from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from core.cleaner import (
    CleanError,
    VALUABLE_FIELDS,
    clean_file,
    parse_version_key,
)

HEADERS = [
    *VALUABLE_FIELDS,
    "建议零售价",
    "批发价",
    "购入价",
]


def make_workbook(rows: list[list], headers: list[str] | None = None) -> Path:
    directory = tempfile.mkdtemp()
    path = Path(directory) / "商品管理20261207160218.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(headers or HEADERS)
    for row in rows:
        sheet.append(row)
    workbook.save(path)
    return path


def valid_row(
    code: str = "021001015",
    name: str = "中南海（冰耀中支）94S硬盒",
    manufacturer: str = "上海烟草",
    brand: str = "中南海",
    pack: str = "6901028010764",
    carton: str = "6901028010771",
    transfer: float = 138.7,
    wholesale: float = 201.4,
    retail: float = 230,
    price_class: str = "一类烟",
) -> list:
    return [
        code,
        name,
        manufacturer,
        brand,
        pack,
        carton,
        transfer,
        wholesale,
        retail,
        price_class,
        retail,
        wholesale,
        transfer,
    ]


class ParseVersionTests(unittest.TestCase):
    def test_valid_timestamp(self) -> None:
        self.assertEqual(
            parse_version_key("商品管理20261207160218.xlsx"),
            "20261207160218",
        )

    def test_missing_timestamp(self) -> None:
        with self.assertRaises(CleanError):
            parse_version_key("商品管理.xlsx")

    def test_invalid_timestamp(self) -> None:
        with self.assertRaises(CleanError):
            parse_version_key("商品管理20261307160218.xlsx")


class CleanFileTests(unittest.TestCase):
    def test_clean_valid_rows(self) -> None:
        path = make_workbook([valid_row(), valid_row(code="021001016")])
        result = clean_file(path)
        self.assertEqual(result.total_rows, 2)
        self.assertEqual(result.pending_rows, 0)
        self.assertEqual(result.rows[0].retail_price, 230)
        self.assertEqual(result.rows[0].review_status, "正常")

    def test_missing_field_rejected(self) -> None:
        headers = [header for header in HEADERS if header != "卷烟价类"]
        path = make_workbook([valid_row()], headers=headers)
        with self.assertRaises(CleanError):
            clean_file(path)

    def test_no_data_rejected(self) -> None:
        path = make_workbook([])
        with self.assertRaises(CleanError):
            clean_file(path)

    def test_row_anomalies_are_flagged(self) -> None:
        bad = valid_row(
            code="123",
            pack="123",
            carton="",
            transfer=300,
            wholesale=200,
            retail=100,
            price_class="五类烟",
        )
        path = make_workbook([bad, valid_row()])
        result = clean_file(path)
        row = result.rows[0]
        self.assertEqual(row.review_status, "待审核")
        self.assertIn("编码格式错误", row.anomaly_reasons)
        self.assertIn("包条形码格式错误", row.anomaly_reasons)
        self.assertIn("条条形码为空", row.anomaly_reasons)
        self.assertIn("价格倒挂：工商调拨价>统一批发价", row.anomaly_reasons)
        self.assertIn("价格倒挂：统一批发价>建议零售价", row.anomaly_reasons)
        self.assertIn("卷烟价类不在允许范围", row.anomaly_reasons)
        self.assertEqual(result.pending_rows, 1)

    def test_duplicate_code_flagged(self) -> None:
        path = make_workbook(
            [
                valid_row(),
                valid_row(name="同编码商品"),
            ]
        )
        result = clean_file(path)
        self.assertEqual(result.pending_rows, 2)
        self.assertIn("编码在文件内重复", result.rows[0].anomaly_reasons)
        self.assertIn("编码在文件内重复", result.rows[1].anomaly_reasons)

    def test_duplicate_retail_mismatch_flagged(self) -> None:
        row = valid_row()
        row[10] = 240
        path = make_workbook([row])
        result = clean_file(path)
        self.assertEqual(result.rows[0].retail_price, 230)
        self.assertIn(
            "建议零售价重复列不一致", result.rows[0].anomaly_reasons
        )

    def test_optional_price_mismatch_flagged(self) -> None:
        row = valid_row()
        row[11] = 210
        row[12] = 145
        path = make_workbook([row])
        result = clean_file(path)
        reasons = result.rows[0].anomaly_reasons
        self.assertIn("批发价与统一批发价不一致", reasons)
        self.assertIn("购入价与工商调拨价不一致", reasons)


if __name__ == "__main__":
    unittest.main()
