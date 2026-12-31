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


from .point_estimate_engine import product_order_key

EXPORT_SHEET_DEFS: tuple[tuple[str, str], ...] = (
    ("summary", "测算说明"),
    ("priorities", "商品优先级与目标"),
    ("matrix", "兑换上限矩阵"),
    ("products", "商品明细"),
    ("tiers", "积分段汇总"),
    ("customers", "客户明细"),
    ("warnings", "异常与预警"),
)
EXPORT_SHEET_LABELS: dict[str, str] = dict(EXPORT_SHEET_DEFS)
ALL_EXPORT_SHEETS: tuple[str, ...] = tuple(key for key, _ in EXPORT_SHEET_DEFS)


def parse_export_sheets(sheets_param: str | None) -> list[str]:
    if sheets_param is None or not str(sheets_param).strip():
        return list(ALL_EXPORT_SHEETS)
    raw = [token.strip() for token in str(sheets_param).split(",") if token.strip()]
    if not raw:
        raise ValueError("请至少选择一个导出面板")
    invalid = [token for token in raw if token not in EXPORT_SHEET_LABELS]
    if invalid:
        raise ValueError(f"不支持的导出面板：{', '.join(invalid)}")
    requested = set(raw)
    return [key for key in ALL_EXPORT_SHEETS if key in requested]


