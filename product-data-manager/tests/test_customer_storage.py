from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from core.archive_storage import ArchiveStorage
from core.cleaner import VALUABLE_FIELDS, clean_file
from core.customer_cleaner import CUSTOMER_FIELDS, clean_customer_file
from core.customer_storage import CustomerStorage
from core.point_range_storage import PointRangeStorage
from core.storage import NotFoundError, Storage
from core.version_center_storage import VersionCenterStorage


def build_customer_file(rows: list[list], filename: str) -> Path:
    directory = tempfile.mkdtemp()
    path = Path(directory) / filename
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(list(CUSTOMER_FIELDS))
    for row in rows:
        sheet.append(row)
    workbook.save(path)
    return path


def build_product_file() -> Path:
    directory = tempfile.mkdtemp()
    path = Path(directory) / "商品管理20261203182409.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(list(VALUABLE_FIELDS))
    sheet.append(
        [
            "021001015",
            "测试卷烟",
            "上海烟草",
            "中南海",
            "6901028010764",
            "6901028010771",
            138.7,
            201.4,
            230,
            "一类烟",
        ]
    )
    workbook.save(path)
    return path


def customer_row(
    code: str,
    name: str,
    district: str = "谯城分局(营销部)",
    market: str = "谯城客户服务部",
    manager: str = "测试经理甲",
    tier: str = "三十档",
    business: str = "食杂店",
    earned: int = 1000,
    used: int = 200,
    expired: int = 0,
    available: int = 800,
    expiring: int = 0,
) -> list:
    return [
        code,
        name,
        district,
        market,
        manager,
        tier,
        business,
        earned,
        used,
        expired,
        available,
        expiring,
    ]


class CustomerStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.storage = CustomerStorage(self.db_path)
        Storage(self.db_path)
        PointRangeStorage(self.db_path)
        self.version_center = VersionCenterStorage(self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _seed(self, rows: list[list]) -> dict:
        path = build_customer_file(
            rows, "客户积分查询（市）20261203182409.xlsx"
        )
        result = clean_customer_file(path)
        return self.storage.create_version(result)

    def test_point_tier_and_range_are_derived_from_cycle_plan(self) -> None:
        version = self._seed(
            [customer_row("341602120024", "积分客户", available=800)]
        )
        month = self.version_center.create_cycle(
            "month",
            period_start="2026-12-01",
            period_end="2026-12-31",
        )
        week = self.version_center.create_cycle(
            "week",
            period_start="2026-12-01",
            period_end="2026-12-07",
            parent_id=int(month["id"]),
        )
        self.version_center.attach_version(
            "customer", int(version["id"]), int(week["id"])
        )

        data = self.storage.query_records(version["id"], page_size=10)
        item = data["items"][0]
        self.assertEqual(item["point_tier"], 5)
        self.assertEqual(item["point_range_label"], "500-1000")

        filtered = self.storage.query_records(
            version["id"], point_tiers=["5"]
        )
        self.assertEqual(filtered["total"], 1)
        excluded = self.storage.query_records(
            version["id"], point_tiers=["4"]
        )
        self.assertEqual(excluded["total"], 0)

        summary = self.storage.get_summary(version["id"])
        tier = next(
            item for item in summary["point_ranges"] if item["seq"] == 5
        )
        self.assertEqual(tier["count"], 1)

    def test_create_query_and_filter(self) -> None:
        version = self._seed(
            [
                customer_row("341602120024", "测试客户甲"),
                customer_row(
                    "341621115668",
                    "测试客户乙",
                    district="涡阳县局(营销部)",
                    market="涡阳客户服务部",
                    tier="二十八档",
                    business="便利店",
                    earned=3000,
                    used=500,
                    available=2500,
                ),
            ]
        )
        self.assertEqual(version["total_rows"], 2)
        self.assertEqual(version["district_count"], 2)

        found = self.storage.query_records(version["id"], search="测试客户乙")
        self.assertEqual(found["total"], 1)

        district = self.storage.query_records(
            version["id"], district="涡阳县局(营销部)"
        )
        self.assertEqual(district["total"], 1)

        tier = self.storage.query_records(version["id"], tier_text="三十档")
        self.assertEqual(tier["total"], 1)

        business = self.storage.query_records(
            version["id"], business_type="便利店"
        )
        self.assertEqual(business["total"], 1)

        sorted_rows = self.storage.query_records(
            version["id"], sort="available_points", order="desc"
        )
        self.assertEqual(sorted_rows["items"][0]["customer_code"], "341621115668")

    def test_review_clear_and_restore(self) -> None:
        version = self._seed(
            [
                customer_row(
                    "341602120024",
                    "异常客户",
                    earned=1000,
                    used=200,
                    available=900,
                ),
                customer_row("341602120025", "正常客户"),
            ]
        )
        self.assertEqual(version["pending_rows"], 1)

        pending = self.storage.query_records(version["id"], status="pending")
        record_id = pending["items"][0]["id"]

        cleared = self.storage.review_record(record_id, "clear")
        self.assertEqual(cleared["record"]["review_status"], "正常")
        self.assertEqual(cleared["record"]["anomaly_cleared"], 1)
        self.assertEqual(cleared["version"]["pending_rows"], 0)
        self.assertEqual(cleared["version"]["cleared_rows"], 1)
        self.assertEqual(cleared["version"]["normal_rows"], 2)

        restored = self.storage.review_record(record_id, "restore")
        self.assertEqual(restored["record"]["review_status"], "待审核")
        self.assertEqual(restored["version"]["pending_rows"], 1)
        self.assertEqual(restored["version"]["cleared_rows"], 0)

    def test_summary(self) -> None:
        version = self._seed(
            [
                customer_row("341602120024", "测试客户甲"),
                customer_row(
                    "341621115668",
                    "测试客户乙",
                    district="涡阳县局(营销部)",
                    market="涡阳客户服务部",
                    tier="二十八档",
                    business="便利店",
                ),
            ]
        )
        summary = self.storage.get_summary(version["id"])
        self.assertEqual(summary["total_rows"], 2)
        self.assertEqual(summary["manager_count"], 1)
        self.assertEqual(summary["earned_points_total"], 2000)
        self.assertEqual(summary["available_points_total"], 1600)
        self.assertIsNone(summary["archive_total_rows"])
        self.assertEqual(len(summary["districts"]), 2)
        self.assertEqual(summary["tiers"][0]["tier_value"], 28)
        self.assertEqual(summary["business_types"][0]["name"], "便利店")

    def test_summary_uses_current_archive_version_customers(self) -> None:
        ArchiveStorage(self.db_path)
        version = self._seed(
            [
                customer_row("341602120024", "积分客户甲", available=800),
                customer_row("341621115668", "积分客户乙", available=0),
            ]
        )
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO archive_versions (
                    version_key, source_filename, uploaded_at,
                    total_rows, normal_rows, pending_rows,
                    cleared_rows, market_dept_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "20261208090000",
                    "客户档案20261208090000.xlsx",
                    "2026-12-08 09:00:00",
                    100,
                    100,
                    0,
                    0,
                    1,
                ),
            )
            connection.execute(
                """
                INSERT INTO archive_versions (
                    version_key, source_filename, uploaded_at,
                    total_rows, normal_rows, pending_rows,
                    cleared_rows, market_dept_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "20261208151203",
                    "客户档案20261208151203.xlsx",
                    "2026-12-08 15:12:03",
                    300,
                    300,
                    0,
                    0,
                    1,
                ),
            )
        summary = self.storage.get_summary(version["id"])
        self.assertEqual(summary["archive_total_rows"], 300)
        self.assertEqual(summary["archive_version_key"], "20261208151203")
        self.assertEqual(summary["credit_customer_count"], 1)

    def test_delete_version_cascades(self) -> None:
        version = self._seed([customer_row("341602120024", "测试客户甲")])
        self.storage.delete_version(version["id"])
        self.assertEqual(self.storage.list_versions(), [])
        with self.assertRaises(NotFoundError):
            self.storage.get_version(version["id"])

    def test_same_version_key_allowed_across_modules(self) -> None:
        product_storage = Storage(self.db_path)
        product_result = clean_file(build_product_file())
        product_version = product_storage.create_version(product_result)
        self.assertEqual(product_version["version_key"], "20261203182409")

        customer_version = self._seed(
            [customer_row("341602120024", "测试客户甲")]
        )
        self.assertEqual(customer_version["version_key"], "20261203182409")
        self.assertEqual(len(product_storage.list_versions()), 1)
        self.assertEqual(len(self.storage.list_versions()), 1)


if __name__ == "__main__":
    unittest.main()
