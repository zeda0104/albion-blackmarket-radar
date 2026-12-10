"""
Albion Online 黑市製造利潤掃描引擎
資料來源：Albion Data Client / AODP API
計算基準：以一般(Normal)、優良(Good)、出眾(Outstanding)為實戰參考，排除不實用的傑作灌水
"""

import os
import json
import math
import time
import threading
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import concurrent.futures
from urllib.parse import unquote, quote
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from items_database import (
    TIERS, QUALITY_MAP, MATERIAL_TYPES,
    EQUIPMENT_DEFINITIONS, get_all_material_ids, get_all_equipment_items,
    get_journal_stats, calculate_quality_chances, get_item_focus_cost,
    MATERIAL_REFINING_CITIES, CITY_CRAFTING_BONUSES, get_item_royal_city_info
)

SERVERS = {
    "east": "https://east.albion-online-data.com/api/v2/stats",
    "west": "https://west.albion-online-data.com/api/v2/stats",
    "europe": "https://europe.albion-online-data.com/api/v2/stats"
}

# 數據目錄與跨城材料行情持久化檔案路徑
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
MATERIALS_CACHE_FILE = os.path.join(DATA_DIR, "materials_cache.json")

# 紅城製造返還率
RRR_NO_FOCUS = 0.152   # 無專注 15.2%
RRR_FOCUS = 0.479      # 專注 47.9%
MARKET_TAX = 0.04      # 即時砸單特權稅 4.0%
ORDER_SETUP_FEE = 0.025 # 批量掛單設定費 2.5%

def _parse_iso_utc(ts: str) -> Optional[datetime]:
    """解析 ISO UTC 時間字串，無效或 0001 占位時間回傳 None"""
    if not ts or str(ts).startswith("0001"):
        return None
    try:
        dt_clean = str(ts).strip().replace(" ", "T").replace("Z", "").split(".")[0]
        if "+" in dt_clean:
            dt_clean = dt_clean.split("+")[0]
        return datetime.fromisoformat(dt_clean).replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _is_newer_ts(ts_a: str, ts_b: str) -> bool:
    """比較兩個 UTC 時間字串，若 ts_a 有效且嚴格新於 ts_b（或 ts_b 無效）回傳 True"""
    dt_a = _parse_iso_utc(ts_a)
    if dt_a is None:
        return False
    dt_b = _parse_iso_utc(ts_b)
    if dt_b is None:
        return True
    return dt_a > dt_b


def parse_price_age(target_date: str) -> tuple:
    """計算市場價格更新時效性，回傳 (badge, level, hours)"""
    price_age_hours = 999.0
    dt_obj = _parse_iso_utc(target_date)
    if dt_obj is not None:
        now_utc = datetime.now(timezone.utc)
        price_age_hours = max(0.0, (now_utc - dt_obj).total_seconds() / 3600.0)

    if price_age_hours <= 1.0:
        return "⚡ 1小時內", "fresh", price_age_hours
    elif price_age_hours <= 24.0:
        return f"🕒 {int(round(price_age_hours))}小時前", "recent", price_age_hours
    elif price_age_hours <= 72.0:
        d = max(1, int(round(price_age_hours / 24.0)))
        return f"⚠️ {d}天前", "stale", price_age_hours
    elif price_age_hours < 999.0:
        d = int(round(price_age_hours / 24.0))
        return f"🚨 {d}天前", "expired", price_age_hours
    else:
        return "無記錄", "unknown", price_age_hours

