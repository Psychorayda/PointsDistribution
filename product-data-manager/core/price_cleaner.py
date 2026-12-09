from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any, Callable

from openpyxl import load_workbook

from .cleaner import CleanError

MONTH_PATTERN = re.compile(r"(?<!\d)(\d{1,2})月")
RETAIL_HEADER_PATTERN = re.compile(r"(\d{1,2})月条零售价")
CIRCULATION_HEADER_PATTERN = re.compile(r"(\d{1,2})月条流通价")
BARCODE_PATTERN = re.compile(r"^\d{13}$")

PRICE_CLASSES = (
    "超一类",
    "高一类",
    "中一类",
    "普一类",
    "二类",
    "三类",
    "四类",
)
HIGH_END_CLASSES = {"超一类", "高一类", "中一类"}
HIGH_PRICE_CLASSES = {"超一类"}

TOTAL_ROW_LABELS = {"合计", "总计", "小计"}


@dataclass(slots=True)
class PriceRow:
    row_no: int
    manufacturer: str
    name: str
    barcode: str
    price_class: str
    is_high_end: str
    is_high_price: str
    wholesale_price: float | None
    suggested_retail_price: float | None
    market_retail_price: float | None
    market_circulation_price: float | None
    anomaly_reasons: str
    review_status: str

    @property
    def is_pending(self) -> bool:
        return self.review_status == "待审核"


@dataclass(slots=True)
class PriceCleanResult:
    version_key: str
    source_filename: str
    rows: list[PriceRow]
    warnings: list[str]
    column_month: int | None = None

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
    def sku_count(self) -> int:
        return len({row.barcode for row in self.rows if row.barcode})

    @property
    def manufacturer_count(self) -> int:
        return len(
            {row.manufacturer for row in self.rows if row.manufacturer}
        )

    @property
    def price_class_count(self) -> int:
        return len(
            {row.price_class for row in self.rows if row.price_class}
        )

    @property
    def inversion_count(self) -> int:
        return sum(1 for row in self.rows if _relation_of(row) == "倒挂")

    @property
    def premium_count(self) -> int:
        return sum(1 for row in self.rows if _relation_of(row) == "溢价")

    @property
    def flat_count(self) -> int:
        return sum(1 for row in self.rows if _relation_of(row) == "持平")

    @property
    def avg_wholesale_price(self) -> float:
        return _average(row.wholesale_price for row in self.rows)

    @property
    def avg_suggested_retail_price(self) -> float:
        return _average(row.suggested_retail_price for row in self.rows)

    @property
    def avg_market_retail_price(self) -> float:
        return _average(row.market_retail_price for row in self.rows)

    @property
    def avg_market_circulation_price(self) -> float:
        return _average(row.market_circulation_price for row in self.rows)

    @property
    def avg_retail_wholesale_diff(self) -> float:
        diffs = [
            float(row.market_retail_price) - float(row.wholesale_price)
            for row in self.rows
            if row.market_retail_price is not None
            and row.wholesale_price is not None
        ]
        return _average(diffs)


def parse_month_from_filename(filename: str) -> int | None:
    """从文件名开头提取业务月份，例如「11月价格采集」→ 11。"""
    stem = Path(filename).stem
    match = MONTH_PATTERN.search(stem)
    if not match:
        return None
    month = int(match.group(1))
    return month if 1 <= month <= 12 else None


def normalize_price_month(value: str) -> str:
    """把用户确认的月份统一成 YYYY-MM，作为价格数据版本号。"""
    raw = str(value or "").strip()
    for fmt in ("%Y-%m", "%Y%m"):
        try:
            parsed = datetime.strptime(raw, fmt)
            return parsed.strftime("%Y-%m")
        except ValueError:
            continue
    raise CleanError(f"归属月份 {value or '为空'} 不是有效月份，请重新选择")


