from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.price_cleaner import PriceCleanResult, PriceRow
from core.price_storage import PriceStorage
from core.storage import NotFoundError, VersionExistsError


def make_row(
    row_no: int,
    manufacturer: str,
    name: str,
    barcode: str,
    price_class: str,
    wholesale: float,
    suggested: float,
    retail: float,
    circulation: float,
    anomaly: str = "",
    status: str = "正常",
    high_end: str = "否",
    high_price: str = "否",
) -> PriceRow:
    return PriceRow(
        row_no=row_no,
        manufacturer=manufacturer,
        name=name,
        barcode=barcode,
        price_class=price_class,
        is_high_end=high_end,
        is_high_price=high_price,
        wholesale_price=wholesale,
        suggested_retail_price=suggested,
        market_retail_price=retail,
        market_circulation_price=circulation,
        anomaly_reasons=anomaly,
        review_status=status,
    )


def make_result(version_key: str, rows: list[PriceRow]) -> PriceCleanResult:
    return PriceCleanResult(
        version_key=version_key,
        source_filename=f"{version_key}价格采集.xlsx",
        rows=rows,
        warnings=[],
        column_month=int(version_key.split("-")[1]),
    )


def standard_rows() -> list[PriceRow]:
    return [
        make_row(
            2,
            "上海烟草",
            "熊猫（典藏中支）硬盒",
            "6901028212526",
            "超一类",
            1000,
            1200,
            1190,
            1150,
            high_end="是",
            high_price="是",
        ),
        make_row(
            3,
            "浙江中烟",
            "利群(休闲细支)硬盒",
            "6901028216708",
            "超一类",
            848,
            1000,
            880,
            845,
            high_end="是",
            high_price="是",
        ),
        make_row(
            4,
            "安徽中烟",
            "测试烟",
            "6901028219999",
            "普一类",
            200,
            210,
            190,
            180,
            anomaly="建议零售价低于批发价",
            status="待审核",
        ),
    ]


class PriceStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = Path(tempfile.mkdtemp())
        self.storage = PriceStorage(self.directory / "price.db")
        self.version = self.storage.create_version(
            make_result("2026-11", standard_rows())
        )

    def test_create_version_and_summary(self) -> None:
        self.assertEqual(self.version["version_key"], "2026-11")
        self.assertEqual(self.version["total_rows"], 3)
        self.assertEqual(self.version["normal_rows"], 2)
        self.assertEqual(self.version["pending_rows"], 1)
        self.assertEqual(self.version["sku_count"], 3)
        self.assertEqual(self.version["manufacturer_count"], 3)
        self.assertEqual(self.version["price_class_count"], 2)
        self.assertEqual(self.version["inversion_count"], 2)
        self.assertEqual(self.version["premium_count"], 1)
        self.assertEqual(self.version["flat_count"], 0)

        summary = self.storage.get_summary(self.version["id"])
        self.assertEqual(len(summary["manufacturers"]), 3)
        self.assertEqual(
            {item["name"] for item in summary["price_classes"]},
            {"超一类", "普一类"},
        )
        self.assertEqual(
            summary["reason_counts"][0]["reason"], "建议零售价低于批发价"
        )
        self.assertAlmostEqual(
            summary["avg_retail_wholesale_diff"], 70.67, places=2
        )

    def test_retired_retail_rule_is_cleaned_on_startup(self) -> None:
        connection = sqlite3.connect(self.directory / "price.db")
        try:
            with connection:
                connection.execute(
                    """
                    UPDATE price_records
                    SET anomaly_reasons = '当月零售价低于批发价',
                        review_status = '待审核'
                    WHERE row_no = 4
                    """
                )
        finally:
            connection.close()

        PriceStorage(self.directory / "price.db")
        data = self.storage.query_records(self.version["id"])
        target = next(item for item in data["items"] if item["row_no"] == 4)
        self.assertEqual(target["anomaly_reasons"], "")
        self.assertEqual(target["review_status"], "正常")

    def test_query_filters_and_sorting(self) -> None:
        version_id = self.version["id"]

        data = self.storage.query_records(version_id, search="熊猫")
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["items"][0]["barcode"], "6901028212526")

        data = self.storage.query_records(
            version_id, manufacturer="浙江中烟"
        )
        self.assertEqual(data["total"], 1)

        data = self.storage.query_records(version_id, price_class="超一类")
        self.assertEqual(data["total"], 2)

        data = self.storage.query_records(version_id, relation="inversion")
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["items"][0]["price_relation"], "倒挂")

        data = self.storage.query_records(version_id, relation="premium")
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["items"][0]["price_relation"], "溢价")

        data = self.storage.query_records(version_id, status="pending")
        self.assertEqual(data["total"], 1)

        data = self.storage.query_records(
            version_id, sort="wholesale_price", order="desc", page_size=1
        )
        self.assertEqual(data["total"], 3)
        self.assertEqual(len(data["items"]), 1)
        self.assertEqual(data["items"][0]["barcode"], "6901028212526")

    def test_history_and_review(self) -> None:
        other = self.storage.create_version(
            make_result(
                "2026-12",
                [
                    make_row(
                        2,
                        "上海烟草",
                        "熊猫（典藏中支）硬盒",
                        "6901028212526",
                        "超一类",
                        1000,
                        1200,
                        1200,
                        1180,
                        high_end="是",
                        high_price="是",
                    )
                ],
            )
        )
        self.assertNotEqual(other["version_key"], self.version["version_key"])

        points = self.storage.get_history("6901028212526")
        self.assertEqual(len(points), 2)
        self.assertEqual(points[0]["version_key"], "2026-11")
        self.assertEqual(points[1]["version_key"], "2026-12")

        records = self.storage.get_all_records(self.version["id"])
        pending = next(row for row in records if row["review_status"] == "待审核")
        cleared = self.storage.review_record(pending["id"], "clear")
        self.assertEqual(cleared["version"]["pending_rows"], 0)
        self.assertEqual(cleared["record"]["review_status"], "正常")

        restored = self.storage.review_record(pending["id"], "restore")
        self.assertEqual(restored["version"]["pending_rows"], 1)
        self.assertEqual(restored["record"]["review_status"], "待审核")

    def test_duplicate_version_rejected(self) -> None:
        with self.assertRaises(VersionExistsError):
            self.storage.create_version(
                make_result("2026-11", standard_rows())
            )

    def test_delete_version(self) -> None:
        self.storage.delete_version(self.version["id"])
        with self.assertRaises(NotFoundError):
            self.storage.get_version(self.version["id"])


if __name__ == "__main__":
    unittest.main()
