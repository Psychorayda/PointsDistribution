from __future__ import annotations

import json
import unittest
from pathlib import Path

from openpyxl import load_workbook

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "core" / "templates"


class TemplateAssetsTests(unittest.TestCase):
    def test_seed_json_contains_235_mappings(self) -> None:
        seed_path = TEMPLATES_DIR / "product_inner_codes_seed.json"
        self.assertTrue(seed_path.exists())
        data = json.loads(seed_path.read_text(encoding="utf-8"))
        self.assertEqual(len(data), 235)
        self.assertEqual(data.get("021053118"), "3413260522000000001")
        for code, inner in data.items():
            self.assertTrue(code.strip())
            self.assertTrue(inner.strip())

    def test_points_earn_template_structure(self) -> None:
        path = TEMPLATES_DIR / "points_earn_template.xlsx"
        self.assertTrue(path.exists())
        wb = load_workbook(path)
        try:
            self.assertEqual(wb.sheetnames, ["积分卡积分设置"])
            ws = wb["积分卡积分设置"]
            merges = {str(r) for r in ws.merged_cells.ranges}
            self.assertIn("A1:K1", merges)
            self.assertEqual(ws.max_row, 2)
            headers = [ws.cell(2, c).value for c in range(1, 7)]
            self.assertEqual(
                headers,
                [
                    "商品编码",
                    "商品内码",
                    "商品名称",
                    "积分卡编码",
                    "积分卡名称",
                    "订购1条增加积分(分/条)",
                ],
            )
            self.assertIn("填写说明：", str(ws.cell(1, 1).value or ""))
        finally:
            wb.close()

    def test_consume_activity_template_structure(self) -> None:
        path = TEMPLATES_DIR / "consume_activity_template.xlsx"
        self.assertTrue(path.exists())
        wb = load_workbook(path)
        try:
            self.assertEqual(
                wb.sheetnames, ["单户兑换上限", "单条消耗积分及总量上限"]
            )
            ws1 = wb["单户兑换上限"]
            merges1 = {str(r) for r in ws1.merged_cells.ranges}
            for ref in ("A1:F1", "A2:A3", "B2:B3", "C2:C3", "D2:D3", "E2:E3", "F2:F3"):
                self.assertIn(ref, merges1)
            self.assertEqual(ws1.max_row, 3)
            self.assertEqual(ws1["G2"].value, "00000000000000000000000000000030")
            self.assertEqual(ws1["AJ2"].value, "00000000000000000000000000000001")
            self.assertEqual(ws1["G3"].value, "三十档")
            self.assertEqual(ws1["AJ3"].value, "一档")

            ws2 = wb["单条消耗积分及总量上限"]
            merges2 = {str(r) for r in ws2.merged_cells.ranges}
            self.assertIn("A1:J1", merges2)
            self.assertEqual(ws2.max_row, 2)
            headers2 = [ws2.cell(2, c).value for c in range(1, 7)]
            self.assertEqual(
                headers2,
                [
                    "序号",
                    "商品编码",
                    "商品内码",
                    "商品名称",
                    "消耗积分（分/条）",
                    "总量上限",
                ],
            )
        finally:
            wb.close()