def suggest_price_month(
    filename: str,
    file_modified: str | None = None,
    now: datetime | None = None,
) -> tuple[str, int | None]:
    """根据文件名月份与文件修改时间推断默认月份，跨年时自动回退一年。"""
    detected = parse_month_from_filename(filename)
    reference = now or datetime.now()
    if file_modified:
        parsed = _parse_modified(file_modified)
        if parsed is not None:
            reference = parsed
    month = detected or reference.month
    year = reference.year
    if detected and detected > reference.month:
        year -= 1
    return f"{year:04d}-{month:02d}", detected


def inspect_price_file(
    path: str | Path,
    original_filename: str | None = None,
    file_modified: str | None = None,
) -> dict[str, Any]:
    """只解析与校验，不写入数据库，用于上传前的格式确认与月份弹窗。"""
    result = parse_price_file(path, original_filename)
    suggested_month, detected = suggest_price_month(
        result.source_filename, file_modified
    )
    warnings = list(result.warnings)
    return {
        "detected_month": detected,
        "detected_month_label": f"{detected}月" if detected else "",
        "column_month": result.column_month,
        "suggested_month": suggested_month,
        "total_rows": result.total_rows,
        "normal_rows": result.normal_rows,
        "pending_rows": result.pending_rows,
        "sku_count": result.sku_count,
        "manufacturer_count": result.manufacturer_count,
        "price_class_count": result.price_class_count,
        "inversion_count": result.inversion_count,
        "premium_count": result.premium_count,
        "flat_count": result.flat_count,
        "warnings": warnings,
    }


def clean_price_file(
    path: str | Path,
    original_filename: str | None = None,
    price_month: str | None = None,
) -> PriceCleanResult:
    result = parse_price_file(path, original_filename)
    result.version_key = normalize_price_month(price_month or "")
    return result


def parse_price_file(
    path: str | Path,
    original_filename: str | None = None,
) -> PriceCleanResult:
    path = Path(path)
    filename = Path(original_filename or path.name).name
    suffix = Path(filename).suffix.lower()
    if suffix not in (".xls", ".xlsx"):
        raise CleanError("仅支持 .xls 或 .xlsx 文件")

    raw_rows = _read_rows(path, suffix)
    header_index, header = _find_header(raw_rows)
    indexes = _resolve_columns(header)
    column_month = _resolve_column_month(header, indexes)

    rows: list[PriceRow] = []
    for offset, raw_row in enumerate(
        raw_rows[header_index + 1 :], start=header_index + 2
    ):
        if not raw_row or all(_is_blank(value) for value in raw_row):
            continue
        barcode = _normalize_barcode(_cell(raw_row, indexes["barcode"]))
        name = _text(_cell(raw_row, indexes["name"]))
        if barcode in TOTAL_ROW_LABELS or name in TOTAL_ROW_LABELS:
            continue
        rows.append(_build_row(offset, raw_row, indexes))

    if not rows:
        raise CleanError("文件中没有可导入的价格数据行")

    _mark_duplicate_barcodes(rows)

    warnings: list[str] = []
    detected = parse_month_from_filename(filename)
    if detected is None:
        warnings.append("文件名中未识别到月份，请手动选择价格归属月份")
    elif column_month is not None and detected != column_month:
        warnings.append(
            f"文件名月份为 {detected} 月，但表头价格列为 "
            f"{column_month} 月，两者不一致，请确认价格归属月份"
        )

    return PriceCleanResult(
        version_key="",
        source_filename=filename,
        rows=rows,
        warnings=warnings,
        column_month=column_month,
    )


def _read_rows(path: Path, suffix: str) -> list[list[Any]]:
    if suffix == ".xls":
        try:
            import xlrd
        except ImportError as exc:  # pragma: no cover - 依赖缺失时的兜底
            raise CleanError(
                "缺少 xlrd 依赖，无法读取 .xls 文件，请安装后重试"
            ) from exc
        try:
            workbook = xlrd.open_workbook(str(path))
        except Exception as exc:  # noqa: BLE001 - 转成可读提示
            raise CleanError(f"无法读取 Excel 文件：{exc}") from exc
        if workbook.nsheets == 0:
            raise CleanError("工作簿中没有工作表")
        sheet = workbook.sheet_by_index(0)
        return [
            sheet.row_values(index) for index in range(sheet.nrows)
        ]

    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - 转成可读提示
        raise CleanError(f"无法读取 Excel 文件：{exc}") from exc
    try:
        if not workbook.sheetnames:
            raise CleanError("工作簿中没有工作表")
        worksheet = workbook.worksheets[0]
        return [list(row) for row in worksheet.iter_rows(values_only=True)]
    finally:
        workbook.close()


