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

RESULT_HEADERS = [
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
]

COLUMN_WIDTHS = {
    "行号": 9,
    "卷烟编码": 14,
    "商品内码": 22,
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
    "状态": 10,
    "原行号": 9,
    "异常原因": 42,
}

TEXT_COLUMNS = {"卷烟编码", "商品内码", "包条形码", "条条形码"}
PRICE_COLUMNS = {"工商调拨价", "统一批发价", "建议零售价"}


def _status(row: dict[str, Any]) -> str:
    return "待审核" if row.get("review_status") == "待审核" else "正常"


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
        RESULT_HEADERS,
        [_export_values(row) for row in normal_rows],
    )

    anomaly_sheet = workbook.create_sheet("异常明细")
    anomaly_headers = ["原行号", *RESULT_HEADERS[1:], "异常原因"]
    _write_sheet(
        anomaly_sheet,
        anomaly_headers,
        [
            [
                row.get("row_no"),
                *_export_values(row)[1:],
                row.get("anomaly_reasons", ""),
            ]
            for row in anomaly_rows
        ],
    )

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _export_values(row: dict[str, Any]) -> list[Any]:
    return [
        row.get("row_no"),
        row.get("code", ""),
        row.get("inner_code", ""),
        row.get("name", ""),
        row.get("manufacturer", ""),
        row.get("brand", ""),
        row.get("pack_barcode", ""),
        row.get("carton_barcode", ""),
        row.get("transfer_price"),
        row.get("wholesale_price"),
        row.get("retail_price"),
        row.get("price_class", ""),
        row.get("tag") or "无",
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
