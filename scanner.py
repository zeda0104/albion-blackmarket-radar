"""
Albion Online 黑市製造利潤掃描引擎
協調層：整合 AODP API 抓取 (aodp_client)、量化公式計算 (pricing_engine) 與本地快取持久化。
"""

import os
import json
import time
import threading
import concurrent.futures
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional

from aodp_client import SERVERS, AODPClient, ALL_MARKET_CITIES, ROYAL_FIVE_CITIES, _cloud_max_workers
from pricing_engine import (
    RRR_NO_FOCUS,
    RRR_FOCUS,
    MARKET_TAX,
    ORDER_SETUP_FEE,
    _parse_iso_utc,
    _is_newer_ts,
    parse_price_age,
    calculate_safe_batch as _pe_calculate_safe_batch,
    evaluate_bubble_and_trough as _pe_evaluate_bubble_and_trough,
    compute_equipment_materials as _pe_compute_equipment_materials,
    calculate_depth_walk as _pe_calculate_depth_walk,
    recalculate_equipment_metrics as _pe_recalculate_equipment_metrics,
    build_equipment_entry as _pe_build_equipment_entry,
    build_refining_entry as _pe_build_refining_entry,
    REFINING_SIX_CITIES,
)
from items_database import (
    TIERS,
    MATERIAL_TYPES,
    get_all_material_ids,
    get_all_artifact_items,
    get_all_enchant_material_ids,
    get_all_equipment_items,
    get_all_refining_recipes,
    get_all_refining_resource_items,
    calculate_quality_chances,
    MATERIAL_REFINING_CITIES,
)

# 數據目錄與跨城材料/神器/精煉行情持久化檔案路徑
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
MATERIALS_CACHE_FILE = os.path.join(DATA_DIR, "materials_cache.json")
ARTIFACTS_CACHE_FILE = os.path.join(DATA_DIR, "artifacts_cache.json")
REFINING_CACHE_FILE = os.path.join(DATA_DIR, "refining_cache.json")

CITY_SHORT_ZH = {
    "Caerleon": "紅城",
    "Fort Sterling": "白城",
    "Lymhurst": "綠城",
    "Bridgewatch": "黃城",
    "Martlock": "藍城",
    "Thetford": "紫城",
    "Brecilien": "迷霧城",
}


