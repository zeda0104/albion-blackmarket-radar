import os
import json
import time
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import openpyxl
from fastapi import HTTPException

import app
import aodp_client
import items_database
import ledger_manager
import pricing_engine
import scanner as scanner_module
from scanner import MarketScanner


class TestItemsDatabaseFormulas(unittest.TestCase):
    def test_focus_cost_includes_sibling_mutual_spec(self):
        # 弓箭 subcat has 3 siblings (2H_BOW, 2H_WARBOW, 2H_LONGBOW)
        # All at 100 -> eff = 100*30 + 100*250 + (3*100)*30 = 3000 + 25000 + 9000 = 37000
        # 32 mats T4.0 -> base_focus = 32 * 53.625 = 1716
        # expected = round(1716 * 0.5**3.7) = 132
        cost_with_subcat = items_database.get_item_focus_cost(
            "4.0",
            {"PLANKS": 32},
            mastery_spec=100,
            item_spec=100,
            subcat="弓箭",
            cat="獵人小屋",
        )
        # Without subcat (falls back to 1 sibling = item_spec), eff = 31000 -> higher cost
        cost_single = items_database.get_item_focus_cost(
            "4.0",
            {"PLANKS": 32},
            mastery_spec=100,
            item_spec=100,
            subcat=None,
        )
        self.assertEqual(cost_with_subcat, 132)
        self.assertGreater(cost_single, cost_with_subcat)

        # Custom item_specs_map with siblings at 0 except target at 100 -> eff = 3000 + 25000 + 3000 = 31000
        cost_map_zero_sibs = items_database.get_item_focus_cost(
            "4.0",
            {"PLANKS": 32},
            mastery_spec=100,
            item_spec=100,
            subcat="弓箭",
            cat="獵人小屋",
            item_specs_map={"2H_BOW": 100, "2H_WARBOW": 0, "2H_LONGBOW": 0},
        )
        self.assertEqual(cost_map_zero_sibs, cost_single)

    def test_quality_chances_sum_to_one(self):
        for inner, outer, food, focus in [
            (0, 0, "none", False),
            (100, 100, "kraken", False),
            (50, 75, "potato", True),
        ]:
            res = items_database.calculate_quality_chances(inner, outer, food, focus)
            total = sum(res["chances"].values())
            self.assertAlmostEqual(total, 1.0, places=6)

    def test_journal_stats_rune_enchant_uses_flat_fame(self):
        # 50 T6 leather shoes (8 leather) crafted as .0 and rune-enchanted to .1:
        # per item = 8 * 270 * 1.0 = 2160 fame -> 2160 / 14400 = 0.15 journals -> 50 * 0.15 = 7.5
        stats_rune = items_database.get_journal_stats(
            "獵人小屋", "6.1", {"LEATHER": 8}, is_rune_enchant=True
        )
        self.assertEqual(stats_rune["craft_fame"], 2160)
        self.assertAlmostEqual(stats_rune["journals_filled"], 0.15, places=3)
        self.assertAlmostEqual(stats_rune["journals_filled"] * 50, 7.5, places=3)

        # Direct .1 craft gives 1.5x fame
        stats_direct = items_database.get_journal_stats(
            "獵人小屋", "6.1", {"LEATHER": 8}, is_rune_enchant=False
        )
        self.assertEqual(stats_direct["craft_fame"], 3240)


