from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from core.incentive_point_storage import IncentivePointStorage
from core.point_formula_storage import (
    PointFormulaError,
    PointFormulaStorage,
)
from core.price_cleaner import PriceCleanResult, PriceRow
from core.price_storage import PriceStorage
from core.product_point_storage import ProductPointStorage


def make_row(
    row_no: int,
    name: str,
    barcode: str,
    price_class: str,
    wholesale: float,
    circulation: float,
) -> PriceRow:
    return PriceRow(
        row_no=row_no,
        manufacturer="测试工业",
        name=name,
        barcode=barcode,
        price_class=price_class,
        is_high_end="否",
        is_high_price="否",
        wholesale_price=wholesale,
        suggested_retail_price=None,
        market_retail_price=None,
        market_circulation_price=circulation,
        anomaly_reasons="",
        review_status="正常",
    )


class PointFormulaStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.db_path = Path(tempfile.mkdtemp()) / "test.db"
        self.store = PointFormulaStorage(self.db_path)

    def scheme_payload(self, scheme: dict, **overrides) -> dict:
        payload = {
            key: scheme[key]
            for key in scheme
            if key
            not in {
                "id",
                "is_active",
                "created_at",
                "updated_at",
                "version_count",
            }
        }
        payload.update(overrides)
        return payload

    def test_default_scheme_and_history(self) -> None:
        active = self.store.get_active_scheme()
        self.assertEqual(active["name"], "默认方案")
        self.assertAlmostEqual(active["margin_rate"], 0.025)
        self.assertAlmostEqual(active["consumption_rate"], 1.05)
        self.assertEqual(len(self.store.get_history(active["id"])), 1)

        updated = self.store.update_scheme(
            active["id"],
            self.scheme_payload(active, margin_rate=0.05),
            base_revision=active["revision"],
        )
        self.assertEqual(updated["revision"], 2)
        history = self.store.get_history(active["id"])
        self.assertEqual([item["revision"] for item in history], [2, 1])

    def test_create_activate_and_delete(self) -> None:
        created = self.store.create_scheme(
            self.scheme_payload(
                self.store.get_active_scheme(), name="高毛利方案"
            )
        )
        self.assertFalse(created["is_active"])
        activated = self.store.activate_scheme(created["id"])
        self.assertTrue(activated["is_active"])
        with self.assertRaises(PointFormulaError):
            self.store.delete_scheme(created["id"])
        old = self.store.list_schemes()[1]
        self.store.delete_scheme(old["id"])
        self.assertEqual(len(self.store.list_schemes()), 1)

    def test_formula_changes_apply_to_new_versions(self) -> None:
        price_store = PriceStorage(self.db_path)
        formula_store = PointFormulaStorage(self.db_path)
        active = formula_store.get_active_scheme()
        formula_store.update_scheme(
            active["id"],
            self.scheme_payload(
                active,
                margin_rate=0.05,
                consumption_rate=1.1,
                nurture_estimated_class_formula="price_class_points * 2",
            ),
            base_revision=active["revision"],
        )

        nurture_store = ProductPointStorage(self.db_path)
        incentive_store = IncentivePointStorage(self.db_path)
        result = PriceCleanResult(
            version_key="2026-11",
            source_filename="2026-11价格采集.xlsx",
            rows=[
                make_row(1, "倒挂甲", "6900000000001", "超一类", 200, 170),
                make_row(2, "溢价乙", "6900000000002", "二类", 100, 200),
            ],
            warnings=[],
        )
        price_version = price_store.create_version(result)
        version = nurture_store.create_from_price_version(
            price_version,
            price_store.get_all_records(price_version["id"]),
        )
        detail = nurture_store.get_version_detail(version["id"])
        entries = {entry["name"]: entry for entry in detail["entries"]}
        self.assertEqual(entries["倒挂甲"]["loss_points"], 30)
        self.assertEqual(entries["倒挂甲"]["base_points"], 10)
        self.assertEqual(entries["倒挂甲"]["loss_based_points"], 40)
        self.assertEqual(entries["倒挂甲"]["class_points"], 8)
        self.assertEqual(detail["version"]["formula_scheme_name"], "默认方案")

        payload = [
            {
                "item_id": entry["item_id"],
                "is_enabled": False,
                "is_manual": False,
                "current_points": entry["current_points"],
            }
            for entry in detail["entries"]
        ]
        saved = nurture_store.save_version(version["id"], payload)
        incentive = incentive_store.ensure_for_nurture_small_version(
            saved["current_small_version"]["id"]
        )
        incentive_entries = {
            entry["name"]: entry for entry in incentive["entries"]
        }
        self.assertEqual(incentive_entries["溢价乙"]["spread_points"], 100)
        self.assertEqual(incentive_entries["溢价乙"]["estimated_points"], 110)

    def test_price_class_points_follow_scheme_version(self) -> None:
        active = self.store.get_active_scheme()
        self.assertEqual(active["price_class_points"]["超一类"], 4)
        self.assertEqual(len(self.store.get_history(active["id"])), 1)

        class_points = dict(active["price_class_points"])
        class_points["超一类"] = 9
        updated = self.store.update_scheme(
            active["id"],
            self.scheme_payload(
                active, price_class_points=class_points
            ),
            base_revision=active["revision"],
        )
        self.assertEqual(updated["revision"], 1)
        self.assertEqual(updated["price_class_points"]["超一类"], 9)
        history = self.store.get_history(active["id"])
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["price_class_points"]["超一类"], 9)

        upgraded = self.store.update_scheme(
            active["id"],
            self.scheme_payload(
                updated,
                nurture_loss_formula="max(-spread, 0) + 1",
                price_class_points=class_points,
            ),
            base_revision=updated["revision"],
        )
        self.assertEqual(upgraded["revision"], 2)
        history = self.store.get_history(active["id"])
        self.assertEqual([item["revision"] for item in history], [2, 1])
        self.assertEqual(
            history[0]["price_class_points"]["超一类"], 9
        )
        self.assertEqual(
            history[1]["price_class_points"]["超一类"], 9
        )

        invalid = dict(class_points)
        invalid["二类"] = -1
        with self.assertRaises(PointFormulaError):
            self.store.update_scheme(
                active["id"],
                self.scheme_payload(upgraded, price_class_points=invalid),
                base_revision=upgraded["revision"],
            )

    def test_price_class_points_change_recalculates_latest(self) -> None:
        price_store = PriceStorage(self.db_path)
        formula_store = self.store
        active = formula_store.get_active_scheme()
        result = PriceCleanResult(
            version_key="2026-11",
            source_filename="2026-11价格采集.xlsx",
            rows=[
                make_row(1, "倒挂甲", "6900000000001", "超一类", 200, 170),
                make_row(2, "溢价乙", "6900000000002", "二类", 100, 200),
            ],
            warnings=[],
        )
        price_version = price_store.create_version(result)
        nurture_store = ProductPointStorage(self.db_path)
        version = nurture_store.create_from_price_version(
            price_version,
            price_store.get_all_records(price_version["id"]),
        )
        detail = nurture_store.get_version_detail(version["id"])
        payload = [
            {
                "item_id": entry["item_id"],
                "is_enabled": False,
                "is_manual": False,
                "current_points": entry["current_points"],
            }
            for entry in detail["entries"]
        ]
        saved = nurture_store.save_version(version["id"], payload)
        self.assertEqual(
            {
                entry["name"]: entry
                for entry in saved["entries"]
            }["倒挂甲"]["estimated_points"],
            4,
        )

        class_points = dict(active["price_class_points"])
        class_points["超一类"] = 7
        updated = formula_store.update_scheme(
            active["id"],
            self.scheme_payload(
                active, price_class_points=class_points
            ),
            base_revision=active["revision"],
        )
        summary = nurture_store.recalculate_latest_with_scheme(updated)
        self.assertEqual(summary["item_count"], 2)
        recalculated = nurture_store.get_version_detail(version["id"])
        entries = {
            entry["name"]: entry for entry in recalculated["entries"]
        }
        self.assertEqual(entries["倒挂甲"]["raw_class_points"], 7)
        self.assertEqual(entries["倒挂甲"]["estimated_points"], 7)
        self.assertEqual(entries["倒挂甲"]["current_points"], 7)


if __name__ == "__main__":
    unittest.main()
