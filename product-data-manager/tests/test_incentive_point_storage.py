from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.incentive_point_storage import (
    IncentivePointError,
    IncentivePointStorage,
)
from core.price_cleaner import PriceCleanResult, PriceRow
from core.price_storage import PriceStorage
from core.product_point_storage import ProductPointStorage
from core.version_center_storage import VersionCenterStorage


def make_row(
    row_no: int,
    name: str,
    barcode: str,
    price_class: str,
    wholesale: float | None,
    circulation: float | None,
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


def make_result(version_key: str, rows: list[PriceRow]) -> PriceCleanResult:
    return PriceCleanResult(
        version_key=version_key,
        source_filename=f"{version_key}价格采集.xlsx",
        rows=rows,
        warnings=[],
    )


class IncentivePointStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = Path(tempfile.mkdtemp())
        self.db_path = directory / "test.db"
        self.price_store = PriceStorage(self.db_path)
        self.nurture_store = ProductPointStorage(self.db_path)
        self.incentive_store = IncentivePointStorage(self.db_path)

    def create_version(
        self, version_key: str, rows: list[PriceRow]
    ) -> dict:
        price_version = self.price_store.create_version(
            make_result(version_key, rows)
        )
        return self.nurture_store.create_from_price_version(
            price_version,
            self.price_store.get_all_records(price_version["id"]),
        )

    def save_nurture(self, version_id: int) -> dict:
        detail = self.nurture_store.get_version_detail(version_id)
        payload = [
            {
                "item_id": entry["item_id"],
                "is_enabled": False,
                "is_manual": False,
                "current_points": entry["current_points"],
            }
            for entry in detail["entries"]
        ]
        return self.nurture_store.save_version(version_id, payload)

    def ensure(self, nurture_small_id: int) -> dict:
        detail = self.incentive_store.ensure_for_nurture_small_version(
            nurture_small_id
        )
        self.assertIsNotNone(detail)
        return detail

    def test_reverse_and_restore_updates_both_tables_and_saves_small_version(
        self,
    ) -> None:
        version = self.create_version(
            "2026-12",
            [
                make_row(
                    1, "倒挂商品", "6900000000001", "超一类", 201.4, 170
                ),
                make_row(
                    2, "溢价商品", "6900000000002", "二类", 100, 120
                ),
            ],
        )
        version_center = VersionCenterStorage(self.db_path)
        month = version_center.create_cycle(
            "month",
            period_start="2026-12-01",
            period_end="2026-12-31",
        )
        week = version_center.create_cycle(
            "week",
            period_start="2026-12-14",
            period_end="2026-12-20",
            parent_id=int(month["id"]),
        )
        version_center.attach_version(
            "product_point", int(version["id"]), int(month["id"])
        )
        barcode = "6900000000001"

        self.nurture_store.set_class_override(
            int(version["id"]), barcode, "incentive", "manual"
        )
        self.incentive_store.sync_with_nurture(int(version["id"]))
        saved = self.nurture_store.save_version(
            int(version["id"]),
            [],
            version_date=str(week["period_end"]),
        )
        small = saved["current_small_version"]
        self.assertEqual(small["version_date"], str(week["period_end"]))
        version_center.attach_version(
            "product_point_small", int(small["id"]), int(week["id"])
        )
        detail = self.ensure(int(small["id"]))
        self.assertEqual(
            detail["current_period"]["nurture_small_version_id"],
            small["id"],
        )
        nurture = {
            entry["barcode"]: entry
            for entry in self.nurture_store.get_version_detail(
                int(version["id"]), base_date=str(week["period_end"])
            )["entries"]
        }
        self.assertEqual(nurture[barcode]["class_override"], "incentive")
        self.assertEqual(nurture[barcode]["natural_module"], "nurture")
        self.assertEqual(nurture[barcode]["effective_module"], "incentive")
        incentive = {
            entry["barcode"]: entry for entry in detail["entries"]
        }
        self.assertIn(barcode, incentive)
        self.assertEqual(incentive[barcode]["class_override"], "incentive")
        self.assertEqual(incentive[barcode]["natural_module"], "nurture")
        self.assertEqual(incentive[barcode]["effective_module"], "incentive")

        self.nurture_store.clear_class_override(int(version["id"]), barcode)
        self.incentive_store.sync_with_nurture(int(version["id"]))
        restored = self.nurture_store.save_version(
            int(version["id"]),
            [],
            version_date=str(week["period_end"]),
        )
        self.assertEqual(
            restored["current_small_version"]["revision"], 2
        )
        restored_detail = self.ensure(int(small["id"]))
        nurture_after = {
            entry["barcode"]: entry
            for entry in restored["entries"]
        }
        self.assertEqual(nurture_after[barcode]["class_override"], "")
        self.assertEqual(nurture_after[barcode]["effective_module"], "nurture")
        incentive_after = {
            entry["barcode"]: entry
            for entry in restored_detail["entries"]
        }
        self.assertNotIn(barcode, incentive_after)
        self.assertIn("6900000000002", incentive_after)

    def test_only_premium_items_and_rounding(self) -> None:
        version = self.create_version(
            "2026-11",
            [
                make_row(
                    1, "利群", "6900000000001", "超一类", 678.4, 1160
                ),
                make_row(
                    2, "熊猫", "6900000000002", "超一类", 1000, 1150
                ),
                make_row(
                    3, "小额", "6900000000003", "二类", 100, 100.4
                ),
                make_row(
                    4, "倒挂", "6900000000004", "普一类", 200, 170
                ),
                make_row(
                    5, "持平", "6900000000005", "三类", 100, 100
                ),
                make_row(
                    6, "缺失", "6900000000006", "四类", 100, None
                ),
            ],
        )
        saved = self.save_nurture(version["id"])
        detail = self.ensure(saved["current_small_version"]["id"])

        self.assertTrue(detail["has_version"])
        self.assertTrue(detail["editable"])
        self.assertEqual(detail["nurture_version"]["item_count"], 6)
        self.assertEqual(len(detail["entries"]), 5)
        entries = {entry["name"]: entry for entry in detail["entries"]}

        self.assertEqual(entries["利群"]["spread_points"], 482)
        self.assertEqual(entries["利群"]["estimated_points"], 506)
        self.assertEqual(entries["利群"]["price_class"], "一类烟")
        self.assertEqual(entries["熊猫"]["spread_points"], 150)
        self.assertEqual(entries["熊猫"]["estimated_points"], 158)
        self.assertEqual(entries["小额"]["spread_points"], 0)
        self.assertEqual(entries["小额"]["estimated_points"], 0)
        self.assertEqual(entries["小额"]["price_class"], "二类烟")
        self.assertEqual(entries["持平"]["spread_points"], 0)
        self.assertEqual(entries["持平"]["estimated_points"], 0)
        self.assertEqual(entries["持平"]["price_class"], "三类烟")
        self.assertIsNone(entries["缺失"]["spread"])
        self.assertEqual(entries["缺失"]["estimated_points"], 0)
        self.assertEqual(entries["缺失"]["price_review_status"], "缺失")

        for entry in detail["entries"]:
            self.assertFalse(entry["is_enabled"])
            self.assertFalse(entry["is_manual"])
            self.assertEqual(entry["previous_points"], 0)
            self.assertEqual(entry["current_points"], entry["estimated_points"])

    def test_copy_previous_and_manual_defaults(self) -> None:
        november = self.create_version(
            "2026-11",
            [make_row(1, "甲", "6900000000001", "超一类", 100, 200)],
        )
        saved = self.save_nurture(november["id"])
        detail = self.ensure(saved["current_small_version"]["id"])
        period = detail["current_period"]
        entry = detail["entries"][0]
        self.assertEqual(entry["estimated_points"], 105)

        saved_detail = self.incentive_store.save_period(
            period["id"],
            [
                {
                    "item_id": entry["item_id"],
                    "is_enabled": True,
                    "is_manual": True,
                    "current_points": 200,
                }
            ],
            base_revision=period["revision"],
        )
        self.assertEqual(
            saved_detail["entries"][0]["current_points"], 200
        )

        december = self.create_version(
            "2026-12",
            [make_row(1, "甲", "6900000000001", "超一类", 100, 200)],
        )
        saved_december = self.save_nurture(december["id"])
        next_detail = self.ensure(
            saved_december["current_small_version"]["id"]
        )
        next_entry = next_detail["entries"][0]
        self.assertTrue(next_entry["is_enabled"])
        self.assertTrue(next_entry["is_manual"])
        self.assertEqual(next_entry["previous_points"], 200)
        self.assertEqual(next_entry["current_points"], 200)

    def test_manual_lock_and_revision(self) -> None:
        version = self.create_version(
            "2026-11",
            [make_row(1, "甲", "6900000000001", "超一类", 100, 200)],
        )
        saved = self.save_nurture(version["id"])
        detail = self.ensure(saved["current_small_version"]["id"])
        period = detail["current_period"]
        item_id = detail["entries"][0]["item_id"]

        locked = self.incentive_store.save_period(
            period["id"],
            [
                {
                    "item_id": item_id,
                    "is_enabled": True,
                    "is_manual": False,
                    "current_points": 999,
                }
            ],
            base_revision=period["revision"],
        )
        self.assertEqual(locked["entries"][0]["current_points"], 105)
        self.assertEqual(
            locked["current_period"]["revision"], period["revision"] + 1
        )

        manual = self.incentive_store.save_period(
            period["id"],
            [
                {
                    "item_id": item_id,
                    "is_enabled": True,
                    "is_manual": True,
                    "current_points": 200,
                }
            ],
            base_revision=locked["current_period"]["revision"],
        )
        self.assertEqual(manual["entries"][0]["current_points"], 200)

        relocked = self.incentive_store.save_period(
            period["id"],
            [
                {
                    "item_id": item_id,
                    "is_enabled": True,
                    "is_manual": False,
                    "current_points": 888,
                }
            ],
            base_revision=manual["current_period"]["revision"],
        )
        self.assertEqual(relocked["entries"][0]["current_points"], 105)

    def test_history_period_is_read_only(self) -> None:
        november = self.create_version(
            "2026-11",
            [make_row(1, "甲", "6900000000001", "超一类", 100, 200)],
        )
        saved_november = self.save_nurture(november["id"])
        nov_detail = self.ensure(
            saved_november["current_small_version"]["id"]
        )
        nov_period = nov_detail["current_period"]

        december = self.create_version(
            "2026-12",
            [make_row(1, "甲", "6900000000001", "超一类", 100, 200)],
        )
        saved_december = self.save_nurture(december["id"])
        self.ensure(saved_december["current_small_version"]["id"])

        historical = self.incentive_store.get_detail(november["id"])
        self.assertFalse(historical["is_latest_big"])
        self.assertFalse(historical["editable"])

        with self.assertRaises(IncentivePointError):
            self.incentive_store.save_period(
                nov_period["id"],
                [
                    {
                        "item_id": nov_detail["entries"][0]["item_id"],
                        "is_enabled": False,
                        "is_manual": False,
                        "current_points": 0,
                    }
                ],
            )

    def test_no_backfill_before_enabled_at(self) -> None:
        version = self.create_version(
            "2026-11",
            [make_row(1, "甲", "6900000000001", "超一类", 100, 200)],
        )
        saved = self.save_nurture(version["id"])
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "UPDATE incentive_point_settings SET enabled_at = ? WHERE id = 1",
                ("2999-01-01 00:00:00",),
            )

        result = self.incentive_store.ensure_for_nurture_small_version(
            saved["current_small_version"]["id"]
        )
        self.assertIsNone(result)
        with self.assertRaises(IncentivePointError):
            self.incentive_store.ensure_for_nurture_small_version(
                saved["current_small_version"]["id"], strict=True
            )
        detail = self.incentive_store.get_detail(version["id"])
        self.assertFalse(detail["has_version"])
        self.assertFalse(detail["can_retry"])

    def test_empty_premium_pool_creates_empty_period(self) -> None:
        version = self.create_version(
            "2026-11",
            [
                make_row(1, "倒挂甲", "6900000000001", "超一类", 200, 170),
                make_row(2, "倒挂乙", "6900000000002", "二类", 100, 90),
            ],
        )
        saved = self.save_nurture(version["id"])
        detail = self.ensure(saved["current_small_version"]["id"])
        self.assertTrue(detail["has_version"])
        self.assertIsNotNone(detail["current_period"])
        self.assertEqual(detail["entries"], [])
        self.assertEqual(detail["summary"]["item_count"], 0)

    def test_delete_nurture_cascades_incentive(self) -> None:
        version = self.create_version(
            "2026-11",
            [make_row(1, "甲", "6900000000001", "超一类", 100, 200)],
        )
        saved = self.save_nurture(version["id"])
        self.ensure(saved["current_small_version"]["id"])
        self.nurture_store.delete_version(version["id"])

        with sqlite3.connect(self.db_path) as connection:
            for table in (
                "incentive_point_versions",
                "incentive_point_items",
                "incentive_point_small_versions",
                "incentive_point_entries",
            ):
                count = connection.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]
                self.assertEqual(count, 0, table)

    def test_classification_override_reverses_module(self) -> None:
        version = self.create_version(
            "2026-11",
            [
                make_row(1, "倒挂甲", "6900000000001", "超一类", 200, 170),
                make_row(2, "溢价乙", "6900000000002", "超一类", 100, 200),
            ],
        )
        saved = self.save_nurture(version["id"])
        detail = self.ensure(saved["current_small_version"]["id"])
        self.assertEqual(len(detail["entries"]), 1)
        self.assertEqual(detail["entries"][0]["name"], "溢价乙")

        self.nurture_store.set_class_override(
            version["id"], "6900000000001", "incentive", "manual"
        )
        self.incentive_store.sync_with_nurture(version["id"])
        detail = self.incentive_store.get_detail(version["id"])
        by_name = {entry["name"]: entry for entry in detail["entries"]}
        self.assertIn("倒挂甲", by_name)
        self.assertEqual(by_name["倒挂甲"]["class_override"], "incentive")
        self.assertEqual(by_name["倒挂甲"]["natural_module"], "nurture")

        self.nurture_store.clear_class_override(
            version["id"], "6900000000001"
        )
        self.incentive_store.sync_with_nurture(version["id"])
        detail = self.incentive_store.get_detail(version["id"])
        self.assertNotIn(
            "倒挂甲", {entry["name"] for entry in detail["entries"]}
        )

    def test_price_delete_keeps_incentive_snapshot(self) -> None:
        version = self.create_version(
            "2026-11",
            [make_row(1, "甲", "6900000000001", "超一类", 100, 200)],
        )
        saved = self.save_nurture(version["id"])
        self.ensure(saved["current_small_version"]["id"])
        self.price_store.delete_version(version["price_version_id"])

        detail = self.incentive_store.get_detail(version["id"])
        self.assertTrue(detail["has_version"])
        self.assertIsNone(detail["incentive_version"]["price_version_id"])
        self.assertEqual(len(detail["entries"]), 1)


if __name__ == "__main__":
    unittest.main()
