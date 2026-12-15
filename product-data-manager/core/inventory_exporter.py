from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11, name="Microsoft YaHei")
BODY_FONT = Font(size=10, name="Microsoft YaHei")
THIN = Side(style="thin", color="D9E2EC")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

CARTONS_PER_BOX = 250

COLUMN_WIDTHS = {
    "序号": 9,
    "原行号": 9,
    "卷烟编码": 14,
    "卷烟名称": 34,
    "总可用数（箱）": 14,
    "总可用数（条）": 14,
    "排名": 8,
    "占比": 10,
    "上期库存（箱）": 14,
    "上期库存（条）": 14,
    "变化量（箱）": 14,
    "变化量（条）": 14,
    "变化率": 10,
    "状态": 10,
    "异常原因": 42,
}

TEXT_COLUMNS = {"卷烟编码"}
QTY_COLUMNS = {"总可用数（箱）", "总可用数（条）", "上期库存（箱）", "上期库存（条）", "变化量（箱）", "变化量（条）"}
PERCENT_COLUMNS = {"占比", "变化率"}


def _status(row: dict[str, Any]) -> str:
    status = row.get("review_status") or "正常"
    if status in ("待审核", "缺失"):
        return status
    return "正常"


def _unit_headers(unit: str) -> list[str]:
    label = "条" if unit == "carton" else "箱"
    return [
        "序号",
        "卷烟编码",
        "卷烟名称",
        f"总可用数（{label}）",
        "排名",
        "占比",
        f"上期库存（{label}）",
        f"变化量（{label}）",
        "变化率",
        "状态",
    ]


def _convert(value: Any, factor: float) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value) * factor
    except (TypeError, ValueError):
        return None


def build_inventory_export(
    version: dict[str, Any],
    normal_rows: list[dict[str, Any]],
    anomaly_rows: list[dict[str, Any]],
    unit: str = "box",
) -> bytes:
    factor = CARTONS_PER_BOX if unit == "carton" else 1.0
    result_headers = _unit_headers(unit)
    workbook = Workbook()
    result_sheet = workbook.active
    result_sheet.title = "清洗结果"

    _write_sheet(
        result_sheet,
        result_headers,
        [_export_values(row, factor) for row in normal_rows],
    )

    anomaly_sheet = workbook.create_sheet("异常明细")
    anomaly_headers = ["原行号", *result_headers[1:], "异常原因"]
    _write_sheet(
        anomaly_sheet,
        anomaly_headers,
        [
            [
                row.get("row_no"),
                *_export_values(row, factor)[1:],
                row.get("anomaly_reasons", ""),
            ]
            for row in anomaly_rows
        ],
    )

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _export_values(row: dict[str, Any], factor: float = 1.0) -> list[Any]:
    rank = row.get("rank")
    share = row.get("share_pct")
    prev_qty = _convert(row.get("prev_qty"), factor)
    if row.get("is_new"):
        delta: Any = "新增"
    elif not row.get("has_prev"):
        delta = "—"
    else:
        delta = _convert(row.get("delta"), factor)
    delta_pct = row.get("delta_pct")
    if row.get("is_new") or not row.get("has_prev") or delta_pct is None:
        delta_pct_value: Any = "—"
    else:
        delta_pct_value = round(float(delta_pct), 1)
    return [
        row.get("row_no"),
        row.get("code", ""),
        row.get("name", ""),
        _convert(row.get("qty"), factor),
        "—" if rank is None else int(rank),
        "—" if share is None else round(float(share), 1),
        "—" if prev_qty is None else round(prev_qty, 6),
        delta if isinstance(delta, str) or delta is None else round(delta, 6),
        delta_pct_value,
        _status(row),
    ]


def _write_sheet(
    worksheet,
    headers: list[str],
    rows: list[list[Any]],
) -> None:
    worksheet.append(headers)
    for cell in worksheet[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER

    for row in rows:
        worksheet.append(row)

    for row in worksheet.iter_rows(min_row=2):
        for cell in row:
            cell.font = BODY_FONT
            cell.border = BORDER
            header = headers[cell.column - 1]
            if header in TEXT_COLUMNS:
                cell.number_format = "@"
                cell.alignment = Alignment(
                    horizontal="left", vertical="center"
                )
            elif header in QTY_COLUMNS:
                cell.number_format = "0.######"
                cell.alignment = Alignment(
                    horizontal="right", vertical="center"
                )
            elif header in PERCENT_COLUMNS:
                cell.number_format = (
                    '0.0"%"' if header == "占比" else '+0.0"%";-0.0"%";0.0"%"'
                )
                cell.alignment = Alignment(
                    horizontal="right", vertical="center"
                )
            else:
                cell.alignment = Alignment(vertical="center")

    for index, header in enumerate(headers, start=1):
        worksheet.column_dimensions[get_column_letter(index)].width = (
            COLUMN_WIDTHS.get(header, 14)
        )

    if worksheet.max_row > 1:
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
    worksheet.row_dimensions[1].height = 22
