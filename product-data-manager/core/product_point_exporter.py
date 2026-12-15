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

HEADERS = [
    "序号",
    "商品名称",
    "生产厂商",
    "价类",
    "价类细分",
    "批发价",
    "价差",
    "亏损积分",
    "基础积分",
    "测算积分",
    "上期积分",
    "本期积分",
    "优先级",
    "是否启用",
    "是否人工赋分",
]

COLUMN_WIDTHS = {
    "序号": 7,
    "商品名称": 34,
    "生产厂商": 14,
    "价类": 10,
    "价类细分": 11,
    "批发价": 11,
    "价差": 11,
    "亏损积分": 10,
    "基础积分": 10,
    "测算积分": 10,
    "上期积分": 10,
    "本期积分": 10,
    "优先级": 9,
    "是否启用": 10,
    "是否人工赋分": 13,
}

PRICE_HEADERS = {"批发价", "价差"}
POINT_HEADERS = {
    "优先级",
    "亏损积分",
    "基础积分",
    "测算积分",
    "上期积分",
    "本期积分",
}


def build_product_point_export(
    version: dict[str, Any],
    small_version: dict[str, Any] | None,
    entries: list[dict[str, Any]],
) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "培育商品积分"
    sheet.append(HEADERS)

    for cell in sheet[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER

    for entry in entries:
        sheet.append(_row_values(entry))

    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.font = BODY_FONT
            cell.border = BORDER
            header = HEADERS[cell.column - 1]
            if header in PRICE_HEADERS:
                cell.number_format = "0.00"
                cell.alignment = Alignment(
                    horizontal="right", vertical="center"
                )
            elif header in POINT_HEADERS:
                cell.number_format = "0"
                cell.alignment = Alignment(
                    horizontal="right", vertical="center"
                )
            elif header in ("是否启用", "是否人工赋分"):
                cell.alignment = Alignment(
                    horizontal="center", vertical="center"
                )
            else:
                cell.alignment = Alignment(vertical="center")

    for index, header in enumerate(HEADERS, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = (
            COLUMN_WIDTHS.get(header, 12)
        )

    if sheet.max_row > 1:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
    sheet.row_dimensions[1].height = 22

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _row_values(entry: dict[str, Any]) -> list[Any]:
    return [
        entry.get("seq"),
        entry.get("name", ""),
        entry.get("manufacturer", ""),
        entry.get("price_class", ""),
        entry.get("price_subclass", ""),
        entry.get("wholesale_price"),
        entry.get("spread"),
        entry.get("loss_points", 0),
        entry.get("base_points", 0),
        entry.get("estimated_points", 0),
        entry.get("previous_points", 0),
        entry.get("current_points", 0),
        entry.get("priority"),
        "是" if entry.get("is_enabled") else "否",
        "是" if entry.get("is_manual") else "否",
    ]
