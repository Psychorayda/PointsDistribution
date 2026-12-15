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


def _header(ws, headers):
    cells = []
    for h in headers:
        c = WriteOnlyCell(ws, value=h)
        c.fill = HEADER_FILL
        c.font = HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cells.append(c)
    ws.append(cells)


def _row(ws, values):
    cells = []
    for v in values:
        c = WriteOnlyCell(ws, value=v)
        c.font = BODY_FONT
        cells.append(c)
    ws.append(cells)


def _widths(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _fmt_points(value: Any) -> str:
    try:
        return f"{int(round(float(value or 0))):,}"
    except (TypeError, ValueError):
        return str(value or 0)


def _fmt_box(value: Any) -> str:
    if value is None or value == "":
        return "—"
    try:
        return f"{float(value):,.3f}"
    except (TypeError, ValueError):
        return str(value)


def _fmt_signed_box(value: Any) -> str:
    if value is None or value == "":
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{'+' if number > 0 else ''}{_fmt_box(number)}"


def _fmt_signed_units(value: Any) -> str:
    try:
        number = round(float(value or 0))
    except (TypeError, ValueError):
        number = 0
    return f"{'+' if number > 0 else ''}{_fmt_points(number)}"


def _fmt_share(value: Any) -> str:
    if value is None or value == "":
        return "—"
    try:
        return f"{float(value):.1f}%"
    except (TypeError, ValueError):
        return str(value)


def build_point_estimate_export(detail: dict, result: dict, customer_details: Iterable[dict] | None = None) -> bytes:
    wb = Workbook(write_only=True)
    s = result.get("summary") or {}
    guard = result.get("guard") or detail.get("guard") or {}
    products = result.get("products") or []
    tiers = result.get("tiers") or []

    ws = wb.create_sheet("测算说明")
    _header(ws, ["项目", "内容"])
    _widths(ws, [24, 80])
    for k, v in [
        ("方案名称", detail.get("name", "")),
        ("方案状态", "已定稿" if detail.get("status") == "confirmed" else "草稿"),
        ("周期", f"{detail.get('cycle_label','')}（{detail.get('cycle_start','')} ~ {detail.get('cycle_end','')}）"),
        ("客户积分版本", detail.get("customer_version_key", "")),
        ("商品库存版本", detail.get("inventory_version_key", "")),
        ("激励期", f"{detail.get('incentive_version_key','')} / {detail.get('incentive_period_date','')}"),
        ("积分区间方案", detail.get("point_range_plan_date", "")),
        ("保底保留率", f"{float(guard.get('retention_ratio') or 0)*100:.2f}%"),
        ("每段最少保留条数", guard.get("min_units", 0)),
        ("客户数", s.get("customer_count", 0)),
        ("当前可用积分", s.get("total_points", 0)),
        ("预计使用积分", s.get("total_used_points", 0)),
        ("使用率%", s.get("usage_rate", 0)),
        ("剩余积分", s.get("remaining_points", 0)),
        ("预计兑换（条）", s.get("total_demand_units", 0)),
        ("预计兑换（箱）", s.get("total_demand_box", 0)),
        ("库存（箱）", s.get("total_stock_box", 0)),
        ("目标（箱）", s.get("total_target_box", 0)),
        ("供需差（箱）", s.get("gap_to_stock_box", 0)),
        ("数据源说明", detail.get("source_note", "")),
    ]:
        _row(ws, [k, v])

    ws = wb.create_sheet("商品明细")
    headers = [
        "商品名称",
        "预计需求（箱/条）",
        "与目标差（箱/条）",
        "与库存差（箱/条）",
        "使用积分",
        "使用占比",
        "独立需求（箱/条）",
    ]
    _header(ws, headers)
    _widths(ws, [32, 24, 24, 24, 14, 12, 24])
    for p in products:
        stock_gap_units = (
            float(p.get("demand_units") or 0)
            - float(p.get("stock_carton") or 0)
        )
        _row(
            ws,
            [
                p.get("name"),
                f"{_fmt_box(p.get('demand_box'))} 箱 / {_fmt_points(p.get('demand_units'))} 条",
                f"{_fmt_signed_box(p.get('gap_target_box'))} 箱 / {_fmt_signed_units(p.get('gap_target_units'))} 条",
                f"{_fmt_signed_box(p.get('gap_stock_box'))} 箱 / {_fmt_signed_units(stock_gap_units)} 条",
                _fmt_points(p.get("used_points")),
                _fmt_share(p.get("used_share")),
                f"{_fmt_box(p.get('standalone_demand_box'))} 箱 / {_fmt_points(p.get('standalone_demand_units'))} 条",
            ],
        )

    ws = wb.create_sheet("积分段汇总")
    headers = [
        "积分段",
        "客户数",
        "总积分",
        "户均",
        "已用积分",
        "剩余总积分",
        "使用率",
        "单户累计上限（政策）",
    ]
    _header(ws, headers)
    _widths(ws, [16, 10, 14, 12, 14, 14, 10, 22])
    for t in tiers:
        per = t.get("per_product") or []
        last = per[-1] if per else {}
        _row(
            ws,
            [
                t.get("label"),
                t.get("customer_count"),
                t.get("total_points"),
                t.get("avg_points"),
                t.get("total_used_points"),
                t.get("remaining_points"),
                _fmt_share(t.get("usage_rate")),
                last.get("policy_cumulative_points", 0),
            ],
        )

    ws = wb.create_sheet("上限矩阵")
    _header(
        ws,
        ["积分段", "客户数"] + [p.get("name") for p in products],
    )
    _widths(ws, [16, 10] + [18] * len(products))
    for t in tiers:
        cells = []
        for p in products:
            caps = p.get("caps") or [0] * len(tiers)
            idx = t.get("seq", 1) - 1
            cells.append(caps[idx] if idx < len(caps) else 0)
        _row(
            ws,
            [t.get("label"), t.get("customer_count"), *cells],
        )
    _row(
        ws,
        ["预计消耗（箱）", ""]
        + [p.get("demand_box") for p in products],
    )

    ws = wb.create_sheet("客户明细")
    headers = [
        "客户编码",
        "客户名称",
        "区县",
        "档位",
        "积分段",
        "当前积分",
        "合计使用",
        "最终剩余",
        "使用率",
    ]
    for p in products:
        n = p.get("name")
        headers += [
            f"{n}_理论量",
            f"{n}_设置上限",
            f"{n}_实际量",
            f"{n}_使用积分",
            f"{n}_剩余积分",
        ]
    _header(ws, headers)
    _widths(ws, [16, 26, 12, 10, 14, 14, 16, 16, 10] + [14] * (len(products) * 5))
    if customer_details is not None:
        for row in customer_details:
            vals = [
                row.get("customer_code"),
                row.get("customer_name"),
                row.get("district"),
                row.get("tier_text"),
                row.get("tier_label"),
                row.get("available_points"),
                row.get("total_used"),
                row.get("final_remaining"),
                _fmt_share(row.get("usage_rate")),
            ]
            steps = row.get("steps") or []
            for i in range(len(products)):
                st = steps[i] if i < len(steps) else {}
                vals += [
                    st.get("theoretical", 0),
                    st.get("cap", 0),
                    st.get("actual", 0),
                    st.get("used", 0),
                    st.get("remaining", 0),
                ]
            _row(ws, vals)

    ws = wb.create_sheet("预警清单")
    _header(ws, ["级别", "类型", "提示内容"])
    _widths(ws, [10, 18, 90])
    level_labels = {"danger": "严重", "warning": "警告", "info": "提示"}
    for w in result.get("warnings") or []:
        _row(
            ws,
            [
                level_labels.get(w.get("level"), w.get("level") or "提示"),
                w.get("type"),
                w.get("message"),
            ],
        )
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