class MarketScanner:
    def __init__(self, server_key: str = "east"):
        self.server_key = server_key
        self.rrr_no_focus = RRR_NO_FOCUS
        self.rrr_focus = RRR_FOCUS
        self.tax = MARKET_TAX
        self.order_fee = ORDER_SETUP_FEE
        self.sell_mode = "order"      # 全部採掛單制 (4% 稅 + 2.5% 掛單費 = 6.5%)
        self.price_basis = "sell_min" # 'sell_min' 或 'buy_max'
        self.journal_subsidy = True
        self.journal_mode = "laborer" # 'laborer' (工人資源產出) 或 'sell' (日誌市價折現) 或 'off'
        self.inner_spec = 100         # 內圈母節點專精 (0~100)
        self.outer_spec = 100         # 外圈單品專精 (0~100)
        self.item_specs: Dict[str, int] = {}
        self.mastery_specs: Dict[str, int] = {}
        self.food = "kraken"          # 'kraken' (+200 阿瓦隆海怪沙拉)
        self.safe_batch_pct = 0.15    # 安全批量基準比例
        self.safe_batch_cap = 50      # 安全批量單品上限封頂 (預設 50 件，防範爆倉賣不完)
        self.bubble_threshold = 0.35  # 暴漲 / 泡泡 / 壓單風險警示門檻 (+35%)
        self.royal_batch_qty = 100    # 皇家製造自訂快捷批量數量 (預設 100 件)

        # 執行緒安全鎖與 AODP HTTP 客戶端（支援測試覆寫 self._http_get）
        self._scan_lock = threading.Lock()
        self.client = AODPClient(
            server_key=server_key,
            http_get_override=lambda url, timeout=12: self._http_get(url, timeout=timeout),
        )
        self.base_url = self.client.base_url
        self.session = self.client.session
        self._cache_lock = self.client._cache_lock
        self.orderbook_cache = self.client.orderbook_cache

        # 快取
        self.last_scan_time: Optional[float] = None
        self.materials_cache: List[Dict[str, Any]] = []
        self.artifacts_cache: List[Dict[str, Any]] = []
        self.enchant_mats_cache: List[Dict[str, Any]] = []
        self.refining_resources_cache: List[Dict[str, Any]] = []
        self.refining_cache: List[Dict[str, Any]] = []
        self.refining_specs: Dict[str, Dict[str, int]] = {}
        self.equipment_cache: List[Dict[str, Any]] = []
        self.custom_rune_prices: Dict[str, Optional[int]] = {"T4": None, "T5": None, "T6": None, "T7": None, "T8": None}
        self.rune_prices_cache: Dict[str, Dict[str, Any]] = {}
        self.is_scanning: bool = False
        self.scan_progress: str = "就緒"

        # 啟動時自動載入本地持久化儲存的跨城材料、神器與精煉行情
        self.load_materials_cache()
        self.load_artifacts_cache()
        self.load_refining_cache()
        if self.materials_cache or self.refining_resources_cache:
            self.recalculate_refining()

    def _http_get(self, url: str, timeout: int = 12):
        """使用共用 Session 發起 GET 請求（含連線重用與 429/5xx 重試）"""
        return self.session.get(url, timeout=timeout)

    def _prune_orderbook_cache(self, now: float, ttl: float = 300.0):
        """委託 AODPClient 清理過期訂單簿快取"""
        self.client.prune_orderbook_cache(now, ttl=ttl)

    def load_materials_cache(self) -> List[Dict[str, Any]]:
        """從本地 data/materials_cache.json 載入跨城材料歷史行情，並即時重算時效性"""
        if not os.path.exists(MATERIALS_CACHE_FILE):
            return []
        try:
            with open(MATERIALS_CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    for m in data:
                        ref_up = m.get("refining_updated_at", "")
                        r_badge, r_lvl, r_hrs = parse_price_age(ref_up)
                        m["refining_age_badge"] = r_badge
                        m["refining_age_level"] = r_lvl
                        m["refining_age_hours"] = round(r_hrs, 1)

                        caer_up = m.get("caerleon_updated_at", "")
                        c_badge, c_lvl, c_hrs = parse_price_age(caer_up)
                        m["caerleon_age_badge"] = c_badge
                        m["caerleon_age_level"] = c_lvl
                        m["caerleon_age_hours"] = round(c_hrs, 1)

                    self.materials_cache = data
                    print(f"[持久化] 已成功從 {MATERIALS_CACHE_FILE} 載入 {len(data)} 款跨城材料行情快取")
                    return data
        except Exception as e:
            print(f"[警告] 讀取材料行情快取失敗: {e}")
        return []

    def save_materials_cache(self, materials_list: List[Dict[str, Any]]):
        """將跨城材料行情持久化寫入本地 data/materials_cache.json，免得下次開啟時忘記"""
        if not materials_list:
            return
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(MATERIALS_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(materials_list, f, ensure_ascii=False, indent=2)
            print(f"[持久化] 已成功將 {len(materials_list)} 款跨城材料行情寫入 {MATERIALS_CACHE_FILE}")
        except Exception as e:
            print(f"[錯誤] 儲存材料行情快取失敗: {e}")

    def load_artifacts_cache(self) -> List[Dict[str, Any]]:
        """從本地 data/artifacts_cache.json 載入跨城神器元件快取並更新時效"""
        if not os.path.exists(ARTIFACTS_CACHE_FILE):
            return []
        try:
            with open(ARTIFACTS_CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    for item in data:
                        c_prices = item.get("city_prices") or {}
                        for _c, cinfo in c_prices.items():
                            b, lvl, _h = parse_price_age(cinfo.get("updated_at", ""))
                            cinfo["age_badge"] = b
                            cinfo["age_level"] = lvl
                    self.artifacts_cache = data
                    print(f"[持久化] 已從 {ARTIFACTS_CACHE_FILE} 載入 {len(data)} 款神器元件行情快取")
                    return data
        except Exception as e:
            print(f"[警告] 讀取神器行情快取失敗: {e}")
        return []

    def save_artifacts_cache(self, artifacts_list: List[Dict[str, Any]]):
        """將跨城神器元件行情持久化寫入本地 data/artifacts_cache.json"""
        if not artifacts_list:
            return
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(ARTIFACTS_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(artifacts_list, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[錯誤] 儲存神器行情快取失敗: {e}")

    def load_refining_cache(self) -> List[Dict[str, Any]]:
        """從本地 data/refining_cache.json 載入原始採集材、T3 精煉材與石磚快取"""
        if not os.path.exists(REFINING_CACHE_FILE):
            return []
        try:
            with open(REFINING_CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    for item in data:
                        c_prices = item.get("city_prices") or {}
                        for _c, cinfo in c_prices.items():
                            b, lvl, _h = parse_price_age(cinfo.get("updated_at", ""))
                            cinfo["age_badge"] = b
                            cinfo["age_level"] = lvl
                    self.refining_resources_cache = data
                    print(f"[持久化] 已從 {REFINING_CACHE_FILE} 載入 {len(data)} 款精煉原始資源快取")
                    return data
        except Exception as e:
            print(f"[警告] 讀取精煉資源快取失敗: {e}")
        return []

    def save_refining_cache(self, resources_list: List[Dict[str, Any]]):
        """將精煉原始資源跨城行情寫入 data/refining_cache.json"""
        if not resources_list:
            return
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(REFINING_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(resources_list, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[錯誤] 儲存精煉資源快取失敗: {e}")

    def _compute_refining_resource_best(self, entry: Dict[str, Any]) -> None:
        city_prices = entry.get("city_prices") or {}
        best_p = 0
        best_c = ""
        for c_name in ROYAL_FIVE_CITIES:
            p = int((city_prices.get(c_name) or {}).get("sell_min", 0) or 0)
            if p > 0 and (best_p == 0 or p < best_p):
                best_p = p
                best_c = c_name
        if best_p <= 0:
            caer_p = int((city_prices.get("Caerleon") or {}).get("sell_min", 0) or 0)
            if caer_p > 0:
                best_p = caer_p
                best_c = "Caerleon"
        entry["best_price"] = best_p
        entry["best_city"] = best_c
        entry["best_city_zh"] = CITY_SHORT_ZH.get(best_c, best_c or "-")

    def fetch_refining_resources(self) -> List[Dict[str, Any]]:
        """抓取 95 款精煉原始資源、T3 基礎精煉材與石磚之六大主城報價（僅 1~2 趟 HTTP）"""
        res_defs = get_all_refining_resource_items()
        all_ids = [r["api_id"] for r in res_defs]
        raw_map = self.client.fetch_refining_resources_raw(all_ids)
        old_map = {r.get("api_id"): r for r in self.refining_resources_cache if r.get("api_id")}

        out: List[Dict[str, Any]] = []
        for rdef in res_defs:
            iid = rdef["api_id"]
            old_item = old_map.get(iid, {})
            old_cities = old_item.get("city_prices") or {}
            city_prices = {}
            for c_name in REFINING_SIX_CITIES:
                c_raw = raw_map.get((iid, c_name), {"sell_min": 0, "buy_max": 0, "updated_at": ""})
                c_old = old_cities.get(c_name, {})
                s_min = int(c_raw.get("sell_min", 0) or 0)
                b_max = int(c_raw.get("buy_max", 0) or 0)
                up_at = c_raw.get("updated_at", "")
                is_manual = False
                old_s = int(c_old.get("sell_min", 0) or 0)
                old_up = c_old.get("updated_at", "")
                if old_s > 0 and (s_min <= 0 or _is_newer_ts(old_up, up_at)):
                    s_min = old_s
                    b_max = int(c_old.get("buy_max", 0) or 0)
                    up_at = old_up
                    is_manual = bool(c_old.get("is_manual", False))
                c_badge, c_lvl, _h = parse_price_age(up_at)
                city_prices[c_name] = {
                    "sell_min": s_min,
                    "buy_max": b_max,
                    "updated_at": up_at,
                    "age_badge": c_badge,
                    "age_level": c_lvl,
                    "is_manual": is_manual,
                }
            entry = {**rdef, "city_prices": city_prices}
            self._compute_refining_resource_best(entry)
            out.append(entry)

        self.refining_resources_cache = out
        self.save_refining_cache(out)
        return out

    def _build_refining_price_lookup(self) -> Dict[str, Dict[str, Dict[str, Any]]]:
        """合併 materials_cache（80 款 T4~T8 精煉材）與 refining_resources_cache（95 款原材/T3/石磚）"""
        lookup: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for m in self.materials_cache or []:
            iid = m.get("api_id")
            if iid and isinstance(m.get("city_prices"), dict):
                lookup[iid] = m["city_prices"]
        for r in self.refining_resources_cache or []:
            iid = r.get("api_id")
            if iid and isinstance(r.get("city_prices"), dict):
                lookup[iid] = r["city_prices"]
        return lookup

    def recalculate_refining(self) -> List[Dict[str, Any]]:
        """依據目前最新價格表與精煉專精配置重算全部 85 條精煉路線"""
        with self._cache_lock:
            lookup = self._build_refining_price_lookup()
            recipes = get_all_refining_recipes()
            tax_rate = (self.tax + self.order_fee) if self.sell_mode == "order" else self.tax
            built = [
                _pe_build_refining_entry(
                    recipe=r,
                    price_lookup=lookup,
                    refining_specs=self.refining_specs,
                    tax_rate=tax_rate,
                )
                for r in recipes
            ]
            self.refining_cache = built
            return built

    def refresh_refining_only(self) -> Dict[str, Any]:
        """獨立極速刷新精煉原材、T3 與石磚報價（~0.5 秒），並同步重算 85 條精煉套利表"""
        t_start = time.time()
        try:
            resources = self.fetch_refining_resources()
            if not self.materials_cache:
                self.fetch_materials()
            refining_list = self.recalculate_refining()
            return {
                "success": True,
                "elapsed": round(time.time() - t_start, 2),
                "refining": refining_list,
                "refining_resources": resources,
                "count": len(refining_list),
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def update_manual_refining_resource_price(self, api_id: str, city: str, price: int) -> Optional[Dict[str, Any]]:
        """手動覆寫精煉原材 / T3 材 / 石磚在指定城市的直購報價 (price == 0 清除手動鎖定)"""
        api_id = str(api_id or "").strip().upper()
        city = str(city or "").strip()
        price = int(price)
        if city not in REFINING_SIX_CITIES:
            raise ValueError(f"不支援的精煉城市名稱: {city}")
        if price < 0:
            raise ValueError("價格不可為負數")

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        updated_item = None
        with self._cache_lock:
            for item in self.refining_resources_cache:
                if item.get("api_id") != api_id:
                    continue
                c_prices = item.setdefault("city_prices", {})
                c_entry = c_prices.setdefault(city, {"sell_min": 0, "buy_max": 0, "updated_at": ""})
                if price > 0:
                    c_entry["sell_min"] = price
                    c_entry["updated_at"] = now_iso
                    c_entry["is_manual"] = True
                    c_entry["age_badge"] = "⚡ 1小時內"
                    c_entry["age_level"] = "fresh"
                else:
                    c_entry["sell_min"] = 0
                    c_entry["updated_at"] = ""
                    c_entry["is_manual"] = False
                    c_entry["age_badge"] = "無記錄"
                    c_entry["age_level"] = "unknown"
                self._compute_refining_resource_best(item)
                updated_item = item
                break

            if updated_item is None:
                return None

            self.save_refining_cache(self.refining_resources_cache)
            self.recalculate_refining()

        return updated_item

    def set_config(
        self,
        server_key: Optional[str] = None,
        rrr_no_focus: Optional[float] = None,
        rrr_focus: Optional[float] = None,
        tax: Optional[float] = None,
        order_fee: Optional[float] = None,
        sell_mode: Optional[str] = None,
        price_basis: Optional[str] = None,
        journal_subsidy: Optional[bool] = None,
        journal_mode: Optional[str] = None,
        inner_spec: Optional[int] = None,
        outer_spec: Optional[int] = None,
        food: Optional[str] = None,
        safe_batch_pct: Optional[float] = None,
        safe_batch_cap: Optional[int] = None,
        bubble_threshold: Optional[float] = None,
        royal_batch_qty: Optional[int] = None,
        custom_rune_prices: Optional[Dict[str, Optional[int]]] = None,
    ):
        if server_key and server_key in SERVERS:
            self.server_key = server_key
            self.client.set_server(server_key)
            self.base_url = self.client.base_url
        if rrr_no_focus is not None:
            self.rrr_no_focus = float(rrr_no_focus)
        if rrr_focus is not None:
            self.rrr_focus = float(rrr_focus)
        if tax is not None:
            self.tax = float(tax)
        if order_fee is not None:
            self.order_fee = float(order_fee)
        if sell_mode in ["instant", "order"]:
            self.sell_mode = sell_mode
        if price_basis in ["sell_min", "buy_max"]:
            self.price_basis = price_basis
        if journal_subsidy is not None:
            self.journal_subsidy = bool(journal_subsidy)
        if journal_mode in ["laborer", "sell", "off"]:
            self.journal_mode = journal_mode
        if inner_spec is not None:
            self.inner_spec = int(inner_spec)
        if outer_spec is not None:
            self.outer_spec = int(outer_spec)
        if food in ["none", "potato", "kraken"]:
            self.food = food
        if safe_batch_pct is not None:
            self.safe_batch_pct = max(0.01, min(1.0, float(safe_batch_pct)))
        if safe_batch_cap is not None:
            self.safe_batch_cap = max(0, int(safe_batch_cap))
        if bubble_threshold is not None:
            self.bubble_threshold = max(0.10, min(2.0, float(bubble_threshold)))
        if royal_batch_qty is not None:
            self.royal_batch_qty = max(1, int(royal_batch_qty))
        if custom_rune_prices is not None:
            self.custom_rune_prices = custom_rune_prices

    def calculate_safe_batch(
        self,
        daily_vol: float,
        unit_cost: int = 0,
        unit_profit: int = 0,
        craftable_qty: Optional[int] = None,
        bubble_risk: str = "stable",
    ) -> int:
        return _pe_calculate_safe_batch(
            daily_vol=daily_vol,
            safe_batch_pct=getattr(self, "safe_batch_pct", 0.15),
            safe_batch_cap=getattr(self, "safe_batch_cap", 50),
            unit_cost=unit_cost,
            unit_profit=unit_profit,
            craftable_qty=craftable_qty,
            bubble_risk=bubble_risk,
        )

    def _evaluate_bubble_and_trough(
        self,
        compat_max_price: int,
        common_7d_avg: int,
        recent_avg_price: int,
        recent_vol: int,
        order_sell_price: int,
    ) -> Dict[str, Any]:
        return _pe_evaluate_bubble_and_trough(
            compat_max_price=compat_max_price,
            common_7d_avg=common_7d_avg,
            recent_avg_price=recent_avg_price,
            recent_vol=recent_vol,
            order_sell_price=order_sell_price,
            bubble_threshold=self.bubble_threshold,
        )

    def fetch_materials(self) -> Dict[tuple, Dict[str, Any]]:
        mat_map = get_all_material_ids()
        mat_prices, caer_depth_map, refining_depth_map = self.client.fetch_material_market_raw(mat_map)

        # 建立本地已持久化之歷史行情對照 (若本次 API 無資料，自動平滑繼承歷史價格，避免丟失)
        old_cache_map = {}
        if self.materials_cache:
            for old_m in self.materials_cache:
                m_key = (old_m.get("mat_type"), old_m.get("tier"))
                old_cache_map[m_key] = old_m

        structured_materials = {}
        for (mat_type, tier), api_id in mat_map.items():
            old_item = old_cache_map.get((mat_type, tier), {})

            # 1. 紅城本地價格 (若 /prices 回傳 0，嘗試以即時訂單簿最低有效賣單補位)
            caer_info = dict(mat_prices.get((api_id, "Caerleon"), {"sell_min": 0, "buy_max": 0, "updated_at": ""}))
            caer_p = caer_info[self.price_basis] if caer_info[self.price_basis] > 0 else caer_info["sell_min"]
            caer_updated_at = caer_info.get("updated_at", "")

            caer_sells = caer_depth_map.get(api_id, [])
            if caer_p <= 0 and caer_sells:
                caer_ob_probe = self._calculate_depth_walk(caer_sells, needed_qty=0, gross_qty=0, fallback_price=0)
                ob_low = caer_ob_probe.get("lowest_price", 0)
                if ob_low > 0:
                    caer_p = ob_low
                    caer_info["sell_min"] = ob_low
                    latest_ob_ts = max((o.get("updated_at", "") for o in caer_ob_probe.get("sell_orders", [])), default="")
                    if latest_ob_ts:
                        caer_updated_at = str(latest_ob_ts).replace("Z", "").split(".")[0]

            # 若本次 API 暫無紅城價格，或本地/手動紀錄時間戳較新，保留既有有效行情
            old_caer_p = old_item.get("caerleon_price", 0)
            old_caer_ts = old_item.get("caerleon_updated_at", "")
            caer_is_manual = False
            if old_caer_p > 0 and (caer_p <= 0 or _is_newer_ts(old_caer_ts, caer_updated_at)):
                caer_p = old_caer_p
                caer_info["sell_min"] = old_item.get("sell_min", caer_p)
                caer_info["buy_max"] = old_item.get("buy_max", 0)
                caer_updated_at = old_caer_ts
                caer_is_manual = bool(old_item.get("caerleon_is_manual", False))

            caer_depth = self._calculate_depth_walk(caer_sells, needed_qty=0, gross_qty=0, fallback_price=caer_p)
            caer_available_qty = caer_depth.get("available_qty", 0)
            if caer_available_qty <= 0 and old_item.get("available_qty", 0) > 0:
                caer_available_qty = old_item.get("available_qty", 0)

            # 2. 對應皇家精煉加成產地城價格
            refining_meta = MATERIAL_REFINING_CITIES.get(mat_type, {})
            refining_city = refining_meta.get("city", "Caerleon")
            refining_city_zh = refining_meta.get("name_zh", refining_city)
            refining_city_short = refining_meta.get("short_name", refining_city)

            ref_info = dict(mat_prices.get((api_id, refining_city), {"sell_min": 0, "buy_max": 0, "updated_at": ""}))
            ref_p = ref_info[self.price_basis] if ref_info[self.price_basis] > 0 else ref_info["sell_min"]
            ref_updated_at = ref_info.get("updated_at", "")

            ref_sells = refining_depth_map.get((refining_city, api_id), [])
            if ref_p <= 0 and ref_sells:
                ref_ob_probe = self._calculate_depth_walk(ref_sells, needed_qty=0, gross_qty=0, fallback_price=0)
                ob_low = ref_ob_probe.get("lowest_price", 0)
                if ob_low > 0:
                    ref_p = ob_low
                    ref_info["sell_min"] = ob_low
                    latest_ob_ts = max((o.get("updated_at", "") for o in ref_ob_probe.get("sell_orders", [])), default="")
                    if latest_ob_ts:
                        ref_updated_at = str(latest_ob_ts).replace("Z", "").split(".")[0]

            old_ref_p = old_item.get("refining_price", 0)
            old_ref_ts = old_item.get("refining_updated_at", "")
            ref_is_manual = False
            if old_ref_p > 0 and (ref_p <= 0 or _is_newer_ts(old_ref_ts, ref_updated_at)):
                ref_p = old_ref_p
                ref_info["sell_min"] = old_item.get("refining_sell_min", ref_p)
                ref_info["buy_max"] = old_item.get("refining_buy_max", 0)
                ref_updated_at = old_ref_ts
                ref_is_manual = bool(old_item.get("refining_is_manual", False))
            elif ref_p <= 0:
                ref_p = caer_p
                ref_updated_at = caer_updated_at

            ref_depth = self._calculate_depth_walk(ref_sells, needed_qty=0, gross_qty=0, fallback_price=ref_p)
            ref_available_qty = ref_depth.get("available_qty", 0)
            if ref_available_qty <= 0 and old_item.get("refining_available_qty", 0) > 0:
                ref_available_qty = old_item.get("refining_available_qty", 0)

            price_diff = caer_p - ref_p if (caer_p > 0 and ref_p > 0) else 0
            price_diff_pct = round((price_diff / caer_p) * 100, 1) if caer_p > 0 and price_diff > 0 else 0.0

            ref_badge, ref_level, ref_hours = parse_price_age(ref_updated_at)
            caer_badge, caer_level, caer_hours = parse_price_age(caer_updated_at)

            all_city_prices = {}
            for c_name in ["Caerleon", "Fort Sterling", "Martlock", "Lymhurst", "Thetford", "Bridgewatch"]:
                c_data = mat_prices.get((api_id, c_name), {"sell_min": 0, "buy_max": 0, "updated_at": ""})
                old_city_data = old_item.get("city_prices", {}).get(c_name, {})
                s_min = c_data.get("sell_min", 0)
                b_max = c_data.get("buy_max", 0)
                c_up = c_data.get("updated_at", "")
                old_c_s = old_city_data.get("sell_min", 0)
                old_c_up = old_city_data.get("updated_at", "")
                if old_c_s > 0 and (s_min <= 0 or _is_newer_ts(old_c_up, c_up)):
                    s_min = old_c_s
                    b_max = old_city_data.get("buy_max", 0)
                    c_up = old_c_up
                c_badge, c_level, _c_hours = parse_price_age(c_up)
                all_city_prices[c_name] = {
                    "sell_min": s_min,
                    "buy_max": b_max,
                    "updated_at": c_up,
                    "age_badge": c_badge,
                    "age_level": c_level,
                }

            structured_materials[(mat_type, tier)] = {
                "mat_type": mat_type,
                "mat_name": MATERIAL_TYPES[mat_type],
                "tier": tier,
                "api_id": api_id,
                "sell_min": caer_info["sell_min"],
                "buy_max": caer_info["buy_max"],
                "price": caer_p if caer_p > 0 else caer_info["sell_min"],
                "caerleon_price": caer_p if caer_p > 0 else caer_info["sell_min"],
                "caerleon_updated_at": caer_updated_at,
                "caerleon_age_badge": caer_badge,
                "caerleon_age_level": caer_level,
                "caerleon_age_hours": round(caer_hours, 1),
                "caerleon_is_manual": caer_is_manual,
                "available_qty": caer_available_qty,
                "is_depth_sufficient": caer_available_qty > 0,
                "depth_lowest_price": caer_depth.get("lowest_price", caer_p),
                "depth_status": caer_depth.get("status", "未知"),
                "refining_city": refining_city,
                "refining_city_zh": refining_city_zh,
                "refining_city_short": refining_city_short,
                "refining_price": ref_p,
                "refining_sell_min": ref_info["sell_min"],
                "refining_buy_max": ref_info["buy_max"],
                "refining_updated_at": ref_updated_at,
                "refining_age_badge": ref_badge,
                "refining_age_level": ref_level,
                "refining_age_hours": round(ref_hours, 1),
                "refining_is_manual": ref_is_manual,
                "refining_available_qty": ref_available_qty,
                "refining_is_depth_sufficient": ref_available_qty > 0,
                "refining_depth_lowest_price": ref_depth.get("lowest_price", ref_p),
                "refining_depth_status": ref_depth.get("status", "未知"),
                "price_diff": price_diff,
                "price_diff_pct": price_diff_pct,
                "city_prices": all_city_prices,
            }

        materials_list = list(structured_materials.values())
        self.materials_cache = materials_list
        self.save_materials_cache(materials_list)
        return structured_materials

    def _compute_artifact_best_prices(self, entry: Dict[str, Any]) -> None:
        """依據 7 城報價重算神器元件的紅城價與皇家五城最低直購價"""
        city_prices = entry.get("city_prices") or {}
        caer_info = city_prices.get("Caerleon", {})
        caer_p = int(caer_info.get("sell_min", 0) or 0)
        caer_up = caer_info.get("updated_at", "")
        caer_badge, caer_lvl, caer_hrs = parse_price_age(caer_up)

        best_royal_p = 0
        best_royal_city = ""
        best_royal_up = ""
        best_royal_manual = False
        for c_name in ROYAL_FIVE_CITIES:
            c_info = city_prices.get(c_name, {})
            p = int(c_info.get("sell_min", 0) or 0)
            if p > 0 and (best_royal_p == 0 or p < best_royal_p):
                best_royal_p = p
                best_royal_city = c_name
                best_royal_up = c_info.get("updated_at", "")
                best_royal_manual = bool(c_info.get("is_manual", False))

        # 若皇家五城皆無賣單，才退而使用紅城價作為皇家備援參考
        if best_royal_p <= 0 and caer_p > 0:
            best_royal_p = caer_p
            best_royal_city = "Caerleon"
            best_royal_up = caer_up
            best_royal_manual = bool(caer_info.get("is_manual", False))

        br_badge, br_lvl, br_hrs = parse_price_age(best_royal_up)
        entry["caerleon_price"] = caer_p
        entry["caerleon_updated_at"] = caer_up
        entry["caerleon_age_badge"] = caer_badge
        entry["caerleon_age_level"] = caer_lvl
        entry["caerleon_age_hours"] = round(caer_hrs, 1)
        entry["caerleon_is_manual"] = bool(caer_info.get("is_manual", False))
        entry["best_royal_price"] = best_royal_p
        entry["best_royal_city"] = best_royal_city
        entry["best_royal_city_zh"] = CITY_SHORT_ZH.get(best_royal_city, best_royal_city or "-")
        entry["best_royal_updated_at"] = best_royal_up
        entry["best_royal_age_badge"] = br_badge
        entry["best_royal_age_level"] = br_lvl
        entry["best_royal_age_hours"] = round(br_hrs, 1)
        entry["best_royal_is_manual"] = best_royal_manual

    def fetch_artifacts(self) -> Dict[str, Dict[str, Any]]:
        """抓取 420 項三階神器元件 (T4~T8) 全城報價並平滑合併本地手動/歷史快取"""
        art_defs = get_all_artifact_items()
        all_ids = [a["api_id"] for a in art_defs]
        raw_map = self.client.fetch_artifact_prices_raw(all_ids)
        old_map = {a.get("api_id"): a for a in self.artifacts_cache if a.get("api_id")}

        structured: Dict[str, Dict[str, Any]] = {}
        for adef in art_defs:
            aid = adef["api_id"]
            old_item = old_map.get(aid, {})
            old_cities = old_item.get("city_prices") or {}
            city_prices = {}
            for c_name in ALL_MARKET_CITIES:
                c_raw = raw_map.get((aid, c_name), {"sell_min": 0, "buy_max": 0, "updated_at": ""})
                c_old = old_cities.get(c_name, {})
                s_min = int(c_raw.get("sell_min", 0) or 0)
                b_max = int(c_raw.get("buy_max", 0) or 0)
                up_at = c_raw.get("updated_at", "")
                is_manual = False
                old_s = int(c_old.get("sell_min", 0) or 0)
                old_up = c_old.get("updated_at", "")
                if old_s > 0 and (s_min <= 0 or _is_newer_ts(old_up, up_at)):
                    s_min = old_s
                    b_max = int(c_old.get("buy_max", 0) or 0)
                    up_at = old_up
                    is_manual = bool(c_old.get("is_manual", False))
                c_badge, c_lvl, _h = parse_price_age(up_at)
                city_prices[c_name] = {
                    "sell_min": s_min,
                    "buy_max": b_max,
                    "updated_at": up_at,
                    "age_badge": c_badge,
                    "age_level": c_lvl,
                    "is_manual": is_manual,
                }
            entry = {
                **adef,
                "city_prices": city_prices,
            }
            self._compute_artifact_best_prices(entry)
            structured[aid] = entry

        artifacts_list = list(structured.values())
        self.artifacts_cache = artifacts_list
        self.save_artifacts_cache(artifacts_list)
        return structured

    def fetch_enchant_materials(self) -> List[Dict[str, Any]]:
        """抓取 T4~T8 符文、魂石、遺跡跨城報價供查價網檢視"""
        raw_map = self.client.fetch_enchant_materials_raw()
        out: List[Dict[str, Any]] = []
        for edef in get_all_enchant_material_ids():
            iid = edef["api_id"]
            city_prices = {}
            best_p = 0
            best_city = ""
            for c_name in ALL_MARKET_CITIES:
                c_raw = raw_map.get((iid, c_name), {"sell_min": 0, "buy_max": 0, "updated_at": ""})
                s_min = int(c_raw.get("sell_min", 0) or 0)
                b_max = int(c_raw.get("buy_max", 0) or 0)
                up_at = c_raw.get("updated_at", "")
                c_badge, c_lvl, _h = parse_price_age(up_at)
                city_prices[c_name] = {
                    "sell_min": s_min,
                    "buy_max": b_max,
                    "updated_at": up_at,
                    "age_badge": c_badge,
                    "age_level": c_lvl,
                }
                if s_min > 0 and (best_p == 0 or s_min < best_p):
                    best_p = s_min
                    best_city = c_name
            out.append({
                **edef,
                "best_price": best_p,
                "best_city": best_city,
                "best_city_zh": CITY_SHORT_ZH.get(best_city, best_city or "-"),
                "city_prices": city_prices,
            })
        self.enchant_mats_cache = out
        return out

    def _compute_equipment_materials(
        self,
        recipe: Dict[str, int],
        tier: str,
        mat_dict: Dict[tuple, Dict[str, Any]],
        artifact_info: Optional[Dict[str, Any]] = None,
        artifact_price_map: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        return _pe_compute_equipment_materials(
            recipe,
            tier,
            mat_dict,
            artifact_info=artifact_info,
            artifact_price_map=artifact_price_map,
        )

    def _sync_materials_to_equipments(
        self,
        mat_dict: Dict[tuple, Dict[str, Any]],
        artifact_price_map: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> None:
        """將最新材料與神器價格字典同步至所有裝備快取並重算成本與利潤指標"""
        if artifact_price_map is None:
            artifact_price_map = {a["api_id"]: a for a in self.artifacts_cache if a.get("api_id")}
        with self._cache_lock:
            if not self.equipment_cache:
                return
            for eq in self.equipment_cache:
                recipe = eq.get("recipe") or {}
                tier = str(eq.get("tier", ""))
                if not recipe or not tier:
                    continue
                is_art = bool(eq.get("is_artifact") and eq.get("artifact_api_id"))
                mat_res = self._compute_equipment_materials(
                    recipe,
                    tier,
                    mat_dict,
                    artifact_info=eq if is_art else None,
                    artifact_price_map=artifact_price_map,
                )
                eq["raw_cost"] = mat_res["raw_cost"]
                eq["craftable_qty"] = mat_res["craftable_qty"]
                eq["is_depth_sufficient"] = mat_res["is_depth_sufficient"]
                eq["missing_materials"] = mat_res["missing_materials"]
                eq["royal_raw_cost"] = mat_res["royal_raw_cost"]
                eq["royal_mats_breakdown"] = mat_res["royal_mats_breakdown"]
                eq["royal_craftable_qty"] = mat_res["royal_craftable_qty"]
                eq["royal_is_depth_sufficient"] = mat_res["royal_is_depth_sufficient"]
                eq["royal_missing_materials"] = mat_res["royal_missing_materials"]
                eq["artifact_caerleon_price"] = mat_res.get("artifact_caerleon_price", 0)
                eq["artifact_royal_price"] = mat_res.get("artifact_royal_price", 0)
                eq["artifact_royal_city"] = mat_res.get("artifact_royal_city", "")
                eq["artifact_royal_city_zh"] = mat_res.get("artifact_royal_city_zh", "")

                re_info = eq.get("rune_enchant")
                if isinstance(re_info, dict) and re_info.get("applicable") and tier.endswith(".1"):
                    flat_tier = f"{tier.split('.')[0]}.0"
                    flat_res = self._compute_equipment_materials(
                        recipe,
                        flat_tier,
                        mat_dict,
                        artifact_info=eq if is_art else None,
                        artifact_price_map=artifact_price_map,
                    )
                    if flat_res["raw_cost"] > 0:
                        re_info["flat_raw_cost"] = flat_res["raw_cost"]
                    if flat_res["royal_raw_cost"] > 0:
                        re_info["royal_flat_raw_cost"] = flat_res["royal_raw_cost"]

            self.recalculate_all_equipments()
        self.recalculate_refining()

    def update_manual_artifact_price(self, api_id: str, city: str, price: int) -> Optional[Dict[str, Any]]:
        """手動覆寫單項神器元件於指定城市之直購價格 (price > 0 鎖定；price == 0 清除手動標記)"""
        api_id = str(api_id or "").strip().upper()
        city = str(city or "").strip()
        price = int(price)
        if city not in ALL_MARKET_CITIES:
            raise ValueError(f"不支援的城市名稱: {city}")
        if price < 0:
            raise ValueError("價格不可為負數")

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        updated_item = None
        with self._cache_lock:
            for item in self.artifacts_cache:
                if item.get("api_id") != api_id:
                    continue
                c_prices = item.setdefault("city_prices", {})
                c_entry = c_prices.setdefault(city, {"sell_min": 0, "buy_max": 0, "updated_at": ""})
                if price > 0:
                    c_entry["sell_min"] = price
                    c_entry["updated_at"] = now_iso
                    c_entry["is_manual"] = True
                    c_entry["age_badge"] = "⚡ 1小時內"
                    c_entry["age_level"] = "fresh"
                else:
                    c_entry["sell_min"] = 0
                    c_entry["updated_at"] = ""
                    c_entry["is_manual"] = False
                    c_entry["age_badge"] = "無記錄"
                    c_entry["age_level"] = "unknown"
                self._compute_artifact_best_prices(item)
                updated_item = item
                break

            if updated_item is None:
                return None

            self.save_artifacts_cache(self.artifacts_cache)
            mat_dict = {(m["mat_type"], m["tier"]): m for m in self.materials_cache}
            art_map = {a["api_id"]: a for a in self.artifacts_cache if a.get("api_id")}
            self._sync_materials_to_equipments(mat_dict, artifact_price_map=art_map)

        return updated_item

    def refresh_artifacts_only(self) -> Dict[str, Any]:
        """獨立快速刷新 420 項神器元件與符文/魂石/遺跡全城報價，並同步重算裝備成本"""
        t_start = time.time()
        try:
            art_map = self.fetch_artifacts()
            enchant_list = self.fetch_enchant_materials()
            mat_dict = {(m["mat_type"], m["tier"]): m for m in self.materials_cache}
            self._sync_materials_to_equipments(mat_dict, artifact_price_map=art_map)
            return {
                "success": True,
                "elapsed": round(time.time() - t_start, 2),
                "artifacts": self.artifacts_cache,
                "enchant_mats": enchant_list,
                "count": len(self.artifacts_cache),
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def update_manual_material_price(self, mat_type: str, tier: str, city_scope: str, price: int) -> Optional[Dict[str, Any]]:
        """手動覆寫單項原物料報價 (price > 0 鎖定較新時間戳避免被舊 API 覆蓋；price == 0 清除手動標記)"""
        mat_type = str(mat_type or "").strip().upper()
        tier = str(tier or "").strip()
        city_scope = str(city_scope or "").strip().lower()
        price = int(price)

        if mat_type not in MATERIAL_TYPES:
            raise ValueError(f"不支援的材料類型: {mat_type}")
        if tier not in TIERS:
            raise ValueError(f"不支援的材料階級: {tier}")
        if city_scope not in ("refining", "caerleon"):
            raise ValueError(f"不支援的城市範圍: {city_scope}")
        if price < 0:
            raise ValueError("價格不可為負數")

        if not self.materials_cache:
            self.load_materials_cache()

        updated_item = None
        with self._cache_lock:
            for item in self.materials_cache:
                if item.get("mat_type") == mat_type and str(item.get("tier")) == tier:
                    updated_item = item
                    break

            if updated_item is None:
                return None

            refining_city = updated_item.get("refining_city") or MATERIAL_REFINING_CITIES.get(mat_type, {}).get("city", "Caerleon")
            city_prices = updated_item.setdefault("city_prices", {})

            if price > 0:
                now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
                badge, lvl, hrs = parse_price_age(now_iso)
                if city_scope == "refining":
                    updated_item["refining_price"] = price
                    updated_item["refining_sell_min"] = price
                    updated_item["refining_updated_at"] = now_iso
                    updated_item["refining_age_badge"] = badge
                    updated_item["refining_age_level"] = lvl
                    updated_item["refining_age_hours"] = round(hrs, 1)
                    updated_item["refining_is_manual"] = True
                    updated_item["refining_depth_lowest_price"] = price
                    updated_item["refining_available_qty"] = max(int(updated_item.get("refining_available_qty", 0) or 0), 9999)
                    updated_item["refining_is_depth_sufficient"] = True
                    c_entry = city_prices.setdefault(refining_city, {"sell_min": 0, "buy_max": 0, "updated_at": "", "age_badge": "無記錄", "age_level": "unknown"})
                    c_entry["sell_min"] = price
                    c_entry["updated_at"] = now_iso
                    c_entry["age_badge"] = badge
                    c_entry["age_level"] = lvl
                else:
                    updated_item["price"] = price
                    updated_item["caerleon_price"] = price
                    updated_item["sell_min"] = price
                    updated_item["caerleon_updated_at"] = now_iso
                    updated_item["caerleon_age_badge"] = badge
                    updated_item["caerleon_age_level"] = lvl
                    updated_item["caerleon_age_hours"] = round(hrs, 1)
                    updated_item["caerleon_is_manual"] = True
                    updated_item["depth_lowest_price"] = price
                    updated_item["available_qty"] = max(int(updated_item.get("available_qty", 0) or 0), 9999)
                    updated_item["is_depth_sufficient"] = True
                    c_entry = city_prices.setdefault("Caerleon", {"sell_min": 0, "buy_max": 0, "updated_at": "", "age_badge": "無記錄", "age_level": "unknown"})
                    c_entry["sell_min"] = price
                    c_entry["updated_at"] = now_iso
                    c_entry["age_badge"] = badge
                    c_entry["age_level"] = lvl

                caer_p = updated_item.get("caerleon_price", 0) or 0
                ref_p = updated_item.get("refining_price", 0) or 0
                price_diff = caer_p - ref_p if (caer_p > 0 and ref_p > 0) else 0
                updated_item["price_diff"] = price_diff
                updated_item["price_diff_pct"] = round((price_diff / caer_p) * 100, 1) if caer_p > 0 and price_diff > 0 else 0.0
            else:
                if city_scope == "refining":
                    updated_item["refining_updated_at"] = ""
                    updated_item["refining_is_manual"] = False
                    updated_item["refining_age_badge"] = "無記錄"
                    updated_item["refining_age_level"] = "unknown"
                    updated_item["refining_age_hours"] = 999.0
                    if refining_city in city_prices:
                        city_prices[refining_city]["updated_at"] = ""
                        city_prices[refining_city]["age_badge"] = "無記錄"
                        city_prices[refining_city]["age_level"] = "unknown"
                else:
                    updated_item["caerleon_updated_at"] = ""
                    updated_item["caerleon_is_manual"] = False
                    updated_item["caerleon_age_badge"] = "無記錄"
                    updated_item["caerleon_age_level"] = "unknown"
                    updated_item["caerleon_age_hours"] = 999.0
                    if "Caerleon" in city_prices:
                        city_prices["Caerleon"]["updated_at"] = ""
                        city_prices["Caerleon"]["age_badge"] = "無記錄"
                        city_prices["Caerleon"]["age_level"] = "unknown"

            self.save_materials_cache(self.materials_cache)
            mat_dict = {(m["mat_type"], m["tier"]): m for m in self.materials_cache}
            self._sync_materials_to_equipments(mat_dict)

        return updated_item

    def refresh_materials_only(self) -> Dict[str, Any]:
        """獨立主動更新跨城材料行情與訂單簿深度 (極速 ~1-2 秒)，同步重算裝備成本並持久化儲存"""
        t_start = time.time()
        try:
            mat_dict = self.fetch_materials()
            materials_list = list(mat_dict.values())
            with self._cache_lock:
                self.materials_cache = materials_list
                self._sync_materials_to_equipments(mat_dict)

            elapsed = time.time() - t_start
            fresh_cnt = 0
            stale_cnt = 0
            exp_cnt = 0
            for m in materials_list:
                lvl = m.get("refining_age_level", "unknown")
                if lvl in ["fresh", "recent"]:
                    fresh_cnt += 1
                elif lvl == "stale":
                    stale_cnt += 1
                else:
                    exp_cnt += 1

            return {
                "success": True,
                "elapsed": elapsed,
                "materials": materials_list,
                "count": len(materials_list),
                "stats": {
                    "fresh": fresh_cnt,
                    "stale": stale_cnt,
                    "expired": exp_cnt,
                },
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def fetch_journal_prices(self) -> Dict[str, int]:
        return self.client.fetch_journal_prices()

    def fetch_rune_prices(self) -> Dict[str, Dict[str, Any]]:
        """取得紅城符石掛單收購價並套用自訂覆寫與保守保底"""
        fallback_map = {
            "T4": 14,
            "T5": 50,
            "T6": 320,
            "T7": 1500,
            "T8": 6000,
        }
        raw_map = self.client.fetch_rune_prices_raw()
        results: Dict[str, Dict[str, Any]] = {}

        for t_key, fallback in fallback_map.items():
            raw = raw_map.get(t_key, {"api_buy": 0, "api_sell": 0, "updated_at": ""})
            custom_p = self.custom_rune_prices.get(t_key)
            if custom_p is not None and custom_p > 0:
                eff = custom_p
                is_custom = True
            else:
                b_max = raw.get("api_buy", 0)
                eff = b_max if b_max > 0 else fallback
                is_custom = False

            results[t_key] = {
                "api_buy": raw.get("api_buy", 0),
                "api_sell": raw.get("api_sell", 0),
                "effective_price": eff,
                "updated_at": raw.get("updated_at", ""),
                "is_custom": is_custom,
            }

        self.rune_prices_cache = results
        return results

    def fetch_black_market_prices(self, item_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        return self.client.fetch_black_market_prices(item_ids)

    def fetch_black_market_history(self, item_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        return self.client.fetch_black_market_history(item_ids)

    def run_full_scan(self) -> Dict[str, Any]:
        if not self._scan_lock.acquire(blocking=False):
            return {"success": False, "message": "正在更新中，請稍候..."}
        self.is_scanning = True
        self.scan_progress = "正在並發抓取精煉材料、420 款神器元件、黑市買單、歷史深度與皇家預估市價..."
        t_start = time.time()

        try:
            equipments = get_all_equipment_items()
            all_equipment_ids = [eq["api_id"] for eq in equipments]

            with concurrent.futures.ThreadPoolExecutor(max_workers=_cloud_max_workers(3)) as executor:
                fut_mat = executor.submit(self.fetch_materials)
                fut_art = executor.submit(self.fetch_artifacts)
                fut_ench = executor.submit(self.fetch_enchant_materials)
                fut_ref = executor.submit(self.fetch_refining_resources)
                fut_prices = executor.submit(self.client.fetch_equipment_prices_combined, all_equipment_ids, True)
                fut_hist = executor.submit(self.fetch_black_market_history, all_equipment_ids)
                fut_journal = executor.submit(self.fetch_journal_prices)
                fut_rune = executor.submit(self.fetch_rune_prices)

                mat_dict = fut_mat.result()
                art_map = fut_art.result()
                enchant_list = fut_ench.result()
                refining_res_list = fut_ref.result()
                bm_prices, royal_emv_prices = fut_prices.result()
                bm_history = fut_hist.result()
                journal_prices = fut_journal.result()
                rune_prices_map = fut_rune.result()

            self.scan_progress = "正在計算利潤、神器 0% 返還成本、皇家預估市價與日誌工人收益..."
            q_chances = calculate_quality_chances(self.inner_spec, self.outer_spec, self.food, False)["chances"]
            processed_equipments = [
                _pe_build_equipment_entry(
                    eq=eq,
                    mat_dict=mat_dict,
                    bm_prices=bm_prices,
                    bm_history=bm_history,
                    journal_prices=journal_prices,
                    rune_prices_map=rune_prices_map,
                    cfg=self,
                    q_chances=q_chances,
                    artifact_price_map=art_map,
                    royal_emv_prices=royal_emv_prices,
                )
                for eq in equipments
            ]

            materials_list = list(mat_dict.values())
            artifacts_list = list(art_map.values())
            now_done = time.time()
            with self._cache_lock:
                self.materials_cache = materials_list
                self.artifacts_cache = artifacts_list
                self.enchant_mats_cache = enchant_list
                self.refining_resources_cache = refining_res_list
                self.equipment_cache = processed_equipments
                self.last_scan_time = now_done
            refining_list = self.recalculate_refining()
            elapsed = now_done - t_start
            self.scan_progress = f"更新完成 (耗時 {elapsed:.2f} 秒，共 {len(processed_equipments)} 件裝備)"

            return {
                "success": True,
                "elapsed": elapsed,
                "total_items": len(processed_equipments),
                "timestamp": self.last_scan_time,
                "materials": materials_list,
                "artifacts": artifacts_list,
                "enchant_mats": enchant_list,
                "refining": refining_list,
                "refining_resources": refining_res_list,
                "equipments": processed_equipments,
                "rune_prices": rune_prices_map,
            }
        except Exception as e:
            self.scan_progress = f"掃描失敗: {str(e)}"
            return {"success": False, "error": str(e)}
        finally:
            self.is_scanning = False
            self._scan_lock.release()

    def recalculate_equipment_metrics(self, eq: Dict[str, Any], q_chances: Optional[Dict[int, float]] = None) -> Dict[str, Any]:
        return _pe_recalculate_equipment_metrics(eq, self, q_chances=q_chances)

    def recalculate_all_equipments(self) -> None:
        """依據當前設定批次重算快取中所有裝備指標"""
        with self._cache_lock:
            if not self.equipment_cache:
                return
            q_chances = calculate_quality_chances(self.inner_spec, self.outer_spec, self.food, False)["chances"]
            for eq in self.equipment_cache:
                self.recalculate_equipment_metrics(eq, q_chances=q_chances)

    def fetch_market_depth(self, items: List[Dict[str, Any]], location: str = "Caerleon", server_key: Optional[str] = None) -> Dict[str, Any]:
        """獵取市場供貨深度並精算買齊材料之正確價格與滑價"""
        norm_location, server, now = self.client.fetch_orderbooks_for_items(
            items, location=location, server_key=server_key
        )

        results = {}
        for item in items:
            api_id = item.get("api_id")
            if not api_id:
                continue
            needed_qty = int(item.get("needed_qty", 0))
            gross_qty = int(item.get("gross_qty", needed_qty))
            fallback_price = int(item.get("fallback_price", 0))

            cache_key = (server, norm_location, api_id)
            with self._cache_lock:
                order_data = self.orderbook_cache.get(cache_key) or self.orderbook_cache.get((server, location, api_id), {})
            sell_orders = order_data.get("sell", [])
            buy_orders = order_data.get("buy", [])

            if api_id.endswith("_RUNE"):
                valid_buy_prices = [int(o.get("price", 0)) for o in buy_orders if int(o.get("price", 0)) > 0]
                best_buy = max(valid_buy_prices) if valid_buy_prices else fallback_price
                if best_buy <= 0:
                    best_buy = fallback_price
                if best_buy <= 0:
                    t_k = api_id.split("_")[0]
                    best_buy = {"T4": 14, "T5": 50, "T6": 320, "T7": 1500, "T8": 6000}.get(t_k, 50)

                total_cost = needed_qty * best_buy
                results[api_id] = {
                    "api_id": api_id,
                    "location": norm_location,
                    "is_sufficient": True,
                    "gross_sufficient": True,
                    "available_qty": sum(int(o.get("amount", 0)) for o in sell_orders) if sell_orders else needed_qty,
                    "needed_qty": needed_qty,
                    "gross_qty": gross_qty,
                    "shortfall": 0,
                    "avg_unit_price": best_buy,
                    "lowest_price": best_buy,
                    "total_cost": total_cost,
                    "slippage_pct": 0.0,
                    "status": "充足 (買單掛單收購)",
                    "consumed_orders": [],
                    "sell_orders": sell_orders[:20] if sell_orders else [],
                    "is_buy_order_mode": True,
                    "buy_order_unit_price": best_buy,
                    "buy_order_note": "📌 符石一律採用集市買單 (Buy Order) 掛單收購，避免直購吃單溢價",
                    "cached_at": order_data.get("timestamp", now),
                    "cached_at_formatted": datetime.fromtimestamp(order_data.get("timestamp", now)).strftime("%H:%M:%S"),
                }
            else:
                depth_info = self._calculate_depth_walk(sell_orders, needed_qty, gross_qty, fallback_price)
                depth_info["api_id"] = api_id
                depth_info["location"] = norm_location
                depth_info["cached_at"] = order_data.get("timestamp", now)
                depth_info["cached_at_formatted"] = datetime.fromtimestamp(order_data.get("timestamp", now)).strftime("%H:%M:%S")
                results[api_id] = depth_info

        return results

    def _calculate_depth_walk(self, raw_sell_orders: List[Dict[str, Any]], needed_qty: int, gross_qty: int, fallback_price: int = 0) -> Dict[str, Any]:
        return _pe_calculate_depth_walk(raw_sell_orders, needed_qty, gross_qty, fallback_price=fallback_price)
