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

TEXT_COLUMNS = {"卷烟条码"}

COLUMN_WIDTHS = {
    "原行号": 9,
    "工业企业": 14,
    "卷烟名称": 34,
    "卷烟条码": 16,
    "价类细分": 11,
    "高端烟": 9,
    "高价位烟": 10,
    "批发价": 11,
    "建议零售价": 12,
    "条零售价": 12,
    "条流通价": 12,
    "批零价差": 11,
    "流通价差": 11,
    "价格关系": 10,
    "异常原因": 38,
    "审核状态": 20,
}


def build_price_export(
    version: dict[str, Any],
    normal_rows: list[dict[str, Any]],
    anomaly_rows: list[dict[str, Any]],
) -> bytes:
    month = _month_label(version.get("version_key", ""))
    retail_header = f"{month}月条零售价" if month else "当月条零售价"
    circulation_header = (
        f"{month}月条流通价" if month else "当月条流通价"
    )

    result_headers = [
        "工业企业",
        "卷烟名称",
        "卷烟条码",
        "价类细分",
        "高端烟",
        "高价位烟",
        "批发价",
        "建议零售价",
        retail_header,
        circulation_header,
        "批零价差",
        "流通价差",
        "价格关系",
    ]
    anomaly_headers = ["原行号", *result_headers, "异常原因", "审核状态"]

    workbook = Workbook()
    result_sheet = workbook.active
    result_sheet.title = "清洗结果"
    _write_sheet(
        result_sheet,
        result_headers,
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
    _write_sheet(anomaly_sheet, anomaly_headers, anomaly_values)

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _export_values(row: dict[str, Any]) -> list[Any]:
    return [
        row.get("manufacturer", ""),
        row.get("name", ""),
        row.get("barcode", ""),
        row.get("price_class", ""),
        row.get("is_high_end", ""),
        row.get("is_high_price", ""),
        row.get("wholesale_price"),
        row.get("suggested_retail_price"),
        row.get("market_retail_price"),
        row.get("market_circulation_price"),
        row.get("retail_wholesale_diff"),
        row.get("circulation_wholesale_diff"),
        row.get("price_relation", ""),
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
            elif header.endswith("价") or header.endswith("价差"):
                cell.number_format = "0.00"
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


def _month_label(version_key: str) -> str:
    parts = str(version_key or "").split("-")
    if len(parts) == 2 and parts[1].isdigit():
        month = int(parts[1])
        if 1 <= month <= 12:
            return str(month)
    return ""
