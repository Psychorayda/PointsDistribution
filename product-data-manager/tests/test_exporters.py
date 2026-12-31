from __future__ import annotations

import unittest
from io import BytesIO

from openpyxl import load_workbook

from core.archive_exporter import build_archive_export
from core.customer_exporter import build_customer_export
from core.exporter import build_export
from core.incentive_point_exporter import build_incentive_point_export
from core.inventory_exporter import build_inventory_export
from core.point_estimate_exporter import build_point_estimate_export
from core.price_exporter import build_price_export
from core.product_point_exporter import build_product_point_export


def _headers(content: bytes, sheet_name: str) -> list[str]:
    workbook = load_workbook(BytesIO(content), read_only=True)
    sheet = workbook[sheet_name]
    values = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
    workbook.close()
    return list(values)


class ExporterHeaderTests(unittest.TestCase):
    def test_product_export_headers(self) -> None:
        content = build_export(
            {"version_key": "2026-11"},
            [
                {
                    "row_no": 2,
                    "code": "021001015",
                    "inner_code": "3413240426000004411",
                    "name": "测试烟",
                    "manufacturer": "测试工业",
                    "brand": "测试品牌",
                    "pack_barcode": "6900000000001",
                    "carton_barcode": "6900000000002",
                    "transfer_price": 10,
                    "wholesale_price": 12,
                    "retail_price": 15,
                    "price_class": "一类烟",
                    "tag": "",
                    "review_status": "正常",
                }
            ],
            [],
        )
        self.assertEqual(
            _headers(content, "清洗结果"),
            [
                "行号",
                "卷烟编码",
                "商品内码",
                "卷烟名称",
                "厂家简称",
                "品牌名称",
                "包条形码",
                "条条形码",
                "工商调拨价",
                "统一批发价",
                "建议零售价",
                "卷烟价类",
                "标签",
                "状态",
            ],
        )

    def test_archive_export_headers(self) -> None:
        content = build_archive_export(
            {"version_key": "2026-11"},
            [
                {
                    "row_no": 2,
                    "review_status": "正常",
                    "is_cloud_pos": "否",
                    "is_national_collection_point": "否",
                }
            ],
            [],
        )
        headers = _headers(content, "清洗结果")
        self.assertEqual(headers[0], "行号")
        self.assertIn("是否云POS户", headers)
        self.assertEqual(headers[-1], "状态")

    def test_customer_export_headers(self) -> None:
        content = build_customer_export(
            {"version_key": "2026-11"},
            [
                {
                    "row_no": 2,
                    "customer_code": "0613416000024",
                    "customer_name": "测试客户",
                    "market_dept": "测试市场部",
                    "manager_name": "张三",
                    "tier_text": "十档",
                    "point_tier": 2,
                    "point_range_label": "100-499",
                    "review_status": "正常",
                }
            ],
            [],
        )
        self.assertEqual(
            _headers(content, "清洗结果"),
            [
                "行号",
                "客户编码",
                "客户名称",
                "市场部",
                "客户经理",
                "档位",
                "积分档位",
                "积分区间",
                "累计获得积分",
                "累计使用积分",
                "累计过期积分",
                "当前可用积分",
                "即将过期积分",
                "状态",
            ],
        )

    def test_price_export_headers(self) -> None:
        content = build_price_export(
            {"version_key": "2026-11"},
            [
                {
                    "row_no": 2,
                    "manufacturer": "测试工业",
                    "name": "测试烟",
                    "barcode": "6900000000001",
                    "price_class": "一类烟",
                    "wholesale_price": 100,
                    "suggested_retail_price": 120,
                    "market_retail_price": 125,
                    "market_circulation_price": 110,
                    "retail_wholesale_diff": 25,
                    "circulation_wholesale_diff": 10,
                    "price_relation": "溢价",
                    "review_status": "正常",
                }
            ],
            [],
        )
        self.assertEqual(
            _headers(content, "清洗结果"),
            [
                "序号",
                "工业企业",
                "卷烟名称",
                "卷烟条码",
                "价类细分",
                "批发价",
                "建议零售价",
                "当月零售价",
                "当月流通价",
                "批零价差",
                "流通价差",
                "价格关系",
                "状态",
            ],
        )

    def test_inventory_export_headers_and_unit(self) -> None:
        row = {
            "row_no": 2,
            "code": "021001015",
            "name": "测试烟",
            "qty": 2,
            "rank": 1,
            "share_pct": 50,
            "has_prev": True,
            "prev_qty": 1,
            "delta": 1,
            "delta_pct": 100,
            "is_new": False,
            "review_status": "正常",
        }
        box_content = build_inventory_export(
            {"version_key": "2026-11"}, [row], [], unit="box"
        )
        self.assertEqual(
            _headers(box_content, "清洗结果"),
            [
                "序号",
                "卷烟编码",
                "卷烟名称",
                "总可用数（箱）",
                "排名",
                "占比",
                "上期库存（箱）",
                "变化量（箱）",
                "变化率",
                "状态",
            ],
        )
        carton_content = build_inventory_export(
            {"version_key": "2026-11"}, [row], [], unit="carton"
        )
        self.assertEqual(
            _headers(carton_content, "清洗结果")[3],
            "总可用数（条）",
        )
        workbook = load_workbook(BytesIO(carton_content), read_only=True)
        values = next(
            workbook["清洗结果"].iter_rows(min_row=2, max_row=2, values_only=True)
        )
        self.assertEqual(values[3], 500)
        workbook.close()

    def test_product_and_incentive_point_export_headers(self) -> None:
        entry = {
            "seq": 1,
            "name": "测试烟",
            "manufacturer": "测试工业",
            "price_class": "一类烟",
            "price_subclass": "超一类",
            "wholesale_price": 100,
            "spread": 10,
            "loss_points": 0,
            "base_points": 0,
            "spread_points": 10,
            "estimated_points": 10,
            "previous_points": 0,
            "current_points": 10,
            "priority": 1,
            "is_enabled": True,
            "is_manual": False,
        }
        nurture = build_product_point_export({}, None, [entry])
        self.assertEqual(
            _headers(nurture, "培育商品积分"),
            [
                "序号",
                "商品名称",
                "生产厂商",
                "价类",
                "价类细分",
                "批发价",
                "价差",
                "亏损积分",
                "基础积分",
                "测算积分",
                "上期积分",
                "本期积分",
                "优先级",
                "是否启用",
                "是否人工赋分",
            ],
        )
        incentive = build_incentive_point_export({}, None, [entry])
        self.assertEqual(
            _headers(incentive, "激励商品积分"),
            [
                "序号",
                "商品名称",
                "生产厂商",
                "价类",
                "价类细分",
                "批发价",
                "顺价价差",
                "顺价积分",
                "测算积分",
                "上期积分",
                "本期积分",
                "优先级",
                "是否启用",
                "是否人工赋分",
            ],
        )

    def test_point_estimate_export_sheets_and_headers(self) -> None:
        detail = {
            "name": "方案",
            "status": "draft",
            "cycle_label": "12月第1周",
            "cycle_start": "2026-12-01",
            "cycle_end": "2026-12-07",
            "products": [
                {
                    "id": 1,
                    "priority": 1,
                    "sort_order": 1,
                    "name": "测试烟",
                    "barcode": "6901028000001",
                    "manufacturer": "测试工业",
                    "points": 10,
                    "stock_box": 2.0,
                    "stock_carton": 500,
                    "target_box": 1.0,
                    "target_carton": 250,
                    "enabled": True,
                }
            ],
        }
        result = {
            "summary": {
                "total_demand_units": 375,
                "total_used_points": 3750,
            },
            "guard": {},
            "products": [
                {
                    "name": "测试烟",
                    "points": 10,
                    "demand_box": 1.5,
                    "demand_units": 375,
                    "target_box": 1.0,
                    "target_carton": 250,
                    "stock_box": 2.0,
                    "stock_carton": 500,
                    "target_achievement": 150.0,
                    "coverage_rate": 75.0,
                    "used_points": 3750,
                    "used_share": 50,
                    "standalone_demand_box": 2.0,
                    "standalone_demand_units": 500,
                    "caps": [10],
                }
            ],
            "tiers": [
                {
                    "seq": 1,
                    "label": "0-99",
                    "customer_count": 3,
                    "total_points": 100,
                    "avg_points": 33.33,
                    "total_demand_units": 30,
                    "total_used_points": 50,
                    "remaining_points": 50,
                    "usage_rate": 50,
                    "per_product": [{"policy_cumulative_points": 100}],
                }
            ],
            "warnings": [
                {
                    "level": "warning",
                    "type": "over_stock",
                    "message": "测试预警",
                }
            ],
        }
        content = build_point_estimate_export(detail, result, [])
        workbook = load_workbook(BytesIO(content), read_only=True)
        self.assertEqual(
            workbook.sheetnames,
            [
                "测算说明",
                "商品优先级与目标",
                "兑换上限矩阵",
                "商品明细",
                "积分段汇总",
                "客户明细",
                "异常与预警",
            ],
        )
        self.assertEqual(
            _headers(content, "商品明细"),
            [
                "商品名称",
                "预计需求（箱/条）",
                "目标（箱/条）",
                "库存（箱/条）",
                "预计占比目标%",
                "预计占比库存%",
                "使用积分",
                "使用占比",
                "单规格全仓需求（箱/条）",
            ],
        )
        self.assertEqual(
            _headers(content, "兑换上限矩阵"),
            [
                "积分段",
                "客户数",
                "测试烟",
                "当前总兑换上限（条/户）",
                "单户政策消耗积分",
                "全段预计兑换（条）",
                "全段预计消耗积分",
            ],
        )
        matrix_rows = list(workbook["兑换上限矩阵"].iter_rows(values_only=True))
        self.assertEqual(matrix_rows[1], ("0-99", 3, 10, 10, 100, 30, 50))
        self.assertEqual(matrix_rows[2][0], "预计消耗（箱）")
        self.assertEqual(matrix_rows[3][0], "目标消耗（箱）")
        self.assertEqual(matrix_rows[3][2], 1.0)
        self.assertEqual(
            _headers(content, "积分段汇总"),
            [
                "积分段",
                "客户数",
                "总积分",
                "户均",
                "已用积分",
                "剩余总积分",
                "使用率",
                "单户累计上限（政策）",
            ],
        )
        self.assertEqual(
            _headers(content, "异常与预警"),
            ["级别", "类型", "提示内容"],
        )
        workbook.close()

        selective = build_point_estimate_export(
            detail,
            result,
            None,
            selected_sheets=["matrix", "products"],
        )
        wb_selective = load_workbook(BytesIO(selective), read_only=True)
        self.assertEqual(wb_selective.sheetnames, ["兑换上限矩阵", "商品明细"])
        wb_selective.close()

        with self.assertRaises(ValueError):
            build_point_estimate_export(detail, result, None, selected_sheets=[])
        with self.assertRaises(ValueError):
            build_point_estimate_export(
                detail, result, None, selected_sheets=["invalid_panel"]
            )


if __name__ == "__main__":
    unittest.main()
