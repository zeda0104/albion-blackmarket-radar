"""
Albion Online 黑市套利雷達 - AODP API 資料抓取與訂單簿快取層
僅負責 HTTP 連線池、重試退避、AODP 批次端點查詢與 TTL 快取管理。
"""

import os
import time
import statistics
import threading
import concurrent.futures
from urllib.parse import unquote, quote
from typing import Dict, List, Any, Optional, Callable, Tuple

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from items_database import MATERIAL_REFINING_CITIES

ALL_MARKET_CITIES = [
    "Caerleon",
    "Fort Sterling",
    "Lymhurst",
    "Bridgewatch",
    "Martlock",
    "Thetford",
    "Brecilien",
]

ROYAL_FIVE_CITIES = [
    "Fort Sterling",
    "Lymhurst",
    "Bridgewatch",
    "Martlock",
    "Thetford",
]


def _cloud_max_workers(default_workers: int) -> int:
    """雲端免費容器 (0.1 vCPU) 與 AODP 限流保護執行緒上限"""
    if os.environ.get("RENDER"):
        return min(default_workers, 2)
    return min(default_workers, 4)


def _chunk_ids_by_url_len(item_ids: List[str], max_chars: int = 3200) -> List[List[str]]:
    """依 AODP URL 長度安全上限動態分批（比固定 50 筆少 2~3 倍請求量，避免觸發 429）"""
    chunks: List[List[str]] = []
    cur: List[str] = []
    cur_len = 0
    for iid in item_ids:
        add_len = len(iid) + (1 if cur else 0)
        if cur and (cur_len + add_len > max_chars):
            chunks.append(cur)
            cur = [iid]
            cur_len = len(iid)
        else:
            cur.append(iid)
            cur_len += add_len
    if cur:
        chunks.append(cur)
    return chunks

SERVERS = {
    "east": "https://east.albion-online-data.com/api/v2/stats",
    "west": "https://west.albion-online-data.com/api/v2/stats",
    "europe": "https://europe.albion-online-data.com/api/v2/stats",
}