def _find_header(
    raw_rows: list[list[Any]],
) -> tuple[int, list[Any]]:
    for index, row in enumerate(raw_rows):
        texts = [_text(value) for value in row]
        if any("卷烟条码" in text for text in texts) and any(
            "批发价" in text for text in texts
        ):
            return index, row
    raise CleanError(
        "未找到包含“卷烟条码”和“批发价”的表头行，"
        "请确认上传的是价格采集导出文件"
    )


def _resolve_columns(header: list[Any]) -> dict[str, int]:
    def find(predicate: Callable[[str], bool]) -> int | None:
        for index, value in enumerate(header):
            if predicate(_text(value)):
                return index
        return None

    wholesale = find(lambda text: text == "批发价")
    if wholesale is None:
        wholesale = find(
            lambda text: "批发价" in text and "建议" not in text
        )

    indexes = {
        "manufacturer": find(lambda text: "工业企业" in text),
        "name": find(lambda text: "卷烟名称" in text),
        "barcode": find(lambda text: "卷烟条码" in text),
        "price_class": find(lambda text: "价类" in text),
        "high_end": find(lambda text: "高端烟" in text),
        "high_price": find(lambda text: "高价位烟" in text),
        "wholesale": wholesale,
        "suggested": find(lambda text: "建议零售价" in text),
        "retail": find(lambda text: "条零售价" in text),
        "circulation": find(lambda text: "条流通价" in text),
    }

    labels = {
        "manufacturer": "工业企业",
        "name": "卷烟名称",
        "barcode": "卷烟条码",
        "price_class": "当前价类细分",
        "high_end": "高端烟",
        "high_price": "高价位烟",
        "wholesale": "批发价",
        "suggested": "建议零售价",
        "retail": "当月条零售价",
        "circulation": "当月条流通价",
    }
    missing = [labels[key] for key, value in indexes.items() if value is None]
    if missing:
        raise CleanError(f"文件缺少必要字段：{'、'.join(missing)}")

    return {key: int(value) for key, value in indexes.items() if value is not None}


def _resolve_column_month(
    header: list[Any], indexes: dict[str, int]
) -> int | None:
    for key, pattern in (
        ("retail", RETAIL_HEADER_PATTERN),
        ("circulation", CIRCULATION_HEADER_PATTERN),
    ):
        match = pattern.search(_text(_cell(header, indexes[key])))
        if match:
            return int(match.group(1))
    return None