def build_point_estimate_export(
    detail: dict,
    result: dict,
    customer_details: Iterable[dict] | None = None,
    selected_sheets: Iterable[str] | None = None,
) -> bytes:
    if selected_sheets is None:
        chosen = list(ALL_EXPORT_SHEETS)
    else:
        raw = [str(item).strip() for item in selected_sheets if str(item).strip()]
        invalid = [item for item in raw if item not in EXPORT_SHEET_LABELS]
        if invalid:
            raise ValueError(f"不支持的导出面板：{', '.join(invalid)}")
        requested = set(raw)
        chosen = [key for key in ALL_EXPORT_SHEETS if key in requested]
        if not chosen:
            raise ValueError("请至少选择一个导出面板")

    wb = Workbook(write_only=True)
    s = result.get("summary") or {}
    guard = result.get("guard") or detail.get("guard") or {}
    products = result.get("products") or []
    tiers = result.get("tiers") or []

    if "summary" in chosen:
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

    if "priorities" in chosen:
        ws = wb.create_sheet("商品优先级与目标")
        headers = [
            "优先级",
            "商品名称",
            "卷烟条码",
            "工业企业",
            "本期分值（分/条）",
            "当前库存（箱）",
            "当前库存（条）",
            "目标消耗（箱）",
            "目标消耗（条）",
            "参与状态",
        ]
        _header(ws, headers)
        _widths(ws, [10, 28, 18, 22, 16, 16, 16, 16, 16, 12])
        source_products = detail.get("products")
        if source_products is None:
            source_products = products
        ordered_products = sorted(list(source_products), key=product_order_key)
        for idx, p in enumerate(ordered_products, 1):
            _row(
                ws,
                [
                    idx,
                    p.get("name") or "",
                    p.get("barcode") or "—",
                    p.get("manufacturer") or "—",
                    int(p.get("points") or 0),
                    round(float(p.get("stock_box") or 0), 3),
                    round(float(p.get("stock_carton") or 0)),
                    round(float(p.get("target_box") or 0), 3),
                    round(float(p.get("target_carton") or 0)),
                    "已启用" if p.get("enabled", True) else "已停用",
                ],
            )

    if "matrix" in chosen:
        ws = wb.create_sheet("兑换上限矩阵")
        _header(
            ws,
            ["积分段", "客户数"]
            + [p.get("name") for p in products]
            + [
                "当前总兑换上限（条/户）",
                "单户政策消耗积分",
                "全段预计兑换（条）",
                "全段预计消耗积分",
            ],
        )
        _widths(ws, [16, 10] + [18] * len(products) + [22, 18, 18, 18])
        for t in tiers:
            cells = []
            policy_points = 0
            has_points = False
            idx = t.get("seq", 1) - 1
            for p in products:
                caps = p.get("caps") or [0] * len(tiers)
                cap_val = int(caps[idx]) if 0 <= idx < len(caps) else 0
                cells.append(cap_val)
                if p.get("points") is not None:
                    has_points = True
                    policy_points += cap_val * int(p.get("points") or 0)
            if not has_points:
                per = t.get("per_product") or []
                policy_points = (
                    int(per[-1].get("policy_cumulative_points") or 0)
                    if per
                    else 0
                )
            _row(
                ws,
                [
                    t.get("label"),
                    t.get("customer_count"),
                    *cells,
                    sum(cells),
                    policy_points,
                    t.get("total_demand_units", 0),
                    t.get("total_used_points", 0),
                ],
            )
        total_demand_units = s.get(
            "total_demand_units",
            sum(int(p.get("demand_units") or 0) for p in products),
        )
        total_used_points = s.get(
            "total_used_points",
            sum(int(p.get("used_points") or 0) for p in products),
        )
        total_target_units = round(
            sum(float(p.get("target_carton") or 0) for p in products)
        )
        _row(
            ws,
            ["预计消耗（箱）", ""]
            + [p.get("demand_box") for p in products]
            + ["", "", total_demand_units, total_used_points],
        )
        _row(
            ws,
            ["目标消耗（箱）", ""]
            + [round(float(p.get("target_box") or 0), 3) for p in products]
            + ["", "", total_target_units, ""],
        )

    if "products" in chosen:
        ws = wb.create_sheet("商品明细")
        headers = [
            "商品名称",
            "预计需求（箱/条）",
            "目标（箱/条）",
            "库存（箱/条）",
            "预计占比目标%",
            "预计占比库存%",
            "使用积分",
            "使用占比",
            "单规格全仓需求（箱/条）",
        ]
        _header(ws, headers)
        _widths(ws, [30, 22, 22, 22, 14, 14, 14, 12, 24])
        total_demand_units = 0
        total_demand_box = 0.0
        total_target_box = 0.0
        total_target_carton = 0.0
        total_stock_box = 0.0
        total_stock_carton = 0.0
        total_used_points = 0
        for p in products:
            demand_units = int(p.get("demand_units") or 0)
            demand_box = float(p.get("demand_box") or 0)
            target_box = float(p.get("target_box") or 0)
            target_carton = float(p.get("target_carton") or 0)
            stock_box = float(p.get("stock_box") or 0)
            stock_carton = float(p.get("stock_carton") or 0)
            used_points = int(p.get("used_points") or 0)
            total_demand_units += demand_units
            total_demand_box += demand_box
            total_target_box += target_box
            total_target_carton += target_carton
            total_stock_box += stock_box
            total_stock_carton += stock_carton
            total_used_points += used_points
            target_ratio = p.get("target_achievement")
            if target_ratio is None and target_carton > 0:
                target_ratio = round(demand_units / target_carton * 100, 2)
            stock_ratio = p.get("coverage_rate")
            if stock_ratio is None and stock_carton > 0:
                stock_ratio = round(demand_units / stock_carton * 100, 2)
            _row(
                ws,
                [
                    p.get("name"),
                    f"{_fmt_box(demand_box)} 箱 / {_fmt_points(demand_units)} 条",
                    f"{_fmt_box(target_box)} 箱 / {_fmt_points(round(target_carton))} 条",
                    f"{_fmt_box(stock_box)} 箱 / {_fmt_points(round(stock_carton))} 条",
                    _fmt_share(target_ratio),
                    _fmt_share(stock_ratio),
                    _fmt_points(used_points),
                    _fmt_share(p.get("used_share")),
                    f"{_fmt_box(p.get('standalone_demand_box'))} 箱 / {_fmt_points(p.get('standalone_demand_units'))} 条",
                ],
            )
        if products:
            sum_target_ratio = (
                round(total_demand_units / total_target_carton * 100, 2)
                if total_target_carton > 0
                else None
            )
            sum_stock_ratio = (
                round(total_demand_units / total_stock_carton * 100, 2)
                if total_stock_carton > 0
                else None
            )
            _row(
                ws,
                [
                    "合计",
                    f"{_fmt_box(total_demand_box)} 箱 / {_fmt_points(total_demand_units)} 条",
                    f"{_fmt_box(total_target_box)} 箱 / {_fmt_points(round(total_target_carton))} 条",
                    f"{_fmt_box(total_stock_box)} 箱 / {_fmt_points(round(total_stock_carton))} 条",
                    _fmt_share(sum_target_ratio),
                    _fmt_share(sum_stock_ratio),
                    _fmt_points(total_used_points),
                    _fmt_share(100.0 if total_used_points else 0.0),
                    "—",
                ],
            )

    if "tiers" in chosen:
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

    if "customers" in chosen:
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

    if "warnings" in chosen:
        ws = wb.create_sheet("异常与预警")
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
