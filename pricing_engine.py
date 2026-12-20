"""
Albion Online 黑市套利雷達 - 純量化與定價計算引擎
僅負責純數學與業務公式計算（零網路 I/O、零檔案 I/O），便於單元測試與回測驗證。
"""

import math
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from items_database import (
    QUALITY_MAP,
    MATERIAL_TYPES,
    get_journal_stats,
    calculate_quality_chances,
    get_item_focus_cost,
    get_item_royal_city_info,
    calculate_refining_rrr,
    get_refining_focus_cost,
    get_refining_station_fee,
)

# 紅城製造返還率與稅費常數
RRR_NO_FOCUS = 0.152    # 無專注 15.2%
RRR_FOCUS = 0.479       # 專注 47.9%
MARKET_TAX = 0.04       # 即時砸單特權稅 4.0%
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


def calculate_safe_batch(
    daily_vol: float,
    safe_batch_pct: float = 0.15,
    safe_batch_cap: int = 50,
    unit_cost: int = 0,
    unit_profit: int = 0,
    craftable_qty: Optional[int] = None,
    bubble_risk: str = "stable",
) -> int:
    """依黑市真實消化量、單次利潤門檻、資金風控與現貨深度計算防卡單安全批量（缺料或無銷量時回傳 0）"""
    if craftable_qty is not None and int(craftable_qty) <= 0:
        return 0

    if daily_vol is None or daily_vol <= 0:
        return 0

    if daily_vol < 1.0:
        return 1

    pct = safe_batch_pct if safe_batch_pct is not None else 0.15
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

    if craftable_qty is not None and int(craftable_qty) > 0:
        qty = min(qty, int(craftable_qty))

    if bubble_risk == "high_risk":
        qty = max(1, qty // 2)

    if safe_batch_cap and safe_batch_cap > 0:
        qty = min(qty, safe_batch_cap)

    return max(1, int(qty))


def evaluate_bubble_and_trough(
    compat_max_price: int,
    common_7d_avg: int,
    recent_avg_price: int,
    recent_vol: int,
    order_sell_price: int,
    bubble_threshold: float = 0.35,
) -> Dict[str, Any]:
    """分軌評估暴漲泡沫 (即時買單 vs 7日均價) 與真實成交低谷 (近1~2日實際成交 vs 7日均價)"""
    live_ratio = round((compat_max_price - common_7d_avg) / float(common_7d_avg), 3) if (compat_max_price > 0 and common_7d_avg > 0) else 0.0
    trough_ratio = round((recent_avg_price - common_7d_avg) / float(common_7d_avg), 3) if (recent_avg_price > 0 and common_7d_avg > 0) else 0.0

    if compat_max_price > 0 and common_7d_avg > 0 and live_ratio >= bubble_threshold:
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


def compute_equipment_materials(
    recipe: Dict[str, int],
    tier: str,
    mat_dict: Dict[tuple, Dict[str, Any]],
    artifact_info: Optional[Dict[str, Any]] = None,
    artifact_price_map: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """從最新材料字典與神器價格表計算紅城直購與皇家產地的原成本、盤口可製造量與缺料明細（神器 0% 返還）"""
    raw_cost = 0
    craftable_qty = 999999
    has_invalid_mat = False
    missing_materials = []
    for mat_type, count in recipe.items():
        mat_info = mat_dict.get((mat_type, tier))
        mat_name = MATERIAL_TYPES.get(mat_type, mat_type)
        p = mat_info.get("caerleon_price", 0) if mat_info else 0
        mat_avail = mat_info.get("available_qty", 0) if mat_info else 0
        if not mat_info or p <= 0:
            has_invalid_mat = True
            craftable_qty = 0
            missing_materials.append({
                "mat_type": mat_type,
                "mat_name": mat_name,
                "tier": tier,
                "needed": count,
                "available": mat_avail,
                "shortfall": count,
                "reason": "無紅城報價",
            })
            continue
        raw_cost += count * p
        if mat_avail < count:
            craftable_qty = 0
            missing_materials.append({
                "mat_type": mat_type,
                "mat_name": mat_name,
                "tier": tier,
                "needed": count,
                "available": mat_avail,
                "shortfall": count - mat_avail,
                "reason": "紅城現貨不足",
            })
        else:
            craftable_qty = min(craftable_qty, mat_avail // count)
    if has_invalid_mat:
        raw_cost = 0
    if has_invalid_mat or craftable_qty == 999999:
        craftable_qty = 0

    royal_raw_cost = 0
    royal_mats_breakdown = []
    royal_craftable_qty = 999999
    royal_has_invalid_mat = False
    royal_missing_materials = []
    for mat_type, count in recipe.items():
        mat_info = mat_dict.get((mat_type, tier))
        mat_name = MATERIAL_TYPES.get(mat_type, mat_type)
        ref_p = mat_info.get("refining_price", 0) if mat_info else 0
        ref_city_zh = mat_info.get("refining_city_zh", "產地城") if mat_info else "產地城"
        caer_p = mat_info.get("caerleon_price", 0) if mat_info else 0
        ref_avail = mat_info.get("refining_available_qty", 0) if mat_info else 0
        if not mat_info or ref_p <= 0:
            royal_has_invalid_mat = True
            royal_craftable_qty = 0
            royal_missing_materials.append({
                "mat_type": mat_type,
                "mat_name": mat_name,
                "tier": tier,
                "city_zh": ref_city_zh,
                "needed": count,
                "available": ref_avail,
                "shortfall": count,
                "reason": "無產地報價",
            })
            continue
        subtotal = count * ref_p
        royal_raw_cost += subtotal
        royal_mats_breakdown.append({
            "mat_type": mat_type,
            "mat_name": mat_name,
            "count": count,
            "city_zh": ref_city_zh,
            "unit_price": ref_p,
            "caerleon_unit_price": caer_p,
            "subtotal": subtotal,
        })
        if ref_avail < count:
            royal_craftable_qty = 0
            royal_missing_materials.append({
                "mat_type": mat_type,
                "mat_name": mat_name,
                "tier": tier,
                "city_zh": ref_city_zh,
                "needed": count,
                "available": ref_avail,
                "shortfall": count - ref_avail,
                "reason": "產地現貨不足",
            })
        else:
            royal_craftable_qty = min(royal_craftable_qty, ref_avail // count)
    if royal_has_invalid_mat:
        royal_raw_cost = 0
    if royal_has_invalid_mat or royal_craftable_qty == 999999:
        royal_craftable_qty = 0

    artifact_caerleon_price = 0
    artifact_royal_price = 0
    artifact_royal_city = ""
    artifact_royal_city_zh = ""
    if artifact_info and artifact_info.get("is_artifact") and artifact_info.get("artifact_api_id"):
        art_api_id = artifact_info["artifact_api_id"]
        art_name = artifact_info.get("artifact_name") or art_api_id
        art_base_tier = f"T{str(tier).split('.')[0]}"
        art_entry = (artifact_price_map or {}).get(art_api_id, {})
        artifact_caerleon_price = int(art_entry.get("caerleon_price", 0) or 0)
        artifact_royal_price = int(art_entry.get("best_royal_price", 0) or 0)
        artifact_royal_city = art_entry.get("best_royal_city", "")
        artifact_royal_city_zh = art_entry.get("best_royal_city_zh", "皇家城")

        if artifact_caerleon_price <= 0:
            craftable_qty = 0
            missing_materials.append({
                "mat_type": "ARTIFACT",
                "mat_name": art_name,
                "tier": art_base_tier,
                "needed": 1,
                "available": 0,
                "shortfall": 1,
                "reason": "無紅城神器報價",
            })
        if artifact_royal_price <= 0:
            royal_craftable_qty = 0
            royal_missing_materials.append({
                "mat_type": "ARTIFACT",
                "mat_name": art_name,
                "tier": art_base_tier,
                "city_zh": "皇家城",
                "needed": 1,
                "available": 0,
                "shortfall": 1,
                "reason": "無皇家城神器報價",
            })
        else:
            royal_mats_breakdown.append({
                "mat_type": "ARTIFACT",
                "mat_name": f"✨ {art_name} (不吃返還)",
                "count": 1,
                "city_zh": artifact_royal_city_zh or "皇家城",
                "unit_price": artifact_royal_price,
                "caerleon_unit_price": artifact_caerleon_price,
                "subtotal": artifact_royal_price,
                "is_artifact": True,
                "no_rrr": True,
            })

    return {
        "raw_cost": raw_cost,
        "craftable_qty": craftable_qty,
        "is_depth_sufficient": (craftable_qty >= 1),
        "missing_materials": missing_materials,
        "royal_raw_cost": royal_raw_cost,
        "royal_mats_breakdown": royal_mats_breakdown,
        "royal_craftable_qty": royal_craftable_qty,
        "royal_is_depth_sufficient": (royal_craftable_qty >= 1),
        "royal_missing_materials": royal_missing_materials,
        "artifact_caerleon_price": artifact_caerleon_price,
        "artifact_royal_price": artifact_royal_price,
        "artifact_royal_city": artifact_royal_city,
        "artifact_royal_city_zh": artifact_royal_city_zh,
    }


def calculate_depth_walk(
    raw_sell_orders: List[Dict[str, Any]],
    needed_qty: int,
    gross_qty: int,
    fallback_price: int = 0,
) -> Dict[str, Any]:
    """剔除幽靈單並沿賣單盤口階梯吃單，計算總成本、平均單價與滑價百分比"""
    latest_ts = ""
    for o in raw_sell_orders:
        up_at = o.get("updated_at", "")
        if up_at > latest_ts:
            latest_ts = up_at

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
            "updated_at": o.get("updated_at", ""),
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
            "status": "供貨充足" if total_available > 0 else "無現貨掛售",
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
            "updated_at": o["updated_at"],
        })

    is_sufficient = (fulfilled_qty >= needed_qty)
    gross_sufficient = (total_available >= gross_qty)
    shortfall = max(0, needed_qty - fulfilled_qty)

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
        "status": status,
    }


def _cfg_get(cfg: Any, name: str, default: Any = None) -> Any:
    if isinstance(cfg, dict):
        return cfg.get(name, default)
    return getattr(cfg, name, default)


def recalculate_equipment_metrics(
    eq: Dict[str, Any],
    cfg: Any,
    q_chances: Optional[Dict[int, float]] = None,
) -> Dict[str, Any]:
    """依據設定重新計算單件裝備的成本、利潤、安全批量、泡沫風險、專注效率與皇家指標"""
    inner_spec = _cfg_get(cfg, "inner_spec", 100)
    outer_spec = _cfg_get(cfg, "outer_spec", 100)
    food = _cfg_get(cfg, "food", "kraken")
    tax = _cfg_get(cfg, "tax", MARKET_TAX)
    order_fee = _cfg_get(cfg, "order_fee", ORDER_SETUP_FEE)
    sell_mode = _cfg_get(cfg, "sell_mode", "order")
    rrr_no_focus = _cfg_get(cfg, "rrr_no_focus", RRR_NO_FOCUS)
    rrr_focus = _cfg_get(cfg, "rrr_focus", RRR_FOCUS)
    journal_mode = _cfg_get(cfg, "journal_mode", "laborer")
    safe_batch_pct = _cfg_get(cfg, "safe_batch_pct", 0.15)
    safe_batch_cap = _cfg_get(cfg, "safe_batch_cap", 50)
    bubble_threshold = _cfg_get(cfg, "bubble_threshold", 0.35)
    mastery_specs = _cfg_get(cfg, "mastery_specs", {}) or {}
    item_specs = _cfg_get(cfg, "item_specs", {}) or {}

    if q_chances is None:
        q_chances = calculate_quality_chances(inner_spec, outer_spec, food, False)["chances"]

    effective_tax = (tax + order_fee) if sell_mode == "order" else tax
    fee_factor = 1.0 - effective_tax

    is_art = bool(eq.get("is_artifact"))
    art_caer = int(eq.get("artifact_caerleon_price", 0) or 0) if is_art else 0
    art_caer_ok = (not is_art) or (art_caer > 0)

    raw = eq.get("raw_cost", 0)
    direct_nf = (int(round(raw * (1.0 - rrr_no_focus))) + art_caer) if (raw > 0 and art_caer_ok) else 0
    direct_f = (int(round(raw * (1.0 - rrr_focus))) + art_caer) if (raw > 0 and art_caer_ok) else 0

    re_info = eq.get("rune_enchant")
    if isinstance(re_info, dict) and re_info.get("applicable") and re_info.get("flat_raw_cost", 0) > 0 and art_caer_ok:
        flat_raw = re_info["flat_raw_cost"]
        total_rune = re_info.get("total_rune_cost", 0)
        flat_nf = int(round(flat_raw * (1.0 - rrr_no_focus))) + art_caer
        flat_f = int(round(flat_raw * (1.0 - rrr_focus))) + art_caer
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

    eq["expected_craft_price"] = int(round(
        eq.get("eff_normal", 0) * q_chances[1] +
        eq.get("eff_good", 0) * q_chances[2] +
        eq.get("eff_outstanding", 0) * q_chances[3] +
        eq.get("eff_excellent", 0) * q_chances[4] +
        eq.get("eff_masterpiece", 0) * q_chances[5]
    ))

    c_max = eq.get("compat_max_price", 0)
    c_7d = eq.get("common_7d_avg", 0)

    order_fee_factor = 1.0 - (tax + order_fee)
    base_ord = max(c_max, c_7d) if (c_max > 0 or c_7d > 0) else 0
    breakeven_ord = int(round(c_nf / order_fee_factor)) if (c_nf > 0 and order_fee_factor > 0) else 0
    order_sell_price = max(base_ord, breakeven_ord) if base_ord > 0 else breakeven_ord

    eq["instant_sell_price"] = c_max
    eq["order_sell_price"] = order_sell_price

    price_is_history = False
    if sell_mode == "order":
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

    unit_sub = eq.get("journal", {}).get("market_subsidy", 0) if journal_mode != "off" else 0
    net_u_prof = p_nf + unit_sub

    bt_info = evaluate_bubble_and_trough(
        compat_max_price=c_max,
        common_7d_avg=c_7d,
        recent_avg_price=eq.get("recent_avg_price", 0),
        recent_vol=eq.get("recent_vol", 0),
        order_sell_price=order_sell_price,
        bubble_threshold=bubble_threshold,
    )
    eq["bubble_ratio"] = bt_info["bubble_ratio"]
    eq["trough_ratio"] = bt_info["trough_ratio"]
    eq["bubble_risk"] = bt_info["bubble_risk"]
    eq["bubble_badge"] = bt_info["bubble_badge"]

    safe_qty = calculate_safe_batch(
        daily_vol,
        safe_batch_pct=safe_batch_pct,
        safe_batch_cap=safe_batch_cap,
        unit_cost=c_nf,
        unit_profit=net_u_prof,
        craftable_qty=eq.get("craftable_qty"),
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

    safe_profit = int(round(net_u_prof * safe_qty)) if net_u_prof > 0 else 0
    eq["safe_batch_profit"] = safe_profit
    eq["realistic_daily_potential"] = safe_profit * 2
    daily_pot = int(round(net_u_prof * daily_vol)) if net_u_prof > 0 and daily_vol > 0 else 0
    eq["daily_profit_potential"] = daily_pot
    eq["price_is_history"] = price_is_history
    eq["weekly_unit_profit_nf"] = int(round(c_7d * fee_factor - c_nf + unit_sub)) if c_7d > 0 and c_nf > 0 else 0

    m_spec = mastery_specs.get(eq.get("subcat"), inner_spec)
    i_spec = item_specs.get(eq.get("base_id"), outer_spec)
    f_cost = get_item_focus_cost(
        eq["tier"],
        eq.get("recipe", {}),
        mastery_spec=m_spec,
        item_spec=i_spec,
        subcat=eq.get("subcat"),
        cat=eq.get("cat"),
        item_specs_map=item_specs,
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

    art_royal = int(eq.get("artifact_royal_price", 0) or 0) if is_art else 0
    art_royal_ok = (not is_art) or (art_royal > 0)

    r_raw = eq.get("royal_raw_cost", 0)
    r_rrr_nf = eq.get("royal_rrr_no_focus", 0.248)
    r_rrr_f = eq.get("royal_rrr_focus", 0.479)
    r_direct_nf = (int(round(r_raw * (1.0 - r_rrr_nf))) + art_royal) if (r_raw > 0 and art_royal_ok) else 0
    r_direct_f = (int(round(r_raw * (1.0 - r_rrr_f))) + art_royal) if (r_raw > 0 and art_royal_ok) else 0

    if isinstance(re_info, dict) and re_info.get("applicable") and re_info.get("royal_flat_raw_cost", 0) > 0 and art_royal_ok:
        r_flat_raw = re_info["royal_flat_raw_cost"]
        total_rune = re_info.get("total_rune_cost", 0)
        r_flat_nf = int(round(r_flat_raw * (1.0 - r_rrr_nf))) + art_royal
        r_flat_f = int(round(r_flat_raw * (1.0 - r_rrr_f))) + art_royal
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

    r_safe_qty = calculate_safe_batch(
        daily_vol,
        safe_batch_pct=safe_batch_pct,
        safe_batch_cap=safe_batch_cap,
        unit_cost=r_c_nf,
        unit_profit=r_p_nf + unit_sub,
        craftable_qty=eq.get("royal_craftable_qty"),
        bubble_risk=eq["bubble_risk"],
    )
    eq["royal_safe_batch_qty"] = r_safe_qty
    r_safe_profit = int(round((r_p_nf + unit_sub) * r_safe_qty)) if ((r_p_nf + unit_sub) > 0 and r_safe_qty > 0) else 0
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


def build_equipment_entry(
    eq: Dict[str, Any],
    mat_dict: Dict[tuple, Dict[str, Any]],
    bm_prices: Dict[str, Dict[str, Any]],
    bm_history: Dict[str, Dict[str, Any]],
    journal_prices: Dict[str, int],
    rune_prices_map: Dict[str, Dict[str, Any]],
    cfg: Any,
    q_chances: Optional[Dict[int, float]] = None,
    artifact_price_map: Optional[Dict[str, Dict[str, Any]]] = None,
    royal_emv_prices: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """依據單件裝備基礎定義與市場行情快照組裝完整的量化評估條目"""
    inner_spec = _cfg_get(cfg, "inner_spec", 100)
    outer_spec = _cfg_get(cfg, "outer_spec", 100)
    food = _cfg_get(cfg, "food", "kraken")
    tax = _cfg_get(cfg, "tax", MARKET_TAX)
    order_fee = _cfg_get(cfg, "order_fee", ORDER_SETUP_FEE)
    sell_mode = _cfg_get(cfg, "sell_mode", "order")
    rrr_no_focus = _cfg_get(cfg, "rrr_no_focus", RRR_NO_FOCUS)
    rrr_focus = _cfg_get(cfg, "rrr_focus", RRR_FOCUS)
    journal_mode = _cfg_get(cfg, "journal_mode", "laborer")
    safe_batch_pct = _cfg_get(cfg, "safe_batch_pct", 0.15)
    safe_batch_cap = _cfg_get(cfg, "safe_batch_cap", 50)
    bubble_threshold = _cfg_get(cfg, "bubble_threshold", 0.35)
    mastery_specs = _cfg_get(cfg, "mastery_specs", {}) or {}
    item_specs = _cfg_get(cfg, "item_specs", {}) or {}

    if q_chances is None:
        q_chances = calculate_quality_chances(inner_spec, outer_spec, food, False)["chances"]

    effective_tax = (tax + order_fee) if sell_mode == "order" else tax
    fee_factor = 1.0 - effective_tax

    api_id = eq["api_id"]
    tier = eq["tier"]
    recipe = eq["recipe"]
    is_artifact = bool(eq.get("is_artifact") and eq.get("artifact_id"))

    mat_res = compute_equipment_materials(
        recipe,
        tier,
        mat_dict,
        artifact_info=eq if is_artifact else None,
        artifact_price_map=artifact_price_map,
    )
    raw_cost = mat_res["raw_cost"]
    craftable_qty = mat_res["craftable_qty"]
    is_depth_sufficient = mat_res["is_depth_sufficient"]
    missing_materials = mat_res["missing_materials"]
    artifact_caerleon_price = mat_res.get("artifact_caerleon_price", 0)
    artifact_royal_price = mat_res.get("artifact_royal_price", 0)
    artifact_royal_city = mat_res.get("artifact_royal_city", "")
    artifact_royal_city_zh = mat_res.get("artifact_royal_city_zh", "")

    art_caer_ok = (not is_artifact) or (artifact_caerleon_price > 0)
    art_royal_ok = (not is_artifact) or (artifact_royal_price > 0)

    cost_no_focus = (int(round(raw_cost * (1.0 - rrr_no_focus))) + artifact_caerleon_price) if (raw_cost > 0 and art_caer_ok) else 0
    cost_focus = (int(round(raw_cost * (1.0 - rrr_focus))) + artifact_caerleon_price) if (raw_cost > 0 and art_caer_ok) else 0

    royal_info = get_item_royal_city_info(eq["subcat"], eq.get("id"))
    royal_city = royal_info["city_id"]
    royal_city_zh = royal_info["name_zh"]
    royal_city_short = royal_info["short_name"]
    royal_city_badge = royal_info["badge_class"]
    royal_city_icon = royal_info.get("icon", "🏰")
    royal_rrr_nf = royal_info["rrr_no_focus"]
    royal_rrr_f = royal_info["rrr_focus"]

    royal_raw_cost = mat_res["royal_raw_cost"]
    royal_mats_breakdown = mat_res["royal_mats_breakdown"]
    royal_craftable_qty = mat_res["royal_craftable_qty"]
    royal_is_depth_sufficient = mat_res["royal_is_depth_sufficient"]
    royal_missing_materials = mat_res["royal_missing_materials"]

    royal_cost_no_focus = (int(round(royal_raw_cost * (1.0 - royal_rrr_nf))) + artifact_royal_price) if (royal_raw_cost > 0 and art_royal_ok) else 0
    royal_cost_focus = (int(round(royal_raw_cost * (1.0 - royal_rrr_f))) + artifact_royal_price) if (royal_raw_cost > 0 and art_royal_ok) else 0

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

        royal_flat_raw_cost = 0
        royal_flat_has_invalid = False
        for mat_type, count in recipe.items():
            mat_0_info = mat_dict.get((mat_type, flat_tier))
            ref_p0 = mat_0_info.get("refining_price", 0) if mat_0_info else 0
            if ref_p0 <= 0:
                royal_flat_has_invalid = True
                break
            royal_flat_raw_cost += count * ref_p0

        if not flat_has_invalid and flat_raw_cost > 0 and art_caer_ok:
            flat_cost_nf = int(round(flat_raw_cost * (1.0 - rrr_no_focus))) + artifact_caerleon_price
            flat_cost_f = int(round(flat_raw_cost * (1.0 - rrr_focus))) + artifact_caerleon_price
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

            if is_cheaper and enchant_cost_nf > 0:
                cost_no_focus = enchant_cost_nf
                cost_focus = enchant_cost_f

        if not royal_flat_has_invalid and royal_flat_raw_cost > 0 and art_royal_ok:
            royal_flat_cost_nf = int(round(royal_flat_raw_cost * (1.0 - royal_rrr_nf))) + artifact_royal_price
            royal_flat_cost_f = int(round(royal_flat_raw_cost * (1.0 - royal_rrr_f))) + artifact_royal_price
            royal_enchant_cost_nf = royal_flat_cost_nf + total_rune_cost
            royal_enchant_cost_f = royal_flat_cost_f + total_rune_cost

            royal_is_cheaper = (royal_enchant_cost_nf < royal_cost_no_focus) if royal_cost_no_focus > 0 else True
            royal_saved_silver = max(0, royal_cost_no_focus - royal_enchant_cost_nf) if royal_is_cheaper else 0

            rune_enchant_info.update({
                "applicable": True,
                "rune_id": rune_id,
                "rune_tier": rune_tier_key,
                "rune_count": rune_count,
                "rune_price": rune_unit_price,
                "total_rune_cost": total_rune_cost,
                "royal_flat_raw_cost": royal_flat_raw_cost,
                "royal_flat_cost_no_focus": royal_flat_cost_nf,
                "royal_flat_cost_focus": royal_flat_cost_f,
                "royal_enchant_cost_no_focus": royal_enchant_cost_nf,
                "royal_enchant_cost_focus": royal_enchant_cost_f,
                "royal_is_cheaper": royal_is_cheaper,
                "royal_saved_silver": royal_saved_silver,
            })

            if royal_is_cheaper and royal_enchant_cost_nf > 0:
                royal_cost_no_focus = royal_enchant_cost_nf
                royal_cost_focus = royal_enchant_cost_f

    item_bm = bm_prices.get(api_id, {"prices": {}, "dates": {}})
    q_prices = item_bm.get("prices", {})
    q_dates = item_bm.get("dates", {})

    target_date = q_dates.get(2) or q_dates.get(1) or (list(q_dates.values())[0] if q_dates else "")
    price_age_badge, price_age_level, price_age_hours = parse_price_age(target_date)

    p_normal = q_prices.get(1, 0)
    p_good = q_prices.get(2, 0)
    p_outstanding = q_prices.get(3, 0)
    p_excellent = q_prices.get(4, 0)
    p_masterpiece = q_prices.get(5, 0)

    eff_normal = p_normal
    eff_good = max(eff_normal, p_good)
    eff_outstanding = max(eff_good, p_outstanding)
    eff_excellent = max(eff_outstanding, p_excellent)
    eff_masterpiece = max(eff_excellent, p_masterpiece)

    compat_max_price = max(eff_normal, eff_good)

    expected_craft_price = int(round(
        eff_normal * q_chances[1] +
        eff_good * q_chances[2] +
        eff_outstanding * q_chances[3] +
        eff_excellent * q_chances[4] +
        eff_masterpiece * q_chances[5]
    ))

    common_max_price = max(p_normal, p_good)
    valid_common = [p for p in [p_normal, p_good] if p > 0]
    common_avg_price = int(round(sum(valid_common) / len(valid_common))) if valid_common else 0
    valid_top3 = [p for p in [p_normal, p_good, p_outstanding] if p > 0]
    top3_avg_price = int(round(sum(valid_top3) / len(valid_top3))) if valid_top3 else 0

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

    is_rune_craft = bool(rune_enchant_info.get("is_cheaper") or rune_enchant_info.get("royal_is_cheaper"))
    journal_info = get_journal_stats(eq["cat"], tier, recipe, journal_prices=journal_prices, is_rune_enchant=is_rune_craft)

    base_order_price = max(compat_max_price, common_7d_avg) if (compat_max_price > 0 or common_7d_avg > 0) else 0
    order_fee_factor = 1.0 - (tax + order_fee)
    breakeven_order_price = int(round(cost_no_focus / order_fee_factor)) if (cost_no_focus > 0 and order_fee_factor > 0) else 0
    order_sell_price = max(base_order_price, breakeven_order_price) if base_order_price > 0 else breakeven_order_price
    instant_sell_price = compat_max_price

    price_is_history = False
    if sell_mode == "order":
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

    profit_no_focus = int(round(benchmark_price * fee_factor - cost_no_focus)) if benchmark_price > 0 and cost_no_focus > 0 else 0
    profit_focus = int(round(benchmark_price * fee_factor - cost_focus)) if benchmark_price > 0 and cost_focus > 0 else 0

    roi_no_focus = round((profit_no_focus / cost_no_focus) * 100, 1) if cost_no_focus > 0 and benchmark_price > 0 else 0.0
    roi_focus = round((profit_focus / cost_focus) * 100, 1) if cost_focus > 0 and benchmark_price > 0 else 0.0

    unit_subsidy = journal_info.get("market_subsidy", 0) if journal_mode != "off" else 0
    net_unit_profit = profit_no_focus + unit_subsidy

    bt_info = evaluate_bubble_and_trough(
        compat_max_price=compat_max_price,
        common_7d_avg=common_7d_avg,
        recent_avg_price=recent_avg_price,
        recent_vol=recent_vol,
        order_sell_price=order_sell_price,
        bubble_threshold=bubble_threshold,
    )
    bubble_ratio = bt_info["bubble_ratio"]
    trough_ratio = bt_info["trough_ratio"]
    bubble_risk = bt_info["bubble_risk"]
    bubble_badge = bt_info["bubble_badge"]
    bubble_tip = bt_info["bubble_tip"]

    safe_batch_qty = calculate_safe_batch(
        daily_avg_vol,
        safe_batch_pct=safe_batch_pct,
        safe_batch_cap=safe_batch_cap,
        unit_cost=cost_no_focus,
        unit_profit=net_unit_profit,
        craftable_qty=craftable_qty,
        bubble_risk=bubble_risk,
    )

    if bubble_risk == "high_risk":
        rec_instant_qty = min(safe_batch_qty, 2)
        rec_order_qty = max(0, safe_batch_qty - rec_instant_qty)
        bubble_tip = f"即時買單 ({compat_max_price:,} 銀) 遠高於 7 天均價 ({common_7d_avg:,} 銀)！黑市頂部高價買單通常僅有少數件數。建議少量 ({rec_instant_qty} 件) 即時砸單吃頂部現折，其餘 ({rec_order_qty} 件) 以穩健價 ({order_sell_price:,} 銀) 掛單出貨，切勿盲目大批量低價砸穿盤口！"
    else:
        rec_instant_qty = safe_batch_qty
        rec_order_qty = safe_batch_qty

    safe_batch_profit = int(round(net_unit_profit * safe_batch_qty)) if net_unit_profit > 0 else 0
    realistic_daily_potential = safe_batch_profit * 2
    daily_profit_potential = int(round(net_unit_profit * daily_avg_vol)) if net_unit_profit > 0 and daily_avg_vol > 0 else 0
    weekly_unit_profit_nf = int(round(common_7d_avg * fee_factor - cost_no_focus + unit_subsidy)) if common_7d_avg > 0 and cost_no_focus > 0 else 0

    royal_profit_no_focus = int(round(benchmark_price * fee_factor - royal_cost_no_focus)) if benchmark_price > 0 and royal_cost_no_focus > 0 else 0
    royal_profit_focus = int(round(benchmark_price * fee_factor - royal_cost_focus)) if benchmark_price > 0 and royal_cost_focus > 0 else 0

    royal_roi_no_focus = round((royal_profit_no_focus / royal_cost_no_focus) * 100, 1) if royal_cost_no_focus > 0 and benchmark_price > 0 else 0.0
    royal_roi_focus = round((royal_profit_focus / royal_cost_focus) * 100, 1) if royal_cost_focus > 0 and benchmark_price > 0 else 0.0

    extra_profit_no_focus = royal_profit_no_focus - profit_no_focus
    extra_profit_focus = royal_profit_focus - profit_focus
    cost_saving_silver = cost_no_focus - royal_cost_no_focus
    cost_saving_pct = round((cost_saving_silver / cost_no_focus) * 100, 1) if cost_no_focus > 0 and cost_saving_silver > 0 else 0.0
    profit_boost_pct = round((extra_profit_no_focus / abs(profit_no_focus)) * 100, 1) if profit_no_focus != 0 else (100.0 if royal_profit_no_focus > 0 else 0.0)

    royal_safe_batch_qty = calculate_safe_batch(
        daily_avg_vol,
        safe_batch_pct=safe_batch_pct,
        safe_batch_cap=safe_batch_cap,
        unit_cost=royal_cost_no_focus,
        unit_profit=royal_profit_no_focus + unit_subsidy,
        craftable_qty=royal_craftable_qty,
        bubble_risk=bubble_risk,
    )
    royal_safe_batch_profit = int(round((royal_profit_no_focus + unit_subsidy) * royal_safe_batch_qty)) if ((royal_profit_no_focus + unit_subsidy) > 0 and royal_safe_batch_qty > 0) else 0
    royal_realistic_potential = royal_safe_batch_profit * 2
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

    if benchmark_price == 0:
        status = "無收單"
    elif profit_no_focus > 0:
        status = "週均可賺" if price_is_history else "無專注可賺"
    elif profit_focus > 0:
        status = "下專注才賺"
    else:
        status = "虧損"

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
            "bm_price": bp,
            "eff_price": eff_p,
            "compat_bonus": compat_bonus,
            "profit_no_focus": np_nf,
            "profit_focus": np_f,
            "is_profitable": np_nf > 0 or np_f > 0,
            "hist_avg_price": q_hist.get("avg", 0),
            "hist_vol": q_hist.get("vol", 0),
        })

    m_spec = mastery_specs.get(eq["subcat"], inner_spec)
    i_spec = item_specs.get(eq["base_id"], outer_spec)
    focus_cost = get_item_focus_cost(
        tier,
        recipe,
        mastery_spec=m_spec,
        item_spec=i_spec,
        subcat=eq["subcat"],
        cat=eq["cat"],
        item_specs_map=item_specs,
    )
    marginal_profit = profit_focus - profit_no_focus
    silver_per_focus = round(marginal_profit / focus_cost, 1) if (focus_cost > 0 and marginal_profit > 0) else 0.0

    emv_raw = (royal_emv_prices or {}).get(api_id, {})
    emv_royal_est = int(emv_raw.get("emv_price", 0) or 0)
    if emv_royal_est > 0:
        emv_price = emv_royal_est
        emv_source = "royal_median"
    elif common_7d_avg > 0:
        emv_price = common_7d_avg
        emv_source = "bm_fallback"
    elif compat_max_price > 0:
        emv_price = compat_max_price
        emv_source = "bm_fallback"
    else:
        emv_price = 0
        emv_source = "none"

    return {
        "api_id": api_id,
        "base_id": eq["base_id"],
        "name": eq["name"],
        "tier": tier,
        "cat": eq["cat"],
        "subcat": eq["subcat"],
        "recipe": eq["recipe"],
        "recipe_str": eq["recipe_str"],
        "is_artifact": is_artifact,
        "artifact_id": eq.get("artifact_id", ""),
        "artifact_name": eq.get("artifact_name", ""),
        "artifact_tier": eq.get("artifact_tier", ""),
        "artifact_tier_label": eq.get("artifact_tier_label", ""),
        "artifact_api_id": eq.get("artifact_api_id", ""),
        "artifact_caerleon_price": artifact_caerleon_price,
        "artifact_royal_price": artifact_royal_price,
        "artifact_royal_city": artifact_royal_city,
        "artifact_royal_city_zh": artifact_royal_city_zh,
        "emv_price": emv_price,
        "emv_source": emv_source,
        "emv_city_count": int(emv_raw.get("emv_city_count", 0) or 0),
        "emv_updated_at": emv_raw.get("emv_updated_at", ""),
        "emv_city_prices": emv_raw.get("emv_city_prices", {}),
        "raw_cost": raw_cost,
        "cost_no_focus": cost_no_focus,
        "cost_focus": cost_focus,
        "p_normal": p_normal,
        "p_good": p_good,
        "p_outstanding": p_outstanding,
        "p_excellent": p_excellent,
        "p_masterpiece": p_masterpiece,
        "common_max_price": common_max_price,
        "common_avg_price": common_avg_price,
        "top3_avg_price": top3_avg_price,
        "eff_normal": eff_normal,
        "eff_good": eff_good,
        "eff_outstanding": eff_outstanding,
        "eff_excellent": eff_excellent,
        "eff_masterpiece": eff_masterpiece,
        "compat_max_price": compat_max_price,
        "expected_craft_price": expected_craft_price,
        "avg_price_7d": avg_price_7d,
        "common_7d_avg": common_7d_avg,
        "recent_avg_price": recent_avg_price,
        "recent_vol": recent_vol,
        "trough_ratio": trough_ratio,
        "daily_avg_vol": daily_avg_vol,
        "total_7d_vol": total_7d_vol,
        "liquidity_rating": liquidity_rating,
        "journal": journal_info,
        "daily_profit_potential": daily_profit_potential,
        "realistic_daily_potential": realistic_daily_potential,
        "safe_batch_profit": safe_batch_profit,
        "weekly_unit_profit_nf": weekly_unit_profit_nf,
        "price_is_history": price_is_history,
        "profit_no_focus": profit_no_focus,
        "profit_focus": profit_focus,
        "roi_no_focus": roi_no_focus,
        "roi_focus": roi_focus,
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
        "focus_cost": focus_cost,
        "silver_per_focus": silver_per_focus,
        "craftable_qty": craftable_qty,
        "is_depth_sufficient": is_depth_sufficient,
        "missing_materials": missing_materials,
        "status": status,
        "qualities": qualities_data,
        "royal_city": royal_city,
        "royal_city_zh": royal_city_zh,
        "royal_city_short": royal_city_short,
        "royal_city_badge": royal_city_badge,
        "royal_city_icon": royal_city_icon,
        "royal_craftable_qty": royal_craftable_qty,
        "royal_is_depth_sufficient": royal_is_depth_sufficient,
        "royal_missing_materials": royal_missing_materials,
        "royal_safe_batch_qty": royal_safe_batch_qty,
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
        "rune_enchant": rune_enchant_info,
        "rune_count": rune_enchant_info["rune_count"] if rune_enchant_info["applicable"] else (eq.get("rune_count") or (sum(recipe.values()) * 12)),
    }


REFINING_SIX_CITIES = [
    "Fort Sterling",
    "Martlock",
    "Lymhurst",
    "Thetford",
    "Bridgewatch",
    "Caerleon",
]
REFINING_ROYAL_FIVE = [
    "Fort Sterling",
    "Martlock",
    "Lymhurst",
    "Thetford",
    "Bridgewatch",
]


def _pick_cheapest_city(city_map: Dict[str, Dict[str, Any]], cities: List[str]) -> tuple:
    """從指定城市集合中找出最低正數賣價 (price, city, updated_at)"""
    best_p = 0
    best_c = ""
    best_ts = ""
    for c in cities:
        info = city_map.get(c) or {}
        p = int(info.get("sell_min", 0) or 0)
        if p > 0 and (best_p == 0 or p < best_p):
            best_p = p
            best_c = c
            best_ts = info.get("updated_at", "") or ""
    return best_p, best_c, best_ts


def _pick_highest_city(city_map: Dict[str, Dict[str, Any]], cities: List[str]) -> tuple:
    """從指定城市集合中找出最高正數賣價 (price, city, updated_at)"""
    best_p = 0
    best_c = ""
    best_ts = ""
    for c in cities:
        info = city_map.get(c) or {}
        p = int(info.get("sell_min", 0) or 0)
        if p > best_p:
            best_p = p
            best_c = c
            best_ts = info.get("updated_at", "") or ""
    return best_p, best_c, best_ts


def build_refining_entry(
    recipe: Dict[str, Any],
    price_lookup: Dict[str, Dict[str, Dict[str, Any]]],
    refining_specs: Optional[Dict[str, Dict[str, int]]] = None,
    station_fee_rate: float = 400.0,
    tax_rate: float = 0.065,
    daily_bonus_pct: float = 0.0,
) -> Dict[str, Any]:
    """純量化計算單一精煉配方（共 85 款 T4~T8）的產地與跨城套利淨利、ROI、專注效率與滿專注日收益"""
    fam = recipe["family"]
    tier = recipe["tier"]
    base_t = recipe["base_tier"]
    bonus_city = recipe["bonus_city"]

    raw_cities = price_lookup.get(recipe["raw_api_id"], {})
    prev_cities = price_lookup.get(recipe["prev_api_id"], {})
    out_cities = price_lookup.get(recipe["out_api_id"], {})

    raw_bonus_p = int((raw_cities.get(bonus_city) or {}).get("sell_min", 0) or 0)
    prev_bonus_p = int((prev_cities.get(bonus_city) or {}).get("sell_min", 0) or 0)
    out_bonus_p = int((out_cities.get(bonus_city) or {}).get("sell_min", 0) or 0)
    out_caer_p = int((out_cities.get("Caerleon") or {}).get("sell_min", 0) or 0)

    raw_best_p, raw_best_city, raw_best_ts = _pick_cheapest_city(raw_cities, REFINING_ROYAL_FIVE)
    prev_best_p, prev_best_city, prev_best_ts = _pick_cheapest_city(prev_cities, REFINING_ROYAL_FIVE)
    out_high_p, out_high_city, out_high_ts = _pick_highest_city(out_cities, REFINING_ROYAL_FIVE)

    # 預設精煉基準：加成城直買原料 + 加成城就地掛賣（缺價時自動退回皇家最低價供參考）
    eff_raw_p = raw_bonus_p if raw_bonus_p > 0 else raw_best_p
    eff_prev_p = prev_bonus_p if prev_bonus_p > 0 else prev_best_p
    eff_out_p = out_bonus_p if out_bonus_p > 0 else out_high_p

    raw_input_cost = (recipe["raw_qty"] * eff_raw_p + recipe["prev_qty"] * eff_prev_p) if (eff_raw_p > 0 and eff_prev_p > 0) else 0
    rrr_nf = calculate_refining_rrr(is_focus=False, is_bonus_city=True, daily_bonus_pct=daily_bonus_pct)
    rrr_f = calculate_refining_rrr(is_focus=True, is_bonus_city=True, daily_bonus_pct=daily_bonus_pct)
    station_fee = get_refining_station_fee(tier, fee_per_100=station_fee_rate)

    fam_spec_map = (refining_specs or {}).get(fam, {})
    own_spec = int(fam_spec_map.get(base_t, fam_spec_map.get(str(base_t), 100)))
    focus_cost = get_refining_focus_cost(tier, own_spec=own_spec, family_specs=fam_spec_map or None)

    unit_cost_nf = (int(round(raw_input_cost * (1.0 - rrr_nf))) + station_fee) if raw_input_cost > 0 else 0
    unit_cost_f = (int(round(raw_input_cost * (1.0 - rrr_f))) + station_fee) if raw_input_cost > 0 else 0

    fee_factor = 1.0 - max(0.0, float(tax_rate or 0.0))
    net_rev = int(round(eff_out_p * fee_factor)) if eff_out_p > 0 else 0

    profit_nf = (net_rev - unit_cost_nf) if (net_rev > 0 and unit_cost_nf > 0) else 0
    profit_f = (net_rev - unit_cost_f) if (net_rev > 0 and unit_cost_f > 0) else 0
    roi_nf = round((profit_nf / unit_cost_nf) * 100.0, 1) if (unit_cost_nf > 0 and net_rev > 0) else 0.0
    roi_f = round((profit_f / unit_cost_f) * 100.0, 1) if (unit_cost_f > 0 and net_rev > 0) else 0.0

    # 實際每點專注淨收益：若無專注已賺錢則計邊際省料；若靠專注才賺則計實際淨利；下專注仍虧損則歸 0
    net_focus_gain = (profit_f - profit_nf) if profit_nf > 0 else profit_f
    silver_per_focus = round(net_focus_gain / focus_cost, 1) if (focus_cost > 0 and profit_f > 0 and net_focus_gain > 0) else 0.0
    crafts_per_10k = int(10000 // focus_cost) if focus_cost > 0 else 0
    daily_10k_focus_profit = profit_f * crafts_per_10k if (profit_f > 0 and crafts_per_10k > 0) else 0

    # 報價最舊時效追蹤
    ts_candidates = [
        (raw_cities.get(bonus_city) or {}).get("updated_at") or raw_best_ts,
        (prev_cities.get(bonus_city) or {}).get("updated_at") or prev_best_ts,
        (out_cities.get(bonus_city) or {}).get("updated_at") or out_high_ts,
    ]
    valid_ts = [t for t in ts_candidates if t and not str(t).startswith("0001")]
    oldest_ts = min(valid_ts) if valid_ts else ""
    age_badge, age_level, age_hours = parse_price_age(oldest_ts)

    return {
        **recipe,
        "raw_city_prices": raw_cities,
        "prev_city_prices": prev_cities,
        "out_city_prices": out_cities,
        "raw_bonus_price": raw_bonus_p,
        "raw_best_royal_price": raw_best_p,
        "raw_best_royal_city": raw_best_city,
        "prev_bonus_price": prev_bonus_p,
        "prev_best_royal_price": prev_best_p,
        "prev_best_royal_city": prev_best_city,
        "out_bonus_price": out_bonus_p,
        "out_best_royal_price": out_high_p,
        "out_best_royal_city": out_high_city,
        "out_caerleon_price": out_caer_p,
        "raw_input_cost": raw_input_cost,
        "rrr_no_focus": rrr_nf,
        "rrr_focus": rrr_f,
        "station_fee": station_fee,
        "focus_cost": focus_cost,
        "unit_cost_nf": unit_cost_nf,
        "unit_cost_f": unit_cost_f,
        "profit_nf": profit_nf,
        "profit_f": profit_f,
        "roi_nf": roi_nf,
        "roi_f": roi_f,
        "silver_per_focus": silver_per_focus,
        "crafts_per_10k": crafts_per_10k,
        "daily_10k_focus_profit": daily_10k_focus_profit,
        "is_missing_quote": not (eff_raw_p > 0 and eff_prev_p > 0 and eff_out_p > 0),
        "price_age_badge": age_badge,
        "price_age_level": age_level,
        "price_age_hours": round(age_hours, 1),
    }
