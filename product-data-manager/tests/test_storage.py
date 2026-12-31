from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from core.cleaner import VALUABLE_FIELDS, clean_file
from core.storage import NotFoundError, Storage

HEADERS = [*VALUABLE_FIELDS, "建议零售价", "批发价", "购入价", "商品内码"]


def build_file(rows: list[list]) -> Path:
    directory = tempfile.mkdtemp()
    path = Path(directory) / "商品管理20261207160218.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(HEADERS)
    for row in rows:
        sheet.append(row)
    workbook.save(path)
    return path


def row(
    code: str,
    name: str,
    retail: float,
    transfer: float | None = None,
    wholesale: float | None = None,
) -> list:
    if transfer is None:
        transfer = round(retail * 0.6, 2)
    if wholesale is None:
        wholesale = round(retail * 0.87, 2)
    return [
        code,
        name,
        "上海烟草",
        "中南海",
        "6901028010764",
        "6901028010771",
        transfer,
        wholesale,
        retail,
        "一类烟",
        retail,
        wholesale,
        transfer,
        f"3416{code}",
    ]


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.storage = Storage(self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _seed(self, rows: list[list]) -> dict:
        result = clean_file(build_file(rows))
        return self.storage.create_version(result)

    def test_create_list_and_query(self) -> None:
        version = self._seed(
            [
                row("021001015", "中南海（冰耀中支）94S硬盒", 230),
                row("021001016", "钻石(硬红)", 80),
            ]
        )
        self.assertEqual(version["total_rows"], 2)
        self.assertEqual(version["pending_rows"], 0)
        self.assertEqual(len(self.storage.list_versions()), 1)

        found = self.storage.query_products(
            version["id"], search="钻石"
        )
        self.assertEqual(found["total"], 1)
        self.assertEqual(found["items"][0]["code"], "021001016")

        pending = self.storage.query_products(
            version["id"], status="pending"
        )
        self.assertEqual(pending["total"], 0)

    def test_review_clear_and_restore(self) -> None:
        version = self._seed(
            [
                row("021001015", "异常商品", 230, transfer=300, wholesale=200),
                row("021001016", "正常商品", 80),
            ]
        )
        self.assertEqual(version["pending_rows"], 1)

        pending = self.storage.query_products(
            version["id"], status="pending"
        )
        product_id = pending["items"][0]["id"]

        cleared = self.storage.review_product(product_id, "clear")
        self.assertEqual(cleared["product"]["review_status"], "正常")
        self.assertEqual(cleared["product"]["anomaly_cleared"], 1)
        self.assertEqual(cleared["version"]["pending_rows"], 0)
        self.assertEqual(cleared["version"]["cleared_rows"], 1)
        self.assertEqual(cleared["version"]["normal_rows"], 2)

        restored = self.storage.review_product(product_id, "restore")
        self.assertEqual(restored["product"]["review_status"], "待审核")
        self.assertEqual(restored["version"]["pending_rows"], 1)
        self.assertEqual(restored["version"]["cleared_rows"], 0)
        self.assertEqual(restored["version"]["normal_rows"], 1)

    def test_summary(self) -> None:
        version = self._seed(
            [
                row("021001015", "异常商品", 230, transfer=300, wholesale=200),
                row("021001016", "正常商品", 80),
            ]
        )
        summary = self.storage.get_summary(version["id"])
        self.assertEqual(summary["total_rows"], 2)
        self.assertEqual(summary["manufacturers"][0]["name"], "上海烟草")
        self.assertGreaterEqual(len(summary["reason_counts"]), 1)

    def test_batch_review_and_delete_records(self) -> None:
        version = self._seed(
            [
                row("021001015", "商品一", 230),
                row("021001016", "商品二", 80),
            ]
        )
        connection = sqlite3.connect(self.db_path)
        try:
            with connection:
                connection.execute(
                    """
                    UPDATE products
                    SET anomaly_reasons = '测试异常',
                        review_status = '待审核'
                    WHERE version_id = ?
                    """,
                    (version["id"],),
                )
        finally:
            connection.close()

        records = self.storage.get_all_products(version["id"])
        ids = [record["id"] for record in records]
        result = self.storage.batch_review(ids, "clear")
        self.assertEqual(result["updated"], 2)
        self.assertEqual(
            self.storage.get_version(version["id"])["pending_rows"], 0
        )

        restored = self.storage.batch_review(ids, "restore")
        self.assertEqual(restored["updated"], 2)
        self.assertEqual(
            self.storage.get_version(version["id"])["pending_rows"], 2
        )

        deleted = self.storage.delete_records([ids[0]])
        self.assertEqual(deleted["deleted"], 1)
        self.assertEqual(
            self.storage.get_version(version["id"])["total_rows"], 1
        )

    def test_delete_version_cascades(self) -> None:
        version = self._seed([row("021001015", "商品", 230)])
        self.storage.delete_version(version["id"])
        self.assertEqual(self.storage.list_versions(), [])
        with self.assertRaises(NotFoundError):
            self.storage.get_version(version["id"])


if __name__ == "__main__":
    unittest.main()
