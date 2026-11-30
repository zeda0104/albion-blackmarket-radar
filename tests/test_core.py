import os
import tempfile
import unittest
from unittest import mock

from fastapi import HTTPException

import app
import items_database
import ledger_manager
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
    def _make_sample_equipment(self, compat_max=50000, common_7d=30000):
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
            "daily_avg_vol": 40.0,
            "journal": {"market_subsidy": 500},
            "bubble_risk": "stable",
        }

    def test_recalculate_modes_and_bubble_risks(self):
        scanner = MarketScanner(server_key="east")
        scanner.materials_cache = [{"mat_type": "PLANKS"}]
        scanner.item_specs = {"2H_BOW": 100, "2H_WARBOW": 100, "2H_LONGBOW": 100}
        scanner.mastery_specs = {"弓箭": 100}

        # 1. High risk bubble (+66.7% >= 35%) in order mode
        eq_high = self._make_sample_equipment(compat_max=50000, common_7d=30000)
        scanner.equipment_cache = [eq_high]
        scanner.set_config(sell_mode="order")
        scanner.recalculate_all_equipments()

        self.assertEqual(eq_high["bubble_risk"], "high_risk")
        self.assertEqual(eq_high["rec_instant_qty"], 2)
        self.assertEqual(eq_high["safe_batch_qty"], 6)  # 40 * 0.15 = 6
        self.assertEqual(eq_high["rec_order_qty"], 4)
        self.assertEqual(eq_high["focus_cost"], 132)
        self.assertGreater(eq_high["royal_profit_no_focus"], eq_high["profit_no_focus"])
        self.assertGreater(eq_high["silver_per_focus"], 0.0)

        # 2. Trough (-33.3% <= -15%) in instant mode
        eq_trough = self._make_sample_equipment(compat_max=20000, common_7d=30000)
        scanner.equipment_cache = [eq_trough]
        scanner.set_config(sell_mode="instant")
        scanner.recalculate_all_equipments()
        self.assertEqual(eq_trough["bubble_risk"], "trough")
        self.assertEqual(eq_trough["instant_sell_price"], 20000)

        # 3. Stable (within -15% .. +35%)
        eq_stable = self._make_sample_equipment(compat_max=31000, common_7d=30000)
        scanner.equipment_cache = [eq_stable]
        scanner.recalculate_all_equipments()
        self.assertEqual(eq_stable["bubble_risk"], "stable")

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


if __name__ == "__main__":
    unittest.main()