def _build_row(
    row_no: int,
    raw_row: list[Any],
    indexes: dict[str, int],
) -> PriceRow:
    reasons: list[str] = []

    manufacturer = _text(_cell(raw_row, indexes["manufacturer"]))
    name = _text(_cell(raw_row, indexes["name"]))
    barcode = _normalize_barcode(_cell(raw_row, indexes["barcode"]))
    price_class = _text(_cell(raw_row, indexes["price_class"]))
    is_high_end = _text(_cell(raw_row, indexes["high_end"]))
    is_high_price = _text(_cell(raw_row, indexes["high_price"]))
    wholesale, wholesale_reason = _parse_price(
        _cell(raw_row, indexes["wholesale"])
    )
    suggested, suggested_reason = _parse_price(
        _cell(raw_row, indexes["suggested"])
    )
    retail, retail_reason = _parse_price(
        _cell(raw_row, indexes["retail"])
    )
    circulation, circulation_reason = _parse_price(
        _cell(raw_row, indexes["circulation"])
    )

    if not manufacturer:
        reasons.append("工业企业为空")
    if not name:
        reasons.append("名称为空")
    if not barcode:
        reasons.append("条码为空")
    elif not BARCODE_PATTERN.match(barcode):
        reasons.append(f"条码格式错误（{barcode}）")
    if not price_class:
        reasons.append("价类为空")
    elif price_class not in PRICE_CLASSES:
        reasons.append(f"价类不在标准范围（{price_class}）")

    for label, value, reason in (
        ("批发价", wholesale, wholesale_reason),
        ("建议零售价", suggested, suggested_reason),
        ("当月零售价", retail, retail_reason),
        ("当月流通价", circulation, circulation_reason),
    ):
        if reason:
            reasons.append(f"{label}{reason}")
        elif value is not None and value <= 0:
            reasons.append(f"{label}为非正数")

    if (
        wholesale is not None
        and suggested is not None
        and suggested < wholesale
    ):
        reasons.append("建议零售价低于批发价")
    if wholesale is not None and retail is not None and retail < wholesale:
        reasons.append("当月零售价低于批发价")
    if (
        retail is not None
        and circulation is not None
        and circulation > retail
    ):
        reasons.append("当月流通价高于零售价")

    if price_class in PRICE_CLASSES:
        reasons.extend(
            _flag_consistency_reason(
                price_class, is_high_end, is_high_price
            )
        )

    return PriceRow(
        row_no=row_no,
        manufacturer=manufacturer,
        name=name,
        barcode=barcode,
        price_class=price_class,
        is_high_end=is_high_end,
        is_high_price=is_high_price,
        wholesale_price=wholesale,
        suggested_retail_price=suggested,
        market_retail_price=retail,
        market_circulation_price=circulation,
        anomaly_reasons="；".join(reasons),
        review_status="待审核" if reasons else "正常",
    )


def _flag_consistency_reason(
    price_class: str, is_high_end: str, is_high_price: str
) -> list[str]:
    reasons: list[str] = []
    expected_high_end = price_class in HIGH_END_CLASSES
    if is_high_end in ("是", "否"):
        if (is_high_end == "是") != expected_high_end:
            reasons.append("高端烟标记与价类不一致")
    else:
        reasons.append("高端烟标记不是是/否")

    expected_high_price = price_class in HIGH_PRICE_CLASSES
    if is_high_price in ("是", "否"):
        if (is_high_price == "是") != expected_high_price:
            reasons.append("高价位烟标记与价类不一致")
    else:
        reasons.append("高价位烟标记不是是/否")
    return reasons


def _mark_duplicate_barcodes(rows: list[PriceRow]) -> None:
    counts = Counter(row.barcode for row in rows if row.barcode)
    for row in rows:
        if row.barcode and counts[row.barcode] > 1:
            _append_reason(row, "条码在文件内重复")


def _append_reason(row: PriceRow, reason: str) -> None:
    existing = [item for item in row.anomaly_reasons.split("；") if item]
    if reason in existing:
        return
    existing.append(reason)
    row.anomaly_reasons = "；".join(existing)
    row.review_status = "待审核"


def _relation_of(row: PriceRow) -> str | None:
    if (
        row.market_circulation_price is None
        or row.wholesale_price is None
    ):
        return None
    diff = round(
        float(row.market_circulation_price) - float(row.wholesale_price), 2
    )
    if diff < 0:
        return "倒挂"
    if diff > 0:
        return "溢价"
    return "持平"


def _parse_price(value: Any) -> tuple[float | None, str]:
    if value is None:
        return None, "缺失"
    if isinstance(value, bool):
        return None, f"非数值（{value}）"
    if isinstance(value, (int, float)):
        return float(value), ""
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None, "缺失"
        normalized = stripped.replace(",", "").replace("，", "")
        try:
            return float(normalized), ""
        except ValueError:
            return None, f"非数值（{stripped}）"
    return None, f"非数值（{value}）"


def _normalize_barcode(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else str(value)
    if isinstance(value, int):
        return str(value)
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text


def _average(values) -> float:
    numbers = [float(value) for value in values if value is not None]
    return round(mean(numbers), 2) if numbers else 0.0


def _parse_modified(value: str) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone().replace(tzinfo=None)
    return parsed


def _cell(raw_row: list[Any], index: int) -> Any:
    return raw_row[index] if 0 <= index < len(raw_row) else None


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())