class AODPClient:
    """AODP (Albion Online Data Project) HTTP 客戶端與訂單簿快取管理器"""

    def __init__(
        self,
        server_key: str = "east",
        http_get_override: Optional[Callable[..., Any]] = None,
    ):
        self.server_key = server_key if server_key in SERVERS else "east"
        self.base_url = SERVERS[self.server_key]
        self._http_get_override = http_get_override
        self._cache_lock = threading.RLock()
        self.orderbook_cache: Dict[tuple, Dict[str, Any]] = {}

        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "AlbionRadar/2.0"})
        adapter = HTTPAdapter(
            pool_connections=12,
            pool_maxsize=12,
            max_retries=Retry(
                total=3,
                backoff_factor=0.8,
                status_forcelist=[429, 500, 502, 503, 504],
                allowed_methods=["GET"],
            ),
        )
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    def set_server(self, server_key: str) -> None:
        if server_key and server_key in SERVERS:
            self.server_key = server_key
            self.base_url = SERVERS[server_key]

    def http_get(self, url: str, timeout: int = 12):
        """使用共用 Session 發起 GET 請求（支援測試覆寫攔截）"""
        if self._http_get_override is not None:
            return self._http_get_override(url, timeout=timeout)
        return self.session.get(url, timeout=timeout)

    def prune_orderbook_cache(self, now: float, ttl: float = 300.0) -> None:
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

    def fetch_material_market_raw(
        self, mat_map: Dict[tuple, str]
    ) -> Tuple[Dict[tuple, Dict[str, Any]], Dict[str, List[Dict[str, Any]]], Dict[tuple, List[Dict[str, Any]]]]:
        """抓取紅城與五大精煉產地城的材料報價及即時訂單簿"""
        all_ids = list(mat_map.values())
        mat_prices: Dict[tuple, Dict[str, Any]] = {}

        chunk_size = 50
        chunks = [all_ids[i:i + chunk_size] for i in range(0, len(all_ids), chunk_size)]

        locations_str = "Caerleon,Fort%20Sterling,Lymhurst,Bridgewatch,Martlock,Thetford"
        for chunk in chunks:
            ids_str = ",".join(chunk)
            url = f"{self.base_url}/prices/{ids_str}?locations={locations_str}&qualities=1"
            try:
                resp = self.http_get(url, timeout=12)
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
                            "updated_at": item.get("sell_price_min_date", ""),
                        }
            except Exception as e:
                print(f"Error fetching materials: {e}")

        caer_depth_map: Dict[str, List[Dict[str, Any]]] = {}
        try:
            now_ts = time.time()
            for ch in [all_ids[i:i + 50] for i in range(0, len(all_ids), 50)]:
                caer_ob_url = f"{self.base_url}/orderbook/{','.join(ch)}?locations=Caerleon&qualities=1"
                ob_resp = self.http_get(caer_ob_url, timeout=12)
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
                                "buy": buys,
                            }
                        caer_depth_map[eid] = sells
        except Exception as e:
            print(f"[警告] 抓取紅城原料訂單簿失敗: {e}")

        refining_depth_map: Dict[tuple, List[Dict[str, Any]]] = {}
        city_mat_ids: Dict[str, set] = {}
        for (mat_type, _tier), api_id in mat_map.items():
            refining_meta = MATERIAL_REFINING_CITIES.get(mat_type, {})
            rcity = refining_meta.get("city", "Caerleon")
            city_mat_ids.setdefault(rcity, set()).add(api_id)

        def fetch_city_orderbook(city: str, ids: List[str]):
            if not ids or city == "Caerleon":
                return city, {}
            u = f"{self.base_url}/orderbook/{','.join(ids)}?locations={quote(city)}&qualities=1"
            try:
                r = self.http_get(u, timeout=12)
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
                                "buy": buys,
                            }
                        c_map[eid] = sells
                    return city, c_map
            except Exception as e:
                print(f"[警告] 抓取 {city} 原料訂單簿失敗: {e}")
            return city, {}

        with concurrent.futures.ThreadPoolExecutor(max_workers=_cloud_max_workers(5)) as ob_executor:
            ob_futures = [ob_executor.submit(fetch_city_orderbook, city, list(ids)) for city, ids in city_mat_ids.items()]
            for fut in concurrent.futures.as_completed(ob_futures):
                c_name, c_sells = fut.result()
                for eid, sells in c_sells.items():
                    refining_depth_map[(c_name, eid)] = sells

        self.prune_orderbook_cache(time.time())
        return mat_prices, caer_depth_map, refining_depth_map

    def fetch_journal_prices(self) -> Dict[str, int]:
        """抓取紅城集市日誌（空本與滿本）即時掛賣最低價"""
        journal_types = ["HUNTER", "MAGE", "WARRIOR", "TOOLMAKER"]
        tiers = [4, 5, 6, 7, 8]
        ids = []
        for j in journal_types:
            for t in tiers:
                ids.append(f"T{t}_JOURNAL_{j}_EMPTY")
                ids.append(f"T{t}_JOURNAL_{j}_FULL")

        url = f"{self.base_url}/prices/{','.join(ids)}?locations=Caerleon"
        prices: Dict[str, int] = {}
        try:
            resp = self.http_get(url, timeout=10)
            if resp.status_code == 200:
                for item in resp.json():
                    iid = item.get("item_id")
                    s_min = item.get("sell_price_min", 0)
                    if s_min > 0:
                        prices[iid] = s_min
        except Exception as e:
            print(f"Error fetching journal prices: {e}")
        return prices

    def fetch_rune_prices_raw(self) -> Dict[str, Dict[str, Any]]:
        """抓取紅城集市 T4~T8 符石買賣單原始報價"""
        rune_ids = ["T4_RUNE", "T5_RUNE", "T6_RUNE", "T7_RUNE", "T8_RUNE"]
        url = f"{self.base_url}/prices/{','.join(rune_ids)}?locations=Caerleon"
        results = {
            t: {"api_buy": 0, "api_sell": 0, "updated_at": ""}
            for t in ["T4", "T5", "T6", "T7", "T8"]
        }
        try:
            resp = self.http_get(url, timeout=10)
            if resp.status_code == 200:
                for item in resp.json():
                    iid = item.get("item_id", "")
                    tier_key = iid.split("_")[0]
                    if tier_key in results:
                        results[tier_key]["api_buy"] = item.get("buy_price_max", 0)
                        results[tier_key]["api_sell"] = item.get("sell_price_min", 0)
                        results[tier_key]["updated_at"] = item.get("buy_price_max_date") or item.get("sell_price_min_date") or ""
        except Exception as e:
            print(f"Error fetching rune prices: {e}")
        return results

    def fetch_black_market_prices(self, item_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        """批次抓取黑市即時收購價 (buy_price_max)"""
        bm_results, _emv = self.fetch_equipment_prices_combined(item_ids, include_royal_emv=False)
        return bm_results

    def fetch_equipment_prices_combined(
        self, item_ids: List[str], include_royal_emv: bool = True
    ) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        """單趟合併抓取黑市即時收購價 (Q1~Q5) 與皇家六城最低賣價 (EMV 抗極端值中位數)，大幅節省 AODP 請求數"""
        bm_results = {api_id: {"prices": {}, "dates": {}} for api_id in item_ids}
        emv_results: Dict[str, Dict[str, Any]] = {}
        if not item_ids:
            return bm_results, emv_results

        locations_str = (
            "Black%20Market,Caerleon,Fort%20Sterling,Lymhurst,Bridgewatch,Martlock,Thetford"
            if include_royal_emv
            else "Black%20Market"
        )
        chunks = _chunk_ids_by_url_len(item_ids, max_chars=3000)

        def fetch_chunk(chunk):
            ids_str = ",".join(chunk)
            url = f"{self.base_url}/prices/{ids_str}?locations={locations_str}"
            try:
                resp = self.http_get(url, timeout=18)
                if resp.status_code == 200:
                    return resp.json()
            except Exception as e:
                print(f"Error fetching prices chunk: {e}")
            return []

        city_best: Dict[str, Dict[str, Tuple[int, str]]] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=_cloud_max_workers(3)) as executor:
            future_to_chunk = {executor.submit(fetch_chunk, ch): ch for ch in chunks}
            for future in concurrent.futures.as_completed(future_to_chunk):
                items_data = future.result()
                if not items_data:
                    continue
                for data in items_data:
                    api_id = data.get("item_id")
                    if api_id not in bm_results:
                        continue
                    city = data.get("city", "Black Market")
                    q = data.get("quality", 1)
                    if city == "Black Market":
                        price = int(data.get("buy_price_max", 0) or 0)
                        date_str = data.get("buy_price_max_date", "") or ""
                        if price > 0:
                            current = bm_results[api_id]["prices"].get(q, 0)
                            if price > current:
                                bm_results[api_id]["prices"][q] = price
                                bm_results[api_id]["dates"][q] = date_str
                    elif include_royal_emv and q in (1, 2):
                        s_min = int(data.get("sell_price_min", 0) or 0)
                        up_at = data.get("sell_price_min_date", "") or ""
                        if s_min > 0:
                            c_map = city_best.setdefault(api_id, {})
                            prev = c_map.get(city)
                            if prev is None or s_min < prev[0]:
                                c_map[city] = (s_min, up_at)

        if include_royal_emv:
            for iid, c_map in city_best.items():
                royal_vals = [p for c, (p, _ts) in c_map.items() if c in ROYAL_FIVE_CITIES and p > 0]
                vals = royal_vals if royal_vals else [p for p, _ts in c_map.values() if p > 0]
                if not vals:
                    continue
                med = statistics.median(vals)
                filtered = [v for v in vals if v <= med * 3.0] or vals
                emv_est = int(round(statistics.median(filtered)))
                newest_ts = max((ts for _p, ts in c_map.values() if ts and not str(ts).startswith("0001")), default="")
                emv_results[iid] = {
                    "emv_price": emv_est,
                    "emv_city_count": len(vals),
                    "emv_updated_at": newest_ts,
                    "emv_city_prices": {c: p for c, (p, _ts) in c_map.items()},
                }

        return bm_results, emv_results

    def fetch_black_market_history(self, item_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        """批次抓取黑市 7 天成交歷史並統計 7 日均價、近期 1~2 日成交均價與流通評級"""
        results = {api_id: {
            "total_7d_vol": 0,
            "daily_avg_vol": 0.0,
            "avg_price_7d": 0,
            "common_7d_avg": 0,
            "recent_avg_price": 0,
            "recent_vol": 0,
            "liquidity_rating": "低流通",
            "by_q": {},
        } for api_id in item_ids}

        chunks = _chunk_ids_by_url_len(item_ids, max_chars=3200)

        def fetch_h_chunk(chunk):
            ids_str = ",".join(chunk)
            url = f"{self.base_url}/history/{ids_str}?locations=Black%20Market&time-scale=24"
            try:
                resp = self.http_get(url, timeout=18)
                if resp.status_code == 200:
                    return resp.json()
            except Exception as e:
                print(f"Error fetching history chunk: {e}")
            return []

        raw_entries = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=_cloud_max_workers(3)) as executor:
            future_to_chunk = {executor.submit(fetch_h_chunk, ch): ch for ch in chunks}
            for future in concurrent.futures.as_completed(future_to_chunk):
                data = future.result()
                if data:
                    raw_entries.extend(data)

        item_stats: Dict[str, Dict[str, Any]] = {}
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
                "avg": int(round(q_rev / q_vol)) if q_vol > 0 else 0,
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
                "by_q": s["by_q"],
            }

        return results

    def fetch_orderbooks_for_items(
        self,
        items: List[Dict[str, Any]],
        location: str = "Caerleon",
        server_key: Optional[str] = None,
    ) -> Tuple[str, str, float]:
        """確保指定品項於目標城市的訂單簿快取有效 (60 秒 TTL)，過期或缺失則並發補抓"""
        server = server_key or self.server_key
        base_url = SERVERS.get(server, self.base_url)
        now = time.time()
        norm_location = unquote(location).strip()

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

        if ids_to_fetch:
            chunk_size = 50
            chunks = [ids_to_fetch[i:i + chunk_size] for i in range(0, len(ids_to_fetch), chunk_size)]

            def _fetch_ob_chunk(ch):
                url = f"{base_url}/orderbook/{','.join(ch)}?locations={quote(norm_location)}&qualities=1"
                try:
                    resp = self.http_get(url, timeout=12)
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
                        "buy": entry.get("buy", []),
                    }
            self.prune_orderbook_cache(now)

        return norm_location, server, now

    def fetch_artifact_prices_raw(
        self, artifact_api_ids: List[str]
    ) -> Dict[Tuple[str, str], Dict[str, Any]]:
        """批次抓取全城（6 主城 + 迷霧城）神器元件報價 (sell_price_min / buy_price_max)"""
        if not artifact_api_ids:
            return {}
        locations_str = ",".join(quote(c) for c in ALL_MARKET_CITIES)
        chunks = _chunk_ids_by_url_len(artifact_api_ids, max_chars=3000)

        def fetch_chunk(ch):
            url = f"{self.base_url}/prices/{','.join(ch)}?locations={locations_str}&qualities=1"
            try:
                resp = self.http_get(url, timeout=15)
                if resp.status_code == 200:
                    return resp.json()
            except Exception as e:
                print(f"[警告] 抓取神器元件行情失敗: {e}")
            return []

        raw_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=_cloud_max_workers(3)) as executor:
            for entries in executor.map(fetch_chunk, chunks):
                for item in entries or []:
                    aid = item.get("item_id")
                    city = item.get("city", "")
                    if not aid or not city:
                        continue
                    s_min = int(item.get("sell_price_min", 0) or 0)
                    b_max = int(item.get("buy_price_max", 0) or 0)
                    up_at = item.get("sell_price_min_date") or item.get("buy_price_max_date") or ""
                    raw_map[(aid, city)] = {
                        "sell_min": s_min if s_min > 0 else 0,
                        "buy_max": b_max if b_max > 0 else 0,
                        "updated_at": up_at,
                    }
        return raw_map

    def fetch_enchant_materials_raw(self) -> Dict[Tuple[str, str], Dict[str, Any]]:
        """抓取全城 T4~T8 符文 (RUNE)、魂石 (SOUL)、遺跡 (RELIC)、阿瓦隆碎片 (SHARD_AVALONIAN) 跨城報價"""
        ids = [f"T{t}_{m}" for m in ["RUNE", "SOUL", "RELIC", "SHARD_AVALONIAN"] for t in [4, 5, 6, 7, 8]]
        locations_str = ",".join(quote(c) for c in ALL_MARKET_CITIES)
        url = f"{self.base_url}/prices/{','.join(ids)}?locations={locations_str}&qualities=1"
        raw_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
        try:
            resp = self.http_get(url, timeout=12)
            if resp.status_code == 200:
                for item in resp.json():
                    iid = item.get("item_id")
                    city = item.get("city", "")
                    if not iid or not city:
                        continue
                    raw_map[(iid, city)] = {
                        "sell_min": int(item.get("sell_price_min", 0) or 0),
                        "buy_max": int(item.get("buy_price_max", 0) or 0),
                        "updated_at": item.get("sell_price_min_date") or item.get("buy_price_max_date") or "",
                    }
        except Exception as e:
            print(f"[警告] 抓取附魔材料跨城行情失敗: {e}")
        return raw_map

    def fetch_refining_resources_raw(
        self, api_ids: List[str]
    ) -> Dict[Tuple[str, str], Dict[str, Any]]:
        """批次抓取精煉原材、T3 精煉材與石磚之六大主城即時報價（95 項僅需 1~2 趟 HTTP）"""
        if not api_ids:
            return {}
        cities = ["Caerleon", "Fort Sterling", "Lymhurst", "Bridgewatch", "Martlock", "Thetford"]
        locations_str = ",".join(quote(c) for c in cities)
        chunks = _chunk_ids_by_url_len(api_ids, max_chars=3000)
        raw_map: Dict[Tuple[str, str], Dict[str, Any]] = {}

        def fetch_chunk(ch):
            url = f"{self.base_url}/prices/{','.join(ch)}?locations={locations_str}&qualities=1"
            try:
                resp = self.http_get(url, timeout=15)
                if resp.status_code == 200:
                    return resp.json()
            except Exception as e:
                print(f"[警告] 抓取精煉原始資源行情失敗: {e}")
            return []

        with concurrent.futures.ThreadPoolExecutor(max_workers=_cloud_max_workers(3)) as executor:
            for entries in executor.map(fetch_chunk, chunks):
                for item in entries or []:
                    iid = item.get("item_id")
                    city = item.get("city", "")
                    if not iid or not city:
                        continue
                    s_min = int(item.get("sell_price_min", 0) or 0)
                    b_max = int(item.get("buy_price_max", 0) or 0)
                    up_at = item.get("sell_price_min_date") or item.get("buy_price_max_date") or ""
                    raw_map[(iid, city)] = {
                        "sell_min": s_min if s_min > 0 else 0,
                        "buy_max": b_max if b_max > 0 else 0,
                        "updated_at": up_at,
                    }
        return raw_map

    def fetch_royal_emv_prices(self, item_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        """抓取皇家五城與紅城裝備最低賣價 (Q1/Q2)，以抗極端值中位數推估遊戲內預估市價 (EMV)"""
        results: Dict[str, Dict[str, Any]] = {}
        if not item_ids:
            return results

        locations_str = "Fort%20Sterling,Lymhurst,Bridgewatch,Martlock,Thetford,Caerleon"
        chunk_size = 60
        chunks = [item_ids[i:i + chunk_size] for i in range(0, len(item_ids), chunk_size)]

        def fetch_chunk(ch):
            url = f"{self.base_url}/prices/{','.join(ch)}?locations={locations_str}&qualities=1,2"
            try:
                resp = self.http_get(url, timeout=15)
                if resp.status_code == 200:
                    return resp.json()
            except Exception as e:
                print(f"[警告] 抓取皇家城預估市價批次失敗: {e}")
            return []

        # per item -> per city best (lowest positive sell_price_min across Q1/Q2)
        city_best: Dict[str, Dict[str, Tuple[int, str]]] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=_cloud_max_workers(6)) as executor:
            for entries in executor.map(fetch_chunk, chunks):
                for entry in entries or []:
                    iid = entry.get("item_id")
                    city = entry.get("city", "")
                    s_min = int(entry.get("sell_price_min", 0) or 0)
                    up_at = entry.get("sell_price_min_date", "") or ""
                    if not iid or not city or s_min <= 0:
                        continue
                    c_map = city_best.setdefault(iid, {})
                    prev = c_map.get(city)
                    if prev is None or s_min < prev[0]:
                        c_map[city] = (s_min, up_at)

        for iid, c_map in city_best.items():
            # 優先以五大皇家城計算中位數；若皇家五城全無單則納入紅城
            royal_vals = [p for c, (p, _ts) in c_map.items() if c in ROYAL_FIVE_CITIES and p > 0]
            vals = royal_vals if royal_vals else [p for p, _ts in c_map.values() if p > 0]
            if not vals:
                continue
            med = statistics.median(vals)
            # 過濾離譜溢價釣魚單（> 3x 中位數）後再取中位數
            filtered = [v for v in vals if v <= med * 3.0] or vals
            emv_est = int(round(statistics.median(filtered)))
            newest_ts = max((ts for _p, ts in c_map.values() if ts and not str(ts).startswith("0001")), default="")
            results[iid] = {
                "emv_price": emv_est,
                "emv_city_count": len(vals),
                "emv_updated_at": newest_ts,
                "emv_city_prices": {c: p for c, (p, _ts) in c_map.items()},
            }
        return results
