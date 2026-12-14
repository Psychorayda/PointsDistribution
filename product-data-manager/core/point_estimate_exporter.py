from __future__ import annotations

from io import BytesIO
from typing import Any, Iterable

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11, name="Microsoft YaHei")
BODY_FONT = Font(size=10, name="Microsoft YaHei")


def _header_row(worksheet, headers: list[str]) -> None:
    cells = []
    for header in headers:
        cell = WriteOnlyCell(worksheet, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
        cells.append(cell)
    worksheet.append(cells)


def _set_widths(worksheet, widths: list[int]) -> None:
    for index, width in enumerate(widths, start=1):
        worksheet.column_dimensions[get_column_letter(index)].width = width


def _append_body(worksheet, values: list[Any]) -> None:
    cells = []
    for value in values:
        cell = WriteOnlyCell(worksheet, value=value)
        cell.font = BODY_FONT
        cells.append(cell)
    worksheet.append(cells)


def build_point_estimate_export(
    detail: dict[str, Any],
    result: dict[str, Any],
    customer_details: Iterable[dict[str, Any]] | None = None,
) -> bytes:
    workbook = Workbook(write_only=True)
    summary = result.get("summary") or {}
    guard = result.get("guard") or detail.get("guard") or {}
    products = result.get("products") or []
    tiers = result.get("tiers") or []

    # 1. 测算说明
    sheet = workbook.create_sheet("测算说明")
    _header_row(sheet, ["项目", "内容"])
    _set_widths(sheet, [24, 80])
    info_rows = [
        ("方案名称", detail.get("name", "")),
        ("方案状态", "已定稿" if detail.get("status") == "confirmed" else "草稿"),
        ("周期", f"{detail.get('cycle_label', '')}（{detail.get('cycle_start', '')} ~ {detail.get('cycle_end', '')}）"),
        ("客户积分版本", detail.get("customer_version_key", "")),
        ("商品库存版本", detail.get("inventory_version_key", "") or "缺失"),
        ("激励期", f"{detail.get('incentive_version_key', '')} / {detail.get('incentive_period_date', '')}"),
        ("积分区间方案", detail.get("point_range_plan_date", "")),
        ("商品主数据版本", detail.get("product_version_key", "")),
        ("保底保留率", f"{float(guard.get('retention_ratio') or 0) * 100:.2f}%"),
        ("每段最少保留条数", guard.get("min_units", 0)),
        ("客户数", summary.get("customer_count", 0)),
        ("当前可用积分合计", summary.get("total_points", 0)),
        ("预计使用积分", summary.get("total_used_points", 0)),
        ("积分使用率", f"{summary.get('usage_rate', 0):.2f}%"),
        ("剩余积分", summary.get("remaining_points", 0)),
        ("预计兑换合计（条）", summary.get("total_demand_units", 0)),
        ("预计兑换合计（箱）", summary.get("total_demand_box", 0)),
        ("库存合计（箱）", summary.get("total_stock_box", 0)),
        ("目标合计（箱）", summary.get("total_target_box", 0)),
        ("供需差（箱）", summary.get("gap_to_stock_box", 0)),
        ("数据源说明", detail.get("source_note", "")),
    ]
    for key, value in info_rows:
        _append_body(sheet, [key, value])

    # 2. 商品汇总
    sheet = workbook.create_sheet("商品汇总")
    headers = [
        "优先级",
        "商品名称",
        "条码",
        "库存编码",
        "本期积分（分值）",
        "库存（箱）",
        "库存（条）",
        "目标（箱）",
        "目标（条）",
        "预计需求（条）",
        "预计需求（箱）",
        "与目标差（条）",
        "与目标差（箱）",
        "目标达成率%",
        "与库存差（箱）",
        "库存覆盖率%",
        "使用积分",
        "使用积分占比%",
        "单商品独立需求（条）",
        "匹配状态",
    ]
    _header_row(sheet, headers)
    _set_widths(sheet, [8, 32, 16, 12, 14, 12, 12, 12, 12, 14, 14, 14, 14, 12, 14, 12, 14, 14, 18, 12])
    for product in products:
        _append_body(
            sheet,
            [
                product.get("priority_rank"),
                product.get("name"),
                product.get("barcode"),
                product.get("inventory_code"),
                product.get("points"),
                product.get("stock_box"),
                product.get("stock_carton"),
                product.get("target_box"),
                product.get("target_carton"),
                product.get("demand_units"),
                product.get("demand_box"),
                product.get("gap_target_units"),
                product.get("gap_target_box"),
                product.get("target_achievement"),
                product.get("gap_stock_box"),
                product.get("coverage_rate"),
                product.get("used_points"),
                product.get("used_share"),
                product.get("standalone_demand_units"),
                product.get("match_status"),
            ],
        )

    # 3. 积分段汇总
    sheet = workbook.create_sheet("积分段汇总")
    headers = [
        "积分段",
        "下限",
        "上限",
        "客户数",
        "总积分",
        "户均积分",
        "预计需求（条）",
        "预计需求（箱）",
        "预计使用积分",
        "剩余总积分",
        "使用率%",
        "剩余占比%",
        "末位初始可兑潜力（条）",
        "末位剩余可兑潜力（条）",
        "末位保底要求（条）",
        "末位保留率%",
        "末位保底状态",
        "末位实际兑换（条）",
    ]
    _header_row(sheet, headers)
    _set_widths(sheet, [16, 8, 10, 10, 14, 12, 14, 14, 14, 14, 10, 10, 18, 18, 16, 14, 14, 16])
    for tier in tiers:
        _append_body(
            sheet,
            [
                tier.get("label"),
                tier.get("lower"),
                tier.get("upper") if tier.get("upper") is not None else "开放",
                tier.get("customer_count"),
                tier.get("total_points"),
                tier.get("avg_points"),
                tier.get("total_demand_units"),
                tier.get("total_demand_box"),
                tier.get("total_used_points"),
                tier.get("remaining_points"),
                tier.get("usage_rate"),
                tier.get("remaining_ratio"),
                tier.get("last_base_potential"),
                tier.get("last_before_potential"),
                tier.get("last_guard_required"),
                tier.get("last_retention_rate"),
                "达标" if tier.get("last_guard_ok") else "不足",
                tier.get("last_actual_units"),
            ],
        )

    # 4. 上限矩阵
    sheet = workbook.create_sheet("上限矩阵")
    headers = ["积分段", "下限", "上限", "客户数"]
    for product in products:
        headers.append(f"{product.get('name')}（上限/户）")
    _header_row(sheet, headers)
    _set_widths(sheet, [16, 8, 10, 10] + [18] * len(products))
    for tier in tiers:
        values = [
            tier.get("label"),
            tier.get("lower"),
            tier.get("upper") if tier.get("upper") is not None else "开放",
            tier.get("customer_count"),
        ]
        for index, product in enumerate(products):
            caps = product.get("caps") or []
            values.append(caps[index] if index < len(caps) else 0)
        _append_body(sheet, values)
    _append_body(
        sheet,
        ["预计需求（条）", "", "", ""] + [product.get("demand_units") for product in products],
    )
    _append_body(
        sheet,
        ["预计需求（箱）", "", "", ""] + [product.get("demand_box") for product in products],
    )
    _append_body(
        sheet,
        ["库存（箱）", "", "", ""] + [product.get("stock_box") for product in products],
    )
    _append_body(
        sheet,
        ["目标（箱）", "", "", ""] + [product.get("target_box") for product in products],
    )

    # 5. 单户政策积分
    sheet = workbook.create_sheet("单户政策积分")
    headers = ["积分段", "客户数"]
    for product in products:
        headers.append(f"{product.get('name')}_单户单品使用积分")
        headers.append(f"{product.get('name')}_单户累计使用积分")
    _header_row(sheet, headers)
    _set_widths(sheet, [16, 10] + [22] * (len(products) * 2))
    for tier in tiers:
        values = [tier.get("label"), tier.get("customer_count")]
        per_product = tier.get("per_product") or []
        for index in range(len(products)):
            entry = per_product[index] if index < len(per_product) else {}
            values.append(entry.get("policy_points", 0))
            values.append(entry.get("policy_cumulative_points", 0))
        _append_body(sheet, values)

    # 6. 客户明细
    sheet = workbook.create_sheet("客户明细")
    headers = [
        "客户编码",
        "客户名称",
        "所属区县",
        "档位",
        "当前可用积分",
        "积分段",
    ]
    for product in products:
        name = product.get("name")
        headers.extend(
            [
                f"{name}_理论量",
                f"{name}_设置上限",
                f"{name}_实际量",
                f"{name}_使用积分",
                f"{name}_剩余积分",
            ]
        )
    headers.extend(["合计使用积分", "最终剩余积分", "使用率%"])
    _header_row(sheet, headers)
    _set_widths(sheet, [16, 26, 12, 10, 14, 14] + [14] * (len(products) * 5) + [16, 16, 10])
    if customer_details is not None:
        for row in customer_details:
            values = [
                row.get("customer_code"),
                row.get("customer_name"),
                row.get("district"),
                row.get("tier_text"),
                row.get("available_points"),
                row.get("tier_label"),
            ]
            steps = row.get("steps") or []
            for index in range(len(products)):
                step = steps[index] if index < len(steps) else {}
                values.extend(
                    [
                        step.get("theoretical", 0),
                        step.get("cap", 0),
                        step.get("actual", 0),
                        step.get("used", 0),
                        step.get("remaining", 0),
                    ]
                )
            values.extend(
                [
                    row.get("total_used", 0),
                    row.get("final_remaining", 0),
                    row.get("usage_rate", 0),
                ]
            )
            _append_body(sheet, values)

    # 7. 预警清单
    sheet = workbook.create_sheet("预警清单")
    _header_row(sheet, ["级别", "类型", "商品/积分段", "内容"])
    _set_widths(sheet, [10, 18, 20, 90])
    for warning in result.get("warnings") or []:
        _append_body(
            sheet,
            [
                warning.get("level"),
                warning.get("type"),
                warning.get("product_id") or warning.get("tier_seq") or "",
                warning.get("message"),
            ],
        )

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
