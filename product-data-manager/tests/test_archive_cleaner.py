from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from core.archive_cleaner import ARCHIVE_FIELDS, clean_archive_file
from core.cleaner import CleanError


def make_archive_file(
    rows: list[list], headers: list[str] | None = None
) -> Path:
    directory = tempfile.mkdtemp()
    path = Path(directory) / "客户档案维护(市公司)20261208151203.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(headers or list(ARCHIVE_FIELDS))
    for row in rows:
        sheet.append(row)
    workbook.save(path)
    return path


def valid_archive_row(
    license_no: str = "341602123485",
    customer_name: str = "测试客户甲",
    customer_code: str = "0613416000024",
    tier: str = "十六档",
    market_dept: str = "谯城客户服务部",
    business_type: str = "食杂店",
    terminal_category: str = "普通终端",
    business_district: str = "居民区",
    gis_lng: str = "115.801612345678",
    gis_lat: str = "33.857012345678",
) -> list:
    return [
        license_no,
        customer_name,
        customer_code,
        tier,
        "周一",
        "1",
        "普通终端",
        terminal_category,
        business_type,
        "城镇",
        "城市",
        market_dept,
        "正常",
        "否",
        business_district,
        "城网",
        "主城区",
        "便利店",
        "传统便利店",
        "居民区",
        "否",
        gis_lng,
        gis_lat,
    ]


class ArchiveCleanTests(unittest.TestCase):
    def test_valid_rows(self) -> None:
        path = make_archive_file(
            [
                valid_archive_row(),
                valid_archive_row(
                    license_no="341602123486",
                    customer_name="测试客户乙",
                    customer_code="0613416000025",
                ),
            ]
        )
        result = clean_archive_file(path)
        self.assertEqual(result.version_key, "20261208151203")
        self.assertEqual(result.total_rows, 2)
        self.assertEqual(result.pending_rows, 0)
        self.assertEqual(result.rows[0].tier_value, 16)
        self.assertEqual(result.market_dept_count, 1)

    def test_projection_keeps_only_valuable_fields(self) -> None:
        path = make_archive_file([valid_archive_row()])
        result = clean_archive_file(path)
        row = result.rows[0]
        self.assertEqual(row.license_no, "341602123485")
        self.assertEqual(row.customer_code, "0613416000024")
        self.assertEqual(row.is_national_collection_point, "否")
        self.assertEqual(row.gis_lng, "115.801612345678")
        self.assertFalse(hasattr(row, "经营地址"))

    def test_blank_rows_skipped(self) -> None:
        path = make_archive_file(
            [valid_archive_row(), [None] * len(ARCHIVE_FIELDS)]
        )
        result = clean_archive_file(path)
        self.assertEqual(result.total_rows, 1)

    def test_missing_field_rejected(self) -> None:
        headers = [field for field in ARCHIVE_FIELDS if field != "GIS纬度"]
        path = make_archive_file([valid_archive_row()], headers=headers)
        with self.assertRaises(CleanError):
            clean_archive_file(path)

    def test_anomalies_flagged(self) -> None:
        bad = valid_archive_row(
            license_no="123",
            customer_name="",
            customer_code="456",
            tier="三十一档",
            gis_lng="abc",
            gis_lat="99.9",
        )
        path = make_archive_file([bad, valid_archive_row()])
        result = clean_archive_file(path)
        row = result.rows[0]
        self.assertEqual(row.review_status, "待审核")
        self.assertIn("许可证号格式错误", row.anomaly_reasons)
        self.assertIn("客户名称为空", row.anomaly_reasons)
        self.assertIn("客户编码格式错误", row.anomaly_reasons)
        self.assertIn("客户分档不在 1–30 范围", row.anomaly_reasons)
        self.assertIn("GIS经度非数值", row.anomaly_reasons)
        self.assertIn("GIS纬度超出范围", row.anomaly_reasons)
        self.assertEqual(row.tier_value, 31)
        self.assertEqual(result.pending_rows, 1)

    def test_duplicate_keys(self) -> None:
        path = make_archive_file(
            [
                valid_archive_row(),
                valid_archive_row(customer_name="同许可证客户"),
            ]
        )
        result = clean_archive_file(path)
        self.assertEqual(result.pending_rows, 2)
        self.assertIn("许可证号在文件内重复", result.rows[0].anomaly_reasons)
        self.assertIn("客户编码在文件内重复", result.rows[0].anomaly_reasons)


if __name__ == "__main__":
    unittest.main()