class TestMarketScannerCore(unittest.TestCase):
    def _make_sample_equipment(self, compat_max=50000, common_7d=30000, recent_avg=0, recent_vol=0):
        return {
            "api_id": "T4_2H_BOW",
            "base_id": "2H_BOW",
            "name": "弓箭",
            "tier": "4.0",
            "cat": "獵人小屋",
            "subcat": "弓箭",
            "recipe": {"PLANKS": 32},
            "raw_cost": 20000,
            "royal_raw_cost": 18000,
            "royal_rrr_no_focus": 0.248,
            "royal_rrr_focus": 0.479,
            "eff_normal": compat_max,
            "eff_good": compat_max,
            "eff_outstanding": compat_max,
            "eff_excellent": compat_max,
            "eff_masterpiece": compat_max,
            "compat_max_price": compat_max,
            "common_max_price": compat_max,
            "common_7d_avg": common_7d,
            "recent_avg_price": recent_avg,
            "recent_vol": recent_vol,
            "daily_avg_vol": 40.0,
            "journal": {"market_subsidy": 500},
            "bubble_risk": "stable",
        }

    def test_recalculate_modes_and_bubble_risks(self):
        scanner = MarketScanner(server_key="east")
        scanner.materials_cache = [{"mat_type": "PLANKS"}]
        scanner.item_specs = {"2H_BOW": 100, "2H_WARBOW": 100, "2H_LONGBOW": 100}
        scanner.mastery_specs = {"弓箭": 100}

        # 1. High risk bubble (+66.7% >= 35%) in order mode -> halves safe batch from 6 to 3
        eq_high = self._make_sample_equipment(compat_max=50000, common_7d=30000, recent_avg=30000, recent_vol=20)
        scanner.equipment_cache = [eq_high]
        scanner.set_config(sell_mode="order")
        scanner.recalculate_all_equipments()

        self.assertEqual(eq_high["bubble_risk"], "high_risk")
        self.assertEqual(eq_high["safe_batch_qty"], 3)  # (40 * 0.15 = 6) // 2 = 3
        self.assertEqual(eq_high["rec_instant_qty"], 2)
        self.assertEqual(eq_high["rec_order_qty"], 1)
        self.assertEqual(eq_high["focus_cost"], 132)
        self.assertGreater(eq_high["royal_profit_no_focus"], eq_high["profit_no_focus"])
        self.assertGreater(eq_high["silver_per_focus"], 0.0)

        # 2a. Low live buy order (20000) but normal recent trades (29500) must NOT trigger trough
        eq_fake_trough = self._make_sample_equipment(compat_max=20000, common_7d=30000, recent_avg=29500, recent_vol=25)
        scanner.equipment_cache = [eq_fake_trough]
        scanner.set_config(sell_mode="instant")
        scanner.recalculate_all_equipments()
        self.assertEqual(eq_fake_trough["bubble_risk"], "stable")
        self.assertEqual(eq_fake_trough["instant_sell_price"], 20000)

        # 2b. Real trough: recent 1~2d trade avg is <= -15% below 7d avg
        eq_real_trough = self._make_sample_equipment(compat_max=28000, common_7d=30000, recent_avg=20000, recent_vol=30)
        scanner.equipment_cache = [eq_real_trough]
        scanner.recalculate_all_equipments()
        self.assertEqual(eq_real_trough["bubble_risk"], "trough")
        self.assertAlmostEqual(eq_real_trough["bubble_ratio"], -0.333, places=3)

        # 3. Stable (within -15% .. +35%)
        eq_stable = self._make_sample_equipment(compat_max=31000, common_7d=30000, recent_avg=30500, recent_vol=20)
        scanner.equipment_cache = [eq_stable]
        scanner.recalculate_all_equipments()
        self.assertEqual(eq_stable["bubble_risk"], "stable")

    def test_calculate_safe_batch_monotonic_profit_capital_and_depth(self):
        scanner = MarketScanner(server_key="east")
        scanner.safe_batch_cap = 0  # test core curve uncapped

        # Monotonic across old 100 and 500 boundaries (no cliff drop)
        q100 = scanner.calculate_safe_batch(100, unit_cost=10000, unit_profit=10000)
        q101 = scanner.calculate_safe_batch(101, unit_cost=10000, unit_profit=10000)
        q500 = scanner.calculate_safe_batch(500, unit_cost=10000, unit_profit=10000)
        q501 = scanner.calculate_safe_batch(501, unit_cost=10000, unit_profit=10000)
        self.assertLessEqual(q100, q101)
        self.assertLessEqual(q500, q501)

        # Low-price fast-moving item bumps toward 50k target batch profit, capped at 25% of daily_vol
        q_bump = scanner.calculate_safe_batch(80, unit_cost=5000, unit_profit=3000)
        self.assertEqual(q_bump, 17)  # ceil(50000/3000)=17 <= floor(80*0.25)=20

        # High-cost item capped by 1.5M silver capital limit
        q_cap = scanner.calculate_safe_batch(200, unit_cost=500000, unit_profit=80000)
        self.assertEqual(q_cap, 3)  # 1,500,000 // 500,000 = 3

        # Depth constraint & high_risk halving
        q_depth = scanner.calculate_safe_batch(200, unit_cost=10000, unit_profit=10000, craftable_qty=8, bubble_risk="high_risk")
        self.assertEqual(q_depth, 4)

    def test_fetch_black_market_history_recent_avg_and_refresh_materials(self):
        scanner = MarketScanner(server_key="east")
        mock_hist = [
            {
                "item_id": "T4_2H_BOW",
                "quality": 1,
                "data": [
                    {"item_count": 10, "avg_price": 10000, "timestamp": "2026-12-01T00:00:00"},
                    {"item_count": 10, "avg_price": 10000, "timestamp": "2026-12-02T00:00:00"},
                    {"item_count": 10, "avg_price": 6000, "timestamp": "2026-12-03T00:00:00"},
                    {"item_count": 10, "avg_price": 6000, "timestamp": "2026-12-04T00:00:00"},
                ],
            }
        ]
        mock_resp = mock.MagicMock(status_code=200)
        mock_resp.json.return_value = mock_hist
        with mock.patch.object(scanner, "_http_get", return_value=mock_resp):
            hist = scanner.fetch_black_market_history(["T4_2H_BOW"])
        self.assertEqual(hist["T4_2H_BOW"]["common_7d_avg"], 8000)
        self.assertEqual(hist["T4_2H_BOW"]["recent_avg_price"], 6000)
        self.assertEqual(hist["T4_2H_BOW"]["recent_vol"], 20)

        # refresh_materials_only must recalculate equipment_cache
        eq = self._make_sample_equipment(compat_max=50000, common_7d=30000)
        scanner.equipment_cache = [eq]
        new_mat_dict = {
            ("PLANKS", "4.0"): {
                "mat_type": "PLANKS",
                "tier": "4.0",
                "caerleon_price": 1000,
                "available_qty": 100,
                "refining_price": 800,
                "refining_city_zh": "沼澤城",
                "refining_available_qty": 200,
                "refining_age_level": "fresh",
            }
        }
        with mock.patch.object(scanner, "fetch_materials", return_value=new_mat_dict):
            res = scanner.refresh_materials_only()
        self.assertTrue(res["success"])
        self.assertEqual(eq["raw_cost"], 32000)
        self.assertEqual(eq["craftable_qty"], 3)  # 100 // 32 = 3
        self.assertEqual(eq["cost_no_focus"], round(32000 * (1.0 - 0.152)))

    def test_calculate_depth_walk_filters_ghost_orders_and_computes_slippage(self):
        scanner = MarketScanner(server_key="east")
        raw_orders = [
            # Stale ghost order below snapshot minimum (100 < 500)
            {"price": 100, "amount": 50, "updated_at": "2026-11-29T10:00:00Z"},
            # Latest snapshot valid orders
            {"price": 500, "amount": 10, "updated_at": "2026-11-30T10:00:00Z"},
            {"price": 600, "amount": 10, "updated_at": "2026-11-30T10:00:00Z"},
        ]
        # Needed 15 -> 10@500 + 5@600 = 8000, avg = 533, slippage = (533-500)/500 = 6.6%
        res = scanner._calculate_depth_walk(raw_orders, needed_qty=15, gross_qty=15, fallback_price=500)
        self.assertTrue(res["is_sufficient"])
        self.assertEqual(res["available_qty"], 20)
        self.assertEqual(res["lowest_price"], 500)
        self.assertEqual(res["total_cost"], 8000)
        self.assertEqual(res["shortfall"], 0)
        self.assertGreater(res["slippage_pct"], 0.0)

        # Shortfall when needed > available (25 > 20)
        res_short = scanner._calculate_depth_walk(raw_orders, needed_qty=25, gross_qty=25, fallback_price=500)
        self.assertFalse(res_short["is_sufficient"])
        self.assertEqual(res_short["shortfall"], 5)
        self.assertEqual(res_short["total_cost"], 10 * 500 + 10 * 600 + 5 * 600)


