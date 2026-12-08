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

RESULT_HEADERS = ["卷烟编码", "卷烟名称", "总可用数（箱）"]
ANOMALY_HEADERS = [
    "原行号",
    "卷烟编码",
    "卷烟名称",
    "总可用数（箱）",
    "异常原因",
    "审核状态",
]

COLUMN_WIDTHS = {
    "原行号": 9,
    "卷烟编码": 14,
    "卷烟名称": 34,
    "总可用数（箱）": 14,
    "异常原因": 42,
    "审核状态": 22,
}

TEXT_COLUMNS = {"卷烟编码"}
QTY_COLUMNS = {"总可用数（箱）"}


def build_inventory_export(
    version: dict[str, Any],
    normal_rows: list[dict[str, Any]],
    anomaly_rows: list[dict[str, Any]],
) -> bytes:
    workbook = Workbook()
    result_sheet = workbook.active
    result_sheet.title = "清洗结果"

    _write_sheet(
        result_sheet,
        RESULT_HEADERS,
        [_export_values(row) for row in normal_rows],
    )

    anomaly_sheet = workbook.create_sheet("异常明细")
    anomaly_values = []
    for row in anomaly_rows:
        status = (
            "待审核"
            if row.get("review_status") == "待审核"
            else "已排除异常（已恢复正常）"
        )
        anomaly_values.append(
            [
                row.get("row_no"),
                *_export_values(row),
                row.get("anomaly_reasons", ""),
                status,
            ]
        )
    _write_sheet(anomaly_sheet, ANOMALY_HEADERS, anomaly_values)

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _export_values(row: dict[str, Any]) -> list[Any]:
    return [
        row.get("code", ""),
        row.get("name", ""),
        row.get("qty"),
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