class MarketScanner:
    def __init__(self, server_key: str = "east"):
        self.server_key = server_key
        self.base_url = SERVERS.get(server_key, SERVERS["east"])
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
        
        # 執行緒安全鎖與共用 HTTP Session（含連線池與 429/5xx 自動退避重試）
        self._scan_lock = threading.Lock()
        self._cache_lock = threading.RLock()
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': 'AlbionRadar/2.0'})
        _adapter = HTTPAdapter(
            pool_connections=16,
            pool_maxsize=16,
            max_retries=Retry(
                total=2,
                backoff_factor=0.5,
                status_forcelist=[429, 500, 502, 503, 504],
                allowed_methods=["GET"],
            ),
        )
        self.session.mount("https://", _adapter)
        self.session.mount("http://", _adapter)

        # 快取
        self.last_scan_time: Optional[float] = None
        self.materials_cache: List[Dict[str, Any]] = []
        self.equipment_cache: List[Dict[str, Any]] = []
        self.orderbook_cache: Dict[tuple, Dict[str, Any]] = {}
        self.custom_rune_prices: Dict[str, Optional[int]] = {"T4": None, "T5": None, "T6": None, "T7": None, "T8": None}
        self.rune_prices_cache: Dict[str, Dict[str, Any]] = {}
        self.is_scanning: bool = False
        self.scan_progress: str = "就緒"

        # 啟動時自動載入本地持久化儲存的跨城材料行情 (免得下次開啟時忘記)
        self.load_materials_cache()

    def _http_get(self, url: str, timeout: int = 12):
        """使用共用 Session 發起 GET 請求（含連線重用與 429/5xx 重試）"""
        return self.session.get(url, timeout=timeout)

    def _prune_orderbook_cache(self, now: float, ttl: float = 300.0):
        """當訂單簿快取超過 500 筆時清理過期項目，避免長期運行記憶體膨脹"""
        with self._cache_lock:
            if len(self.orderbook_cache) <= 500:
                return
            expired_keys = [
                k for k, v in self.orderbook_cache.items()
                if now - v.get("timestamp", 0) > ttl
            ]
            for k in expired_keys:
                self.orderbook_cache.pop(k, None)

    def load_materials_cache(self) -> List[Dict[str, Any]]:
        """從本地 data/materials_cache.json 載入跨城材料歷史行情，並即時重算時效性"""
        if not os.path.exists(MATERIALS_CACHE_FILE):
            return []
        try:
            with open(MATERIALS_CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    for m in data:
                        # 產地時效
                        ref_up = m.get("refining_updated_at", "")
                        r_badge, r_lvl, r_hrs = parse_price_age(ref_up)
                        m["refining_age_badge"] = r_badge
                        m["refining_age_level"] = r_lvl
                        m["refining_age_hours"] = round(r_hrs, 1)

                        # 紅城時效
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

    def set_config(self, server_key: Optional[str] = None, 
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
                   custom_rune_prices: Optional[Dict[str, Optional[int]]] = None):
        if server_key and server_key in SERVERS:
            self.server_key = server_key
            self.base_url = SERVERS[server_key]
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
        craftable_qty: int = 0,
        bubble_risk: str = "stable",
    ) -> int:
        """依黑市真實消化量、單次利潤門檻、資金風控與現貨深度計算防卡單安全批量"""
        if daily_vol < 1.0:
            return 1

        pct = getattr(self, "safe_batch_pct", 0.15)
        if daily_vol <= 100:
            base_qty = daily_vol * pct
        else:
            base_qty = 100.0 * pct + math.sqrt((daily_vol - 100.0) * 100.0) * pct * 0.5

        anti_stuck_cap = max(1, int(math.floor(daily_vol * 0.25)))
        qty = max(1, int(round(base_qty)))

        TARGET_BATCH_PROFIT = 50000
        if unit_profit > 0 and qty * unit_profit < TARGET_BATCH_PROFIT:
            profit_need = math.ceil(TARGET_BATCH_PROFIT / unit_profit)
            qty = min(max(qty, profit_need), anti_stuck_cap)

        if unit_cost > 0:
            capital_cap = max(1, int(1_500_000 // unit_cost))
            qty = min(qty, capital_cap)

        if craftable_qty > 0:
            qty = min(qty, int(craftable_qty))

        if bubble_risk == "high_risk":
            qty = max(1, qty // 2)

        if hasattr(self, "safe_batch_cap") and self.safe_batch_cap > 0:
            qty = min(qty, self.safe_batch_cap)

        return max(1, int(qty))

    def _evaluate_bubble_and_trough(
        self,
        compat_max_price: int,
        common_7d_avg: int,
        recent_avg_price: int,
        recent_vol: int,
        order_sell_price: int,
    ) -> Dict[str, Any]:
        """分軌評估暴漲泡沫 (即時買單 vs 7日均價) 與真實成交低谷 (近1~2日實際成交 vs 7日均價)"""
        live_ratio = round((compat_max_price - common_7d_avg) / float(common_7d_avg), 3) if (compat_max_price > 0 and common_7d_avg > 0) else 0.0
        trough_ratio = round((recent_avg_price - common_7d_avg) / float(common_7d_avg), 3) if (recent_avg_price > 0 and common_7d_avg > 0) else 0.0

        if compat_max_price > 0 and common_7d_avg > 0 and live_ratio >= self.bubble_threshold:
            pct_val = int(round(live_ratio * 100))
            return {
                "bubble_risk": "high_risk",
                "bubble_ratio": live_ratio,
                "trough_ratio": trough_ratio,
                "bubble_badge": f"⚠️ 暴漲 +{pct_val}%",
                "bubble_tip": "",
            }
        if recent_avg_price > 0 and common_7d_avg > 0 and trough_ratio <= -0.15:
            pct_val = int(round(trough_ratio * 100))
            return {
                "bubble_risk": "trough",
                "bubble_ratio": trough_ratio,
                "trough_ratio": trough_ratio,
                "bubble_badge": f"💎 成交低谷 {pct_val}%",
                "bubble_tip": (
                    f"近 1~2 日實際成交均價 ({recent_avg_price:,} 銀，量 {recent_vol} 件) "
                    f"低於 7 天成交均價 ({common_7d_avg:,} 銀) {abs(pct_val)}%，屬於真實成交低谷；"
                    f"建議以穩健價 ({order_sell_price:,} 銀) 掛單等待回溫。"
                ),
            }
        if compat_max_price > 0 and common_7d_avg == 0:
            return {
                "bubble_risk": "low_history",
                "bubble_ratio": 0.0,
                "trough_ratio": trough_ratio,
                "bubble_badge": "🆕 歷史單少",
                "bubble_tip": "此商品過去一週黑市成交量極少，建議小批量試水溫。",
            }
        return {
            "bubble_risk": "stable",
            "bubble_ratio": trough_ratio if (recent_avg_price > 0 and common_7d_avg > 0) else live_ratio,
            "trough_ratio": trough_ratio,
            "bubble_badge": "🟢 價格穩健",
            "bubble_tip": "近期成交與一週均價相當吻合，流動性消化正常，適宜依安全批量穩定出貨。",
        }

    def fetch_materials(self) -> Dict[tuple, Dict[str, Any]]:
        mat_map = get_all_material_ids()
        all_ids = list(mat_map.values())
        headers = {'User-Agent': 'AlbionRadar/2.0'}
        mat_prices = {}
        
        chunk_size = 50
        chunks = [all_ids[i:i + chunk_size] for i in range(0, len(all_ids), chunk_size)]
        
        # 同時抓取紅城與五大皇家精煉產地城行情
        locations_str = "Caerleon,Fort%20Sterling,Lymhurst,Bridgewatch,Martlock,Thetford"
        for chunk in chunks:
            ids_str = ",".join(chunk)
            url = f"{self.base_url}/prices/{ids_str}?locations={locations_str}&qualities=1"
            try:
                resp = self._http_get(url, timeout=12)
                if resp.status_code == 200:
                    for item in resp.json():
                        item_id = item.get("item_id")
                        city = item.get("city", "Caerleon")
                        s_min = item.get("sell_price_min", 0)
                        b_max = item.get("buy_price_max", 0)
                        key = (item_id, city)
                        mat_prices[key] = {
                            "sell_min": s_min if s_min > 0 else 0,
                            "buy_max": b_max if b_max > 0 else 0,
                            "updated_at": item.get("sell_price_min_date", "")
                        }
            except Exception as e:
                print(f"Error fetching materials: {e}")

        # 抓取紅城原物料即時訂單簿深度 (分批抓取確保不超長)
        caer_depth_map = {}
        try:
            now_ts = time.time()
            for ch in [all_ids[i:i + 50] for i in range(0, len(all_ids), 50)]:
                caer_ob_url = f"{self.base_url}/orderbook/{','.join(ch)}?locations=Caerleon&qualities=1"
                ob_resp = self._http_get(caer_ob_url, timeout=12)
                if ob_resp.status_code == 200:
                    for entry in ob_resp.json():
                        eid = entry.get("item_id")
                        sells = entry.get("sell", [])
                        buys = entry.get("buy", [])
                        ck = (self.server_key, "Caerleon", eid)
                        with self._cache_lock:
                            self.orderbook_cache[ck] = {
                                "timestamp": now_ts,
                                "sell": sells,
                                "buy": buys
                            }
                        caer_depth_map[eid] = sells
        except Exception as e:
            print(f"[警告] 抓取紅城原料訂單簿失敗: {e}")

        # 同步抓取五大皇家精煉產地城原物料即時訂單簿深度 (白城木材、藍城皮革、綠城布料、紫城鐵礦、黃城石塊)
        refining_depth_map = {}
        city_mat_ids = {}
        for (mat_type, tier), api_id in mat_map.items():
            refining_meta = MATERIAL_REFINING_CITIES.get(mat_type, {})
            rcity = refining_meta.get("city", "Caerleon")
            city_mat_ids.setdefault(rcity, set()).add(api_id)

        def fetch_city_orderbook(city, ids):
            if not ids or city == "Caerleon":
                return city, {}
            u = f"{self.base_url}/orderbook/{','.join(ids)}?locations={quote(city)}&qualities=1"
            try:
                r = self._http_get(u, timeout=12)
                if r.status_code == 200:
                    c_map = {}
                    now_ts = time.time()
                    for entry in r.json():
                        eid = entry.get("item_id")
                        sells = entry.get("sell", [])
                        buys = entry.get("buy", [])
                        ck = (self.server_key, city, eid)
                        with self._cache_lock:
                            self.orderbook_cache[ck] = {
                                "timestamp": now_ts,
                                "sell": sells,
                                "buy": buys
                            }
                        c_map[eid] = sells
                    return city, c_map
            except Exception as e:
                print(f"[警告] 抓取 {city} 原料訂單簿失敗: {e}")
            return city, {}

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ob_executor:
            ob_futures = [ob_executor.submit(fetch_city_orderbook, city, list(ids)) for city, ids in city_mat_ids.items()]
            for fut in concurrent.futures.as_completed(ob_futures):
                c_name, c_sells = fut.result()
                for eid, sells in c_sells.items():
                    refining_depth_map[(c_name, eid)] = sells

        self._prune_orderbook_cache(time.time())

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

            # 計算紅城訂單簿現貨總量 (已透過 _calculate_depth_walk 徹底排除幽靈單)
            caer_depth = self._calculate_depth_walk(caer_sells, needed_qty=0, gross_qty=0, fallback_price=caer_p)
            caer_available_qty = caer_depth.get("available_qty", 0)
            if caer_available_qty <= 0 and old_item.get("available_qty", 0) > 0:
                caer_available_qty = old_item.get("available_qty", 0)

            # 2. 對應皇家精煉加成產地城價格 (木材->白城, 皮革->藍城, 布料->綠城, 鐵錠->紫城, 石磚->黃城)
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

            # 若本次 API 暫無產地價格，或本地/手動紀錄時間戳較新，保留既有有效產地行情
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
                # 若完全無數據，安全保底退回紅城價
                ref_p = caer_p
                ref_updated_at = caer_updated_at

            # 計算精煉產地城訂單簿現貨總量
            ref_depth = self._calculate_depth_walk(ref_sells, needed_qty=0, gross_qty=0, fallback_price=ref_p)
            ref_available_qty = ref_depth.get("available_qty", 0)
            if ref_available_qty <= 0 and old_item.get("refining_available_qty", 0) > 0:
                ref_available_qty = old_item.get("refining_available_qty", 0)

            # 價差與省錢幅度
            price_diff = caer_p - ref_p if (caer_p > 0 and ref_p > 0) else 0
            price_diff_pct = round((price_diff / caer_p) * 100, 1) if caer_p > 0 and price_diff > 0 else 0.0

            ref_badge, ref_level, ref_hours = parse_price_age(ref_updated_at)
            caer_badge, caer_level, caer_hours = parse_price_age(caer_updated_at)

            # 彙整五大城行情快照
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
                c_badge, c_level, c_hours = parse_price_age(c_up)
                all_city_prices[c_name] = {
                    "sell_min": s_min,
                    "buy_max": b_max,
                    "updated_at": c_up,
                    "age_badge": c_badge,
                    "age_level": c_level
                }

            structured_materials[(mat_type, tier)] = {
                "mat_type": mat_type,
                "mat_name": MATERIAL_TYPES[mat_type],
                "tier": tier,
                "api_id": api_id,
                # 紅城本地行情 (相容既有模型)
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
                # 皇家精煉產地直供行情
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
                "city_prices": all_city_prices
            }

        # 自動將最新抓取之跨城材料行情持久化寫入本地 data/materials_cache.json
        materials_list = list(structured_materials.values())
        self.materials_cache = materials_list
        self.save_materials_cache(materials_list)
        return structured_materials

    def _compute_equipment_materials(self, recipe: Dict[str, int], tier: str, mat_dict: Dict[tuple, Dict[str, Any]]) -> Dict[str, Any]:
        """從最新材料字典計算紅城直購與皇家產地的原成本、盤口可製造量與材料明細"""
        raw_cost = 0
        craftable_qty = 999999
        has_invalid_mat = False
        for mat_type, count in recipe.items():
            mat_info = mat_dict.get((mat_type, tier))
            p = mat_info.get("caerleon_price", 0) if mat_info else 0
            if not mat_info or p <= 0:
                has_invalid_mat = True
                craftable_qty = 0
                break
            raw_cost += count * p
            mat_avail = mat_info.get("available_qty", 0)
            if mat_avail < count:
                craftable_qty = 0
            else:
                craftable_qty = min(craftable_qty, mat_avail // count)
        if has_invalid_mat or craftable_qty == 999999:
            craftable_qty = 0

        royal_raw_cost = 0
        royal_mats_breakdown = []
        royal_craftable_qty = 999999
        royal_has_invalid_mat = False
        for mat_type, count in recipe.items():
            mat_info = mat_dict.get((mat_type, tier))
            ref_p = mat_info.get("refining_price", 0) if mat_info else 0
            ref_city_zh = mat_info.get("refining_city_zh", "產地城") if mat_info else "產地城"
            caer_p = mat_info.get("caerleon_price", 0) if mat_info else 0
            if not mat_info or ref_p <= 0:
                royal_has_invalid_mat = True
                royal_craftable_qty = 0
                break
            subtotal = count * ref_p
            royal_raw_cost += subtotal
            royal_mats_breakdown.append({
                "mat_type": mat_type,
                "mat_name": MATERIAL_TYPES.get(mat_type, mat_type),
                "count": count,
                "city_zh": ref_city_zh,
                "unit_price": ref_p,
                "caerleon_unit_price": caer_p,
                "subtotal": subtotal
            })
            ref_avail = mat_info.get("refining_available_qty", 0)
            if ref_avail < count:
                royal_craftable_qty = 0
            else:
                royal_craftable_qty = min(royal_craftable_qty, ref_avail // count)
        if royal_has_invalid_mat or royal_craftable_qty == 999999:
            royal_craftable_qty = 0

        return {
            "raw_cost": raw_cost,
            "craftable_qty": craftable_qty,
            "is_depth_sufficient": (craftable_qty >= 1),
            "royal_raw_cost": royal_raw_cost,
            "royal_mats_breakdown": royal_mats_breakdown,
            "royal_craftable_qty": royal_craftable_qty,
            "royal_is_depth_sufficient": (royal_craftable_qty >= 1),
        }

    def _sync_materials_to_equipments(self, mat_dict: Dict[tuple, Dict[str, Any]]) -> None:
        """將最新材料字典同步至所有裝備快取並重算成本與利潤指標"""
        with self._cache_lock:
            if not self.equipment_cache:
                return
            for eq in self.equipment_cache:
                recipe = eq.get("recipe") or {}
                tier = str(eq.get("tier", ""))
                if not recipe or not tier:
                    continue
                mat_res = self._compute_equipment_materials(recipe, tier, mat_dict)
                eq["raw_cost"] = mat_res["raw_cost"]
                eq["craftable_qty"] = mat_res["craftable_qty"]
                eq["is_depth_sufficient"] = mat_res["is_depth_sufficient"]
                eq["royal_raw_cost"] = mat_res["royal_raw_cost"]
                eq["royal_mats_breakdown"] = mat_res["royal_mats_breakdown"]
                eq["royal_craftable_qty"] = mat_res["royal_craftable_qty"]
                eq["royal_is_depth_sufficient"] = mat_res["royal_is_depth_sufficient"]

                re_info = eq.get("rune_enchant")
                if isinstance(re_info, dict) and re_info.get("applicable") and tier.endswith(".1"):
                    flat_tier = f"{tier.split('.')[0]}.0"
                    flat_res = self._compute_equipment_materials(recipe, flat_tier, mat_dict)
                    if flat_res["raw_cost"] > 0:
                        re_info["flat_raw_cost"] = flat_res["raw_cost"]
                    if flat_res["royal_raw_cost"] > 0:
                        re_info["royal_flat_raw_cost"] = flat_res["royal_raw_cost"]

            self.recalculate_all_equipments()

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
                    "expired": exp_cnt
                }
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def fetch_journal_prices(self) -> Dict[str, int]:
        """抓取紅城集市日誌（空本與滿本）即時掛賣最低價，提供最精確的日誌折現補貼依據"""
        journal_types = ["HUNTER", "MAGE", "WARRIOR", "TOOLMAKER"]
        tiers = [4, 5, 6, 7, 8]
        ids = []
        for j in journal_types:
            for t in tiers:
                ids.append(f"T{t}_JOURNAL_{j}_EMPTY")
                ids.append(f"T{t}_JOURNAL_{j}_FULL")

        headers = {'User-Agent': 'AlbionRadar/2.0'}
        url = f"{self.base_url}/prices/{','.join(ids)}?locations=Caerleon"
        prices = {}
        try:
            resp = self._http_get(url, timeout=10)
            if resp.status_code == 200:
                for item in resp.json():
                    iid = item.get("item_id")
                    s_min = item.get("sell_price_min", 0)
                    if s_min > 0:
                        prices[iid] = s_min
        except Exception as e:
            print(f"Error fetching journal prices: {e}")
        return prices

    def fetch_rune_prices(self) -> Dict[str, Dict[str, Any]]:
        """
        抓取紅城集市 T4、T5、T6、T7、T8 符石行情（掛單收購價 buy_price_max 與 直購價 sell_price_min）。
        若 API 無買單價則退回賣單價，若完全無數據則採用保底行情 (T4: 14, T5: 50, T6: 320, T7: 1500, T8: 6000)。
        """
        rune_ids = ["T4_RUNE", "T5_RUNE", "T6_RUNE", "T7_RUNE", "T8_RUNE"]
        headers = {'User-Agent': 'AlbionRadar/2.0'}
        url = f"{self.base_url}/prices/{','.join(rune_ids)}?locations=Caerleon"
        
        fallback_map = {
            "T4": 14,
            "T5": 50,
            "T6": 320,
            "T7": 1500,
            "T8": 6000
        }
        
        results = {
            "T4": {"api_buy": 0, "api_sell": 0, "effective_price": fallback_map["T4"], "updated_at": "", "is_custom": False},
            "T5": {"api_buy": 0, "api_sell": 0, "effective_price": fallback_map["T5"], "updated_at": "", "is_custom": False},
            "T6": {"api_buy": 0, "api_sell": 0, "effective_price": fallback_map["T6"], "updated_at": "", "is_custom": False},
            "T7": {"api_buy": 0, "api_sell": 0, "effective_price": fallback_map["T7"], "updated_at": "", "is_custom": False},
            "T8": {"api_buy": 0, "api_sell": 0, "effective_price": fallback_map["T8"], "updated_at": "", "is_custom": False},
        }
        
        try:
            resp = self._http_get(url, timeout=10)
            if resp.status_code == 200:
                for item in resp.json():
                    iid = item.get("item_id", "")
                    tier_key = iid.split("_")[0]  # "T4", "T5", "T6"
                    if tier_key in results:
                        b_max = item.get("buy_price_max", 0)
                        s_min = item.get("sell_price_min", 0)
                        results[tier_key]["api_buy"] = b_max
                        results[tier_key]["api_sell"] = s_min
                        results[tier_key]["updated_at"] = item.get("buy_price_max_date") or item.get("sell_price_min_date") or ""
        except Exception as e:
            print(f"Error fetching rune prices: {e}")

        # 計算實效單價 (支援使用者自訂覆寫優先)
        # 嚴格遵照使用者指示：符石只考慮採用掛單 (Buy Order) 方式收，以免直購溢價！
        for t_key, fallback in fallback_map.items():
            custom_p = self.custom_rune_prices.get(t_key)
            if custom_p is not None and custom_p > 0:
                results[t_key]["effective_price"] = custom_p
                results[t_key]["is_custom"] = True
            else:
                b_max = results[t_key]["api_buy"]
                # 符石一律優先採納市場最高買單收購價 (Buy Order)，若 API 暫無買單價則退回保守保底掛單行情，絕不吃直購賣單價
                eff = b_max if b_max > 0 else fallback
                results[t_key]["effective_price"] = eff
                results[t_key]["is_custom"] = False

        self.rune_prices_cache = results
        return results

    def fetch_black_market_prices(self, item_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        headers = {'User-Agent': 'AlbionRadar/2.0'}
        results = {api_id: {"prices": {}, "dates": {}} for api_id in item_ids}
        
        chunk_size = 50
        chunks = [item_ids[i:i + chunk_size] for i in range(0, len(item_ids), chunk_size)]
        
        def fetch_chunk(chunk):
            ids_str = ",".join(chunk)
            url = f"{self.base_url}/prices/{ids_str}?locations=Black%20Market"
            try:
                resp = self._http_get(url, timeout=15)
                if resp.status_code == 200:
                    return resp.json()
            except Exception as e:
                print(f"Error fetching prices chunk: {e}")
            return []

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
            future_to_chunk = {executor.submit(fetch_chunk, ch): ch for ch in chunks}
            for future in concurrent.futures.as_completed(future_to_chunk):
                items_data = future.result()
                if items_data:
                    for data in items_data:
                        api_id = data.get("item_id")
                        q = data.get("quality", 1)
                        # 黑市是賣給 NPC 收購單 (立即出售)，必須取 buy_price_max。
                        price = data.get("buy_price_max", 0)
                        date_str = data.get("buy_price_max_date", "")
                        if api_id in results and price > 0:
                            current = results[api_id]["prices"].get(q, 0)
                            if price > current:
                                results[api_id]["prices"][q] = price
                                results[api_id]["dates"][q] = date_str

        return results

    def fetch_black_market_history(self, item_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        headers = {'User-Agent': 'AlbionRadar/2.0'}
        results = {api_id: {
            "total_7d_vol": 0,
            "daily_avg_vol": 0.0,
            "avg_price_7d": 0,
            "common_7d_avg": 0,
            "recent_avg_price": 0,
            "recent_vol": 0,
            "liquidity_rating": "低流通",
            "by_q": {}
        } for api_id in item_ids}
        
        chunk_size = 50
        chunks = [item_ids[i:i + chunk_size] for i in range(0, len(item_ids), chunk_size)]
        
        def fetch_h_chunk(chunk):
            ids_str = ",".join(chunk)
            url = f"{self.base_url}/history/{ids_str}?locations=Black%20Market&time-scale=24"
            try:
                resp = self._http_get(url, timeout=15)
                if resp.status_code == 200:
                    return resp.json()
            except Exception as e:
                print(f"Error fetching history chunk: {e}")
            return []

        raw_entries = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
            future_to_chunk = {executor.submit(fetch_h_chunk, ch): ch for ch in chunks}
            for future in concurrent.futures.as_completed(future_to_chunk):
                data = future.result()
                if data:
                    raw_entries.extend(data)

        # 整理統計各裝備歷史數據
        item_stats = {}
        for entry in raw_entries:
            api_id = entry.get("item_id")
            if not api_id or api_id not in results:
                continue
            q = entry.get("quality", 1)
            pts = sorted(entry.get("data", []), key=lambda x: x.get("timestamp", ""))[-7:]
            if not pts:
                continue
            
            if api_id not in item_stats:
                item_stats[api_id] = {"total_vol": 0, "total_rev": 0, "by_q": {}, "all_pts": []}
                
            q_vol = sum(p.get("item_count", 0) for p in pts)
            q_rev = sum(p.get("item_count", 0) * p.get("avg_price", 0) for p in pts)
            
            item_stats[api_id]["total_vol"] += q_vol
            item_stats[api_id]["total_rev"] += q_rev
            item_stats[api_id]["by_q"][q] = {
                "vol": q_vol,
                "avg": int(round(q_rev / q_vol)) if q_vol > 0 else 0
            }
            for p in pts:
                cnt = p.get("item_count", 0)
                avg_p = p.get("avg_price", 0)
                if cnt > 0 and avg_p > 0:
                    d_key = str(p.get("timestamp", ""))[:10]
                    item_stats[api_id]["all_pts"].append((d_key, q, cnt, cnt * avg_p))

        for api_id, s in item_stats.items():
            tot = s["total_vol"]
            avg_7d = int(round(s["total_rev"] / tot)) if tot > 0 else 0
            daily_vol = round(tot / 7.0, 1)
            
            q1 = s["by_q"].get(1, {"avg": 0, "vol": 0})
            q2 = s["by_q"].get(2, {"avg": 0, "vol": 0})
            common_vol = q1["vol"] + q2["vol"]
            common_rev = (q1["avg"] * q1["vol"]) + (q2["avg"] * q2["vol"])
            common_avg = int(round(common_rev / common_vol)) if common_vol > 0 else avg_7d

            # 近期 1~2 日實際成交加權均價（優先 Q1+Q2 常規品質，若無則退回全品質）
            active_dates = sorted({pt[0] for pt in s["all_pts"]})[-2:]
            recent_dates = set(active_dates)
            recent_common_vol = sum(pt[2] for pt in s["all_pts"] if pt[0] in recent_dates and pt[1] in (1, 2))
            recent_common_rev = sum(pt[3] for pt in s["all_pts"] if pt[0] in recent_dates and pt[1] in (1, 2))
            if recent_common_vol > 0:
                recent_avg_price = int(round(recent_common_rev / recent_common_vol))
                recent_vol = recent_common_vol
            else:
                recent_all_vol = sum(pt[2] for pt in s["all_pts"] if pt[0] in recent_dates)
                recent_all_rev = sum(pt[3] for pt in s["all_pts"] if pt[0] in recent_dates)
                recent_avg_price = int(round(recent_all_rev / recent_all_vol)) if recent_all_vol > 0 else 0
                recent_vol = recent_all_vol
            
            if daily_vol >= 50:
                liq = "高流通"
            elif daily_vol >= 10:
                liq = "中流通"
            else:
                liq = "低流通"
                
            results[api_id] = {
                "total_7d_vol": tot,
                "daily_avg_vol": daily_vol,
                "avg_price_7d": avg_7d,
                "common_7d_avg": common_avg,
                "recent_avg_price": recent_avg_price,
                "recent_vol": recent_vol,
                "liquidity_rating": liq,
                "by_q": s["by_q"]
            }

        return results

    def run_full_scan(self) -> Dict[str, Any]:
        if not self._scan_lock.acquire(blocking=False):
            return {"success": False, "message": "正在更新中，請稍候..."}
        self.is_scanning = True
        self.scan_progress = "正在並發抓取材料行情、黑市即時買單與一週歷史深度..."
        t_start = time.time()
        
        try:
            equipments = get_all_equipment_items()
            all_equipment_ids = [eq["api_id"] for eq in equipments]
            
            # 並發執行五個核心網路查詢任務 (材料、黑市收單、一週歷史深度、紅城日誌市價、紅城符石行情)
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                fut_mat = executor.submit(self.fetch_materials)
                fut_bm = executor.submit(self.fetch_black_market_prices, all_equipment_ids)
                fut_hist = executor.submit(self.fetch_black_market_history, all_equipment_ids)
                fut_journal = executor.submit(self.fetch_journal_prices)
                fut_rune = executor.submit(self.fetch_rune_prices)
                
                mat_dict = fut_mat.result()
                bm_prices = fut_bm.result()
                bm_history = fut_hist.result()
                journal_prices = fut_journal.result()
                rune_prices_map = fut_rune.result()
            
            self.scan_progress = "正在計算利潤、向下相容保底與日誌工人收益..."
            processed_equipments = []
            
            # 手續費因子：即時砸單 4.0%，批量掛單 4.0% + 2.5% = 6.5%
            effective_tax = (self.tax + self.order_fee) if self.sell_mode == "order" else self.tax
            fee_factor = 1.0 - effective_tax
            
            for eq in equipments:
                api_id = eq["api_id"]
                tier = eq["tier"]
                recipe = eq["recipe"]
                
                # 直購材料原成本與紅城現貨盤口深度審核
                raw_cost = 0
                craftable_qty = 999999
                has_invalid_mat = False
                
                for mat_type, count in recipe.items():
                    mat_info = mat_dict.get((mat_type, tier))
                    p = mat_info.get("caerleon_price", 0) if mat_info else 0
                    if not mat_info or p <= 0:
                        has_invalid_mat = True
                        craftable_qty = 0
                        break
                    raw_cost += count * p
                    
                    # 盤口現貨深度判定：原料現貨是否足以製造至少 1 件
                    mat_avail = mat_info.get("available_qty", 0)
                    if mat_avail < count:
                        craftable_qty = 0
                    else:
                        craftable_qty = min(craftable_qty, mat_avail // count)
                        
                if has_invalid_mat or craftable_qty == 999999:
                    craftable_qty = 0
                    
                is_depth_sufficient = (craftable_qty >= 1)
                
                # 無專注 (15.2% 返還) 與 專注 (47.9% 返還) 實質成本
                cost_no_focus = int(round(raw_cost * (1.0 - self.rrr_no_focus))) if raw_cost > 0 else 0
                cost_focus = int(round(raw_cost * (1.0 - self.rrr_focus))) if raw_cost > 0 else 0
                
                # ================== 皇家五大城市製造模型 ==================
                royal_info = get_item_royal_city_info(eq["subcat"], eq.get("id"))
                royal_city = royal_info["city_id"]
                royal_city_zh = royal_info["name_zh"]
                royal_city_short = royal_info["short_name"]
                royal_city_badge = royal_info["badge_class"]
                royal_city_icon = royal_info.get("icon", "🏰")
                royal_rrr_nf = royal_info["rrr_no_focus"]  # 0.248 (或紅城 0.152)
                royal_rrr_f = royal_info["rrr_focus"]      # 0.479

                # 皇家精煉產地原成本與現貨盤口深度審核
                royal_raw_cost = 0
                royal_mats_breakdown = []
                royal_craftable_qty = 999999
                royal_has_invalid_mat = False

                for mat_type, count in recipe.items():
                    mat_info = mat_dict.get((mat_type, tier))
                    ref_p = mat_info.get("refining_price", 0) if mat_info else 0
                    ref_city_zh = mat_info.get("refining_city_zh", "產地城") if mat_info else "產地城"
                    caer_p = mat_info.get("caerleon_price", 0) if mat_info else 0
                    if not mat_info or ref_p <= 0:
                        royal_has_invalid_mat = True
                        royal_craftable_qty = 0
                        break

                    subtotal = count * ref_p
                    royal_raw_cost += subtotal
                    royal_mats_breakdown.append({
                        "mat_type": mat_type,
                        "mat_name": MATERIAL_TYPES.get(mat_type, mat_type),
                        "count": count,
                        "city_zh": ref_city_zh,
                        "unit_price": ref_p,
                        "caerleon_unit_price": caer_p,
                        "subtotal": subtotal
                    })

                    # 皇家精煉產地現貨深度判定
                    ref_avail = mat_info.get("refining_available_qty", 0)
                    if ref_avail < count:
                        royal_craftable_qty = 0
                    else:
                        royal_craftable_qty = min(royal_craftable_qty, ref_avail // count)

                if royal_has_invalid_mat or royal_craftable_qty == 999999:
                    royal_craftable_qty = 0

                royal_is_depth_sufficient = (royal_craftable_qty >= 1)

                # 皇家加成城市實質成本 (完全無運費/物流扣除)
                royal_cost_no_focus = int(round(royal_raw_cost * (1.0 - royal_rrr_nf))) if royal_raw_cost > 0 else 0
                royal_cost_focus = int(round(royal_raw_cost * (1.0 - royal_rrr_f))) if royal_raw_cost > 0 else 0
                
                # ================== 紅城 .1 符石附魔比價與最適成本引擎 ==================
                rune_enchant_info = {
                    "applicable": False,
                    "rune_id": "",
                    "rune_tier": "",
                    "rune_count": 0,
                    "rune_price": 0,
                    "total_rune_cost": 0,
                    "direct_cost_no_focus": cost_no_focus,
                    "direct_cost_focus": cost_focus,
                    "enchant_cost_no_focus": 0,
                    "enchant_cost_focus": 0,
                    "is_cheaper": False,
                    "saved_silver": 0,
                    "royal_direct_cost_no_focus": royal_cost_no_focus,
                    "royal_direct_cost_focus": royal_cost_focus,
                    "royal_enchant_cost_no_focus": 0,
                    "royal_enchant_cost_focus": 0,
                    "royal_is_cheaper": False,
                    "royal_saved_silver": 0,
                }
                
                if str(tier).endswith(".1"):
                    base_tier = str(tier).split(".")[0]
                    rune_tier_key = f"T{base_tier}"
                    rune_id = f"T{base_tier}_RUNE"
                    rune_data = rune_prices_map.get(rune_tier_key, {})
                    rune_unit_price = rune_data.get("effective_price", 0)
                    rune_count = eq.get("rune_count") or (sum(recipe.values()) * 12)
                    total_rune_cost = rune_count * rune_unit_price
                    
                    # 計算 .0 裝備的製造原成本 (紅城材料)
                    flat_tier = f"{base_tier}.0"
                    flat_raw_cost = 0
                    flat_has_invalid = False
                    for mat_type, count in recipe.items():
                        mat_0_info = mat_dict.get((mat_type, flat_tier))
                        p0 = mat_0_info.get("caerleon_price", 0) if mat_0_info else 0
                        if not mat_0_info or p0 <= 0:
                            flat_has_invalid = True
                            break
                        flat_raw_cost += count * p0
                        
                    # 皇家精煉產地的 .0 原成本
                    royal_flat_raw_cost = 0
                    royal_flat_has_invalid = False
                    for mat_type, count in recipe.items():
                        mat_0_info = mat_dict.get((mat_type, flat_tier))
                        ref_p0 = mat_0_info.get("refining_price", 0) if mat_0_info else 0
                        if ref_p0 <= 0:
                            royal_flat_has_invalid = True
                            break
                        royal_flat_raw_cost += count * ref_p0

                    if not flat_has_invalid and flat_raw_cost > 0:
                        flat_cost_nf = int(round(flat_raw_cost * (1.0 - self.rrr_no_focus)))
                        flat_cost_f = int(round(flat_raw_cost * (1.0 - self.rrr_focus)))
                        enchant_cost_nf = flat_cost_nf + total_rune_cost
                        enchant_cost_f = flat_cost_f + total_rune_cost
                        
                        is_cheaper = (enchant_cost_nf < cost_no_focus) if cost_no_focus > 0 else True
                        saved_silver = max(0, cost_no_focus - enchant_cost_nf) if is_cheaper else 0
                        
                        rune_enchant_info.update({
                            "applicable": True,
                            "rune_id": rune_id,
                            "rune_tier": rune_tier_key,
                            "rune_count": rune_count,
                            "rune_price": rune_unit_price,
                            "total_rune_cost": total_rune_cost,
                            "flat_raw_cost": flat_raw_cost,
                            "flat_cost_no_focus": flat_cost_nf,
                            "flat_cost_focus": flat_cost_f,
                            "enchant_cost_no_focus": enchant_cost_nf,
                            "enchant_cost_focus": enchant_cost_f,
                            "is_cheaper": is_cheaper,
                            "saved_silver": saved_silver,
                        })
                        
                        # 自動採用最優成本作為淨利計算基準
                        if is_cheaper and enchant_cost_nf > 0:
                            cost_no_focus = enchant_cost_nf
                            cost_focus = enchant_cost_f

                    if not royal_flat_has_invalid and royal_flat_raw_cost > 0:
                        royal_flat_cost_nf = int(round(royal_flat_raw_cost * (1.0 - royal_rrr_nf)))
                        royal_flat_cost_f = int(round(royal_flat_raw_cost * (1.0 - royal_rrr_f)))
                        royal_enchant_cost_nf = royal_flat_cost_nf + total_rune_cost
                        royal_enchant_cost_f = royal_flat_cost_f + total_rune_cost
                        
                        royal_is_cheaper = (royal_enchant_cost_nf < royal_cost_no_focus) if royal_cost_no_focus > 0 else True
                        royal_saved_silver = max(0, royal_cost_no_focus - royal_enchant_cost_nf) if royal_is_cheaper else 0
                        
                        rune_enchant_info.update({
                            "royal_flat_raw_cost": royal_flat_raw_cost,
                            "royal_flat_cost_no_focus": royal_flat_cost_nf,
                            "royal_flat_cost_focus": royal_flat_cost_f,
                            "royal_enchant_cost_no_focus": royal_enchant_cost_nf,
                            "royal_enchant_cost_focus": royal_enchant_cost_f,
                            "royal_is_cheaper": royal_is_cheaper,
                            "royal_saved_silver": royal_saved_silver,
                        })
                        
                        # 皇家自動採用最優成本作為淨利計算基準
                        if royal_is_cheaper and royal_enchant_cost_nf > 0:
                            royal_cost_no_focus = royal_enchant_cost_nf
                            royal_cost_focus = royal_enchant_cost_f
                
                # 即時黑市原始收單價與時間戳記
                item_bm = bm_prices.get(api_id, {"prices": {}, "dates": {}})
                q_prices = item_bm.get("prices", {})
                q_dates = item_bm.get("dates", {})

                # 時效性解析
                target_date = q_dates.get(2) or q_dates.get(1) or (list(q_dates.values())[0] if q_dates else "")
                price_age_badge, price_age_level, price_age_hours = parse_price_age(target_date)

                p_normal = q_prices.get(1, 0)       # 一般 (Normal, Q1)
                p_good = q_prices.get(2, 0)         # 優良 (Good, Q2)
                p_outstanding = q_prices.get(3, 0)  # 出眾/優秀 (Outstanding, Q3)
                p_excellent = q_prices.get(4, 0)    # 卓越 (Excellent, Q4)
                p_masterpiece = q_prices.get(5, 0)  # 傑作 (Masterpiece, Q5)
                
                # ================== 3. 黑市向下相容機制 ==================
                # 當黑市發布低品質買單，高品質裝備可以直接砸入！
                # 故有效保底價為：max(自身品質價, 更低品質的買單價)
                eff_normal = p_normal
                eff_good = max(eff_normal, p_good)
                eff_outstanding = max(eff_good, p_outstanding)
                eff_excellent = max(eff_outstanding, p_excellent)
                eff_masterpiece = max(eff_excellent, p_masterpiece)
                
                # 向下相容後的常規最高收購價
                compat_max_price = max(eff_normal, eff_good)
                
                # 官方多重擲骰品質機率模型 (計算專精與沙拉加成)
                q_calc = calculate_quality_chances(self.inner_spec, self.outer_spec, self.food, False)
                q_chances = q_calc["chances"]
                
                # 大量批量製作加權期望售價 (向下相容有效保底價 × 多重擲骰品質機率)
                expected_craft_price = int(round(
                    eff_normal * q_chances[1] +
                    eff_good * q_chances[2] +
                    eff_outstanding * q_chances[3] +
                    eff_excellent * q_chances[4] +
                    eff_masterpiece * q_chances[5]
                ))
                
                # 原始常規品質收購價 (未相容)
                common_max_price = max(p_normal, p_good)
                valid_common = [p for p in [p_normal, p_good] if p > 0]
                common_avg_price = int(round(sum(valid_common) / len(valid_common))) if valid_common else 0
                valid_top3 = [p for p in [p_normal, p_good, p_outstanding] if p > 0]
                top3_avg_price = int(round(sum(valid_top3) / len(valid_top3))) if valid_top3 else 0

                # ================== 1. 一週歷史均價與深度數據 ==================
                hist_info = bm_history.get(api_id, {
                    "total_7d_vol": 0, "daily_avg_vol": 0.0,
                    "avg_price_7d": 0, "common_7d_avg": 0,
                    "recent_avg_price": 0, "recent_vol": 0,
                    "liquidity_rating": "低流通", "by_q": {}
                })
                avg_price_7d = hist_info.get("avg_price_7d", 0)
                common_7d_avg = hist_info.get("common_7d_avg", 0)
                recent_avg_price = hist_info.get("recent_avg_price", 0)
                recent_vol = hist_info.get("recent_vol", 0)
                daily_avg_vol = hist_info.get("daily_avg_vol", 0.0)
                total_7d_vol = hist_info.get("total_7d_vol", 0)
                liquidity_rating = hist_info.get("liquidity_rating", "低流通")
                
                # ================== 4. 日誌補貼與紅城島工人產出 ==================
                is_rune_craft = bool(rune_enchant_info.get("is_cheaper") or rune_enchant_info.get("royal_is_cheaper"))
                journal_info = get_journal_stats(eq["cat"], tier, recipe, journal_prices=journal_prices, is_rune_enchant=is_rune_craft)
                
                # ================== 5. 黑市風控定價引擎與雙軌建議 ==================
                # 穩健掛單價邏輯：
                # 1. 基準價：取 當前收單價 (compat_max_price) 與 7天均價 (common_7d_avg) 的較大者
                #    當價格暴漲時，市場掛單落在 compat_max_price 附近（玩家在黑市掛單競爭），絕不可退回歷史低均價拋售；
                #    當買單處於低谷時，掛在 7天均價 等待 NPC 買價回升。
                base_order_price = max(compat_max_price, common_7d_avg) if (compat_max_price > 0 or common_7d_avg > 0) else 0
                order_fee_factor = 1.0 - (self.tax + self.order_fee)
                
                # 2. 保本防線：掛單扣除 6.5% 稅費後，絕不應低於成本！
                #    若成本高於基準價，掛單價至少需以保本價 (成本 / order_fee_factor) 為底線，避免推薦虧損出貨
                breakeven_order_price = int(round(cost_no_focus / order_fee_factor)) if (cost_no_focus > 0 and order_fee_factor > 0) else 0
                order_sell_price = max(base_order_price, breakeven_order_price) if base_order_price > 0 else breakeven_order_price
                instant_sell_price = compat_max_price

                # 基準價格判定：
                # 1. 若為掛單模式以穩健掛單價為準
                # 2. 若為即時模式：優先採向下相容即時買單 (compat_max_price)
                #    若無即時買單 (或即時買單為0)，但有歷史週均價 (common_7d_avg)，
                #    則自動以週均價為保底基準價計算利潤，防範漏掉穩定獲利裝備與避免暴漲虛高！
                price_is_history = False
                if self.sell_mode == "order":
                    benchmark_price = order_sell_price
                else:
                    if compat_max_price > 0:
                        benchmark_price = compat_max_price
                    elif common_7d_avg > 0:
                        benchmark_price = common_7d_avg
                        price_is_history = True
                    elif common_max_price > 0:
                        benchmark_price = common_max_price
                    else:
                        benchmark_price = 0
                
                # 計算基準利潤 (扣除當前模式手續費)
                profit_no_focus = int(round(benchmark_price * fee_factor - cost_no_focus)) if benchmark_price > 0 and cost_no_focus > 0 else 0
                profit_focus = int(round(benchmark_price * fee_factor - cost_focus)) if benchmark_price > 0 and cost_focus > 0 else 0
                
                roi_no_focus = round((profit_no_focus / cost_no_focus) * 100, 1) if cost_no_focus > 0 and benchmark_price > 0 else 0.0
                roi_focus = round((profit_focus / cost_focus) * 100, 1) if cost_focus > 0 and benchmark_price > 0 else 0.0
                
                # 日誌補貼
                unit_subsidy = journal_info.get("market_subsidy", 0) if self.journal_mode != "off" else 0
                net_unit_profit = profit_no_focus + unit_subsidy

                # 暴漲泡沫與近期成交低谷分軌判定
                bt_info = self._evaluate_bubble_and_trough(
                    compat_max_price=compat_max_price,
                    common_7d_avg=common_7d_avg,
                    recent_avg_price=recent_avg_price,
                    recent_vol=recent_vol,
                    order_sell_price=order_sell_price,
                )
                bubble_ratio = bt_info["bubble_ratio"]
                trough_ratio = bt_info["trough_ratio"]
                bubble_risk = bt_info["bubble_risk"]
                bubble_badge = bt_info["bubble_badge"]
                bubble_tip = bt_info["bubble_tip"]

                # 動態安全批量 (依銷量、單次利潤門檻、資金風控、現貨深度與暴漲減半)
                safe_batch_qty = self.calculate_safe_batch(
                    daily_avg_vol,
                    unit_cost=cost_no_focus,
                    unit_profit=net_unit_profit,
                    craftable_qty=craftable_qty,
                    bubble_risk=bubble_risk,
                )

                # 雙軌出貨定價與件數拆單規劃
                if bubble_risk == "high_risk":
                    rec_instant_qty = min(safe_batch_qty, 2)
                    rec_order_qty = max(0, safe_batch_qty - rec_instant_qty)
                    bubble_tip = f"即時買單 ({compat_max_price:,} 銀) 遠高於 7 天均價 ({common_7d_avg:,} 銀)！黑市頂部高價買單通常僅有少數件數。建議少量 ({rec_instant_qty} 件) 即時砸單吃頂部現折，其餘 ({rec_order_qty} 件) 以穩健價 ({order_sell_price:,} 銀) 掛單出貨，切勿盲目大批量低價砸穿盤口！"
                else:
                    rec_instant_qty = safe_batch_qty
                    rec_order_qty = safe_batch_qty

                # 單批安全利潤 (Safe Batch Profit = 單件淨利 × 安全批量)
                safe_batch_profit = int(round(net_unit_profit * safe_batch_qty)) if net_unit_profit > 0 else 0

                # 穩健單日潛力：估計個人單日平穩消化 2 批安全批量 (約佔黑市日銷 5%~10%)
                realistic_daily_potential = safe_batch_profit * 2

                # 每日理論極限總利潤 = 單件實質淨利 × 日均銷量
                daily_profit_potential = int(round(net_unit_profit * daily_avg_vol)) if net_unit_profit > 0 and daily_avg_vol > 0 else 0

                # 均價後淨利 (當即時價格暴漲時，一旦被壓回均價後的單件實質淨利)
                weekly_unit_profit_nf = int(round(common_7d_avg * fee_factor - cost_no_focus + unit_subsidy)) if common_7d_avg > 0 and cost_no_focus > 0 else 0

                # ================== 皇家五大城市製造收益 (無運費/物流扣除) ==================
                royal_profit_no_focus = int(round(benchmark_price * fee_factor - royal_cost_no_focus)) if benchmark_price > 0 and royal_cost_no_focus > 0 else 0
                royal_profit_focus = int(round(benchmark_price * fee_factor - royal_cost_focus)) if benchmark_price > 0 and royal_cost_focus > 0 else 0

                royal_roi_no_focus = round((royal_profit_no_focus / royal_cost_no_focus) * 100, 1) if royal_cost_no_focus > 0 and benchmark_price > 0 else 0.0
                royal_roi_focus = round((royal_profit_focus / royal_cost_focus) * 100, 1) if royal_cost_focus > 0 and benchmark_price > 0 else 0.0

                extra_profit_no_focus = royal_profit_no_focus - profit_no_focus
                extra_profit_focus = royal_profit_focus - profit_focus
                cost_saving_silver = cost_no_focus - royal_cost_no_focus
                cost_saving_pct = round((cost_saving_silver / cost_no_focus) * 100, 1) if cost_no_focus > 0 and cost_saving_silver > 0 else 0.0
                profit_boost_pct = round((extra_profit_no_focus / abs(profit_no_focus)) * 100, 1) if profit_no_focus != 0 else (100.0 if royal_profit_no_focus > 0 else 0.0)

                # 皇家單批利潤與實質日潛力
                royal_safe_batch_profit = int(round((royal_profit_no_focus + unit_subsidy) * safe_batch_qty)) if (royal_profit_no_focus + unit_subsidy) > 0 else 0
                royal_realistic_potential = royal_safe_batch_profit * 2
                # 皇家每日理論極限總利潤 = 皇家單件淨利 × 黑市日均銷量
                royal_daily_potential = int(round((royal_profit_no_focus + unit_subsidy) * daily_avg_vol)) if (royal_profit_no_focus + unit_subsidy) > 0 and daily_avg_vol > 0 else 0
                royal_weekly_unit_profit_nf = int(round(common_7d_avg * fee_factor - royal_cost_no_focus + unit_subsidy)) if common_7d_avg > 0 and royal_cost_no_focus > 0 else 0

                if benchmark_price == 0:
                    royal_status = "無收單"
                elif royal_profit_no_focus > 0:
                    royal_status = "週均可賺" if price_is_history else "無專注可賺"
                elif royal_profit_focus > 0:
                    royal_status = "下專注才賺"
                else:
                    royal_status = "虧損"
                
                # 判斷狀態
                if benchmark_price == 0:
                    status = "無收單"
                elif profit_no_focus > 0:
                    status = "週均可賺" if price_is_history else "無專注可賺"
                elif profit_focus > 0:
                    status = "下專注才賺"
                else:
                    status = "虧損"

                # 各品質明細 (含原始價、向下相容保底價與相容補貼差額)
                eff_map = {1: eff_normal, 2: eff_good, 3: eff_outstanding, 4: eff_excellent, 5: eff_masterpiece}
                qualities_data = []
                for q_level, q_name in QUALITY_MAP.items():
                    bp = q_prices.get(q_level, 0)
                    eff_p = eff_map.get(q_level, bp)
                    compat_bonus = eff_p - bp if (eff_p > bp and bp > 0) else (eff_p if bp == 0 and eff_p > 0 else 0)
                    
                    np_nf = int(round(eff_p * fee_factor - cost_no_focus)) if eff_p > 0 and cost_no_focus > 0 else 0
                    np_f = int(round(eff_p * fee_factor - cost_focus)) if eff_p > 0 and cost_focus > 0 else 0
                    
                    q_hist = hist_info.get("by_q", {}).get(q_level, {"avg": 0, "vol": 0})
                    
                    qualities_data.append({
                        "quality": q_level,
                        "quality_name": q_name,
                        "bm_price": bp,                     # 原始買單價
                        "eff_price": eff_p,                 # 向下相容有效保底價
                        "compat_bonus": compat_bonus,       # 相容提升溢價
                        "profit_no_focus": np_nf,
                        "profit_focus": np_f,
                        "is_profitable": np_nf > 0 or np_f > 0,
                        "hist_avg_price": q_hist.get("avg", 0),
                        "hist_vol": q_hist.get("vol", 0)
                    })

                # ================== 6. 專注效率與邊際銀/點 ==================
                m_spec = self.mastery_specs.get(eq["subcat"], self.inner_spec)
                i_spec = self.item_specs.get(eq["base_id"], self.outer_spec)
                focus_cost = get_item_focus_cost(
                    tier,
                    recipe,
                    mastery_spec=m_spec,
                    item_spec=i_spec,
                    subcat=eq["subcat"],
                    cat=eq["cat"],
                    item_specs_map=self.item_specs,
                )
                marginal_profit = profit_focus - profit_no_focus
                silver_per_focus = round(marginal_profit / focus_cost, 1) if (focus_cost > 0 and marginal_profit > 0) else 0.0

                processed_equipments.append({
                    "api_id": api_id,
                    "base_id": eq["base_id"],
                    "name": eq["name"],
                    "tier": tier,
                    "cat": eq["cat"],
                    "subcat": eq["subcat"],
                    "recipe": eq["recipe"],
                    "recipe_str": eq["recipe_str"],
                    
                    # 成本
                    "raw_cost": raw_cost,
                    "cost_no_focus": cost_no_focus,
                    "cost_focus": cost_focus,
                    
                    # 原始即時買單價
                    "p_normal": p_normal,
                    "p_good": p_good,
                    "p_outstanding": p_outstanding,
                    "p_excellent": p_excellent,
                    "p_masterpiece": p_masterpiece,
                    "common_max_price": common_max_price,
                    "common_avg_price": common_avg_price,
                    "top3_avg_price": top3_avg_price,
                    
                    # 3. 向下相容有效買單價與加權期望售價
                    "eff_normal": eff_normal,
                    "eff_good": eff_good,
                    "eff_outstanding": eff_outstanding,
                    "eff_excellent": eff_excellent,
                    "eff_masterpiece": eff_masterpiece,
                    "compat_max_price": compat_max_price,
                    "expected_craft_price": expected_craft_price,
                    
                    # 1. 歷史一週均價與黑市銷量深度
                    "avg_price_7d": avg_price_7d,
                    "common_7d_avg": common_7d_avg,
                    "recent_avg_price": recent_avg_price,
                    "recent_vol": recent_vol,
                    "trough_ratio": trough_ratio,
                    "daily_avg_vol": daily_avg_vol,
                    "total_7d_vol": total_7d_vol,
                    "liquidity_rating": liquidity_rating,
                    
                    # 4. 製作日誌與紅城島工人產出
                    "journal": journal_info,
                    
                    # 暴利與實戰綜合指標
                    "daily_profit_potential": daily_profit_potential,
                    "realistic_daily_potential": realistic_daily_potential,
                    "safe_batch_profit": safe_batch_profit,
                    "weekly_unit_profit_nf": weekly_unit_profit_nf,
                    "price_is_history": price_is_history,
                    
                    # 利潤 (無專注 vs 專注)
                    "profit_no_focus": profit_no_focus,
                    "profit_focus": profit_focus,
                    "roi_no_focus": roi_no_focus,
                    "roi_focus": roi_focus,

                    # 5. 黑市風控定價引擎
                    "safe_batch_qty": safe_batch_qty,
                    "bubble_ratio": bubble_ratio,
                    "bubble_risk": bubble_risk,
                    "bubble_badge": bubble_badge,
                    "bubble_tip": bubble_tip,
                    "instant_sell_price": instant_sell_price,
                    "order_sell_price": order_sell_price,
                    "rec_instant_qty": rec_instant_qty,
                    "rec_order_qty": rec_order_qty,
                    "price_age_hours": round(price_age_hours, 1),
                    "price_age_badge": price_age_badge,
                    "price_age_level": price_age_level,

                    # 6. 專注效率與紅城現貨深度指標
                    "focus_cost": focus_cost,
                    "silver_per_focus": silver_per_focus,
                    "craftable_qty": craftable_qty,
                    "is_depth_sufficient": is_depth_sufficient,
                    
                    "status": status,
                    "qualities": qualities_data,

                    # 7. 皇家城市製造專用指標 (加成城製造 + 精煉產地直供 + 黑市無運費扣除)
                    "royal_city": royal_city,
                    "royal_city_zh": royal_city_zh,
                    "royal_city_short": royal_city_short,
                    "royal_city_badge": royal_city_badge,
                    "royal_city_icon": royal_city_icon,
                    "royal_craftable_qty": royal_craftable_qty,
                    "royal_is_depth_sufficient": royal_is_depth_sufficient,
                    "royal_rrr_no_focus": royal_rrr_nf,
                    "royal_rrr_focus": royal_rrr_f,
                    "royal_raw_cost": royal_raw_cost,
                    "royal_cost_no_focus": royal_cost_no_focus,
                    "royal_cost_focus": royal_cost_focus,
                    "royal_profit_no_focus": royal_profit_no_focus,
                    "royal_profit_focus": royal_profit_focus,
                    "royal_roi_no_focus": royal_roi_no_focus,
                    "royal_roi_focus": royal_roi_focus,
                    "extra_profit_no_focus": extra_profit_no_focus,
                    "extra_profit_focus": extra_profit_focus,
                    "cost_saving_silver": cost_saving_silver,
                    "cost_saving_pct": cost_saving_pct,
                    "profit_boost_pct": profit_boost_pct,
                    "royal_daily_potential": royal_daily_potential,
                    "royal_safe_batch_profit": royal_safe_batch_profit,
                    "royal_realistic_potential": royal_realistic_potential,
                    "royal_weekly_unit_profit_nf": royal_weekly_unit_profit_nf,
                    "royal_status": royal_status,
                    "royal_mats_breakdown": royal_mats_breakdown,

                    # 6. 紅城 .1 符石附魔比價
                    "rune_enchant": rune_enchant_info,
                    "rune_count": rune_enchant_info["rune_count"] if rune_enchant_info["applicable"] else (eq.get("rune_count") or (sum(recipe.values()) * 12))
                })

            materials_list = list(mat_dict.values())
            now_done = time.time()
            with self._cache_lock:
                self.materials_cache = materials_list
                self.equipment_cache = processed_equipments
                self.last_scan_time = now_done
            elapsed = now_done - t_start
            self.scan_progress = f"更新完成 (耗時 {elapsed:.2f} 秒，共 {len(processed_equipments)} 件裝備)"
            
            return {
                "success": True,
                "elapsed": elapsed,
                "total_items": len(processed_equipments),
                "timestamp": self.last_scan_time,
                "materials": materials_list,
                "equipments": processed_equipments,
                "rune_prices": rune_prices_map
            }
        except Exception as e:
            self.scan_progress = f"掃描失敗: {str(e)}"
            return {"success": False, "error": str(e)}
        finally:
            self.is_scanning = False
            self._scan_lock.release()

    def recalculate_equipment_metrics(self, eq: Dict[str, Any], q_chances: Optional[Dict[int, float]] = None) -> Dict[str, Any]:
        """依據目前掃描器設定重新計算單件裝備的成本、利潤、安全批量、泡沫風險、專注效率與皇家指標"""
        if q_chances is None:
            q_chances = calculate_quality_chances(self.inner_spec, self.outer_spec, self.food, False)["chances"]

        effective_tax = (self.tax + self.order_fee) if self.sell_mode == "order" else self.tax
        fee_factor = 1.0 - effective_tax

        raw = eq.get("raw_cost", 0)
        direct_nf = int(round(raw * (1.0 - self.rrr_no_focus))) if raw > 0 else 0
        direct_f = int(round(raw * (1.0 - self.rrr_focus))) if raw > 0 else 0

        re_info = eq.get("rune_enchant")
        if isinstance(re_info, dict) and re_info.get("applicable") and re_info.get("flat_raw_cost", 0) > 0:
            flat_raw = re_info["flat_raw_cost"]
            total_rune = re_info.get("total_rune_cost", 0)
            flat_nf = int(round(flat_raw * (1.0 - self.rrr_no_focus)))
            flat_f = int(round(flat_raw * (1.0 - self.rrr_focus)))
            ench_nf = flat_nf + total_rune
            ench_f = flat_f + total_rune
            is_cheaper = (ench_nf < direct_nf) if direct_nf > 0 else True
            re_info["direct_cost_no_focus"] = direct_nf
            re_info["direct_cost_focus"] = direct_f
            re_info["flat_cost_no_focus"] = flat_nf
            re_info["flat_cost_focus"] = flat_f
            re_info["enchant_cost_no_focus"] = ench_nf
            re_info["enchant_cost_focus"] = ench_f
            re_info["is_cheaper"] = is_cheaper
            re_info["saved_silver"] = max(0, direct_nf - ench_nf) if is_cheaper else 0
            c_nf = ench_nf if (is_cheaper and ench_nf > 0) else direct_nf
            c_f = ench_f if (is_cheaper and ench_nf > 0) else direct_f
        else:
            c_nf = direct_nf
            c_f = direct_f

        eq["cost_no_focus"] = c_nf
        eq["cost_focus"] = c_f

        # 更新批量期望價
        eq["expected_craft_price"] = int(round(
            eq.get("eff_normal", 0) * q_chances[1] +
            eq.get("eff_good", 0) * q_chances[2] +
            eq.get("eff_outstanding", 0) * q_chances[3] +
            eq.get("eff_excellent", 0) * q_chances[4] +
            eq.get("eff_masterpiece", 0) * q_chances[5]
        ))

        c_max = eq.get("compat_max_price", 0)
        c_7d = eq.get("common_7d_avg", 0)

        # 穩健掛單價與保本計算 (掛單扣 6.5% 稅費後不可低於成本)
        order_fee_factor = 1.0 - (self.tax + self.order_fee)
        base_ord = max(c_max, c_7d) if (c_max > 0 or c_7d > 0) else 0
        breakeven_ord = int(round(c_nf / order_fee_factor)) if (c_nf > 0 and order_fee_factor > 0) else 0
        order_sell_price = max(base_ord, breakeven_ord) if base_ord > 0 else breakeven_ord

        eq["instant_sell_price"] = c_max
        eq["order_sell_price"] = order_sell_price

        price_is_history = False
        if self.sell_mode == "order":
            bm = order_sell_price
        else:
            if c_max > 0:
                bm = c_max
            elif c_7d > 0:
                bm = c_7d
                price_is_history = True
            elif eq.get("common_max_price", 0) > 0:
                bm = eq.get("common_max_price", 0)
            else:
                bm = 0

        p_nf = int(round(bm * fee_factor - c_nf)) if bm > 0 and c_nf > 0 else 0
        p_f = int(round(bm * fee_factor - c_f)) if bm > 0 and c_f > 0 else 0
        eq["profit_no_focus"] = p_nf
        eq["profit_focus"] = p_f
        eq["roi_no_focus"] = round((p_nf / c_nf) * 100, 1) if c_nf > 0 and bm > 0 else 0.0
        eq["roi_focus"] = round((p_f / c_f) * 100, 1) if c_f > 0 and bm > 0 else 0.0
        daily_vol = eq.get("daily_avg_vol", 0.0)

        unit_sub = eq.get("journal", {}).get("market_subsidy", 0) if self.journal_mode != "off" else 0
        net_u_prof = p_nf + unit_sub

        # 暴漲泡沫與近期成交低谷分軌判定
        bt_info = self._evaluate_bubble_and_trough(
            compat_max_price=c_max,
            common_7d_avg=c_7d,
            recent_avg_price=eq.get("recent_avg_price", 0),
            recent_vol=eq.get("recent_vol", 0),
            order_sell_price=order_sell_price,
        )
        eq["bubble_ratio"] = bt_info["bubble_ratio"]
        eq["trough_ratio"] = bt_info["trough_ratio"]
        eq["bubble_risk"] = bt_info["bubble_risk"]
        eq["bubble_badge"] = bt_info["bubble_badge"]

        # 重新計算安全批量 (銷量、單次利潤門檻、資金風控、現貨深度與暴漲減半)
        safe_qty = self.calculate_safe_batch(
            daily_vol,
            unit_cost=c_nf,
            unit_profit=net_u_prof,
            craftable_qty=eq.get("craftable_qty", 0),
            bubble_risk=eq["bubble_risk"],
        )
        eq["safe_batch_qty"] = safe_qty

        if eq["bubble_risk"] == "high_risk":
            eq["rec_instant_qty"] = min(safe_qty, 2)
            eq["rec_order_qty"] = max(0, safe_qty - eq["rec_instant_qty"])
            eq["bubble_tip"] = f"即時買單 ({c_max:,} 銀) 遠高於 7 天均價 ({c_7d:,} 銀)！黑市頂部買單量通常極少。建議即時砸單 {eq['rec_instant_qty']} 件吃頂部現折，其餘 {eq['rec_order_qty']} 件以穩健價 ({order_sell_price:,} 銀) 掛單出貨，切勿盲目大批量直接砸單！"
        else:
            eq["rec_instant_qty"] = safe_qty
            eq["rec_order_qty"] = safe_qty
            eq["bubble_tip"] = bt_info["bubble_tip"]

        # 單批安全利潤與穩健日潛力
        safe_profit = int(round(net_u_prof * safe_qty)) if net_u_prof > 0 else 0
        eq["safe_batch_profit"] = safe_profit
        eq["realistic_daily_potential"] = safe_profit * 2
        daily_pot = int(round(net_u_prof * daily_vol)) if net_u_prof > 0 and daily_vol > 0 else 0
        eq["daily_profit_potential"] = daily_pot
        eq["price_is_history"] = price_is_history
        eq["weekly_unit_profit_nf"] = int(round(c_7d * fee_factor - c_nf + unit_sub)) if c_7d > 0 and c_nf > 0 else 0

        # 重新計算專注效率 (銀/點)，含同系互助專精 FCE
        m_spec = self.mastery_specs.get(eq.get("subcat"), self.inner_spec)
        i_spec = self.item_specs.get(eq.get("base_id"), self.outer_spec)
        f_cost = get_item_focus_cost(
            eq["tier"],
            eq.get("recipe", {}),
            mastery_spec=m_spec,
            item_spec=i_spec,
            subcat=eq.get("subcat"),
            cat=eq.get("cat"),
            item_specs_map=self.item_specs,
        )
        eq["focus_cost"] = f_cost
        marg = p_f - p_nf
        eq["silver_per_focus"] = round(marg / f_cost, 1) if (f_cost > 0 and marg > 0) else 0.0

        if bm == 0:
            eq["status"] = "無收單"
        elif p_nf > 0:
            eq["status"] = "週均可賺" if price_is_history else "無專注可賺"
        elif p_f > 0:
            eq["status"] = "下專注才賺"
        else:
            eq["status"] = "虧損"

        # 重新計算皇家城市製造指標
        r_raw = eq.get("royal_raw_cost", 0)
        r_rrr_nf = eq.get("royal_rrr_no_focus", 0.248)
        r_rrr_f = eq.get("royal_rrr_focus", 0.479)
        r_direct_nf = int(round(r_raw * (1.0 - r_rrr_nf))) if r_raw > 0 else 0
        r_direct_f = int(round(r_raw * (1.0 - r_rrr_f))) if r_raw > 0 else 0

        if isinstance(re_info, dict) and re_info.get("applicable") and re_info.get("royal_flat_raw_cost", 0) > 0:
            r_flat_raw = re_info["royal_flat_raw_cost"]
            total_rune = re_info.get("total_rune_cost", 0)
            r_flat_nf = int(round(r_flat_raw * (1.0 - r_rrr_nf)))
            r_flat_f = int(round(r_flat_raw * (1.0 - r_rrr_f)))
            r_ench_nf = r_flat_nf + total_rune
            r_ench_f = r_flat_f + total_rune
            r_is_cheaper = (r_ench_nf < r_direct_nf) if r_direct_nf > 0 else True
            re_info["royal_direct_cost_no_focus"] = r_direct_nf
            re_info["royal_direct_cost_focus"] = r_direct_f
            re_info["royal_flat_cost_no_focus"] = r_flat_nf
            re_info["royal_flat_cost_focus"] = r_flat_f
            re_info["royal_enchant_cost_no_focus"] = r_ench_nf
            re_info["royal_enchant_cost_focus"] = r_ench_f
            re_info["royal_is_cheaper"] = r_is_cheaper
            re_info["royal_saved_silver"] = max(0, r_direct_nf - r_ench_nf) if r_is_cheaper else 0
            r_c_nf = r_ench_nf if (r_is_cheaper and r_ench_nf > 0) else r_direct_nf
            r_c_f = r_ench_f if (r_is_cheaper and r_ench_nf > 0) else r_direct_f
        else:
            r_c_nf = r_direct_nf
            r_c_f = r_direct_f

        eq["royal_cost_no_focus"] = r_c_nf
        eq["royal_cost_focus"] = r_c_f

        r_p_nf = int(round(bm * fee_factor - r_c_nf)) if bm > 0 and r_c_nf > 0 else 0
        r_p_f = int(round(bm * fee_factor - r_c_f)) if bm > 0 and r_c_f > 0 else 0
        eq["royal_profit_no_focus"] = r_p_nf
        eq["royal_profit_focus"] = r_p_f
        eq["royal_roi_no_focus"] = round((r_p_nf / r_c_nf) * 100, 1) if r_c_nf > 0 and bm > 0 else 0.0
        eq["royal_roi_focus"] = round((r_p_f / r_c_f) * 100, 1) if r_c_f > 0 and bm > 0 else 0.0

        extra_nf = r_p_nf - p_nf
        eq["extra_profit_no_focus"] = extra_nf
        eq["extra_profit_focus"] = r_p_f - p_f
        c_saving = c_nf - r_c_nf
        eq["cost_saving_silver"] = c_saving
        eq["cost_saving_pct"] = round((c_saving / c_nf) * 100, 1) if c_nf > 0 and c_saving > 0 else 0.0
        eq["profit_boost_pct"] = round((extra_nf / abs(p_nf)) * 100, 1) if p_nf != 0 else (100.0 if r_p_nf > 0 else 0.0)

        r_safe_profit = int(round((r_p_nf + unit_sub) * safe_qty)) if (r_p_nf + unit_sub) > 0 else 0
        eq["royal_safe_batch_profit"] = r_safe_profit
        eq["royal_realistic_potential"] = r_safe_profit * 2
        r_daily_pot = int(round((r_p_nf + unit_sub) * daily_vol)) if (r_p_nf + unit_sub) > 0 and daily_vol > 0 else 0
        eq["royal_daily_potential"] = r_daily_pot
        eq["royal_weekly_unit_profit_nf"] = int(round(c_7d * fee_factor - r_c_nf + unit_sub)) if c_7d > 0 and r_c_nf > 0 else 0

        if bm == 0:
            eq["royal_status"] = "無收單"
        elif r_p_nf > 0:
            eq["royal_status"] = "週均可賺" if price_is_history else "無專注可賺"
        elif r_p_f > 0:
            eq["royal_status"] = "下專注才賺"
        else:
            eq["royal_status"] = "虧損"

        return eq

    def recalculate_all_equipments(self) -> None:
        """依據當前設定批次重算快取中所有裝備指標"""
        with self._cache_lock:
            if not self.equipment_cache:
                return
            q_chances = calculate_quality_chances(self.inner_spec, self.outer_spec, self.food, False)["chances"]
            for eq in self.equipment_cache:
                self.recalculate_equipment_metrics(eq, q_chances=q_chances)

    def fetch_market_depth(self, items: List[Dict[str, Any]], location: str = "Caerleon", server_key: Optional[str] = None) -> Dict[str, Any]:
        """
        獵取市場供貨深度並精算買齊材料之正確價格與滑價
        items 格式: [{"api_id": "...", "needed_qty": 170, "gross_qty": 200, "fallback_price": 7000}, ...]
        """
        server = server_key or self.server_key
        base_url = SERVERS.get(server, self.base_url)
        headers = {'User-Agent': 'AlbionRadar/2.0'}
        now = time.time()
        norm_location = unquote(location).strip()
        
        # 1. 整理需要向 AODP 抓取訂單簿的 item_id (有快取且未過期 60 秒則重用)
        ids_to_fetch = []
        with self._cache_lock:
            for item in items:
                api_id = item.get("api_id")
                if not api_id:
                    continue
                cache_key = (server, norm_location, api_id)
                cached = self.orderbook_cache.get(cache_key) or self.orderbook_cache.get((server, location, api_id))
                if not cached or (now - cached.get("timestamp", 0) > 60):
                    ids_to_fetch.append(api_id)
                
        # 2. 批次調用 AODP API（多批時並發抓取）
        if ids_to_fetch:
            chunk_size = 50
            chunks = [ids_to_fetch[i:i + chunk_size] for i in range(0, len(ids_to_fetch), chunk_size)]

            def _fetch_ob_chunk(ch):
                url = f"{base_url}/orderbook/{','.join(ch)}?locations={quote(norm_location)}&qualities=1"
                try:
                    resp = self._http_get(url, timeout=12)
                    if resp.status_code == 200:
                        return resp.json()
                except Exception as e:
                    print(f"[警告] 抓取訂單簿深度失敗: {e}")
                return []

            entries = []
            if len(chunks) == 1:
                entries = _fetch_ob_chunk(chunks[0])
            else:
                with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ob_exec:
                    for res in ob_exec.map(_fetch_ob_chunk, chunks):
                        if res:
                            entries.extend(res)

            with self._cache_lock:
                for entry in entries:
                    eid = entry.get("item_id")
                    eloc = unquote(entry.get("city", norm_location)).strip()
                    cache_key = (server, eloc, eid)
                    self.orderbook_cache[cache_key] = {
                        "timestamp": now,
                        "sell": entry.get("sell", []),
                        "buy": entry.get("buy", [])
                    }
            self._prune_orderbook_cache(now)
                    
        # 3. 逐品項精算深度與採購滑價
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
            
            # 🔴 符石一律採用集市買單 (Buy Order) 掛單收購，不吃直購賣單深度滑價與溢價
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
                    "cached_at_formatted": datetime.fromtimestamp(order_data.get("timestamp", now)).strftime("%H:%M:%S")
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
        # 1. 找出訂單簿中最新的快照時間戳記
        latest_ts = ""
        for o in raw_sell_orders:
            up_at = o.get("updated_at", "")
            if up_at > latest_ts:
                latest_ts = up_at
                
        # 2. 決定最低有效掛售價格門檻，徹底剔除已成交/已過期之幽靈單
        # 在阿爾比恩 AODP 中，若訂單已被買光，資料庫不會即時刪除舊單，造成陳舊低價幽靈單殘留。
        # 若最新快照已有掛單，則最新快照的最低報價即為真實盤口起點；
        # 同時配合 API 驗證的 sell_price_min (fallback_price)，低於此價格者必為已成交幽靈單。
        min_allowed_price = fallback_price
        if latest_ts:
            latest_prices = [
                int(o.get("price", 0))
                for o in raw_sell_orders
                if o.get("price", 0) > 0 and o.get("updated_at", "") == latest_ts
            ]
            if latest_prices:
                snapshot_min = min(latest_prices)
                if min_allowed_price > 0:
                    min_allowed_price = min(min_allowed_price, snapshot_min)
                else:
                    min_allowed_price = snapshot_min
                    
        price_threshold = min_allowed_price if min_allowed_price > 0 else 1

        valid_orders = [
            {
                "price": int(o.get("price", 0)),
                "amount": int(o.get("amount", 0)),
                "updated_at": o.get("updated_at", "")
            }
            for o in raw_sell_orders
            if o.get("price", 0) >= price_threshold and o.get("amount", 0) > 0
        ]
        valid_orders.sort(key=lambda x: x["price"])
        
        total_available = sum(o["amount"] for o in valid_orders)
        lowest_price = valid_orders[0]["price"] if valid_orders else fallback_price
        
        if needed_qty <= 0:
            return {
                "needed_qty": 0,
                "gross_qty": gross_qty,
                "available_qty": total_available,
                "is_sufficient": True,
                "gross_sufficient": (total_available >= gross_qty),
                "shortfall": 0,
                "lowest_price": lowest_price,
                "avg_unit_price": lowest_price,
                "total_cost": 0,
                "slippage_pct": 0.0,
                "consumed_orders": [],
                "sell_orders": valid_orders[:25],
                "status": "供貨充足" if total_available > 0 else "無現貨掛售"
            }
            
        remaining = needed_qty
        total_cost = 0
        fulfilled_qty = 0
        consumed_orders = []
        
        for idx, o in enumerate(valid_orders):
            if remaining <= 0:
                break
            take = min(o["amount"], remaining)
            subtotal = take * o["price"]
            total_cost += subtotal
            fulfilled_qty += take
            remaining -= take
            consumed_orders.append({
                "tier_index": idx + 1,
                "price": o["price"],
                "amount": o["amount"],
                "used_qty": take,
                "subtotal": subtotal,
                "is_full_take": (take == o["amount"]),
                "updated_at": o["updated_at"]
            })
            
        is_sufficient = (fulfilled_qty >= needed_qty)
        gross_sufficient = (total_available >= gross_qty)
        shortfall = max(0, needed_qty - fulfilled_qty)
        
        # 若現貨不足，短缺部分以當前可得最高賣單價或保底價預估
        if shortfall > 0:
            fill_price = valid_orders[-1]["price"] if valid_orders else fallback_price
            total_cost += shortfall * fill_price
            
        avg_unit_price = int(round(total_cost / needed_qty)) if needed_qty > 0 else lowest_price
        
        slippage_pct = 0.0
        if lowest_price > 0 and avg_unit_price > lowest_price:
            slippage_pct = round(((avg_unit_price - lowest_price) / lowest_price) * 100, 2)
            
        if total_available == 0:
            status = "無現貨掛售"
        elif is_sufficient:
            status = "供貨充足"
        else:
            status = "供貨不足"
            
        return {
            "needed_qty": needed_qty,
            "gross_qty": gross_qty,
            "available_qty": total_available,
            "is_sufficient": is_sufficient,
            "gross_sufficient": gross_sufficient,
            "shortfall": shortfall,
            "lowest_price": lowest_price,
            "avg_unit_price": avg_unit_price,
            "total_cost": total_cost,
            "slippage_pct": slippage_pct,
            "consumed_orders": consumed_orders,
            "sell_orders": valid_orders[:25],
            "status": status
        }
