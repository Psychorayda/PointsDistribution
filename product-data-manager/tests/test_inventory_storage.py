from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from core.inventory_cleaner import clean_inventory_file
from core.inventory_storage import InventoryStorage
from core.storage import VersionExistsError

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


def build_file(rows: list[list]) -> Path:
    directory = tempfile.mkdtemp()
    path = Path(directory) / "库存查询.xlsx"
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


class InventoryStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.storage = InventoryStorage(self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _seed(self, date: str, rows: list[list]) -> dict:
        result = clean_inventory_file(build_file(rows), "库存查询.xlsx", date)
        return self.storage.create_version(result)

    def test_query_enrichment(self) -> None:
        self._seed(
            "2026-12-01",
            [
                stock_row("021000001", "云烟(紫)", 100),
                stock_row("021000002", "黄山硬盒", 50),
            ],
        )
        version = self._seed(
            "2026-12-08",
            [
                stock_row("021000001", "云烟(紫)", 120),
                stock_row("021000003", "玉溪软盒", 30),
            ],
        )

        data = self.storage.query_records(version["id"], sort="qty", order="desc")
        self.assertEqual(data["total"], 2)
        first, second = data["items"]
        self.assertEqual(first["code"], "021000001")
        self.assertEqual(first["rank"], 1)
        self.assertAlmostEqual(first["share_pct"], 80.0)
        self.assertEqual(first["prev_qty"], 100)
        self.assertAlmostEqual(first["delta"], 20)
        self.assertAlmostEqual(first["delta_pct"], 20.0)

        self.assertEqual(second["code"], "021000003")
        self.assertEqual(second["rank"], 2)
        self.assertTrue(second["is_new"])
        self.assertIsNone(second["prev_qty"])

    def test_summary_comparison(self) -> None:
        self._seed(
            "2026-12-01",
            [
                stock_row("021000001", "云烟(紫)", 100),
                stock_row("021000002", "黄山硬盒", 50),
            ],
        )
        version = self._seed(
            "2026-12-08",
            [
                stock_row("021000001", "云烟(紫)", 120),
                stock_row("021000003", "玉溪软盒", 30),
            ],
        )

        summary = self.storage.get_summary(version["id"])
        self.assertEqual(summary["prev_version_key"], "2026-12-01")
        self.assertAlmostEqual(summary["total_qty"], 150)
        self.assertAlmostEqual(summary["prev_total_qty"], 150)
        self.assertAlmostEqual(summary["delta_total"], 0)
        self.assertEqual(summary["new_sku_count"], 1)
        self.assertEqual(summary["removed_sku_count"], 1)
        self.assertEqual(summary["in_stock_count"], 2)

    def test_history(self) -> None:
        self._seed("2026-12-01", [stock_row("021000001", "云烟(紫)", 100)])
        self._seed("2026-12-08", [stock_row("021000001", "云烟(紫)", 120)])

        points = self.storage.get_history("021000001")
        self.assertEqual(len(points), 2)
        self.assertEqual(points[0]["version_key"], "2026-12-01")
        self.assertAlmostEqual(points[1]["qty"], 120)
        self.assertEqual(self.storage.get_history(""), [])

    def test_review_clear_and_restore(self) -> None:
        version = self._seed(
            "2026-12-08",
            [
                stock_row("123", "异常商品", 10),
                stock_row("021000001", "正常商品", 20),
            ],
        )
        self.assertEqual(version["pending_rows"], 1)

        pending = self.storage.query_records(version["id"], status="pending")
        record_id = pending["items"][0]["id"]

        cleared = self.storage.review_record(record_id, "clear")
        self.assertEqual(cleared["record"]["review_status"], "正常")
        self.assertEqual(cleared["version"]["pending_rows"], 0)
        self.assertEqual(cleared["version"]["cleared_rows"], 1)

        restored = self.storage.review_record(record_id, "restore")
        self.assertEqual(restored["record"]["review_status"], "待审核")
        self.assertEqual(restored["version"]["pending_rows"], 1)

    def test_duplicate_date_rejected(self) -> None:
        self._seed("2026-12-08", [stock_row("021000001", "云烟(紫)", 1)])
        result = clean_inventory_file(
            build_file([stock_row("021000001", "云烟(紫)", 2)]),
            "库存查询.xlsx",
            "2026-12-08",
        )
        with self.assertRaises(VersionExistsError):
            self.storage.create_version(result)


if __name__ == "__main__":
    unittest.main()