class TestLedgerManager(unittest.TestCase):
    def test_ledger_crud_and_bounds_check(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_xlsx = os.path.join(tmpdir, "記帳.xlsx")
            with mock.patch.object(ledger_manager, "LEDGER_FILE", tmp_xlsx), \
                 mock.patch.object(ledger_manager, "get_ledger_file_path", return_value=tmp_xlsx):
                ledger_manager.init_ledger_file()
                self.assertTrue(
                    ledger_manager.add_ledger_record({
                        "date": "2026-11-30",
                        "type": "支出",
                        "tier": "T4.0",
                        "name": "弓箭材料",
                        "quality": "一般",
                        "qty": 10,
                        "price": 1000,
                        "fee": 0,
                    })
                )
                self.assertTrue(
                    ledger_manager.add_ledger_record({
                        "date": "2026-11-30",
                        "type": "收入",
                        "tier": "T4.0",
                        "name": "弓箭",
                        "quality": "一般",
                        "qty": 10,
                        "price": 2000,
                        "fee": 1300,
                        "sell_mode": "order",
                    })
                )
                data = ledger_manager.get_ledger_records()
                self.assertEqual(len(data["records"]), 2)
                self.assertEqual(data["total_expense"], 10000)
                self.assertEqual(data["total_income"], 18700)
                self.assertEqual(data["net_profit"], 8700)

                # Out-of-bounds deletes must fail safely
                self.assertFalse(ledger_manager.delete_ledger_record(0))
                self.assertFalse(ledger_manager.delete_ledger_record(99))

                # Valid delete
                self.assertTrue(ledger_manager.delete_ledger_record(1))
                data_after = ledger_manager.get_ledger_records()
                self.assertEqual(len(data_after["records"]), 1)

                # Restore overwrites cleanly
                self.assertTrue(
                    ledger_manager.restore_ledger_records([
                        {
                            "date": "2026-11-30",
                            "type": "收入",
                            "tier": "T6.0",
                            "name": "長弓",
                            "qty": 2,
                            "price": 50000,
                            "fee": 6500,
                            "sell_mode": "order",
                        }
                    ])
                )
                restored = ledger_manager.get_ledger_records()
                self.assertEqual(len(restored["records"]), 1)
                self.assertEqual(restored["records"][0]["name"], "長弓")


class TestAccessTokenGuard(unittest.TestCase):
    def test_verify_write_access(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ACCESS_TOKEN", None)
            # No ACCESS_TOKEN set -> open access
            app.verify_write_access(x_access_token=None, token=None)

        with mock.patch.dict(os.environ, {"ACCESS_TOKEN": "secret-token-123"}):
            with self.assertRaises(HTTPException) as ctx_missing:
                app.verify_write_access(x_access_token=None, token=None)
            self.assertEqual(ctx_missing.exception.status_code, 401)

            with self.assertRaises(HTTPException) as ctx_wrong:
                app.verify_write_access(x_access_token="wrong", token=None)
            self.assertEqual(ctx_wrong.exception.status_code, 401)

            app.verify_write_access(x_access_token="secret-token-123", token=None)
            app.verify_write_access(x_access_token=None, token="secret-token-123")


class TestCrossDeviceSyncApi(unittest.TestCase):
    def test_save_specs_sets_updated_at_and_no_cache_header(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_specs = os.path.join(tmpdir, "specs.json")
            with mock.patch.object(app, "SPECS_FILE", tmp_specs):
                req = app.SpecsRequest(inner_spec=88, outer_spec=99, item_specs={"2H_BOW": 77})
                res = app.save_specs(req)
                self.assertTrue(res["success"])
                self.assertIsInstance(res["data"]["updated_at"], int)
                loaded = app.load_saved_specs()
                self.assertEqual(loaded["item_specs"]["2H_BOW"], 77)
                self.assertEqual(loaded["updated_at"], res["data"]["updated_at"])

        try:
            from fastapi.testclient import TestClient
            with mock.patch.object(app.scanner, "run_full_scan", return_value={"success": True}):
                with TestClient(app.app) as client:
                    resp = client.get("/api/specs")
                    self.assertEqual(resp.status_code, 200)
                    self.assertIn("no-store", resp.headers.get("cache-control", ""))
        except ImportError:
            pass


class TestMaterialManualPriceAndFreshness(unittest.TestCase):
    def _build_minimal_materials(self):
        return [
            {
                "mat_type": "PLANKS",
                "mat_name": "木材",
                "tier": "4.0",
                "api_id": "T4_PLANKS",
                "sell_min": 599,
                "buy_max": 500,
                "price": 599,
                "caerleon_price": 599,
                "caerleon_updated_at": "2026-12-10T16:00:00",
                "caerleon_is_manual": False,
                "available_qty": 1000,
                "refining_city": "Fort Sterling",
                "refining_city_zh": "白城 (Fort Sterling)",
                "refining_city_short": "白城",
                "refining_price": 310,
                "refining_sell_min": 310,
                "refining_buy_max": 291,
                "refining_updated_at": "2026-12-10T10:05:00",
                "refining_is_manual": False,
                "refining_available_qty": 5000,
                "city_prices": {},
            },
            {
                "mat_type": "PLANKS",
                "mat_name": "木材",
                "tier": "4.1",
                "api_id": "T4_PLANKS_LEVEL1@1",
                "sell_min": 646,
                "buy_max": 416,
                "price": 646,
                "caerleon_price": 646,
                "caerleon_updated_at": "2026-12-10T16:00:00",
                "caerleon_is_manual": False,
                "available_qty": 1000,
                "refining_city": "Fort Sterling",
                "refining_city_zh": "白城 (Fort Sterling)",
                "refining_city_short": "白城",
                "refining_price": 386,
                "refining_sell_min": 386,
                "refining_buy_max": 0,
                "refining_updated_at": "2026-11-17T05:30:00",
                "refining_is_manual": False,
                "refining_available_qty": 1000,
                "city_prices": {},
            },
        ]

    def test_fetch_materials_orderbook_fallback_and_timestamp_protection(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_cache = os.path.join(tmpdir, "materials_cache.json")
            with mock.patch.object(scanner_module, "MATERIALS_CACHE_FILE", tmp_cache):
                sc = MarketScanner(server_key="east")
                sc.materials_cache = []

                def fake_http_get(url, timeout=12):
                    resp = mock.MagicMock(status_code=200)
                    if "/prices/" in url:
                        resp.json.return_value = [
                            {
                                "item_id": "T4_PLANKS",
                                "city": "Fort Sterling",
                                "sell_price_min": 310,
                                "buy_price_max": 290,
                                "sell_price_min_date": "2026-12-10T10:05:00",
                            },
                            {
                                "item_id": "T4_PLANKS_LEVEL1@1",
                                "city": "Fort Sterling",
                                "sell_price_min": 0,
                                "buy_price_max": 0,
                                "sell_price_min_date": "0001-01-01T00:00:00",
                            },
                        ]
                    elif "/orderbook/" in url and "Fort%20Sterling" in url:
                        resp.json.return_value = [
                            {
                                "item_id": "T4_PLANKS_LEVEL1@1",
                                "sell": [
                                    {"price": 450, "amount": 500, "updated_at": "2026-12-10T18:00:00Z"}
                                ],
                                "buy": [],
                            }
                        ]
                    else:
                        resp.json.return_value = []
                    return resp

                with mock.patch.object(sc, "_http_get", side_effect=fake_http_get):
                    mat_dict = sc.fetch_materials()

                # /prices returned 0 -> orderbook fallback populates 450 & timestamp
                self.assertEqual(mat_dict[("PLANKS", "4.1")]["refining_price"], 450)
                self.assertEqual(mat_dict[("PLANKS", "4.1")]["refining_updated_at"], "2026-12-10T18:00:00")

                # Simulate a newer manual price on T4_PLANKS (2026-12-10T20:00:00)
                mat_dict[("PLANKS", "4.0")]["refining_price"] = 350
                mat_dict[("PLANKS", "4.0")]["refining_sell_min"] = 350
                mat_dict[("PLANKS", "4.0")]["refining_updated_at"] = "2026-12-10T20:00:00"
                mat_dict[("PLANKS", "4.0")]["refining_is_manual"] = True
                sc.materials_cache = list(mat_dict.values())

                # Older API timestamp (10:05) must NOT overwrite newer manual price (20:00)
                with mock.patch.object(sc, "_http_get", side_effect=fake_http_get):
                    mat_dict_after = sc.fetch_materials()
                self.assertEqual(mat_dict_after[("PLANKS", "4.0")]["refining_price"], 350)
                self.assertTrue(mat_dict_after[("PLANKS", "4.0")]["refining_is_manual"])

                # Strictly newer API timestamp (22:00) MUST replace manual price
                def fake_newer_get(url, timeout=12):
                    resp = mock.MagicMock(status_code=200)
                    if "/prices/" in url:
                        resp.json.return_value = [
                            {
                                "item_id": "T4_PLANKS",
                                "city": "Fort Sterling",
                                "sell_price_min": 360,
                                "buy_price_max": 340,
                                "sell_price_min_date": "2026-12-10T22:00:00",
                            }
                        ]
                    else:
                        resp.json.return_value = []
                    return resp

                with mock.patch.object(sc, "_http_get", side_effect=fake_newer_get):
                    mat_dict_newer = sc.fetch_materials()
                self.assertEqual(mat_dict_newer[("PLANKS", "4.0")]["refining_price"], 360)
                self.assertFalse(mat_dict_newer[("PLANKS", "4.0")]["refining_is_manual"])

    def test_manual_material_price_override_and_api(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_cache = os.path.join(tmpdir, "materials_cache.json")
            with mock.patch.object(scanner_module, "MATERIALS_CACHE_FILE", tmp_cache):
                sc = MarketScanner(server_key="east")
                sc.materials_cache = self._build_minimal_materials()
                eq_41 = {
                    "api_id": "T4_2H_BOW@1",
                    "base_id": "2H_BOW",
                    "name": "T4.1 弓箭",
                    "tier": "4.1",
                    "cat": "獵人小屋",
                    "subcat": "弓箭",
                    "recipe": {"PLANKS": 32},
                    "raw_cost": 32 * 646,
                    "royal_raw_cost": 32 * 386,
                    "royal_rrr_no_focus": 0.248,
                    "royal_rrr_focus": 0.479,
                    "compat_max_price": 40000,
                    "common_7d_avg": 38000,
                    "recent_avg_price": 38000,
                    "recent_vol": 20,
                    "daily_avg_vol": 30.0,
                    "eff_normal": 40000,
                    "eff_good": 40000,
                    "eff_outstanding": 40000,
                    "eff_excellent": 40000,
                    "eff_masterpiece": 40000,
                    "craftable_qty": 10,
                    "royal_craftable_qty": 10,
                    "journal": {"market_subsidy": 1000},
                    "rune_enchant": {
                        "applicable": True,
                        "rune_id": "T4_RUNE",
                        "rune_tier": "T4",
                        "rune_count": 384,
                        "rune_price": 13,
                        "total_rune_cost": 384 * 13,
                        "flat_raw_cost": 32 * 599,
                        "royal_flat_raw_cost": 32 * 310,
                    },
                }
                sc.equipment_cache = [eq_41]

                updated = sc.update_manual_material_price("PLANKS", "4.1", "refining", 420)
                self.assertIsNotNone(updated)
                self.assertEqual(updated["refining_price"], 420)
                self.assertTrue(updated["refining_is_manual"])
                self.assertEqual(eq_41["royal_raw_cost"], 32 * 420)
                self.assertTrue(os.path.exists(tmp_cache))
                with open(tmp_cache, encoding="utf-8") as f:
                    saved = json.load(f)
                self.assertEqual(saved[1]["refining_price"], 420)

                # Reset manual lock with price=0
                reset_item = sc.update_manual_material_price("PLANKS", "4.1", "refining", 0)
                self.assertFalse(reset_item["refining_is_manual"])
                self.assertEqual(reset_item["refining_updated_at"], "")

                # Test FastAPI endpoint handler directly (and verify invalid input raises 400)
                with mock.patch.object(app, "scanner", sc):
                    req = app.ManualMaterialPriceRequest(
                        mat_type="PLANKS",
                        tier="4.1",
                        city_scope="refining",
                        price=435,
                    )
                    res = app.set_manual_material_price(req)
                    self.assertTrue(res["success"])
                    self.assertEqual(res["material"]["refining_price"], 435)

                    with self.assertRaises(HTTPException) as bad_ctx:
                        app.set_manual_material_price(
                            app.ManualMaterialPriceRequest(
                                mat_type="INVALID",
                                tier="4.1",
                                city_scope="refining",
                                price=100,
                            )
                        )
                    self.assertEqual(bad_ctx.exception.status_code, 400)


class TestPricingEngineDirect(unittest.TestCase):
    def test_pure_pricing_engine_functions(self):
        qty = pricing_engine.calculate_safe_batch(
            daily_vol=80,
            safe_batch_pct=0.15,
            safe_batch_cap=50,
            unit_cost=5000,
            unit_profit=3000,
        )
        self.assertEqual(qty, 17)

        bt = pricing_engine.evaluate_bubble_and_trough(
            compat_max_price=50000,
            common_7d_avg=30000,
            recent_avg_price=30000,
            recent_vol=20,
            order_sell_price=50000,
            bubble_threshold=0.35,
        )
        self.assertEqual(bt["bubble_risk"], "high_risk")

        walk = pricing_engine.calculate_depth_walk(
            [
                {"price": 100, "amount": 50, "updated_at": "2026-11-29T10:00:00Z"},
                {"price": 500, "amount": 10, "updated_at": "2026-11-30T10:00:00Z"},
                {"price": 600, "amount": 10, "updated_at": "2026-11-30T10:00:00Z"},
            ],
            needed_qty=15,
            gross_qty=15,
            fallback_price=500,
        )
        self.assertEqual(walk["total_cost"], 8000)

        cfg = SimpleNamespace(
            inner_spec=100,
            outer_spec=100,
            food="kraken",
            tax=0.04,
            order_fee=0.025,
            sell_mode="order",
            rrr_no_focus=0.152,
            rrr_focus=0.479,
            journal_mode="laborer",
            safe_batch_pct=0.15,
            safe_batch_cap=50,
            bubble_threshold=0.35,
            mastery_specs={"弓箭": 100},
            item_specs={"2H_BOW": 100, "2H_WARBOW": 100, "2H_LONGBOW": 100},
        )
        eq = {
            "api_id": "T4_2H_BOW",
            "base_id": "2H_BOW",
            "name": "弓箭",
            "tier": "4.0",
            "cat": "獵人小屋",
            "subcat": "弓箭",
            "recipe": {"PLANKS": 32},
            "raw_cost": 20000,
            "royal_raw_cost": 18000,
            "royal_rrr_no_focus": 0.248,
            "royal_rrr_focus": 0.479,
            "eff_normal": 50000,
            "eff_good": 50000,
            "eff_outstanding": 50000,
            "eff_excellent": 50000,
            "eff_masterpiece": 50000,
            "compat_max_price": 50000,
            "common_max_price": 50000,
            "common_7d_avg": 30000,
            "recent_avg_price": 30000,
            "recent_vol": 20,
            "daily_avg_vol": 40.0,
            "journal": {"market_subsidy": 500},
        }
        pricing_engine.recalculate_equipment_metrics(eq, cfg)
        self.assertEqual(eq["focus_cost"], 132)
        self.assertEqual(eq["bubble_risk"], "high_risk")
        self.assertGreater(eq["royal_profit_no_focus"], eq["profit_no_focus"])


class TestAODPClient(unittest.TestCase):
    def test_server_switch_and_cache_pruning(self):
        client = aodp_client.AODPClient(server_key="east")
        self.assertEqual(client.base_url, aodp_client.SERVERS["east"])
        client.set_server("europe")
        self.assertEqual(client.server_key, "europe")
        self.assertEqual(client.base_url, aodp_client.SERVERS["europe"])

        now = time.time()
        for i in range(510):
            client.orderbook_cache[("europe", "Caerleon", f"ITEM_{i}")] = {
                "timestamp": now - 400 if i < 100 else now,
                "sell": [],
                "buy": [],
            }
        client.prune_orderbook_cache(now, ttl=300.0)
        self.assertEqual(len(client.orderbook_cache), 410)


class TestLedgerSQLiteAndMigration(unittest.TestCase):
    def test_stable_ids_after_deletion(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_xlsx = os.path.join(tmpdir, "記帳.xlsx")
            with mock.patch.object(ledger_manager, "LEDGER_FILE", tmp_xlsx), \
                 mock.patch.object(ledger_manager, "get_ledger_file_path", return_value=tmp_xlsx):
                ledger_manager.init_ledger_file()
                ledger_manager.add_ledger_record({"name": "項目A", "type": "支出", "qty": 1, "price": 1000})
                ledger_manager.add_ledger_record({"name": "項目B", "type": "收入", "qty": 1, "price": 2000})
                data = ledger_manager.get_ledger_records()
                self.assertEqual([r["id"] for r in data["records"]], [1, 2])

                self.assertTrue(ledger_manager.delete_ledger_record(1))
                after_del = ledger_manager.get_ledger_records()
                self.assertEqual(len(after_del["records"]), 1)
                self.assertEqual(after_del["records"][0]["id"], 2)
                self.assertEqual(after_del["records"][0]["name"], "項目B")

                # Deleting old id 1 again fails; deleting stable id 2 succeeds
                self.assertFalse(ledger_manager.delete_ledger_record(1))
                self.assertTrue(ledger_manager.delete_ledger_record(2))
                self.assertEqual(len(ledger_manager.get_ledger_records()["records"]), 0)

    def test_one_time_xlsx_migration_and_export(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_xlsx = os.path.join(tmpdir, "記帳.xlsx")
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "記帳明細"
            ws.append(ledger_manager.COLUMNS)
            ws.append(["2026-12-01", "支出", "T4.0", "舊資料A", "一般", 2, 500, 0, 1000, "-"])
            ws.append(["2026-12-01", "收入", "T4.0", "舊資料B", "一般", 1, 3000, 195, 2805, "掛單賣出"])
            wb.save(tmp_xlsx)

            with mock.patch.object(ledger_manager, "LEDGER_FILE", tmp_xlsx), \
                 mock.patch.object(ledger_manager, "get_ledger_file_path", return_value=tmp_xlsx):
                migrated = ledger_manager.get_ledger_records()
                self.assertEqual(len(migrated["records"]), 2)
                self.assertEqual(migrated["records"][0]["name"], "舊資料A")
                self.assertEqual(migrated["records"][1]["name"], "舊資料B")
                self.assertEqual(migrated["net_profit"], 1805)

                # Delete all records -> must NOT re-import from old .xlsx
                for rec in migrated["records"]:
                    self.assertTrue(ledger_manager.delete_ledger_record(rec["id"]))
                self.assertEqual(len(ledger_manager.get_ledger_records()["records"]), 0)

                # Add one fresh record and export to Excel
                ledger_manager.add_ledger_record({
                    "date": "2026-12-11",
                    "type": "收入",
                    "tier": "T6.0",
                    "name": "新匯出裝備",
                    "quality": "優良",
                    "qty": 3,
                    "price": 10000,
                    "fee": 1950,
                    "sell_mode": "order",
                })
                exported_path = ledger_manager.export_ledger_to_excel()
                self.assertTrue(os.path.exists(exported_path))
                wb_out = openpyxl.load_workbook(exported_path, data_only=True)
                rows_out = list(wb_out.active.iter_rows(values_only=True))
                self.assertEqual(list(rows_out[0]), ledger_manager.COLUMNS)
                self.assertEqual(len(rows_out), 2)
                self.assertEqual(rows_out[1][3], "新匯出裝備")
                self.assertEqual(rows_out[1][8], 28050)


class TestFrontendModulesAndMime(unittest.TestCase):
    def test_static_es_modules_and_mime_types(self):
        root = os.path.dirname(os.path.dirname(__file__))
        expected_files = [
            os.path.join(root, "static", "index.html"),
            os.path.join(root, "static", "css", "app.css"),
            os.path.join(root, "static", "js", "api.js"),
            os.path.join(root, "static", "js", "utils.js"),
            os.path.join(root, "static", "js", "state.js"),
            os.path.join(root, "static", "js", "ledger.js"),
            os.path.join(root, "static", "js", "specs.js"),
            os.path.join(root, "static", "js", "radar.js"),
            os.path.join(root, "static", "js", "royal.js"),
            os.path.join(root, "static", "js", "batch.js"),
            os.path.join(root, "static", "js", "mammoth.js"),
            os.path.join(root, "static", "js", "main.js"),
        ]
        for fpath in expected_files:
            self.assertTrue(os.path.exists(fpath), f"Missing frontend file: {fpath}")

        with open(os.path.join(root, "static", "index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn('/static/css/app.css', html)
        self.assertIn('/static/js/main.js', html)

        try:
            from fastapi.testclient import TestClient
            with mock.patch.object(app.scanner, "run_full_scan", return_value={"success": True}):
                with TestClient(app.app) as client:
                    home_resp = client.get("/")
                    self.assertEqual(home_resp.status_code, 200)
                    self.assertIn("no-cache", home_resp.headers.get("cache-control", "").lower())

                    js_resp = client.get("/static/js/main.js")
                    self.assertEqual(js_resp.status_code, 200)
                    self.assertIn("javascript", js_resp.headers.get("content-type", "").lower())
                    self.assertIn("no-cache", js_resp.headers.get("cache-control", "").lower())

                    css_resp = client.get("/static/css/app.css")
                    self.assertEqual(css_resp.status_code, 200)
                    self.assertIn("text/css", css_resp.headers.get("content-type", "").lower())
                    self.assertIn("no-cache", css_resp.headers.get("cache-control", "").lower())
        except ImportError:
            pass


class TestChecklist24Fixes(unittest.TestCase):
    def test_brecilien_city_crafting_bonus_for_bags_and_capes(self):
        for subcat in ("背包", "披風"):
            info = items_database.get_item_royal_city_info(subcat)
            self.assertEqual(info["city_id"], "Brecilien")
            self.assertAlmostEqual(info["rrr_no_focus"], 0.248, places=3)
            self.assertAlmostEqual(info["rrr_focus"], 0.479, places=3)

        fist_info = items_database.get_item_royal_city_info("戰拳")
        self.assertEqual(fist_info["city_id"], "Caerleon")
        self.assertAlmostEqual(fist_info["rrr_no_focus"], 0.152, places=3)

    def test_missing_materials_tracking_and_zero_safe_batch(self):
        mat_dict = {
            ("LEATHER", "6.1"): {
                "caerleon_price": 0,
                "available_qty": 0,
                "refining_price": 1200,
                "refining_city_zh": "藍城 (Martlock)",
                "refining_available_qty": 5,
            },
            ("CLOTH", "6.1"): {
                "caerleon_price": 1500,
                "available_qty": 100,
                "refining_price": 1100,
                "refining_city_zh": "綠城 (Lymhurst)",
                "refining_available_qty": 100,
            },
        }
        mat_res = pricing_engine.compute_equipment_materials(
            {"LEATHER": 16, "CLOTH": 8}, "6.1", mat_dict
        )
        self.assertEqual(mat_res["craftable_qty"], 0)
        self.assertFalse(mat_res["is_depth_sufficient"])
        self.assertEqual(mat_res["raw_cost"], 0)
        self.assertEqual(len(mat_res["missing_materials"]), 1)
        self.assertEqual(mat_res["missing_materials"][0]["mat_type"], "LEATHER")
        self.assertEqual(mat_res["missing_materials"][0]["reason"], "無紅城報價")

        self.assertEqual(mat_res["royal_craftable_qty"], 0)
        self.assertFalse(mat_res["royal_is_depth_sufficient"])
        self.assertEqual(len(mat_res["royal_missing_materials"]), 1)
        self.assertEqual(mat_res["royal_missing_materials"][0]["shortfall"], 11)
        self.assertEqual(mat_res["royal_missing_materials"][0]["reason"], "產地現貨不足")

        # calculate_safe_batch returns 0 when craftable_qty == 0, and works normally when None
        self.assertEqual(
            pricing_engine.calculate_safe_batch(
                50.0, unit_cost=10000, unit_profit=5000, craftable_qty=0
            ),
            0,
        )
        self.assertGreater(
            pricing_engine.calculate_safe_batch(
                50.0, unit_cost=10000, unit_profit=5000, craftable_qty=None
            ),
            0,
        )

    def test_recalculate_zeroes_safe_batch_when_out_of_stock(self):
        scanner = MarketScanner(server_key="east")
        eq = {
            "api_id": "T6_2H_BOW@1",
            "base_id": "2H_BOW",
            "name": "T6.1 長弓",
            "tier": "6.1",
            "cat": "獵人小屋",
            "subcat": "弓箭",
            "recipe": {"PLANKS": 32},
            "raw_cost": 40000,
            "royal_raw_cost": 35000,
            "royal_rrr_no_focus": 0.248,
            "royal_rrr_focus": 0.479,
            "eff_normal": 80000,
            "eff_good": 80000,
            "eff_outstanding": 80000,
            "eff_excellent": 80000,
            "eff_masterpiece": 80000,
            "compat_max_price": 80000,
            "common_max_price": 80000,
            "common_7d_avg": 78000,
            "recent_avg_price": 78000,
            "recent_vol": 30,
            "daily_avg_vol": 40.0,
            "journal": {"market_subsidy": 500},
            "craftable_qty": 0,
            "royal_craftable_qty": 0,
        }
        scanner.recalculate_equipment_metrics(eq)
        self.assertEqual(eq["safe_batch_qty"], 0)
        self.assertEqual(eq["safe_batch_profit"], 0)
        self.assertEqual(eq["royal_safe_batch_qty"], 0)
        self.assertEqual(eq["royal_safe_batch_profit"], 0)

    def test_zero_volume_safe_batch_and_round2_ui_markers(self):
        self.assertEqual(
            pricing_engine.calculate_safe_batch(0.0, unit_cost=10000, unit_profit=5000, craftable_qty=10),
            0,
        )
        self.assertEqual(
            pricing_engine.calculate_safe_batch(0.4, unit_cost=10000, unit_profit=5000, craftable_qty=10),
            1,
        )
        root = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(root, "static", "index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn("?v=20261221b", html)
        self.assertNotIn("?v=20261221a", html)
        self.assertIn("量化製造與查價網", html)
        self.assertIn("radarEmptyDiagnostics", html)
        self.assertIn("materialsMissingQuoteCount", html)

    def test_round3_formatting_and_loss_guard_markers(self):
        root = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(root, "static", "index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn("formatSignedNumber", html)
        self.assertIn("canAddRadarBatch", html)
        self.assertIn("canAddRoyalBatch", html)
        self.assertIn("返還率 RRR", html)
        self.assertIn("不可直接相加", html)
        self.assertIn("虧損警告", html)
        with open(os.path.join(root, "static", "js", "utils.js"), encoding="utf-8") as f:
            utils_js = f.read()
        self.assertIn("export const formatSignedNumber", utils_js)
        self.assertIn("export const getProfitTextClass", utils_js)


class TestArtifactsEmvAndPriceChecker(unittest.TestCase):
    def test_artifact_definitions_and_zero_rrr_pricing(self):
        self.assertEqual(len(items_database.ARTIFACT_EQUIPMENT_DEFINITIONS), 84)
        self.assertEqual(len(items_database.AVALON_EQUIPMENT_DEFINITIONS), 28)
        all_eqs = items_database.get_all_equipment_items()
        self.assertEqual(len(all_eqs), 192 * 20)
        all_arts = items_database.get_all_artifact_items()
        self.assertEqual(len(all_arts), 112 * 5)
        all_ench = items_database.get_all_enchant_material_ids()
        self.assertEqual(len(all_ench), 20)
        self.assertEqual(len([e for e in all_ench if e["mat_type"] == "SHARD_AVALONIAN"]), 5)

        # Pick 2H_BOW_KEEPER (巴頓之弓, 32 PLANKS + 1 ARTEFACT_2H_BOW_KEEPER) at T4.0
        badon = next(e for e in all_eqs if e["api_id"] == "T4_2H_BOW_KEEPER")
        self.assertTrue(badon["is_artifact"])
        self.assertEqual(badon["artifact_api_id"], "T4_ARTEFACT_2H_BOW_KEEPER")

        # Verify Avalonian Mistpiercer (T6_2H_BOW_AVALON) 0% RRR artifact pricing
        mist = next(e for e in all_eqs if e["api_id"] == "T6_2H_BOW_AVALON")
        self.assertTrue(mist["is_artifact"])
        self.assertEqual(mist["artifact_tier"], "avalon")
        self.assertEqual(mist["artifact_api_id"], "T6_ARTEFACT_2H_BOW_AVALON")
        mist_mats = {
            ("PLANKS", "6.0"): {
                "mat_type": "PLANKS",
                "tier": "6.0",
                "caerleon_price": 1000,
                "available_qty": 320,
                "refining_price": 900,
                "refining_available_qty": 320,
                "refining_city_zh": "白城",
            }
        }
        mist_art_map = {
            "T6_ARTEFACT_2H_BOW_AVALON": {
                "api_id": "T6_ARTEFACT_2H_BOW_AVALON",
                "caerleon_price": 120000,
                "best_royal_price": 100000,
                "best_royal_city": "Lymhurst",
                "best_royal_city_zh": "綠城",
            }
        }
        mist_cfg = SimpleNamespace(
            inner_spec=100, outer_spec=100, food="kraken",
            tax=0.04, order_fee=0.025, sell_mode="order",
            rrr_no_focus=0.152, rrr_focus=0.479, journal_mode="off",
            safe_batch_pct=0.15, safe_batch_cap=50, bubble_threshold=0.35,
            mastery_specs={}, item_specs={},
        )
        mist_entry = pricing_engine.build_equipment_entry(
            eq=mist,
            mat_dict=mist_mats,
            bm_prices={"T6_2H_BOW_AVALON": {"prices": {1: 200000}, "dates": {1: "2026-12-20T00:00:00"}}},
            bm_history={"T6_2H_BOW_AVALON": {"total_7d_vol": 21, "daily_avg_vol": 3.0, "avg_price_7d": 200000, "common_7d_avg": 200000, "recent_avg_price": 200000, "recent_vol": 6, "liquidity_rating": "低流通", "by_q": {}}},
            journal_prices={},
            rune_prices_map={},
            cfg=mist_cfg,
            artifact_price_map=mist_art_map,
        )
        self.assertEqual(mist_entry["cost_no_focus"], round(32000 * (1 - 0.152)) + 120000)
        self.assertEqual(mist_entry["royal_cost_no_focus"], round(28800 * (1 - 0.248)) + 100000)

        mat_dict = {
            ("PLANKS", "4.0"): {
                "mat_type": "PLANKS",
                "tier": "4.0",
                "caerleon_price": 100,
                "available_qty": 320,
                "refining_price": 100,
                "refining_available_qty": 320,
                "refining_city_zh": "白城",
            }
        }
        art_map = {
            "T4_ARTEFACT_2H_BOW_KEEPER": {
                "api_id": "T4_ARTEFACT_2H_BOW_KEEPER",
                "caerleon_price": 50000,
                "best_royal_price": 40000,
                "best_royal_city": "Lymhurst",
                "best_royal_city_zh": "綠城",
            }
        }
        cfg = SimpleNamespace(
            inner_spec=100, outer_spec=100, food="kraken",
            tax=0.04, order_fee=0.025, sell_mode="order",
            rrr_no_focus=0.152, rrr_focus=0.479, journal_mode="off",
            safe_batch_pct=0.15, safe_batch_cap=50, bubble_threshold=0.35,
            mastery_specs={}, item_specs={},
        )
        entry = pricing_engine.build_equipment_entry(
            eq=badon,
            mat_dict=mat_dict,
            bm_prices={"T4_2H_BOW_KEEPER": {"prices": {1: 80000}, "dates": {1: "2026-12-16T00:00:00"}}},
            bm_history={"T4_2H_BOW_KEEPER": {"total_7d_vol": 70, "daily_avg_vol": 10.0, "avg_price_7d": 80000, "common_7d_avg": 80000, "recent_avg_price": 80000, "recent_vol": 20, "liquidity_rating": "中流通", "by_q": {}}},
            journal_prices={},
            rune_prices_map={},
            cfg=cfg,
            artifact_price_map=art_map,
            royal_emv_prices={"T4_2H_BOW_KEEPER": {"emv_price": 90000, "emv_city_count": 4, "emv_updated_at": "2026-12-16T00:00:00", "emv_city_prices": {}}},
        )
        # Refined mats = 32 * 100 = 3200; Red City NF = round(3200 * 0.848) + 50000 = 2714 + 50000 = 52714
        # Royal (Lymhurst 24.8%) NF = round(3200 * 0.752) + 40000 = 2406 + 40000 = 42406
        self.assertEqual(entry["cost_no_focus"], round(3200 * (1 - 0.152)) + 50000)
        self.assertEqual(entry["royal_cost_no_focus"], round(3200 * (1 - 0.248)) + 40000)
        self.assertEqual(entry["emv_price"], 90000)
        self.assertEqual(entry["emv_source"], "royal_median")

        # Missing artifact price -> craftable_qty == 0 and missing_materials tracks ARTIFACT
        missing_res = pricing_engine.compute_equipment_materials(
            badon["recipe"], "4.0", mat_dict, artifact_info=badon, artifact_price_map={}
        )
        self.assertEqual(missing_res["craftable_qty"], 0)
        self.assertEqual(missing_res["royal_craftable_qty"], 0)
        self.assertTrue(any(m["mat_type"] == "ARTIFACT" for m in missing_res["missing_materials"]))
        self.assertTrue(any(m["mat_type"] == "ARTIFACT" for m in missing_res["royal_missing_materials"]))

    def test_royal_emv_median_outlier_filtering_and_manual_artifact_price(self):
        mock_payload = [
            {"item_id": "T4_2H_BOW", "city": "Black Market", "quality": 1, "buy_price_max": 12000, "buy_price_max_date": "2026-12-16T00:00:00"},
            {"item_id": "T4_2H_BOW", "city": "Fort Sterling", "quality": 1, "sell_price_min": 10000, "sell_price_min_date": "2026-12-16T00:00:00"},
            {"item_id": "T4_2H_BOW", "city": "Lymhurst", "quality": 1, "sell_price_min": 10500, "sell_price_min_date": "2026-12-16T01:00:00"},
            {"item_id": "T4_2H_BOW", "city": "Martlock", "quality": 1, "sell_price_min": 11000, "sell_price_min_date": "2026-12-16T01:00:00"},
            # Extreme troll outlier > 3x median must be filtered out
            {"item_id": "T4_2H_BOW", "city": "Bridgewatch", "quality": 1, "sell_price_min": 999999, "sell_price_min_date": "2026-12-16T01:00:00"},
        ]
        mock_resp = mock.MagicMock(status_code=200)
        mock_resp.json.return_value = mock_payload
        client = aodp_client.AODPClient("east", http_get_override=lambda u, timeout=12: mock_resp)
        bm, emv = client.fetch_equipment_prices_combined(["T4_2H_BOW"], include_royal_emv=True)
        self.assertEqual(bm["T4_2H_BOW"]["prices"][1], 12000)
        self.assertEqual(emv["T4_2H_BOW"]["emv_price"], 10500)

        with tempfile.TemporaryDirectory() as tmp:
            old_art_file = scanner_module.ARTIFACTS_CACHE_FILE
            scanner_module.ARTIFACTS_CACHE_FILE = os.path.join(tmp, "artifacts_cache.json")
            try:
                s = MarketScanner("east")
                s.artifacts_cache = [{
                    "api_id": "T4_ARTEFACT_2H_BOW_KEEPER",
                    "artifact_name": "雕飾白骨",
                    "city_prices": {c: {"sell_min": 0, "buy_max": 0, "updated_at": ""} for c in aodp_client.ALL_MARKET_CITIES},
                }]
                updated = s.update_manual_artifact_price("T4_ARTEFACT_2H_BOW_KEEPER", "Lymhurst", 35000)
                self.assertIsNotNone(updated)
                self.assertEqual(updated["best_royal_price"], 35000)
                self.assertEqual(updated["best_royal_city"], "Lymhurst")
                self.assertTrue(updated["best_royal_is_manual"])
            finally:
                scanner_module.ARTIFACTS_CACHE_FILE = old_art_file

    def test_healthz_and_new_ui_markers(self):
        hz = app.healthz()
        self.assertTrue(hz["ok"])
        root = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(root, "static", "index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn("sidebarCollapsed", html)
        self.assertIn("royalSellChannel", html)
        self.assertIn("royalEmvDiscountPct", html)
        self.assertIn("priceCheckerTab", html)
        self.assertIn("coming_potion", html)
        self.assertIn("currentTab === 'refining'", html)
        self.assertIn("raw_resources", html)
        self.assertIn("avalon", html)
        self.assertIn("阿瓦隆碎片", html)
        self.assertIn("specsSubTab", html)
        self.assertIn("refiningTotalSpecAll", html)


class TestRefiningModule(unittest.TestCase):
    def test_refining_recipes_rrr_focus_and_station_fee(self):
        recipes = items_database.get_all_refining_recipes()
        resources = items_database.get_all_refining_resource_items()
        self.assertEqual(len(recipes), 85)
        self.assertEqual(len(resources), 95)

        # Official Albion Refining RRR: +58% -> 36.71%, +117% -> 53.92%
        self.assertAlmostEqual(items_database.calculate_refining_rrr(False, True, 0), 0.3671, places=4)
        self.assertAlmostEqual(items_database.calculate_refining_rrr(True, True, 0), 0.5392, places=4)
        self.assertGreater(
            items_database.calculate_refining_rrr(True, True, 20),
            items_database.calculate_refining_rrr(True, True, 0),
        )

        # Official Refining Focus: 500/500 T8.3 = round(2694 / 16) = 168; 0/500 T4.0 = 54
        self.assertEqual(items_database.get_refining_focus_cost("8.3", own_spec=100), 168)
        self.assertEqual(items_database.get_refining_focus_cost("4.0", own_spec=0), 54)

        # Official Station Fee: T4.0 iv=16, 400/100 -> round(16 * 0.1125 * 4) = 7
        self.assertEqual(items_database.get_refining_station_fee("4.0", fee_per_100=400), 7)

    def test_refining_silver_per_focus_loss_guard_and_manual_override(self):
        recipes = items_database.get_all_refining_recipes()
        t6_planks = next(r for r in recipes if r["id"] == "T6_PLANKS")

        # Case 1: Profitable with focus, losing without focus -> silver_per_focus uses realized profit_f / focus_cost
        lookup_gain = {
            "T6_WOOD": {"Fort Sterling": {"sell_min": 500, "updated_at": "2026-12-20T00:00:00"}},
            "T5_PLANKS": {"Fort Sterling": {"sell_min": 1000, "updated_at": "2026-12-20T00:00:00"}},
            "T6_PLANKS": {"Fort Sterling": {"sell_min": 1800, "updated_at": "2026-12-20T00:00:00"}},
        }
        entry_gain = pricing_engine.build_refining_entry(t6_planks, lookup_gain, station_fee_rate=400, tax_rate=0.065)
        self.assertLess(entry_gain["profit_nf"], 0)
        self.assertGreater(entry_gain["profit_f"], 0)
        self.assertAlmostEqual(
            entry_gain["silver_per_focus"],
            round(entry_gain["profit_f"] / entry_gain["focus_cost"], 1),
            places=1,
        )

        # Case 2: Losing even WITH focus -> silver_per_focus MUST be 0.0 (never recommend burning focus for a loss)
        lookup_loss = {
            "T6_WOOD": {"Fort Sterling": {"sell_min": 1500, "updated_at": "2026-12-20T00:00:00"}},
            "T5_PLANKS": {"Fort Sterling": {"sell_min": 3000, "updated_at": "2026-12-20T00:00:00"}},
            "T6_PLANKS": {"Fort Sterling": {"sell_min": 1800, "updated_at": "2026-12-20T00:00:00"}},
        }
        entry_loss = pricing_engine.build_refining_entry(t6_planks, lookup_loss, station_fee_rate=400, tax_rate=0.065)
        self.assertLess(entry_loss["profit_f"], 0)
        self.assertEqual(entry_loss["silver_per_focus"], 0.0)
        self.assertEqual(entry_loss["daily_10k_focus_profit"], 0)

        # Manual refining resource override + API response
        with tempfile.TemporaryDirectory() as tmp:
            old_ref_file = scanner_module.REFINING_CACHE_FILE
            scanner_module.REFINING_CACHE_FILE = os.path.join(tmp, "refining_cache.json")
            try:
                s = MarketScanner("east")
                s.refining_resources_cache = [{
                    "api_id": "T4_WOOD",
                    "name": "T4.0 原木",
                    "city_prices": {c: {"sell_min": 0, "buy_max": 0, "updated_at": ""} for c in pricing_engine.REFINING_SIX_CITIES},
                }]
                updated = s.update_manual_refining_resource_price("T4_WOOD", "Fort Sterling", 95)
                self.assertIsNotNone(updated)
                self.assertEqual(updated["best_price"], 95)
                self.assertEqual(updated["best_city"], "Fort Sterling")
            finally:
                scanner_module.REFINING_CACHE_FILE = old_ref_file

        api_res = app.get_refining()
        self.assertTrue(api_res["success"])
        self.assertEqual(api_res["count"], 85)

    def test_refining_best_sell_excludes_caerleon(self):
        recipes = items_database.get_all_refining_recipes()
        t6_planks = next(r for r in recipes if r["id"] == "T6_PLANKS")
        lookup = {
            "T6_WOOD": {"Fort Sterling": {"sell_min": 500, "updated_at": "2026-12-20T00:00:00"}},
            "T5_PLANKS": {"Fort Sterling": {"sell_min": 1000, "updated_at": "2026-12-20T00:00:00"}},
            "T6_PLANKS": {
                "Fort Sterling": {"sell_min": 1800, "updated_at": "2026-12-20T00:00:00"},
                "Lymhurst": {"sell_min": 2500, "updated_at": "2026-12-20T00:00:00"},
                "Caerleon": {"sell_min": 9999, "updated_at": "2026-12-20T00:00:00"},
            },
        }
        entry = pricing_engine.build_refining_entry(t6_planks, lookup, station_fee_rate=400, tax_rate=0.065)
        self.assertEqual(entry["out_best_royal_city"], "Lymhurst")
        self.assertEqual(entry["out_best_royal_price"], 2500)
        self.assertEqual(entry["out_caerleon_price"], 9999)

        root = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(root, "static", "index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn("皇家城市最高價", html)
        self.assertNotIn("六城最高價", html)
        self.assertIn("emv_trade", html)
        self.assertIn("玩家交易", html)
        self.assertIn("refiningEmvDiscountOffPct", html)

        with open(os.path.join(root, "static", "js", "refining.js"), encoding="utf-8") as f:
            refining_js = f.read()
        self.assertNotIn("SIX_CITIES", refining_js)
        self.assertIn("getRefiningEmvInfo", refining_js)
        self.assertIn("saveCustomRefiningEmv", refining_js)


if __name__ == "__main__":
    unittest.main()
