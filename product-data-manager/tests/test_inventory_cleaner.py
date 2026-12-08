from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from core.cleaner import CleanError
from core.inventory_cleaner import (
    clean_inventory_file,
    normalize_snapshot_date,
)

HEADER_ROW_1 = [
    "卷烟编码",
    "卷烟名称",
    "合计",
    None,
    None,
    "亳州业务库",
    None,
    None,
]
HEADER_ROW_2 = [
    None,
    None,
    "总可用数（箱）",
    "总冻结数（箱）",
    "总库存数（箱）",
    "总可用数（箱）",
    "总冻结数（箱）",
    "总库存数（箱）",
]


def make_workbook(rows: list[list]) -> Path:
    directory = tempfile.mkdtemp()
    path = Path(directory) / "库存查询 (29).xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(HEADER_ROW_1)
    sheet.append(HEADER_ROW_2)
    for row in rows:
        sheet.append(row)
    workbook.save(path)
    return path


def stock_row(code: str, name: str, qty: float) -> list:
    return [code, name, qty, 0, qty, qty, 0, qty]


class NormalizeDateTests(unittest.TestCase):
    def test_accepts_date_and_compact(self) -> None:
        self.assertEqual(normalize_snapshot_date("2026-12-08"), "2026-12-08")
        self.assertEqual(normalize_snapshot_date("20261208"), "2026-12-08")

    def test_rejects_invalid(self) -> None:
        with self.assertRaises(CleanError):
            normalize_snapshot_date("2026-13-08")
        with self.assertRaises(CleanError):
            normalize_snapshot_date("")


class CleanInventoryTests(unittest.TestCase):
    def test_reads_bozhou_available_column_and_skips_total(self) -> None:
        path = make_workbook(
            [
                stock_row("021186007", "云烟(紫)", 935.996),
                stock_row("021053028", "黄山硬盒", 734.228),
                ["合计", "", 1670.224, 0, 1670.224, 1670.224, 0, 1670.224],
            ]
        )
        result = clean_inventory_file(path, "库存查询 (29).xlsx", "2026-12-08")
        self.assertEqual(result.version_key, "2026-12-08")
        self.assertEqual(result.total_rows, 2)
        self.assertEqual(result.pending_rows, 0)
        self.assertAlmostEqual(result.total_qty, 1670.224)
        self.assertEqual(result.rows[0].code, "021186007")
        self.assertAlmostEqual(result.rows[0].qty, 935.996)

    def test_missing_warehouse_group_rejected(self) -> None:
        directory = tempfile.mkdtemp()
        path = Path(directory) / "库存查询.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["卷烟编码", "卷烟名称", "合计", None, None, "其他库"])
        sheet.append([None, None, "总可用数（箱）", "总冻结数（箱）", "总库存数（箱）", "总可用数（箱）"])
        sheet.append(stock_row("021186007", "云烟(紫)", 1.0))
        workbook.save(path)
        with self.assertRaises(CleanError):
            clean_inventory_file(path, "库存查询.xlsx", "2026-12-08")

    def test_row_anomalies_flagged(self) -> None:
        path = make_workbook(
            [
                stock_row("123", "", -5),
                stock_row("021186007", "云烟(紫)", 10),
            ]
        )
        result = clean_inventory_file(path, "库存查询.xlsx", "2026-12-08")
        bad = result.rows[0]
        self.assertEqual(bad.review_status, "待审核")
        self.assertIn("编码格式错误", bad.anomaly_reasons)
        self.assertIn("名称为空", bad.anomaly_reasons)
        self.assertIn("总可用数为负数", bad.anomaly_reasons)
        self.assertEqual(result.pending_rows, 1)

    def test_duplicate_codes_flagged(self) -> None:
        path = make_workbook(
            [
                stock_row("021186007", "云烟(紫)", 1),
                stock_row("021186007", "云烟(紫)重复", 2),
            ]
        )
        result = clean_inventory_file(path, "库存查询.xlsx", "2026-12-08")
        self.assertEqual(result.pending_rows, 2)
        self.assertIn("编码在文件内重复", result.rows[0].anomaly_reasons)


if __name__ == "__main__":
    unittest.main()
