from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from core.price_cleaner import PriceCleanResult, PriceRow
from core.price_storage import PriceStorage
from core.product_point_storage import (
    ProductPointConflictError,
    ProductPointError,
    ProductPointStorage,
)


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


class ProductPointStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = Path(tempfile.mkdtemp())
        self.db_path = directory / "test.db"
        self.price_store = PriceStorage(self.db_path)
        self.storage = ProductPointStorage(self.db_path)

    def create_points(
        self, version_key: str, rows: list[PriceRow]
    ) -> dict:
        price_version = self.price_store.create_version(
            make_result(version_key, rows)
        )
        return self.storage.create_from_price_version(
            price_version,
            self.price_store.get_all_records(price_version["id"]),
        )

    def entries_payload(
        self,
        detail: dict,
        *,
        enabled: set[str] | None = None,
        manual: set[str] | None = None,
        currents: dict[str, int] | None = None,
    ) -> list[dict]:
        enabled = enabled or set()
        manual = manual or set()
        currents = currents or {}
        return [
            {
                "item_id": entry["item_id"],
                "is_enabled": entry["name"] in enabled,
                "is_manual": entry["name"] in manual,
                "current_points": currents.get(
                    entry["name"], entry["current_points"]
                ),
            }
            for entry in detail["entries"]
        ]

    def test_calculation_and_defaults(self) -> None:
        version = self.create_points(
            "2026-11",
            [
                make_row(
                    1, "倒挂商品", "6900000000001", "超一类", 201.4, 170
                ),
                make_row(
                    2, "溢价商品", "6900000000002", "二类", 100, 120
                ),
                make_row(
                    3, "缺失商品", "6900000000003", "普一类", 200, None
                ),
            ],
        )
        detail = self.storage.get_version_detail(version["id"])
        self.assertEqual(detail["mode"], "draft")
        self.assertEqual(detail["version"]["inversion_count"], 1)

        entries = {entry["name"]: entry for entry in detail["entries"]}
        loss = entries["倒挂商品"]
        self.assertEqual(loss["spread"], -31.4)
        self.assertEqual(loss["loss_points"], 32)
        self.assertEqual(loss["base_points"], 6)
        self.assertEqual(loss["loss_based_points"], 38)
        self.assertEqual(loss["class_points"], 4)

        premium = entries["溢价商品"]
        self.assertEqual(premium["loss_points"], 0)
        self.assertEqual(premium["base_points"], 0)
        self.assertEqual(premium["class_points"], 1)

        missing = entries["缺失商品"]
        self.assertTrue(missing["price_missing"])
        self.assertEqual(missing["loss_points"], 0)
        self.assertEqual(missing["class_points"], 2)

        for entry in detail["entries"]:
            self.assertFalse(entry["is_enabled"])
            self.assertFalse(entry["is_manual"])
            self.assertEqual(entry["previous_points"], 0)
            self.assertEqual(entry["current_points"], entry["class_points"])

    def test_save_and_same_day_overwrite(self) -> None:
        version = self.create_points(
            "2026-11",
            [make_row(1, "甲", "6900000000001", "超一类", 201.4, 170)],
        )
        detail = self.storage.get_version_detail(version["id"])
        payload = self.entries_payload(
            detail,
            enabled={"甲"},
            manual={"甲"},
            currents={"甲": 38},
        )
        saved = self.storage.save_version(version["id"], payload)
        self.assertEqual(saved["mode"], "today")
        self.assertEqual(saved["current_small_version"]["revision"], 1)
        entry = saved["entries"][0]
        self.assertTrue(entry["is_enabled"])
        self.assertTrue(entry["is_manual"])
        self.assertEqual(entry["previous_points"], 0)
        self.assertEqual(entry["estimated_points"], 38)
        self.assertEqual(entry["current_points"], 38)

        overwritten = self.storage.save_version(
            version["id"],
            [{**payload[0], "current_points": 39}],
            base_revision=1,
        )
        self.assertEqual(
            overwritten["current_small_version"]["revision"], 2
        )
        entry = overwritten["entries"][0]
        self.assertEqual(entry["previous_points"], 0)
        self.assertEqual(entry["current_points"], 39)

        with self.assertRaises(ProductPointConflictError):
            self.storage.save_version(
                version["id"], payload, base_revision=1
            )

    def test_save_to_custom_week_date_and_reload(self) -> None:
        version = self.create_points(
            "2026-11",
            [make_row(1, "甲", "6900000000001", "超一类", 201.4, 170)],
        )
        detail = self.storage.get_version_detail(
            version["id"], base_date="2026-12-06"
        )
        self.assertEqual(detail["mode"], "draft")
        payload = self.entries_payload(
            detail,
            enabled={"甲"},
            currents={"甲": 9},
        )
        saved = self.storage.save_version(
            version["id"], payload, version_date="2026-12-06"
        )
        self.assertEqual(saved["mode"], "saved")
        self.assertEqual(
            saved["current_small_version"]["version_date"], "2026-12-06"
        )
        self.assertEqual(saved["entries"][0]["current_points"], 9)

        reloaded = self.storage.get_version_detail(
            version["id"], base_date="2026-12-06"
        )
        self.assertEqual(reloaded["mode"], "saved")
        self.assertEqual(reloaded["current_small_version"]["revision"], 1)
        self.assertEqual(reloaded["entries"][0]["current_points"], 9)

        draft_other_week = self.storage.get_version_detail(
            version["id"], base_date="2026-12-13"
        )
        self.assertEqual(draft_other_week["mode"], "draft")
        self.assertEqual(
            draft_other_week["entries"][0]["previous_points"], 9
        )

    def test_cross_version_inheritance_and_backtracking(self) -> None:
        self.create_points(
            "2026-10",
            [make_row(1, "甲", "6900000000001", "超一类", 201.4, 170)],
        )
        version = self.create_points(
            "2026-11",
            [
                make_row(
                    1, "甲", "6900000000001", "超一类", 201.4, 170
                ),
                make_row(2, "乙", "6900000000002", "二类", 100, 120),
            ],
        )
        detail = self.storage.get_version_detail(version["id"])
        self.storage.save_version(
            version["id"],
            self.entries_payload(
                detail,
                enabled={"甲"},
                manual={"甲", "乙"},
                currents={"甲": 40, "乙": 5},
            ),
        )

        december = self.create_points(
            "2026-12",
            [
                make_row(
                    1, "甲", "6900000000001", "超一类", 201.4, 170
                ),
                make_row(2, "乙", "6900000000002", "二类", 100, 120),
                make_row(3, "丙", "6900000000003", "中一类", 300, 250),
            ],
        )
        draft = self.storage.get_version_detail(december["id"])
        entries = {entry["name"]: entry for entry in draft["entries"]}

        self.assertTrue(entries["甲"]["is_enabled"])
        self.assertTrue(entries["甲"]["is_manual"])
        self.assertEqual(entries["甲"]["previous_points"], 40)
        self.assertEqual(entries["甲"]["current_points"], 40)

        self.assertFalse(entries["乙"]["is_enabled"])
        self.assertTrue(entries["乙"]["is_manual"])
        self.assertEqual(entries["乙"]["previous_points"], 5)
        self.assertEqual(entries["乙"]["current_points"], 5)

        self.assertFalse(entries["丙"]["is_enabled"])
        self.assertFalse(entries["丙"]["is_manual"])
        self.assertEqual(entries["丙"]["previous_points"], 0)
        self.assertEqual(
            entries["丙"]["current_points"],
            entries["丙"]["class_points"],
        )

    def test_class_points_follow_price_subclass(self) -> None:
        classes = {
            "超一类": 4,
            "高一类": 4,
            "中一类": 3,
            "普一类": 2,
            "二类": 1,
            "三类": 0,
            "四类": 0,
        }
        rows = [
            make_row(
                index,
                price_class,
                f"69000000000{index:02d}",
                price_class,
                100,
                90,
            )
            for index, price_class in enumerate(classes, start=1)
        ]
        version = self.create_points("2026-11", rows)
        detail = self.storage.get_version_detail(version["id"])
        for entry in detail["entries"]:
            self.assertEqual(
                entry["class_points"],
                classes[entry["price_subclass"]],
            )
            self.assertEqual(
                entry["current_points"], entry["class_points"]
            )

    def test_price_version_delete_keeps_points(self) -> None:
        version = self.create_points(
            "2026-11",
            [make_row(1, "甲", "6900000000001", "超一类", 201.4, 170)],
        )
        detail = self.storage.get_version_detail(version["id"])
        self.storage.save_version(
            version["id"],
            self.entries_payload(
                detail, enabled={"甲"}, manual={"甲"}, currents={"甲": 38}
            ),
        )
        self.price_store.delete_version(version["price_version_id"])
        kept = self.storage.get_version_detail(version["id"])
        self.assertTrue(kept["version"]["price_version_deleted"])
        self.assertEqual(kept["entries"][0]["current_points"], 38)

    def test_history_big_version_is_read_only(self) -> None:
        version = self.create_points(
            "2026-11",
            [make_row(1, "甲", "6900000000001", "超一类", 201.4, 170)],
        )
        detail = self.storage.get_version_detail(version["id"])
        self.create_points(
            "2026-12",
            [make_row(1, "甲", "6900000000001", "超一类", 201.4, 170)],
        )
        with self.assertRaises(ProductPointError):
            self.storage.save_version(
                version["id"],
                self.entries_payload(detail, enabled={"甲"}),
            )

    def test_reupload_same_month_refreshes_draft_items(self) -> None:
        version = self.create_points(
            "2026-11",
            [make_row(1, "甲", "6900000000001", "超一类", 201.4, 170)],
        )
        self.price_store.delete_version(version["price_version_id"])
        refreshed = self.create_points(
            "2026-11",
            [
                make_row(
                    1, "甲", "6900000000001", "超一类", 300, 250
                ),
                make_row(2, "乙", "6900000000002", "二类", 100, 120),
            ],
        )
        self.assertEqual(refreshed["id"], version["id"])
        detail = self.storage.get_version_detail(version["id"])
        self.assertEqual(len(detail["entries"]), 2)
        self.assertEqual(detail["entries"][0]["loss_points"], 50)
        self.assertEqual(detail["entries"][0]["base_points"], 8)


    def test_priority_is_saved_and_inherited_by_next_period(self) -> None:
        version = self.create_points(
            "2026-11",
            [
                make_row(1, "甲", "6900000000001", "超一类", 201.4, 170),
                make_row(2, "乙", "6900000000002", "二类", 100, 120),
            ],
        )
        detail = self.storage.get_version_detail(version["id"])
        payload = []
        for index, entry in enumerate(detail["entries"]):
            payload.append(
                {
                    "item_id": entry["item_id"],
                    "is_enabled": True,
                    "is_manual": False,
                    "current_points": entry["current_points"],
                    "priority": 5 if index == 0 else 2,
                    "sort_order": 2 if index == 0 else 1,
                }
            )
        saved = self.storage.save_version(
            version["id"], payload, version_date="2026-11-08"
        )
        small_id = saved["current_small_version"]["id"]
        small_detail = self.storage.get_small_version(small_id)
        self.assertTrue(small_detail["is_latest"])
        saved_entries = small_detail["entries"]
        self.assertEqual(saved_entries[0]["priority"], 5)
        self.assertEqual(saved_entries[1]["sort_order"], 1)

        next_version = self.create_points(
            "2026-12",
            [
                make_row(1, "甲", "6900000000001", "超一类", 201.4, 170),
                make_row(2, "乙", "6900000000002", "二类", 100, 120),
            ],
        )
        draft = self.storage.get_version_detail(next_version["id"])
        draft_priority = {
            entry["barcode"]: entry["priority"] for entry in draft["entries"]
        }
        self.assertEqual(draft_priority["6900000000001"], 5)
        self.assertEqual(draft_priority["6900000000002"], 2)


if __name__ == "__main__":
    unittest.main()
