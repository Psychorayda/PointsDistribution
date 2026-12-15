from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from core.archive_cleaner import ARCHIVE_FIELDS, clean_archive_file
from core.archive_storage import ArchiveStorage
from core.storage import NotFoundError


def build_archive_file(rows: list[list]) -> Path:
    directory = tempfile.mkdtemp()
    path = Path(directory) / "客户档案维护(市公司)20261208151203.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(list(ARCHIVE_FIELDS))
    for row in rows:
        sheet.append(row)
    workbook.save(path)
    return path


def archive_row(
    license_no: str,
    name: str,
    code: str,
    tier: str = "十六档",
    dept: str = "谯城客户服务部",
    business: str = "食杂店",
    terminal: str = "普通终端",
    district: str = "居民区",
) -> list:
    return [
        license_no,
        name,
        code,
        tier,
        "周一",
        "1",
        "普通终端",
        terminal,
        business,
        "城镇",
        "城市",
        dept,
        "正常",
        "否",
        district,
        "城网",
        "主城区",
        "便利店",
        "传统便利店",
        "居民区",
        "否",
        "115.801612345678",
        "33.857012345678",
    ]


class ArchiveStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.storage = ArchiveStorage(self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _seed(self, rows: list[list]) -> dict:
        result = clean_archive_file(build_archive_file(rows))
        return self.storage.create_version(result)

    def test_create_query_and_filter(self) -> None:
        version = self._seed(
            [
                archive_row("341602123485", "测试客户甲", "0613416000024"),
                archive_row(
                    "341622123486",
                    "测试客户乙",
                    "0613416000025",
                    tier="二十八档",
                    dept="蒙城客户服务部",
                    business="便利店",
                    terminal="一星现代终端",
                    district="商业集贸区",
                ),
            ]
        )
        self.assertEqual(version["total_rows"], 2)
        self.assertEqual(version["market_dept_count"], 2)

        found = self.storage.query_records(version["id"], search="测试客户乙")
        self.assertEqual(found["total"], 1)

        dept = self.storage.query_records(
            version["id"], market_dept="蒙城客户服务部"
        )
        self.assertEqual(dept["total"], 1)

        business = self.storage.query_records(
            version["id"], business_type="便利店"
        )
        self.assertEqual(business["total"], 1)

        terminal = self.storage.query_records(
            version["id"], terminal_category="一星现代终端"
        )
        self.assertEqual(terminal["total"], 1)

        district = self.storage.query_records(
            version["id"], business_district="商业集贸区"
        )
        self.assertEqual(district["total"], 1)

        sorted_rows = self.storage.query_records(
            version["id"], sort="tier_value", order="desc"
        )
        self.assertEqual(
            sorted_rows["items"][0]["license_no"], "341622123486"
        )

    def test_review_clear_and_restore(self) -> None:
        version = self._seed(
            [
                archive_row("123", "异常客户", "456"),
                archive_row("341602123485", "正常客户", "0613416000024"),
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
                archive_row("341602123485", "测试客户甲", "0613416000024"),
                archive_row(
                    "341622123486",
                    "测试客户乙",
                    "0613416000025",
                    dept="蒙城客户服务部",
                    business="便利店",
                    terminal="一星现代终端",
                    district="商业集贸区",
                ),
            ]
        )
        summary = self.storage.get_summary(version["id"])
        self.assertEqual(summary["total_rows"], 2)
        self.assertEqual(summary["market_dept_count"], 2)
        self.assertEqual(len(summary["market_depts"]), 2)
        self.assertEqual(len(summary["business_types"]), 2)
        self.assertEqual(len(summary["terminal_categories"]), 2)
        self.assertEqual(len(summary["business_districts"]), 2)
        self.assertEqual(summary["cloud_pos_count"], 0)
        self.assertEqual(summary["national_collection_point_count"], 0)

    def test_national_collection_point_count(self) -> None:
        point_row = archive_row(
            "341602123485", "国采点客户", "0613416000024"
        )
        point_row[20] = "是"
        version = self._seed([point_row])
        summary = self.storage.get_summary(version["id"])
        self.assertEqual(summary["national_collection_point_count"], 1)

    def test_delete_version_cascades(self) -> None:
        version = self._seed(
            [archive_row("341602123485", "测试客户甲", "0613416000024")]
        )
        self.storage.delete_version(version["id"])
        self.assertEqual(self.storage.list_versions(), [])
        with self.assertRaises(NotFoundError):
            self.storage.get_version(version["id"])


if __name__ == "__main__":
    unittest.main()
