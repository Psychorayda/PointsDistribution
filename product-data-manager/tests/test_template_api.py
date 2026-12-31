from __future__ import annotations

import importlib
import os
import shutil
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException
from openpyxl import load_workbook

REAL_DB = Path(__file__).resolve().parent.parent / "data" / "app.db"


class TemplateApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls.tmpdir.name) / "app.db"
        shutil.copy2(REAL_DB, cls.db_path)
        cls.prev_env = os.environ.get("PDM_DB")
        os.environ["PDM_DB"] = str(cls.db_path)
        import app as app_module

        cls.app = importlib.reload(app_module)

    @classmethod
    def tearDownClass(cls) -> None:
        if cls.prev_env is None:
            os.environ.pop("PDM_DB", None)
        else:
            os.environ["PDM_DB"] = cls.prev_env
        cls.tmpdir.cleanup()

    def test_update_product_inner_code_api(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            self.app.update_product_inner_code(
                999999, self.app.InnerCodePayload(inner_code="123")
            )
        self.assertEqual(ctx.exception.status_code, 404)

        versions = self.app.store.list_versions()
        product = self.app.store.get_all_products(versions[0]["id"])[0]
        res = self.app.update_product_inner_code(
            product["id"], self.app.InnerCodePayload(inner_code="3413999999999999999")
        )
        self.assertEqual(res["product"]["inner_code"], "3413999999999999999")
        # restore
        self.app.update_product_inner_code(
            product["id"],
            self.app.InnerCodePayload(inner_code=product.get("inner_code") or ""),
        )

    def test_product_points_preview_and_template_export(self) -> None:
        versions = self.app.product_point_store.list_versions()
        self.assertTrue(versions)
        vid = int(versions[0]["id"])

        preview = self.app.export_product_point_preview(vid)
        self.assertEqual(preview["default_card_code"], "AHJFK3416")
        self.assertEqual(preview["default_card_name"], "徽韵香积分卡")
        self.assertGreater(preview["eligible_count"], 0)

        resp = self.app.export_product_point_version(
            vid, mode="template", card_code="TEST01", card_name="测试积分卡"
        )
        self.assertEqual(resp.status_code, 200)
        wb = load_workbook(BytesIO(resp.body))
        try:
            self.assertEqual(wb.sheetnames, ["积分卡积分设置"])
            ws = wb["积分卡积分设置"]
            self.assertEqual(ws.max_row, 2 + preview["eligible_count"])
            self.assertEqual(ws.cell(3, 4).value, "TEST01")
            self.assertEqual(ws.cell(3, 5).value, "测试积分卡")
        finally:
            wb.close()

        with self.assertRaises(HTTPException) as ctx:
            self.app.export_product_point_version(vid, mode="invalid")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_point_estimate_preview_and_consume_template_export(self) -> None:
        import sqlite3

        conn = sqlite3.connect(self.db_path)
        row = conn.execute(
            "SELECT id FROM point_estimate_scenarios ORDER BY id DESC LIMIT 1"
        ).fetchone()
        conn.close()
        self.assertIsNotNone(row)
        sid = int(row[0])

        preview = self.app.export_point_estimate_template_preview(sid)
        self.assertGreater(preview["enabled_product_count"], 0)
        self.assertGreater(len(preview["tiers"]), 0)

        resp = self.app.export_point_estimate_scenario(
            sid, sheets=None, mode="consume_template"
        )
        self.assertEqual(resp.status_code, 200)
        wb = load_workbook(BytesIO(resp.body))
        try:
            self.assertEqual(
                wb.sheetnames, ["单户兑换上限", "单条消耗积分及总量上限"]
            )
            ws1 = wb["单户兑换上限"]
            ws2 = wb["单条消耗积分及总量上限"]
            self.assertEqual(
                ws1.max_row,
                3 + preview["enabled_product_count"] * len(preview["tiers"]),
            )
            self.assertEqual(ws2.max_row, 2 + preview["enabled_product_count"])
            # Ensure no "不限量"
            for r in range(4, ws1.max_row + 1):
                for c in range(7, 37):
                    self.assertIsInstance(ws1.cell(r, c).value, int)
        finally:
            wb.close()
