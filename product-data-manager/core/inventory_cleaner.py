from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .cleaner import CleanError

WAREHOUSE_GROUP = "亳州业务库"
AVAILABLE_HEADER = "总可用数"
CODE_FALLBACK_INDEX = 0
NAME_FALLBACK_INDEX = 1
QTY_FALLBACK_INDEX = 5

CODE_PATTERN = re.compile(r"^\d{9}$")
TOTAL_ROW_LABELS = {"合计", "总计", "小计"}


@dataclass(slots=True)
class InventoryRow:
    row_no: int
    code: str
    name: str
    qty: float | None
    anomaly_reasons: str
    review_status: str

    @property
    def is_pending(self) -> bool:
        return self.review_status == "待审核"


@dataclass(slots=True)
class InventoryCleanResult:
    version_key: str
    source_filename: str
    rows: list[InventoryRow]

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
        return len({row.code for row in self.rows if row.code})

    @property
    def total_qty(self) -> float:
        return round(
            sum(row.qty for row in self.rows if row.qty is not None), 6
        )


def normalize_snapshot_date(value: str) -> str:
    """把用户选择的日期统一成 YYYY-MM-DD，作为数据版本号。"""
    raw = str(value or "").strip()
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            parsed = datetime.strptime(raw, fmt)
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            continue
    raise CleanError(f"版本日期 {value or '为空'} 不是有效日期，请重新选择")


def clean_inventory_file(
    path: str | Path,
    original_filename: str | None = None,
    snapshot_date: str | None = None,
) -> InventoryCleanResult:
    path = Path(path)
    filename = Path(original_filename or path.name).name
    if Path(filename).suffix.lower() != ".xlsx":
        raise CleanError("仅支持 .xlsx 文件，请先将文件另存为 Excel 2007+ 格式")

    version_key = normalize_snapshot_date(snapshot_date or "")

    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - 把底层解析错误转成可读提示
        raise CleanError(f"无法读取 Excel 文件：{exc}") from exc

    try:
        if not workbook.sheetnames:
            raise CleanError("工作簿中没有工作表")

        worksheet = workbook.worksheets[0]
        row_iterator = worksheet.iter_rows(values_only=True)
        first_row = next(row_iterator, None)
        second_row = next(row_iterator, None)
        if first_row is None or second_row is None:
            raise CleanError("工作表为空或缺少两层表头，无法解析")

        code_index, name_index, qty_index = _resolve_columns(
            first_row, second_row
        )

        rows: list[InventoryRow] = []
        for excel_row_no, raw_row in enumerate(row_iterator, start=3):
            if not raw_row or all(_is_blank(value) for value in raw_row):
                continue
            code = _text(_cell(raw_row, code_index))
            name = _text(_cell(raw_row, name_index))
            if code in TOTAL_ROW_LABELS or name in TOTAL_ROW_LABELS:
                continue
            rows.append(
                _build_row(excel_row_no, raw_row, code_index, name_index, qty_index)
            )

        if not rows:
            raise CleanError("文件中没有可导入的库存数据行")

        _mark_duplicate_codes(rows)
        return InventoryCleanResult(
            version_key=version_key,
            source_filename=filename,
            rows=rows,
        )
    finally:
        workbook.close()


def _resolve_columns(
    first_row: tuple[Any, ...], second_row: tuple[Any, ...]
) -> tuple[int, int, int]:
    """按表头定位编码、名称与“亳州业务库-总可用数”列。"""
    group_start = None
    for index, value in enumerate(first_row):
        if WAREHOUSE_GROUP in _text(value):
            group_start = index
            break
    if group_start is None:
        raise CleanError(
            f"未找到“{WAREHOUSE_GROUP}”表头组，请确认上传的是库存查询导出文件"
        )

    group_end = len(second_row)
    for index in range(group_start + 1, len(first_row)):
        if _text(first_row[index]):
            group_end = index
            break

    qty_index = None
    for index in range(group_start, min(group_end, len(second_row))):
        if AVAILABLE_HEADER in _text(second_row[index]):
            qty_index = index
            break
    if qty_index is None:
        for index in range(group_start, min(group_end, len(second_row))):
            if "可用" in _text(second_row[index]):
                qty_index = index
                break
    if qty_index is None:
        raise CleanError(
            f"“{WAREHOUSE_GROUP}”表头组下未找到“{AVAILABLE_HEADER}（箱）”字段"
        )

    code_index = CODE_FALLBACK_INDEX
    name_index = NAME_FALLBACK_INDEX
    code_found = name_found = False
    for row in (first_row, second_row):
        for index, value in enumerate(row):
            text = _text(value)
            if not code_found and "卷烟编码" in text:
                code_index = index
                code_found = True
            if not name_found and "卷烟名称" in text:
                name_index = index
                name_found = True
    if not code_found:
        code_index = CODE_FALLBACK_INDEX
    if not name_found:
        name_index = NAME_FALLBACK_INDEX

    return code_index, name_index, qty_index


def _build_row(
    row_no: int,
    raw_row: tuple[Any, ...],
    code_index: int,
    name_index: int,
    qty_index: int,
) -> InventoryRow:
    reasons: list[str] = []

    code = _text(_cell(raw_row, code_index))
    name = _text(_cell(raw_row, name_index))
    qty, qty_reason = _parse_qty(_cell(raw_row, qty_index))

    if not code:
        reasons.append("编码为空")
    elif not CODE_PATTERN.match(code):
        reasons.append(f"编码格式错误（{code}）")
    if not name:
        reasons.append("名称为空")

    if qty_reason:
        reasons.append(f"总可用数{qty_reason}")
    elif qty is not None and qty < 0:
        reasons.append("总可用数为负数")

    return InventoryRow(
        row_no=row_no,
        code=code,
        name=name,
        qty=qty,
        anomaly_reasons="；".join(reasons),
        review_status="待审核" if reasons else "正常",
    )


def _mark_duplicate_codes(rows: list[InventoryRow]) -> None:
    counts = Counter(row.code for row in rows if row.code)
    for row in rows:
        if row.code and counts[row.code] > 1:
            _append_reason(row, "编码在文件内重复")


def _append_reason(row: InventoryRow, reason: str) -> None:
    existing = [item for item in row.anomaly_reasons.split("；") if item]
    if reason in existing:
        return
    existing.append(reason)
    row.anomaly_reasons = "；".join(existing)
    row.review_status = "待审核"


def _parse_qty(value: Any) -> tuple[float | None, str]:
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


def _cell(raw_row: tuple[Any, ...], index: int) -> Any:
    return raw_row[index] if 0 <= index < len(raw_row) else None


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())
