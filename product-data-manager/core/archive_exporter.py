from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .archive_cleaner import ARCHIVE_FIELDS

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11, name="Microsoft YaHei")
BODY_FONT = Font(size=10, name="Microsoft YaHei")
THIN = Side(style="thin", color="D9E2EC")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

RESULT_HEADERS = [
    "行号",
    "许可证号",
    "客户名称",
    "客户编码",
    "客户分档",
    "订货周期",
    "订货周次",
    "终端层级大类",
    "终端类别",
    "经营业态",
    "市场类型",
    "市场类型细分",
    "市场部",
    "经营状态",
    "是否云POS户",
    "商圈类型",
    "(国)市场类型",
    "(国)城乡分类代码",
    "(国)业态类型",
    "(国标)业态细分",
    "(国)商圈类型",
    "是否国家局信息采集点",
    "GIS经度",
    "GIS纬度",
    "状态",
]

COLUMN_WIDTHS = {
    "行号": 9,
    "许可证号": 15,
    "客户名称": 11,
    "客户编码": 16,
    "客户分档": 10,
    "订货周期": 10,
    "订货周次": 10,
    "终端层级大类": 13,
    "终端类别": 14,
    "经营业态": 12,
    "市场类型": 10,
    "市场类型细分": 13,
    "市场部": 16,
    "经营状态": 10,
    "是否云POS户": 12,
    "商圈类型": 12,
    "(国)市场类型": 13,
    "(国)城乡分类代码": 16,
    "(国)业态类型": 13,
    "(国标)业态细分": 16,
    "(国)商圈类型": 13,
    "是否国家局信息采集点": 18,
    "GIS经度": 16,
    "GIS纬度": 16,
    "状态": 10,
    "原行号": 9,
    "异常原因": 44,
}

TEXT_COLUMNS = {
    "许可证号",
    "客户编码",
    "GIS经度",
    "GIS纬度",
}


def _status(row: dict[str, Any]) -> str:
    return "待审核" if row.get("review_status") == "待审核" else "正常"


def build_archive_export(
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
        row.get("license_no", ""),
        row.get("customer_name", ""),
        row.get("customer_code", ""),
        row.get("tier_text", ""),
        row.get("order_cycle", ""),
        row.get("order_week", ""),
        row.get("terminal_level", ""),
        row.get("terminal_category", ""),
        row.get("business_type", ""),
        row.get("market_type", ""),
        row.get("market_subtype", ""),
        row.get("market_dept", ""),
        row.get("business_status", ""),
        row.get("is_cloud_pos", ""),
        row.get("business_district", ""),
        row.get("national_market_type", ""),
        row.get("national_urban_rural_code", ""),
        row.get("national_business_type", ""),
        row.get("national_business_subtype", ""),
        row.get("national_business_district", ""),
        row.get("is_national_collection_point", ""),
        row.get("gis_lng", ""),
        row.get("gis_lat", ""),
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
            else:
                cell.alignment = Alignment(vertical="center")

    for index, header in enumerate(headers, start=1):
        worksheet.column_dimensions[get_column_letter(index)].width = (
            COLUMN_WIDTHS.get(header, 12)
        )

    if worksheet.max_row > 1:
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
    worksheet.row_dimensions[1].height = 22
