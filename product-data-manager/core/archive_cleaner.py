from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .cleaner import CleanError, parse_version_key
from .customer_cleaner import parse_tier_value

ARCHIVE_FIELDS: tuple[str, ...] = (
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
    "是否云pos户",
    "商圈类型",
    "(国)市场类型",
    "(国)城乡分类代码",
    "(国)业态类型",
    "(国标)业态细分",
    "(国)商圈类型",
    "是否国家局信息采集点",
    "GIS经度",
    "GIS纬度",
)

LICENSE_PATTERN = re.compile(r"^\d{12}$")
CUSTOMER_CODE_PATTERN = re.compile(r"^\d{13}$")


@dataclass(slots=True)
class ArchiveRow:
    row_no: int
    license_no: str
    customer_name: str
    customer_code: str
    tier_text: str
    tier_value: int | None
    order_cycle: str
    order_week: str
    terminal_level: str
    terminal_category: str
    business_type: str
    market_type: str
    market_subtype: str
    market_dept: str
    business_status: str
    is_cloud_pos: str
    business_district: str
    national_market_type: str
    national_urban_rural_code: str
    national_business_type: str
    national_business_subtype: str
    national_business_district: str
    is_national_collection_point: str
    gis_lng: str
    gis_lat: str
    anomaly_reasons: str
    review_status: str

    @property
    def is_pending(self) -> bool:
        return self.review_status == "待审核"


@dataclass(slots=True)
class ArchiveCleanResult:
    version_key: str
    source_filename: str
    rows: list[ArchiveRow]

    @property
    def total_rows(self) -> int:
        return len(self.rows)

    @property
    def pending_rows(self) -> int:
        return sum(1 for row in self.rows if row.is_pending)

    @property
    def normal_rows(self) -> int:
        return self.total_rows - self.pending_rows

    @property
    def market_dept_count(self) -> int:
        return len({row.market_dept for row in self.rows if row.market_dept})


def clean_archive_file(
    path: str | Path, original_filename: str | None = None
) -> ArchiveCleanResult:
    path = Path(path)
    filename = Path(original_filename or path.name).name
    version_key = parse_version_key(filename)

    if Path(filename).suffix.lower() != ".xlsx":
        raise CleanError("仅支持 .xlsx 文件，请先将文件另存为 Excel 2007+ 格式")

    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise CleanError(f"无法读取 Excel 文件：{exc}") from exc

    try:
        if not workbook.sheetnames:
            raise CleanError("工作簿中没有工作表")

        worksheet = workbook.worksheets[0]
        row_iterator = worksheet.iter_rows(values_only=True)
        header_row = next(row_iterator, None)
        if header_row is None:
            raise CleanError("工作表为空，未找到表头")

        headers = [_text(value) for value in header_row]
        positions: dict[str, list[int]] = {}
        for index, header in enumerate(headers):
            if header:
                positions.setdefault(header, []).append(index)

        missing = [field for field in ARCHIVE_FIELDS if field not in positions]
        if missing:
            raise CleanError(
                "缺少必要字段："
                + "、".join(missing)
                + "。请确认上传的是客户档案维护导出文件"
            )

        rows: list[ArchiveRow] = []
        for excel_row_no, raw_row in enumerate(row_iterator, start=2):
            if not raw_row or all(_is_blank(value) for value in raw_row):
                continue
            rows.append(_build_row(excel_row_no, raw_row, positions))

        if not rows:
            raise CleanError("文件中没有可导入的客户档案数据行")

        _mark_duplicates(rows)
        return ArchiveCleanResult(
            version_key=version_key,
            source_filename=filename,
            rows=rows,
        )
    finally:
        workbook.close()


def _build_row(
    row_no: int,
    raw_row: tuple[Any, ...],
    positions: dict[str, list[int]],
) -> ArchiveRow:
    def text(field: str) -> str:
        indexes = positions.get(field, ())
        if not indexes:
            return ""
        index = indexes[0]
        return _text(raw_row[index] if index < len(raw_row) else None)

    reasons: list[str] = []

    license_no = text("许可证号")
    customer_name = text("客户名称")
    customer_code = text("客户编码")
    tier_text = text("客户分档")
    gis_lng = text("GIS经度")
    gis_lat = text("GIS纬度")

    if not license_no:
        reasons.append("许可证号为空")
    elif not LICENSE_PATTERN.match(license_no):
        reasons.append(f"许可证号格式错误（{license_no}）")
    if not customer_name:
        reasons.append("客户名称为空")
    if not customer_code:
        reasons.append("客户编码为空")
    elif not CUSTOMER_CODE_PATTERN.match(customer_code):
        reasons.append(f"客户编码格式错误（{customer_code}）")

    tier_value = None
    if not tier_text:
        reasons.append("客户分档为空")
    else:
        tier_value = parse_tier_value(tier_text)
        if tier_value is None:
            reasons.append(f"客户分档格式错误（{tier_text}）")
        elif not 1 <= tier_value <= 30:
            reasons.append(f"客户分档不在 1–30 范围（{tier_text}）")

    _check_coordinate(gis_lng, "GIS经度", -180, 180, reasons)
    _check_coordinate(gis_lat, "GIS纬度", -90, 90, reasons)

    return ArchiveRow(
        row_no=row_no,
        license_no=license_no,
        customer_name=customer_name,
        customer_code=customer_code,
        tier_text=tier_text,
        tier_value=tier_value,
        order_cycle=text("订货周期"),
        order_week=text("订货周次"),
        terminal_level=text("终端层级大类"),
        terminal_category=text("终端类别"),
        business_type=text("经营业态"),
        market_type=text("市场类型"),
        market_subtype=text("市场类型细分"),
        market_dept=text("市场部"),
        business_status=text("经营状态"),
        is_cloud_pos=text("是否云pos户"),
        business_district=text("商圈类型"),
        national_market_type=text("(国)市场类型"),
        national_urban_rural_code=text("(国)城乡分类代码"),
        national_business_type=text("(国)业态类型"),
        national_business_subtype=text("(国标)业态细分"),
        national_business_district=text("(国)商圈类型"),
        is_national_collection_point=text("是否国家局信息采集点"),
        gis_lng=gis_lng,
        gis_lat=gis_lat,
        anomaly_reasons="；".join(reasons),
        review_status="待审核" if reasons else "正常",
    )


def _check_coordinate(
    value: str, label: str, low: float, high: float, reasons: list[str]
) -> None:
    if not value:
        reasons.append(f"{label}为空")
        return
    try:
        number = float(value)
    except ValueError:
        reasons.append(f"{label}非数值（{value}）")
        return
    if not low <= number <= high:
        reasons.append(f"{label}超出范围（{value}）")


def _mark_duplicates(rows: list[ArchiveRow]) -> None:
    license_counts = Counter(row.license_no for row in rows if row.license_no)
    code_counts = Counter(row.customer_code for row in rows if row.customer_code)
    for row in rows:
        if row.license_no and license_counts[row.license_no] > 1:
            _append_reason(row, "许可证号在文件内重复")
        if row.customer_code and code_counts[row.customer_code] > 1:
            _append_reason(row, "客户编码在文件内重复")


def _append_reason(row: ArchiveRow, reason: str) -> None:
    existing = [item for item in row.anomaly_reasons.split("；") if item]
    if reason in existing:
        return
    existing.append(reason)
    row.anomaly_reasons = "；".join(existing)
    row.review_status = "待审核"


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())
