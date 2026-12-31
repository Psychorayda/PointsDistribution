from __future__ import annotations

import unittest
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from core.template_exporter import (
    DEFAULT_CARD_CODE,
    DEFAULT_CARD_NAME,
    build_consume_activity_template_export,
    build_points_earn_template_export,
    format_consume_tiers,
    preview_consume_activity_export,
    preview_points_earn_export,
)

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "core" / "templates"


class TemplateExporterTests(unittest.TestCase):
    def test_format_consume_tiers_matches_different_boundaries(self) -> None:
        self.assertEqual(
            format_consume_tiers([0]),
            [{"code": "1", "label": "0"}],
        )
        self.assertEqual(
            format_consume_tiers([0, 50, 200, 1000, 3000]),
            [
                {"code": "1", "label": "0-50"},
                {"code": "2", "label": "50-200"},
                {"code": "3", "label": "200-1000"},
                {"code": "4", "label": "1000-3000"},
                {"code": "5", "label": "3000"},
            ],
        )

    def test_points_earn_template_preserves_exact_structure_and_filters_rows(
        self,
    ) -> None:
        products = [
            {
                "code": "021053118",
                "inner_code": "3413260522000000001",
                "name": "黄山（青凇中支）89S硬盒",
                "pack_barcode": "6901028111111",
                "carton_barcode": "6901028111112",
            },
            {
                "code": "999999999",
                "inner_code": "",
                "name": "缺内码商品",
                "pack_barcode": "6901028222221",
                "carton_barcode": "6901028222222",
            },
        ]
        entries = [
            {
                "seq": 1,
                "barcode": "6901028111112",
                "name": "黄山（青凇中支）89S硬盒",
                "is_enabled": 1,
                "current_points": 12.5,
            },
            {
                "seq": 2,
                "barcode": "6901028222222",
                "name": "缺内码商品",
                "is_enabled": 1,
                "current_points": 5,
            },
            {
                "seq": 3,
                "barcode": "6901028111112",
                "name": "零分启用商品",
                "is_enabled": 1,
                "current_points": 0,
            },
            {
                "seq": 4,
                "barcode": "6901028111112",
                "name": "未启用有分商品",
                "is_enabled": 0,
                "current_points": 20,
            },
        ]

        preview = preview_points_earn_export(entries, products, {})
        self.assertEqual(preview["default_card_code"], DEFAULT_CARD_CODE)
        self.assertEqual(preview["default_card_name"], DEFAULT_CARD_NAME)
        self.assertEqual(preview["eligible_count"], 2)
        self.assertEqual(len(preview["missing_inner_code_items"]), 1)
        self.assertEqual(preview["missing_inner_code_items"][0]["code"], "999999999")

        # Custom card code/name
        raw_bytes = build_points_earn_template_export(
            entries, products, {}, card_code="CARD001", card_name="测试卡"
        )
        tpl_wb = load_workbook(TEMPLATES_DIR / "points_earn_template.xlsx")
        out_wb = load_workbook(BytesIO(raw_bytes))
        try:
            self.assertEqual(out_wb.sheetnames, tpl_wb.sheetnames)
            ws_tpl = tpl_wb["积分卡积分设置"]
            ws_out = out_wb["积分卡积分设置"]
            self.assertEqual(
                sorted(str(r) for r in ws_out.merged_cells.ranges),
                sorted(str(r) for r in ws_tpl.merged_cells.ranges),
            )
            self.assertEqual(ws_out["A1"].value, ws_tpl["A1"].value)
            for c in range(1, 7):
                self.assertEqual(ws_out.cell(2, c).value, ws_tpl.cell(2, c).value)
            self.assertEqual(ws_out.max_row, 4)  # 2 header rows + 2 eligible rows

            self.assertEqual(ws_out.cell(3, 1).value, "021053118")
            self.assertEqual(ws_out.cell(3, 2).value, "3413260522000000001")
            self.assertEqual(ws_out.cell(3, 3).value, "黄山（青凇中支）89S硬盒")
            self.assertEqual(ws_out.cell(3, 4).value, "CARD001")
            self.assertEqual(ws_out.cell(3, 5).value, "测试卡")
            self.assertEqual(ws_out.cell(3, 6).value, 12.5)
            self.assertEqual(ws_out.cell(3, 1).number_format, "@")
            self.assertEqual(ws_out.cell(3, 2).number_format, "@")

            # Missing inner code left blank (None)
            self.assertEqual(ws_out.cell(4, 1).value, "999999999")
            self.assertIsNone(ws_out.cell(4, 2).value)
        finally:
            tpl_wb.close()
            out_wb.close()

        # Blank card code/name falls back to defaults
        default_bytes = build_points_earn_template_export(
            entries, products, {}, card_code="   ", card_name=""
        )
        wb_def = load_workbook(BytesIO(default_bytes))
        try:
            ws_def = wb_def["积分卡积分设置"]
            self.assertEqual(ws_def.cell(3, 4).value, DEFAULT_CARD_CODE)
            self.assertEqual(ws_def.cell(3, 5).value, DEFAULT_CARD_NAME)
        finally:
            wb_def.close()

    def test_consume_activity_template_dynamic_tiers_and_no_unlimited(
        self,
    ) -> None:
        products = [
            {
                "code": "021053118",
                "inner_code": "3413260522000000001",
                "name": "黄山（青凇中支）89S硬盒",
                "pack_barcode": "6901028111111",
                "carton_barcode": "6901028111112",
            },
            {
                "code": "888888888",
                "inner_code": "",
                "name": "无内码测算商品",
                "pack_barcode": "6901028333331",
                "carton_barcode": "6901028333332",
            },
        ]
        detail = {
            "boundaries": [0, 10, 100, 5000],
            "products": [
                {
                    "id": 1,
                    "seq": 1,
                    "priority": 1,
                    "name": "黄山（青凇中支）89S硬盒",
                    "barcode": "6901028111112",
                    "inventory_code": "021053118",
                    "points": 15,
                    "target_carton": 100.2,
                    "enabled": True,
                    "caps": [1, 2, 0],  # 4th tier missing -> defaults to 0
                },
                {
                    "id": 2,
                    "seq": 2,
                    "priority": 2,
                    "name": "无内码测算商品",
                    "barcode": "6901028333332",
                    "inventory_code": "888888888",
                    "points": 8,
                    "target_carton": 50.0,
                    "enabled": True,
                    "caps": [0, 0, 3, 5],
                },
                {
                    "id": 3,
                    "seq": 3,
                    "priority": 3,
                    "name": "停用商品",
                    "barcode": "6901028999999",
                    "inventory_code": "021000000",
                    "points": 5,
                    "target_carton": 10,
                    "enabled": False,
                    "caps": [1, 1, 1, 1],
                },
            ],
        }

        preview = preview_consume_activity_export(detail, products, {})
        self.assertEqual(preview["enabled_product_count"], 2)
        self.assertEqual(len(preview["tiers"]), 4)
        self.assertEqual(len(preview["missing_inner_code_items"]), 1)

        raw_bytes = build_consume_activity_template_export(detail, products, {})
        tpl_wb = load_workbook(TEMPLATES_DIR / "consume_activity_template.xlsx")
        out_wb = load_workbook(BytesIO(raw_bytes))
        try:
            self.assertEqual(out_wb.sheetnames, tpl_wb.sheetnames)
            ws1_tpl = tpl_wb["单户兑换上限"]
            ws1 = out_wb["单户兑换上限"]
            self.assertEqual(
                sorted(str(r) for r in ws1.merged_cells.ranges),
                sorted(str(r) for r in ws1_tpl.merged_cells.ranges),
            )
            self.assertEqual(ws1["A1"].value, ws1_tpl["A1"].value)
            self.assertEqual(ws1["G2"].value, ws1_tpl["G2"].value)
            self.assertEqual(ws1["AJ3"].value, ws1_tpl["AJ3"].value)
            # 3 header rows + 2 enabled products * 4 tiers = 11 rows
            self.assertEqual(ws1.max_row, 11)

            labels = [ws1.cell(r, 6).value for r in range(4, 8)]
            codes = [ws1.cell(r, 5).value for r in range(4, 8)]
            self.assertEqual(codes, ["1", "2", "3", "4"])
            self.assertEqual(labels, ["0-10", "10-100", "100-5000", "5000"])

            # Verify no "不限量" and 0 stays 0 across all 30 tier columns (G=7..AJ=36)
            for r in range(4, 12):
                for c in range(7, 37):
                    val = ws1.cell(r, c).value
                    self.assertIsInstance(val, int)
                    self.assertNotEqual(val, "不限量")

            # Product 1 row 4 (tier 1): cap=1; row 7 (tier 4, missing cap): cap=0
            self.assertEqual(ws1.cell(4, 7).value, 1)
            self.assertEqual(ws1.cell(4, 36).value, 1)
            self.assertEqual(ws1.cell(7, 7).value, 0)
            self.assertEqual(ws1.cell(7, 36).value, 0)

            # Product 2 missing inner_code left blank
            self.assertEqual(ws1.cell(8, 2).value, "888888888")
            self.assertIsNone(ws1.cell(8, 3).value)

            # Sheet 2
            ws2_tpl = tpl_wb["单条消耗积分及总量上限"]
            ws2 = out_wb["单条消耗积分及总量上限"]
            self.assertEqual(
                sorted(str(r) for r in ws2.merged_cells.ranges),
                sorted(str(r) for r in ws2_tpl.merged_cells.ranges),
            )
            self.assertEqual(ws2["A1"].value, ws2_tpl["A1"].value)
            self.assertEqual(ws2.max_row, 4)  # 2 header rows + 2 enabled products
            self.assertEqual(ws2.cell(3, 1).value, 1)
            self.assertEqual(ws2.cell(3, 2).value, "021053118")
            self.assertEqual(ws2.cell(3, 3).value, "3413260522000000001")
            self.assertEqual(ws2.cell(3, 5).value, 15)
            self.assertEqual(ws2.cell(3, 6).value, 101)  # ceil(100.2)
            self.assertEqual(ws2.cell(4, 1).value, 2)
            self.assertIsNone(ws2.cell(4, 3).value)
            self.assertEqual(ws2.cell(4, 6).value, 50)
        finally:
            tpl_wb.close()
            out_wb.close()
