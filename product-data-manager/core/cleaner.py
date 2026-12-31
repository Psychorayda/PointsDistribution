from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

VALUABLE_FIELDS: tuple[str, ...] = (
    "卷烟编码",
    "卷烟名称",
    "厂家简称",
    "品牌名称",
    "包条形码",
    "条条形码",
    "工商调拨价",
    "统一批发价",
    "建议零售价",
    "卷烟价类",
)

PRICE_CLASSES: tuple[str, ...] = ("一类烟", "二类烟", "三类烟", "四类烟")

VERSION_PATTERN = re.compile(r"(?<!\d)(\d{14})(?!\d)")
CODE_PATTERN = re.compile(r"^\d{9}$")
BARCODE_PATTERN = re.compile(r"^\d{13}$")


class CleanError(Exception):
    """文件级错误：无法解析、格式不符或缺少必要字段。"""


@dataclass(slots=True)
class CleanRow:
    row_no: int
    code: str
    name: str
    manufacturer: str
    brand: str
    pack_barcode: str
    carton_barcode: str
    transfer_price: float | None
    wholesale_price: float | None
    retail_price: float | None
    price_class: str
    anomaly_reasons: str
    review_status: str
    inner_code: str = ""

    @property
    def is_pending(self) -> bool:
        return self.review_status == "待审核"


@dataclass(slots=True)
class CleanResult:
    version_key: str
    source_filename: str
    rows: list[CleanRow]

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
    def manufacturer_count(self) -> int:
        return len({row.manufacturer for row in self.rows if row.manufacturer})


def parse_version_key(filename: str) -> str:
    """从文件名中提取 14 位导出时间戳，作为数据版本号。"""
    stem = Path(filename).stem
    matches = VERSION_PATTERN.findall(stem)
    if not matches:
        raise CleanError(
            "文件名中未找到 14 位导出时间戳（YYYYMMDDHHMMSS），无法生成数据版本"
        )
    version_key = matches[-1]
    try:
        datetime.strptime(version_key, "%Y%m%d%H%M%S")
    except ValueError as exc:
        raise CleanError(f"文件名中的时间戳 {version_key} 不是有效日期") from exc
    return version_key


def clean_file(path: str | Path, original_filename: str | None = None) -> CleanResult:
    """读取并清洗商品管理导出文件，返回带异常标记的明细。"""
    path = Path(path)
    filename = Path(original_filename or path.name).name
    version_key = parse_version_key(filename)

    if Path(filename).suffix.lower() != ".xlsx":
        raise CleanError("仅支持 .xlsx 文件，请先将文件另存为 Excel 2007+ 格式")

    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - 需要把底层解析错误转成可读提示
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

        missing = [field for field in VALUABLE_FIELDS if field not in positions]
        if missing:
            raise CleanError(
                "缺少必要字段："
                + "、".join(missing)
                + "。请确认上传的是商品管理导出文件"
            )

        rows: list[CleanRow] = []
        for excel_row_no, raw_row in enumerate(row_iterator, start=2):
            if not raw_row or all(_is_blank(value) for value in raw_row):
                continue
            rows.append(_build_row(excel_row_no, raw_row, positions))

        if not rows:
            raise CleanError("文件中没有可导入的商品数据行")

        _mark_duplicate_codes(rows)
        return CleanResult(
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
) -> CleanRow:
    def raw(field: str) -> Any:
        indexes = positions.get(field, ())
        if not indexes:
            return None
        index = indexes[0]
        return raw_row[index] if index < len(raw_row) else None

    def text(field: str) -> str:
        return _text(raw(field))

    reasons: list[str] = []

    code = text("卷烟编码")
    inner_code = text("商品内码")
    name = text("卷烟名称")
    manufacturer = text("厂家简称")
    brand = text("品牌名称")
    pack_barcode = text("包条形码")
    carton_barcode = text("条条形码")
    price_class = text("卷烟价类")

    if not code:
        reasons.append("编码为空")
    elif not CODE_PATTERN.match(code):
        reasons.append(f"编码格式错误（{code}）")
    if not name:
        reasons.append("名称为空")
    if not manufacturer:
        reasons.append("厂家简称为空")
    if not brand:
        reasons.append("品牌名称为空")

    if not pack_barcode:
        reasons.append("包条形码为空")
    elif not BARCODE_PATTERN.match(pack_barcode):
        reasons.append(f"包条形码格式错误（{pack_barcode}）")

    if not carton_barcode:
        reasons.append("条条形码为空")
    elif not BARCODE_PATTERN.match(carton_barcode):
        reasons.append(f"条条形码格式错误（{carton_barcode}）")

    transfer_price = _price_with_reason(raw("工商调拨价"), "工商调拨价", reasons)
    wholesale_price = _price_with_reason(raw("统一批发价"), "统一批发价", reasons)
    retail_price = _price_with_reason(raw("建议零售价"), "建议零售价", reasons)

    for label, value in (
        ("工商调拨价", transfer_price),
        ("统一批发价", wholesale_price),
        ("建议零售价", retail_price),
    ):
        if value is not None and value <= 0:
            reasons.append(f"{label}不是正数")

    if (
        transfer_price is not None
        and wholesale_price is not None
        and transfer_price > wholesale_price
    ):
        reasons.append("价格倒挂：工商调拨价>统一批发价")
    if (
        wholesale_price is not None
        and retail_price is not None
        and wholesale_price > retail_price
    ):
        reasons.append("价格倒挂：统一批发价>建议零售价")

    if not price_class:
        reasons.append("卷烟价类为空")
    elif price_class not in PRICE_CLASSES:
        reasons.append(f"卷烟价类不在允许范围（{price_class}）")

    _check_duplicate_columns(
        raw_row, positions, transfer_price, wholesale_price, retail_price, reasons
    )

    return CleanRow(
        row_no=row_no,
        code=code,
        name=name,
        manufacturer=manufacturer,
        brand=brand,
        pack_barcode=pack_barcode,
        carton_barcode=carton_barcode,
        transfer_price=transfer_price,
        wholesale_price=wholesale_price,
        retail_price=retail_price,
        price_class=price_class,
        anomaly_reasons="；".join(reasons),
        review_status="待审核" if reasons else "正常",
        inner_code=inner_code,
    )


