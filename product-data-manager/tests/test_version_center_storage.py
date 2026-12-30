from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.archive_storage import ArchiveStorage
from core.customer_storage import CustomerStorage
from core.inventory_storage import InventoryStorage
from core.point_range_storage import PointRangeStorage
from core.price_storage import PriceStorage
from core.product_point_storage import ProductPointStorage
from core.storage import Storage
from core.version_center_storage import (
    CycleNotEmptyError,
    VersionCenterError,
    VersionCenterStorage,
    VersionDependencyError,
)


class VersionCenterStorageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "app.db"
        Storage(self.db_path)
        CustomerStorage(self.db_path)
        ArchiveStorage(self.db_path)
        InventoryStorage(self.db_path)
        PriceStorage(self.db_path)
        ProductPointStorage(self.db_path)
        PointRangeStorage(self.db_path)
        self.store = VersionCenterStorage(self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    # ---------- helpers ----------

    def _insert(self, sql: str, params: tuple) -> int:
        connection = sqlite3.connect(self.db_path)
        try:
            with connection:
                cursor = connection.execute(sql, params)
                return int(cursor.lastrowid)
        finally:
            connection.close()

    def add_product(self, key: str = "20261201100000", pending: int = 0) -> int:
        return self._insert(
            """
            INSERT INTO versions (
                version_key, source_filename, uploaded_at,
                total_rows, normal_rows, pending_rows,
                cleared_rows, manufacturer_count
            ) VALUES (?, ?, '2026-12-01 10:00:00', 10, ?, ?, 0, 1)
            """,
            (key, f"{key}商品.xlsx", 10 - pending, pending),
        )

    def add_archive(self, key: str = "20261201110000") -> int:
        return self._insert(
            """
            INSERT INTO archive_versions (
                version_key, source_filename, uploaded_at,
                total_rows, normal_rows, pending_rows,
                cleared_rows, market_dept_count
            ) VALUES (?, ?, '2026-12-01 11:00:00', 10, 10, 0, 0, 1)
            """,
            (key, f"{key}档案.xlsx"),
        )

    def add_customer(self, key: str = "20261203100000") -> int:
        return self._insert(
            """
            INSERT INTO customer_versions (
                version_key, source_filename, uploaded_at,
                total_rows, normal_rows, pending_rows,
                cleared_rows, district_count
            ) VALUES (?, ?, '2026-12-03 10:00:00', 10, 10, 0, 0, 1)
            """,
            (key, f"{key}客户.xlsx"),
        )

    def add_inventory(self, key: str = "2026-12-03") -> int:
        return self._insert(
            """
            INSERT INTO inventory_versions (
                version_key, source_filename, uploaded_at,
                total_rows, normal_rows, pending_rows,
                cleared_rows, sku_count, total_qty
            ) VALUES (?, ?, '2026-12-03 10:00:00', 10, 10, 0, 0, 1, 100)
            """,
            (key, f"{key}库存.xlsx"),
        )

    def add_price(self, key: str = "2026-12") -> int:
        return self._insert(
            """
            INSERT INTO price_versions (
                version_key, source_filename, uploaded_at,
                total_rows, normal_rows, pending_rows, cleared_rows,
                sku_count, manufacturer_count, price_class_count,
                avg_wholesale_price, avg_suggested_retail_price,
                avg_market_retail_price, avg_market_circulation_price,
                avg_retail_wholesale_diff, inversion_count,
                premium_count, flat_count
            ) VALUES (?, ?, '2026-12-01 09:00:00', 10, 10, 0, 0,
                      1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0)
            """,
            (key, f"{key}价格.xlsx"),
        )

    def add_product_point(self, key: str = "2026-12") -> int:
        return self._insert(
            """
            INSERT INTO product_point_versions (
                version_key, price_version_id, price_version_key,
                source_filename, created_at, item_count,
                inversion_count, small_version_count, margin_rate
            ) VALUES (?, NULL, ?, '价格.xlsx', '2026-12-01 09:30:00',
                      10, 0, 0, 0.025)
            """,
            (key, key),
        )

    def month_cycle(self) -> dict:
        return self.store.create_cycle("month", period_start="2026-12-01")

    def week_cycle(self, parent_id: int) -> dict:
        return self.store.create_cycle(
            "week",
            period_start="2026-12-01",
            period_end="2026-12-07",
            parent_id=parent_id,
        )

    # ---------- cycles ----------

    def test_create_month_and_week_cycle(self) -> None:
        month = self.month_cycle()
        self.assertEqual(month["level"], "month")
        self.assertEqual(month["period_start"], "2026-12-01")
        self.assertEqual(month["period_end"], "2026-12-31")
        self.assertEqual(self.month_cycle()["id"], month["id"])

        week = self.week_cycle(int(month["id"]))
        self.assertEqual(week["parent_id"], month["id"])
        self.assertEqual(week["label"], "12-01 ~ 12-07")

        with self.assertRaises(Exception):
            self.store.create_cycle(
                "week",
                period_start="2026-12-05",
                period_end="2026-12-10",
                parent_id=int(month["id"]),
            )

    # ---------- dependencies ----------

    def test_custom_month_range_description_and_calendar(self) -> None:
        month = self.store.create_cycle(
            "month",
            period_start="2026-12-05",
            period_end="2027-01-04",
            label="跨月访销",
            description="基线",
            remark="备注",
        )
        self.assertEqual(month["period_start"], "2026-12-05")
        self.assertEqual(month["period_end"], "2027-01-04")
        self.assertEqual(month["description"], "基线")
        self.assertEqual(month["remark"], "备注")
        self.assertEqual(month["period_key"], "2026-12-05")

        week = self.store.create_cycle(
            "week",
            period_start="2026-12-07",
            period_end="2026-12-13",
            parent_id=int(month["id"]),
        )
        calendar = self.store.calendar("2026-12-01", "2026-12-31")
        labels = {item["label"] for item in calendar["cycles"]}
        self.assertIn("跨月访销", labels)
        self.assertIn(week["label"], labels)

        updated = self.store.update_cycle(
            int(month["id"]),
            label="改名",
            description="新描述",
            period_end="2027-01-06",
        )
        self.assertEqual(updated["label"], "改名")
        self.assertEqual(updated["description"], "新描述")
        self.assertEqual(updated["period_end"], "2027-01-06")

        with self.assertRaises(Exception):
            self.store.create_cycle(
                "month",
                period_start="2026-12-20",
                period_end="2027-01-20",
            )

    def test_bind_point_range_from_month_and_later_months(self) -> None:
        dec = self.month_cycle()
        jan = self.store.create_cycle("month", period_start="2027-01-01")
        feb = self.store.create_cycle("month", period_start="2027-02-01")
        week = self.week_cycle(int(dec["id"]))
        ranges = PointRangeStorage(self.db_path)
        old_default = ranges.list_versions()[0]
        new_version = ranges.save_version([0, 50, 500], plan_date="2026-12-30")

        self.assertEqual(
            self.store.get_cycle(int(dec["id"]))["point_range_version_id"],
            old_default["id"],
        )
        result = self.store.bind_point_range_from_cycle(
            int(jan["id"]), int(new_version["id"])
        )
        self.assertEqual(result["updated_count"], 2)
        self.assertEqual(
            [int(item["id"]) for item in result["updated_cycles"]],
            [int(jan["id"]), int(feb["id"])],
        )
        self.assertEqual(
            self.store.get_cycle(int(dec["id"]))["point_range_version_id"],
            old_default["id"],
        )
        self.assertEqual(
            self.store.get_cycle(int(jan["id"]))["point_range_version_id"],
            new_version["id"],
        )
        self.assertEqual(
            self.store.get_cycle(int(feb["id"]))["point_range_version_id"],
            new_version["id"],
        )
        effective = self.store.overview(int(jan["id"]))["point_range"]
        self.assertEqual(effective["version_key"], "2026-12-30")

        with self.assertRaises(VersionCenterError):
            self.store.bind_point_range_from_cycle(
                int(week["id"]), int(new_version["id"])
            )
        with self.assertRaises(VersionCenterError):
            self.store.bind_point_range_from_cycle(int(feb["id"]), 99999)

    def test_inventory_requires_product(self) -> None:
        month = self.month_cycle()
        week = self.week_cycle(int(month["id"]))

        with self.assertRaises(VersionDependencyError):
            self.store.assert_upload_allowed("inventory", int(week["id"]))

        product_id = self.add_product()
        self.store.attach_version("product", product_id, int(month["id"]))
        result = self.store.check_upload("inventory", int(week["id"]))
        self.assertTrue(result["ok"])
        self.assertEqual(result["items"][0]["status"], "ready")

    def test_customer_requires_archive_but_point_range_is_soft(self) -> None:
        month = self.month_cycle()
        week = self.week_cycle(int(month["id"]))
        result = self.store.check_upload("customer", int(week["id"]))
        self.assertFalse(result["ok"])
        self.assertEqual(len(result["hard_missing"]), 1)
        self.assertEqual(result["hard_missing"][0]["dataset"], "archive")
        self.assertEqual(len(result["soft_missing"]), 0)

        archive_id = self.add_archive()
        self.store.attach_version("archive", archive_id, int(month["id"]))
        result = self.store.check_upload("customer", int(week["id"]))
        self.assertTrue(result["ok"])

        customer_id = self.add_customer()
        self.store.attach_version("customer", customer_id, int(week["id"]))
        node = self.store.version_center_node("customer", customer_id)
        self.assertEqual(len(node["dependencies"]), 2)
        self.assertEqual(
            {item["label"] for item in node["dependencies"]},
            {"客户档案", "积分区间"},
        )

    def test_product_point_requires_price(self) -> None:
        month = self.month_cycle()
        with self.assertRaises(VersionDependencyError):
            self.store.assert_upload_allowed(
                "product_point", int(month["id"])
            )
        price_id = self.add_price()
        self.store.attach_version("price", price_id, int(month["id"]))
        product_point_id = self.add_product_point()
        self.store.attach_version(
            "product_point", product_point_id, int(month["id"])
        )
        node = self.store.version_center_node(
            "product_point", product_point_id
        )
        self.assertEqual(node["dependencies"][0]["label"], "采集价格")

    # ---------- deletion ----------

    def test_cycle_with_versions_cannot_be_deleted(self) -> None:
        month = self.month_cycle()
        week = self.week_cycle(int(month["id"]))
        customer_id = self.add_customer()
        self.store.attach_version("customer", customer_id, int(week["id"]))

        with self.assertRaises(CycleNotEmptyError):
            self.store.delete_cycle(int(week["id"]))
        with self.assertRaises(CycleNotEmptyError):
            self.store.delete_cycle(int(month["id"]))

        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "DELETE FROM customer_versions WHERE id = ?", (customer_id,)
            )
        self.store.on_version_deleted("customer", customer_id)
        self.store.delete_cycle(int(week["id"]))

    def test_reference_tracking_and_source_deleted(self) -> None:
        month = self.month_cycle()
        price_id = self.add_price()
        self.store.attach_version("price", price_id, int(month["id"]))
        product_point_id = self.add_product_point()
        self.store.attach_version(
            "product_point", product_point_id, int(month["id"])
        )

        references = self.store.version_references("price", price_id)
        self.assertEqual(len(references), 1)
        self.assertEqual(references[0]["label"], "商品积分")

        self.store.on_version_deleted("price", price_id)
        node = self.store.version_center_node(
            "product_point", product_point_id
        )
        self.assertTrue(node["dependencies"][0]["source_deleted"])

    # ---------- overview / migration ----------

    def test_overview_without_cycles_guides_creation(self) -> None:
        overview = self.store.overview()
        self.assertIsNone(overview["month_cycle"])
        self.assertEqual(
            overview["next_actions"][0]["action"], "create_month"
        )

    def test_overview_status_and_next_actions(self) -> None:
        month = self.month_cycle()
        product_id = self.add_product(pending=2)
        self.store.attach_version("product", product_id, int(month["id"]))
        overview = self.store.overview(int(month["id"]))
        cards = {card["dataset"]: card for card in overview["month_cards"]}
        self.assertEqual(cards["product"]["status"], "anomaly")
        self.assertEqual(cards["archive"]["status"], "missing")
        self.assertEqual(overview["month_completion"]["total"], 4)
        actions = {action["action"] for action in overview["next_actions"]}
        self.assertIn("upload", actions)

    def test_legacy_versions_are_migrated(self) -> None:
        product_id = self.add_product("20261201100000")
        customer_id = self.add_customer("20261203100000")
        migrated = VersionCenterStorage(self.db_path)

        with sqlite3.connect(self.db_path) as connection:
            connection.row_factory = sqlite3.Row
            product_row = connection.execute(
                "SELECT cycle_id FROM versions WHERE id = ?", (product_id,)
            ).fetchone()
            customer_row = connection.execute(
                "SELECT cycle_id FROM customer_versions WHERE id = ?",
                (customer_id,),
            ).fetchone()

        self.assertIsNotNone(product_row["cycle_id"])
        self.assertIsNotNone(customer_row["cycle_id"])
        months = migrated.list_cycles("month")
        self.assertEqual(len(months), 1)
        self.assertEqual(months[0]["period_key"], "2026-12-01")
        weeks = migrated.list_cycles("week")
        self.assertGreaterEqual(len(weeks), 1)
        overview = migrated.overview(int(months[0]["id"]))
        cards = {card["dataset"]: card for card in overview["month_cards"]}
        self.assertEqual(cards["product"]["status"], "ready")


if __name__ == "__main__":
    unittest.main()
