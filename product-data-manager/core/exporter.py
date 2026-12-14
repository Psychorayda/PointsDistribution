from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .cleaner import VALUABLE_FIELDS

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11, name="Microsoft YaHei")
BODY_FONT = Font(size=10, name="Microsoft YaHei")
THIN = Side(style="thin", color="D9E2EC")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

COLUMN_WIDTHS = {
    "卷烟编码": 14,
    "卷烟名称": 34,
    "厂家简称": 14,
    "品牌名称": 14,
    "包条形码": 17,
    "条条形码": 17,
    "工商调拨价": 12,
    "统一批发价": 12,
    "建议零售价": 12,
    "卷烟价类": 11,
    "标签": 9,
    "原行号": 9,
    "异常原因": 42,
    "审核状态": 22,
}

TEXT_COLUMNS = {"卷烟编码", "包条形码", "条条形码"}
PRICE_COLUMNS = {"工商调拨价", "统一批发价", "建议零售价"}

ANOMALY_STATUS_LABELS = {
    "待审核": "待审核",
    "正常": "已排除异常（已恢复正常）",
}


def build_export(
    version: dict[str, Any],
    normal_rows: list[dict[str, Any]],
    anomaly_rows: list[dict[str, Any]],
) -> bytes:
    workbook = Workbook()
    result_sheet = workbook.active
    result_sheet.title = "清洗结果"

    _write_sheet(
        result_sheet,
        [*VALUABLE_FIELDS, "标签"],
        [_export_values(row) for row in normal_rows],
    )

    anomaly_sheet = workbook.create_sheet("异常明细")
    anomaly_headers = [
        "原行号",
        *VALUABLE_FIELDS,
        "标签",
        "异常原因",
        "审核状态",
    ]
    anomaly_values = []
    for row in anomaly_rows:
        if row.get("review_status") == "待审核":
            status = ANOMALY_STATUS_LABELS["待审核"]
        else:
            status = ANOMALY_STATUS_LABELS["正常"]
        anomaly_values.append(
            [
                row.get("row_no"),
                *_export_values(row),
                row.get("anomaly_reasons", ""),
                status,
            ]
        )
    _write_sheet(anomaly_sheet, anomaly_headers, anomaly_values)

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _export_values(row: dict[str, Any]) -> list[Any]:
    return [
        row.get("code", ""),
        row.get("name", ""),
        row.get("manufacturer", ""),
        row.get("brand", ""),
        row.get("pack_barcode", ""),
        row.get("carton_barcode", ""),
        row.get("transfer_price"),
        row.get("wholesale_price"),
        row.get("retail_price"),
        row.get("price_class", ""),
        row.get("tag", "无"),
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
            cell.alignment = Alignment(vertical="center")
            header = headers[cell.column - 1]
            if header in TEXT_COLUMNS:
                cell.number_format = "@"
                cell.alignment = Alignment(
                    horizontal="left", vertical="center"
                )
            elif header in PRICE_COLUMNS:
                cell.number_format = "0.00"
                cell.alignment = Alignment(
                    horizontal="right", vertical="center"
                )

    for index, header in enumerate(headers, start=1):
        worksheet.column_dimensions[get_column_letter(index)].width = (
            COLUMN_WIDTHS.get(header, 14)
        )

    if worksheet.max_row > 1:
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
    worksheet.row_dimensions[1].height = 22