def _check_duplicate_columns(
    raw_row: tuple[Any, ...],
    positions: dict[str, list[int]],
    transfer_price: float | None,
    wholesale_price: float | None,
    retail_price: float | None,
    reasons: list[str],
) -> None:
    """对导出文件中重复出现的价格列做交叉校验。"""

    def value_at(index: int) -> Any:
        return raw_row[index] if index < len(raw_row) else None

    retail_indexes = positions.get("建议零售价", [])
    for index in retail_indexes[1:]:
        other, _ = _parse_price(value_at(index))
        if _differs(retail_price, other):
            reasons.append(
                "建议零售价重复列不一致"
                f"（{_format_number(retail_price)} / {_format_number(other)}）"
            )
            break

    if "批发价" in positions:
        other, _ = _parse_price(value_at(positions["批发价"][0]))
        if _differs(wholesale_price, other):
            reasons.append(
                "批发价与统一批发价不一致"
                f"（{_format_number(wholesale_price)} / {_format_number(other)}）"
            )

    if "购入价" in positions:
        other, _ = _parse_price(value_at(positions["购入价"][0]))
        if _differs(transfer_price, other):
            reasons.append(
                "购入价与工商调拨价不一致"
                f"（{_format_number(transfer_price)} / {_format_number(other)}）"
            )


def _mark_duplicate_codes(rows: list[CleanRow]) -> None:
    counts = Counter(row.code for row in rows if row.code)
    for row in rows:
        if row.code and counts[row.code] > 1:
            _append_reason(row, "编码在文件内重复")


def _append_reason(row: CleanRow, reason: str) -> None:
    existing = [item for item in row.anomaly_reasons.split("；") if item]
    if reason in existing:
        return
    existing.append(reason)
    row.anomaly_reasons = "；".join(existing)
    row.review_status = "待审核"


def _price_with_reason(
    value: Any, label: str, reasons: list[str]
) -> float | None:
    parsed, reason = _parse_price(value)
    if reason:
        reasons.append(f"{label}{reason}")
    return parsed


def _parse_price(value: Any) -> tuple[float | None, str]:
    if value is None:
        return None, "缺失"
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None, "缺失"
        normalized = stripped.replace(",", "").replace("，", "")
        try:
            return float(normalized), ""
        except ValueError:
            return None, f"非数值（{stripped}）"
    if isinstance(value, bool):
        return None, f"非数值（{value}）"
    if isinstance(value, (int, float)):
        return float(value), ""
    return None, f"非数值（{value}）"


def _differs(left: float | None, right: float | None) -> bool:
    return (
        left is not None
        and right is not None
        and abs(left - right) > 0.005
    )


def _format_number(value: float | None) -> str:
    if value is None:
        return "空"
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())
