from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .customer_cleaner import CUSTOMER_FIELDS

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11, name="Microsoft YaHei")
BODY_FONT = Font(size=10, name="Microsoft YaHei")
THIN = Side(style="thin", color="D9E2EC")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

COLUMN_WIDTHS = {
    "原行号": 9,
    "客户编码": 15,
    "客户名称": 11,
    "所属区县": 20,
    "市场部": 16,
    "客户经理": 11,
    "档位": 10,
    "业态": 12,
    "累计获得积分": 13,
    "累计使用积分": 13,
    "累计过期积分": 13,
    "当前可用积分": 13,
    "即将过期积分": 13,
    "积分档位": 10,
    "积分区间": 14,
    "异常原因": 44,
    "审核状态": 22,
}

TEXT_COLUMNS = {"客户编码"}
POINT_COLUMNS = {
    "累计获得积分",
    "累计使用积分",
    "累计过期积分",
    "当前可用积分",
    "即将过期积分",
}


def build_customer_export(
    version: dict[str, Any],
    normal_rows: list[dict[str, Any]],
    anomaly_rows: list[dict[str, Any]],
) -> bytes:
    workbook = Workbook()
    result_sheet = workbook.active
    result_sheet.title = "清洗结果"

    _write_sheet(
        result_sheet,
        [*CUSTOMER_FIELDS, "积分档位", "积分区间"],
        [_export_values(row) for row in normal_rows],
    )

    anomaly_sheet = workbook.create_sheet("异常明细")
    anomaly_headers = [
        "原行号",
        *CUSTOMER_FIELDS,
        "积分档位",
        "积分区间",
        "异常原因",
        "审核状态",
    ]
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
        row.get("customer_code", ""),
        row.get("customer_name", ""),
        row.get("district", ""),
        row.get("market_dept", ""),
        row.get("manager_name", ""),
        row.get("tier_text", ""),
        row.get("business_type", ""),
        row.get("earned_points"),
        row.get("used_points"),
        row.get("expired_points"),
        row.get("available_points"),
        row.get("expiring_points"),
        row.get("point_tier"),
        row.get("point_range_label", ""),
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
            elif header in POINT_COLUMNS:
                cell.number_format = "0"
                cell.alignment = Alignment(
                    horizontal="right", vertical="center"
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
