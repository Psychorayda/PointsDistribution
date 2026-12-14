from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from core.cleaner import CleanError
from core.price_cleaner import (
    clean_price_file,
    inspect_price_file,
    normalize_price_month,
    parse_month_from_filename,
    suggest_price_month,
)

HEADER = [
    "工业企业",
    "卷烟名称",
    "卷烟条码",
    "当前价类细分",
    "高端烟",
    "高价位烟",
    "批发价",
    "建议零售价",
    "11月条零售价",
    "11月条流通价",
]


def make_workbook(
    rows: list[list],
    filename: str = "11月价格采集-中尧.xlsx",
    header: list[str] | None = None,
) -> Path:
    directory = tempfile.mkdtemp()
    path = Path(directory) / filename
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(header or HEADER)
    for row in rows:
        sheet.append(row)
    workbook.save(path)
    return path


def price_row(
    manufacturer: str,
    name: str,
    barcode,
    price_class: str,
    high_end: str,
    high_price: str,
    wholesale: float,
    suggested: float,
    retail: float,
    circulation: float,
) -> list:
    return [
        manufacturer,
        name,
        barcode,
        price_class,
        high_end,
        high_price,
        wholesale,
        suggested,
        retail,
        circulation,
    ]


class MonthHelperTests(unittest.TestCase):
    def test_parse_month_from_filename(self) -> None:
        self.assertEqual(
            parse_month_from_filename("11月价格采集-中尧.xls"), 11
        )
        self.assertEqual(parse_month_from_filename("1月价格采集.xlsx"), 1)
        self.assertIsNone(parse_month_from_filename("价格采集.xls"))

    def test_normalize_price_month(self) -> None:
        self.assertEqual(normalize_price_month("2026-11"), "2026-11")
        self.assertEqual(normalize_price_month("202611"), "2026-11")
        with self.assertRaises(CleanError):
            normalize_price_month("2026-13")
        with self.assertRaises(CleanError):
            normalize_price_month("")

    def test_suggest_month_cross_year(self) -> None:
        month, detected = suggest_price_month(
            "12月价格采集.xls", "2027-01-05T10:00:00"
        )
        self.assertEqual(month, "2026-12")
        self.assertEqual(detected, 12)

        month, detected = suggest_price_month(
            "11月价格采集.xls", "2026-12-07T02:47:04"
        )
        self.assertEqual(month, "2026-11")
        self.assertEqual(detected, 11)


class CleanPriceTests(unittest.TestCase):
    def test_reads_prices_and_computes_relations(self) -> None:
        path = make_workbook(
            [
                price_row(
                    "上海烟草",
                    "熊猫（典藏中支）硬盒",
                    6901028212526,
                    "超一类",
                    "是",
                    "是",
                    1000,
                    1200,
                    1190,
                    1150,
                ),
                price_row(
                    "浙江中烟",
                    "利群(休闲细支)硬盒",
                    "6901028216708",
                    "超一类",
                    "是",
                    "是",
                    848,
                    1000,
                    880,
                    845,
                ),
            ]
        )
        result = clean_price_file(path, path.name, "2026-11")

        self.assertEqual(result.version_key, "2026-11")
        self.assertEqual(result.total_rows, 2)
        self.assertEqual(result.pending_rows, 0)
        self.assertEqual(result.sku_count, 2)
        self.assertEqual(result.manufacturer_count, 2)
        self.assertEqual(result.rows[0].barcode, "6901028212526")
        self.assertAlmostEqual(result.avg_wholesale_price, 924.0)
        self.assertAlmostEqual(result.avg_market_retail_price, 1035.0)
        self.assertAlmostEqual(result.avg_retail_wholesale_diff, 111.0)
        self.assertEqual(result.premium_count, 1)
        self.assertEqual(result.inversion_count, 1)
        self.assertEqual(result.flat_count, 0)

    def test_anomalies_are_flagged_not_dropped(self) -> None:
        path = make_workbook(
            [
                price_row(
                    "安徽中烟",
                    "测试烟",
                    6901028219999,
                    "普一类",
                    "否",
                    "否",
                    200,
                    210,
                    190,
                    180,
                ),
                price_row(
                    "云南中烟",
                    "测试二",
                    6901028218888,
                    "二类",
                    "是",
                    "否",
                    150,
                    180,
                    160,
                    140,
                ),
                price_row(
                    "云南中烟",
                    "测试二重复",
                    6901028218888,
                    "二类",
                    "否",
                    "否",
                    150,
                    180,
                    160,
                    140,
                ),
            ]
        )
        result = clean_price_file(path, path.name, "2026-11")

        self.assertEqual(result.total_rows, 3)
        self.assertEqual(result.pending_rows, 2)
        self.assertNotIn("当月零售价低于批发价", result.rows[0].anomaly_reasons)
        self.assertEqual(result.rows[0].review_status, "正常")
        self.assertIn("高端烟标记与价类不一致", result.rows[1].anomaly_reasons)
        self.assertIn("条码在文件内重复", result.rows[1].anomaly_reasons)
        self.assertIn("条码在文件内重复", result.rows[2].anomaly_reasons)

    def test_missing_required_column_rejected(self) -> None:
        header = HEADER[:6] + HEADER[7:]
        path = make_workbook(
            [
                price_row(
                    "上海烟草",
                    "熊猫",
                    6901028212526,
                    "超一类",
                    "是",
                    "是",
                    1000,
                    1200,
                    1190,
                    1150,
                )
            ],
            header=header,
        )
        with self.assertRaises(CleanError) as context:
            clean_price_file(path, path.name, "2026-11")
        self.assertIn("批发价", str(context.exception))

    def test_inspect_warns_when_filename_and_header_month_differ(self) -> None:
        path = make_workbook(
            [
                price_row(
                    "上海烟草",
                    "熊猫",
                    6901028212526,
                    "超一类",
                    "是",
                    "是",
                    1000,
                    1200,
                    1190,
                    1150,
                )
            ],
            filename="10月价格采集-中尧.xlsx",
        )
        info = inspect_price_file(
            path, path.name, "2026-12-07T02:47:04"
        )
        self.assertEqual(info["detected_month"], 10)
        self.assertEqual(info["column_month"], 11)
        self.assertEqual(info["suggested_month"], "2026-10")
        self.assertTrue(
            any("不一致" in warning for warning in info["warnings"])
        )


if __name__ == "__main__":
    unittest.main()
