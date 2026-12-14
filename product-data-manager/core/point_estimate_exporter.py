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


def _widths(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _row(ws, values):
    cells = []
    for v in values:
        c = WriteOnlyCell(ws, value=v)
        c.font = BODY_FONT
        cells.append(c)
    ws.append(cells)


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

    ws = wb.create_sheet("商品汇总")
    headers = ["优先级", "商品名称", "条码", "库存编码", "本期积分", "库存（箱）", "库存（条）", "目标（箱）", "目标（条）", "预计需求（条）", "预计需求（箱）", "与目标差（条）", "与目标差（箱）", "目标达成率%", "与库存差（箱）", "库存覆盖率%", "使用积分", "使用占比%", "独立需求（条）", "匹配状态"]
    _header(ws, headers)
    _widths(ws, [8, 32, 16, 12, 10, 12, 12, 12, 12, 14, 14, 14, 14, 12, 14, 12, 14, 12, 16, 12])
    for p in products:
        _row(ws, [p.get("priority_rank"), p.get("name"), p.get("barcode"), p.get("inventory_code"), p.get("points"), p.get("stock_box"), p.get("stock_carton"), p.get("target_box"), p.get("target_carton"), p.get("demand_units"), p.get("demand_box"), p.get("gap_target_units"), p.get("gap_target_box"), p.get("target_achievement"), p.get("gap_stock_box"), p.get("coverage_rate"), p.get("used_points"), p.get("used_share"), p.get("standalone_demand_units"), p.get("match_status")])

    ws = wb.create_sheet("积分段汇总")
    headers = ["积分段", "下限", "上限", "客户数", "总积分", "户均积分", "预计需求（条）", "预计需求（箱）", "预计使用积分", "剩余总积分", "使用率%", "剩余占比%", "末位初始潜力", "末位剩余潜力", "保底要求", "末位保留率%", "保底状态", "末位实际兑换"]
    _header(ws, headers)
    _widths(ws, [16, 8, 10, 10, 14, 12, 14, 14, 14, 14, 10, 10, 16, 16, 14, 14, 12, 14])
    for t in tiers:
        _row(ws, [t.get("label"), t.get("lower"), t.get("upper") if t.get("upper") is not None else "开放", t.get("customer_count"), t.get("total_points"), t.get("avg_points"), t.get("total_demand_units"), t.get("total_demand_box"), t.get("total_used_points"), t.get("remaining_points"), t.get("usage_rate"), t.get("remaining_ratio"), t.get("last_base_potential"), t.get("last_before_potential"), t.get("last_guard_required"), t.get("last_retention_rate"), "达标" if t.get("last_guard_ok") else "不足", t.get("last_actual_units")])

    ws = wb.create_sheet("上限矩阵")
    _header(ws, ["积分段", "下限", "上限", "客户数"] + [f"{p.get('name')}（上限/户）" for p in products])
    _widths(ws, [16, 8, 10, 10] + [18] * len(products))
    for t in tiers:
        caps_cells = []
        for p in products:
            caps = p.get("caps") or [0] * len(tiers)
            caps_cells.append(caps[t.get("seq", 1) - 1] if t.get("seq", 1) - 1 < len(caps) else 0)
        _row(ws, [t.get("label"), t.get("lower"), t.get("upper") if t.get("upper") is not None else "开放", t.get("customer_count"), *caps_cells])
    _row(ws, ["预计需求（箱）", "", "", ""] + [p.get("demand_box") for p in products])

    ws = wb.create_sheet("单户政策积分")
    headers = ["积分段", "客户数"]
    for p in products:
        headers += [f"{p.get('name')}_单户单品使用积分", f"{p.get('name')}_单户累计使用积分"]
    _header(ws, headers)
    _widths(ws, [16, 10] + [22] * (len(products) * 2))
    for t in tiers:
        vals = [t.get("label"), t.get("customer_count")]
        per = t.get("per_product") or []
        for i in range(len(products)):
            e = per[i] if i < len(per) else {}
            vals += [e.get("policy_points", 0), e.get("policy_cumulative_points", 0)]
        _row(ws, vals)

    ws = wb.create_sheet("客户明细")
    headers = ["客户编码", "客户名称", "所属区县", "档位", "当前可用积分", "积分段"]
    for p in products:
        n = p.get("name")
        headers += [f"{n}_理论量", f"{n}_设置上限", f"{n}_实际量", f"{n}_使用积分", f"{n}_剩余积分"]
    headers += ["合计使用积分", "最终剩余积分", "使用率%"]
    _header(ws, headers)
    _widths(ws, [16, 26, 12, 10, 14, 14] + [14] * (len(products) * 5) + [16, 16, 10])
    if customer_details is not None:
        for row in customer_details:
            vals = [row.get("customer_code"), row.get("customer_name"), row.get("district"), row.get("tier_text"), row.get("available_points"), row.get("tier_label")]
            steps = row.get("steps") or []
            for i in range(len(products)):
                st = steps[i] if i < len(steps) else {}
                vals += [st.get("theoretical", 0), st.get("cap", 0), st.get("actual", 0), st.get("used", 0), st.get("remaining", 0)]
            vals += [row.get("total_used", 0), row.get("final_remaining", 0), row.get("usage_rate", 0)]
            _row(ws, vals)

    ws = wb.create_sheet("预警清单")
    _header(ws, ["级别", "类型", "商品/积分段", "内容"])
    _widths(ws, [10, 18, 20, 90])
    for w in result.get("warnings") or []:
        _row(ws, [w.get("level"), w.get("type"), w.get("product_id") or w.get("tier_seq") or "", w.get("message")])

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
