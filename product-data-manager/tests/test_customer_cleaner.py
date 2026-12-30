from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from core.cleaner import CleanError
from core.customer_cleaner import (
    CUSTOMER_FIELDS,
    clean_customer_file,
    parse_tier_value,
)


def make_customer_file(rows: list[list], headers: list[str] | None = None) -> Path:
    directory = tempfile.mkdtemp()
    path = Path(directory) / "客户积分查询（市）20261203182409.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(headers or list(CUSTOMER_FIELDS))
    for row in rows:
        sheet.append(row)
    workbook.save(path)
    return path


def valid_customer_row(
    code: str = "0613416052097",
    name: str = "测试客户甲",
    district: str = "谯城分局(营销部)",
    market: str = "谯城客户服务部",
    manager: str = "测试经理甲",
    tier: str = "三十档",
    business: str = "食杂店",
    earned: int = 8845,
    used: int = 2180,
    expired: int = 0,
    available: int = 6665,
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


class TierParseTests(unittest.TestCase):
    def test_tiers(self) -> None:
        cases = {
            "六档": 6,
            "十档": 10,
            "十一档": 11,
            "二十档": 20,
            "二十三档": 23,
            "三十档": 30,
        }
        for text, expected in cases.items():
            self.assertEqual(parse_tier_value(text), expected, text)

    def test_invalid_tiers(self) -> None:
        for text in ("", "档", "abc", "十十档"):
            self.assertIsNone(parse_tier_value(text), text)


class CustomerCleanTests(unittest.TestCase):
    def test_valid_rows(self) -> None:
        path = make_customer_file(
            [
                valid_customer_row(),
                valid_customer_row(code="0613416052098", name="测试客户乙"),
            ]
        )
        result = clean_customer_file(path)
        self.assertEqual(result.total_rows, 2)
        self.assertEqual(result.pending_rows, 0)
        self.assertEqual(result.rows[0].tier_value, 30)
        self.assertEqual(result.rows[0].available_points, 6665)
        self.assertEqual(result.district_count, 1)

    def test_legacy_12_digit_code_still_accepted(self) -> None:
        path = make_customer_file([valid_customer_row(code="341602120024")])
        result = clean_customer_file(path)
        self.assertEqual(result.pending_rows, 0)

    def test_code_length_must_be_12_or_13(self) -> None:
        for code in ("34160212002", "06134160520971"):
            path = make_customer_file([valid_customer_row(code=code)])
            result = clean_customer_file(path)
            self.assertIn("客户编码格式错误", result.rows[0].anomaly_reasons)

    def test_blank_rows_skipped(self) -> None:
        path = make_customer_file(
            [valid_customer_row(), [None] * 12, [None] * 12]
        )
        result = clean_customer_file(path)
        self.assertEqual(result.total_rows, 1)

    def test_missing_field_rejected(self) -> None:
        headers = [h for h in CUSTOMER_FIELDS if h != "即将过期积分"]
        path = make_customer_file([valid_customer_row()], headers=headers)
        with self.assertRaises(CleanError):
            clean_customer_file(path)

    def test_anomalies_flagged(self) -> None:
        bad = valid_customer_row(
            code="123",
            name="",
            tier="三十一档",
            earned=100,
            used=80,
            expired=0,
            available=10,
            expiring=20,
        )
        path = make_customer_file([bad, valid_customer_row()])
        result = clean_customer_file(path)
        row = result.rows[0]
        self.assertEqual(row.review_status, "待审核")
        self.assertIn("客户编码格式错误", row.anomaly_reasons)
        self.assertIn("客户名称为空", row.anomaly_reasons)
        self.assertIn("档位不在 1–30 范围", row.anomaly_reasons)
        self.assertIn("积分勾稽不平", row.anomaly_reasons)
        self.assertIn("即将过期积分>当前可用积分", row.anomaly_reasons)
        self.assertEqual(row.tier_value, 31)
        self.assertEqual(result.pending_rows, 1)

    def test_negative_and_non_integer_points(self) -> None:
        bad = valid_customer_row(
            earned=100.5,
            used=-1,
            expired=0,
            available=101,
        )
        path = make_customer_file([bad])
        result = clean_customer_file(path)
        reasons = result.rows[0].anomaly_reasons
        self.assertIn("累计获得积分不是整数", reasons)
        self.assertIn("累计使用积分为负数", reasons)

    def test_duplicate_customer_code(self) -> None:
        path = make_customer_file(
            [
                valid_customer_row(),
                valid_customer_row(name="同编码客户"),
            ]
        )
        result = clean_customer_file(path)
        self.assertEqual(result.pending_rows, 2)
        self.assertIn("客户编码在文件内重复", result.rows[0].anomaly_reasons)


if __name__ == "__main__":
    unittest.main()
