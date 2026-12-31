from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from core.cleaner import CleanResult, CleanRow, clean_file
from core.storage import NotFoundError, Storage


def _make_row(
    row_no: int,
    code: str,
    name: str,
    *,
    inner_code: str = "",
    anomaly_reasons: str = "",
    review_status: str = "正常",
) -> CleanRow:
    return CleanRow(
        row_no=row_no,
        code=code,
        name=name,
        manufacturer="测试工业",
        brand="测试品牌",
        pack_barcode="6900000000001",
        carton_barcode="6900000000002",
        transfer_price=10.0,
        wholesale_price=12.0,
        retail_price=15.0,
        price_class="一类烟",
        anomaly_reasons=anomaly_reasons,
        review_status=review_status,
        inner_code=inner_code,
    )


def _create_product_xlsx(
    path: Path,
    headers: list[str],
    rows: list[list[object]],
) -> None:
    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for r in rows:
        ws.append(r)
    wb.save(path)
    wb.close()


class InnerCodeStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test.db"

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_seed_loaded_and_existing_products_backfilled_without_changing_status(
        self,
    ) -> None:
        # Create legacy DB without inner_code column or product_inner_codes table
        conn = sqlite3.connect(self.db_path)
        conn.executescript(
            """
            CREATE TABLE versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version_key TEXT NOT NULL UNIQUE,
                source_filename TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                total_rows INTEGER NOT NULL,
                normal_rows INTEGER NOT NULL,
                pending_rows INTEGER NOT NULL,
                cleared_rows INTEGER NOT NULL,
                manufacturer_count INTEGER NOT NULL
            );
            CREATE TABLE products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version_id INTEGER NOT NULL,
                row_no INTEGER NOT NULL,
                code TEXT NOT NULL DEFAULT '',
                name TEXT NOT NULL DEFAULT '',
                manufacturer TEXT NOT NULL DEFAULT '',
                brand TEXT NOT NULL DEFAULT '',
                pack_barcode TEXT NOT NULL DEFAULT '',
                carton_barcode TEXT NOT NULL DEFAULT '',
                transfer_price REAL,
                wholesale_price REAL,
                retail_price REAL,
                price_class TEXT NOT NULL DEFAULT '',
                anomaly_reasons TEXT NOT NULL DEFAULT '',
                review_status TEXT NOT NULL DEFAULT '正常',
                anomaly_cleared INTEGER NOT NULL DEFAULT 0,
                reviewed_at TEXT
            );
            INSERT INTO versions (version_key, source_filename, uploaded_at, total_rows, normal_rows, pending_rows, cleared_rows, manufacturer_count)
            VALUES ('20261201000000', 'legacy_20261201000000.xlsx', '2026-12-01 00:00:00', 2, 2, 0, 0, 1);
            INSERT INTO products (version_id, row_no, code, name, review_status, anomaly_reasons)
            VALUES
                (1, 2, '021053118', '黄山（青凇中支）89S硬盒', '正常', ''),
                (1, 3, '999999999', '历史无内码商品', '正常', '');
            """
        )
        conn.commit()
        conn.close()

        store = Storage(self.db_path)
        mapping = store.get_inner_code_map()
        self.assertEqual(len(mapping), 235)
        self.assertEqual(mapping["021053118"], "3413260522000000001")

        products = store.get_all_products(1)
        by_code = {p["code"]: p for p in products}
        self.assertEqual(by_code["021053118"]["inner_code"], "3413260522000000001")
        self.assertEqual(by_code["021053118"]["review_status"], "正常")
        self.assertEqual(by_code["999999999"]["inner_code"], "")
        self.assertEqual(by_code["999999999"]["review_status"], "正常")
        self.assertEqual(by_code["999999999"]["anomaly_reasons"], "")

    def test_new_version_import_auto_fills_or_flags_missing_inner_code(
        self,
    ) -> None:
        store = Storage(self.db_path)
        xlsx = Path(self.tmpdir.name) / "products_20261215120000.xlsx"
        headers = [
            "卷烟编码",
            "卷烟名称",
            "厂家简称",
            "品牌名称",
            "包条形码",
            "条条形码",
            "工商调拨价",
            "统一批发价",
            "建议零售价",
            "卷烟价类",
        ]
        _create_product_xlsx(
            xlsx,
            headers,
            [
                [
                    " 021053118 ",
                    "黄山（青凇中支）89S硬盒",
                    "安徽中烟",
                    "黄山",
                    "6901028123456",
                    "6901028123457",
                    100,
                    120,
                    150,
                    "一类烟",
                ],
                [
                    "888888888",
                    "全新无内码商品",
                    "安徽中烟",
                    "黄山",
                    "6901028123458",
                    "6901028123459",
                    100,
                    120,
                    150,
                    "一类烟",
                ],
            ],
        )
        cleaned = clean_file(xlsx)
        version = store.create_version(cleaned)
        self.assertEqual(version["total_rows"], 2)
        self.assertEqual(version["normal_rows"], 1)
        self.assertEqual(version["pending_rows"], 1)

        by_code = {p["code"]: p for p in store.get_all_products(version["id"])}
        self.assertEqual(by_code["021053118"]["inner_code"], "3413260522000000001")
        self.assertEqual(by_code["021053118"]["review_status"], "正常")
        self.assertEqual(by_code["888888888"]["inner_code"], "")
        self.assertEqual(by_code["888888888"]["review_status"], "待审核")
        self.assertIn("商品内码缺失", by_code["888888888"]["anomaly_reasons"])

    def test_new_version_import_with_inner_code_updates_mapping(self) -> None:
        store = Storage(self.db_path)
        result = CleanResult(
            version_key="20261216120000",
            source_filename="products_20261216120000.xlsx",
            rows=[
                _make_row(
                    2,
                    "777777777",
                    "新商品带内码",
                    inner_code="3413999900000000001",
                )
            ],
        )
        version = store.create_version(result)
        self.assertEqual(version["normal_rows"], 1)
        self.assertEqual(
            store.get_inner_code_map().get("777777777"),
            "3413999900000000001",
        )

    def test_update_product_inner_code_clears_and_restores_anomaly(self) -> None:
        store = Storage(self.db_path)
        result = CleanResult(
            version_key="20261217120000",
            source_filename="products_20261217120000.xlsx",
            rows=[
                _make_row(2, "666666666", "仅缺内码"),
                _make_row(
                    3,
                    "555555555",
                    "价格倒挂且缺内码",
                    anomaly_reasons="价格倒挂：工商调拨价>统一批发价",
                    review_status="待审核",
                ),
            ],
        )
        version = store.create_version(result)
        products = {p["code"]: p for p in store.get_all_products(version["id"])}
        p_only = products["666666666"]
        p_both = products["555555555"]

        # 补全仅缺内码 -> 自动恢复正常
        updated1 = store.update_product_inner_code(p_only["id"], "3413000000000000001")
        self.assertEqual(updated1["product"]["inner_code"], "3413000000000000001")
        self.assertEqual(updated1["product"]["review_status"], "正常")
        self.assertEqual(updated1["product"]["anomaly_reasons"], "")
        self.assertEqual(
            store.get_inner_code_map()["666666666"], "3413000000000000001"
        )

        # 补全同时有其他异常 -> 仅移除商品内码缺失，保持待审核
        updated2 = store.update_product_inner_code(p_both["id"], "3413000000000000002")
        self.assertEqual(updated2["product"]["review_status"], "待审核")
        self.assertEqual(
            updated2["product"]["anomaly_reasons"],
            "价格倒挂：工商调拨价>统一批发价",
        )

        # 清空已正常商品的内码 -> 重新报警待审核
        cleared = store.update_product_inner_code(p_only["id"], "   ")
        self.assertEqual(cleared["product"]["inner_code"], "")
        self.assertEqual(cleared["product"]["review_status"], "待审核")
        self.assertIn("商品内码缺失", cleared["product"]["anomaly_reasons"])

        with self.assertRaises(NotFoundError):
            store.update_product_inner_code(999999, "3413000000000000003")

    def test_import_inner_codes_from_template_skips_merged_note_row(self) -> None:
        store = Storage(self.db_path)
        version = store.create_version(
            CleanResult(
                version_key="20261218120000",
                source_filename="products_20261218120000.xlsx",
                rows=[_make_row(2, "444444444", "模板补录商品")],
            )
        )
        tpl = Path(self.tmpdir.name) / "template_upload.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.title = "积分卡积分设置"
        ws.merge_cells("A1:K1")
        ws["A1"] = "填写说明：商品编码、商品内码由系统生成"
        ws.append(["商品编码", "商品内码", "商品名称"])
        ws.append(["444444444", "3413444444444444444", "模板补录商品"])
        wb.save(tpl)
        wb.close()

        summary = store.import_inner_codes_from_xlsx(tpl, version_id=version["id"])
        self.assertEqual(summary["mapping_updated"], 1)
        self.assertEqual(summary["products_backfilled"], 1)
        self.assertEqual(summary["anomalies_cleared"], 1)

        p = store.get_all_products(version["id"])[0]
        self.assertEqual(p["inner_code"], "3413444444444444444")
        self.assertEqual(p["review_status"], "正常")
        self.assertEqual(p["anomaly_reasons"], "")

    def test_product_query_searches_and_sorts_by_inner_code(self) -> None:
        store = Storage(self.db_path)
        version = store.create_version(
            CleanResult(
                version_key="20261219120000",
                source_filename="products_20261219120000.xlsx",
                rows=[
                    _make_row(2, "100000001", "商品A", inner_code="3413000000000000099"),
                    _make_row(3, "100000002", "商品B", inner_code="3413000000000000011"),
                ],
            )
        )
        search_res = store.query_products(version["id"], search="000000011")
        self.assertEqual(search_res["total"], 1)
        self.assertEqual(search_res["items"][0]["code"], "100000002")

        sort_res = store.query_products(version["id"], sort="inner_code", order="asc")
        self.assertEqual(
            [item["code"] for item in sort_res["items"]],
            ["100000002", "100000001"],
        )

    def test_add_product_without_inner_code_flags_anomaly(self) -> None:
        store = Storage(self.db_path)
        version = store.create_version(
            CleanResult(
                version_key="20261220120000",
                source_filename="products_20261220120000.xlsx",
                rows=[_make_row(2, "021053118", "黄山（青凇中支）89S硬盒")],
            )
        )
        added = store.add_product(
            version["id"], {"code": "333333333", "name": "手动新增缺内码"}
        )
        self.assertEqual(added["product"]["inner_code"], "")
        self.assertEqual(added["product"]["review_status"], "待审核")
        self.assertIn("商品内码缺失", added["product"]["anomaly_reasons"])
