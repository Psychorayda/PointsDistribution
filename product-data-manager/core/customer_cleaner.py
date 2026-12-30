from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .cleaner import CleanError, parse_version_key

CUSTOMER_FIELDS: tuple[str, ...] = (
    "客户编码",
    "客户名称",
    "所属区县",
    "市场部",
    "客户经理",
    "档位",
    "业态",
    "累计获得积分",
    "累计使用积分",
    "累计过期积分",
    "当前可用积分",
    "即将过期积分",
)

# 兼容两代客户编码：旧导出为 12 位数字（如 341602120024，与许可证号同形），
# 2026-12 起的新导出为 13 位数字（如 0613416052097，与客户档案客户编码同形）。
CUSTOMER_CODE_PATTERN = re.compile(r"^\d{12,13}$")
CN_DIGITS = {
    "一": 1,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}


@dataclass(slots=True)
class CustomerRow:
    row_no: int
    customer_code: str
    customer_name: str
    district: str
    market_dept: str
    manager_name: str
    tier_text: str
    tier_value: int | None
    business_type: str
    earned_points: int | None
    used_points: int | None
    expired_points: int | None
    available_points: int | None
    expiring_points: int | None
    anomaly_reasons: str
    review_status: str

    @property
    def is_pending(self) -> bool:
        return self.review_status == "待审核"


@dataclass(slots=True)
class CustomerCleanResult:
    version_key: str
    source_filename: str
    rows: list[CustomerRow]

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
    def district_count(self) -> int:
        return len({row.district for row in self.rows if row.district})


def parse_tier_value(text: str) -> int | None:
    """把“二十三档”等中文档位转成 23，无法解析时返回 None。"""
    value = text.strip()
    if value.endswith("档"):
        value = value[:-1].strip()
    if not value:
        return None
    if value == "十":
        return 10
    if value.startswith("十"):
        rest = value[1:]
        if len(rest) == 1 and rest in CN_DIGITS:
            return 10 + CN_DIGITS[rest]
        return None
    if value.endswith("十"):
        head = value[:-1]
        if len(head) == 1 and head in CN_DIGITS:
            return CN_DIGITS[head] * 10
        return None
    if "十" in value:
        parts = value.split("十")
        if (
            len(parts) == 2
            and len(parts[0]) == 1
            and len(parts[1]) == 1
            and parts[0] in CN_DIGITS
            and parts[1] in CN_DIGITS
        ):
            return CN_DIGITS[parts[0]] * 10 + CN_DIGITS[parts[1]]
        return None
    if len(value) == 1:
        return CN_DIGITS.get(value)
    return None


def clean_customer_file(
    path: str | Path, original_filename: str | None = None
) -> CustomerCleanResult:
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

        missing = [field for field in CUSTOMER_FIELDS if field not in positions]
        if missing:
            raise CleanError(
                "缺少必要字段："
                + "、".join(missing)
                + "。请确认上传的是客户积分查询导出文件"
            )

        rows: list[CustomerRow] = []
        for excel_row_no, raw_row in enumerate(row_iterator, start=2):
            if not raw_row or all(_is_blank(value) for value in raw_row):
                continue
            rows.append(_build_row(excel_row_no, raw_row, positions))

        if not rows:
            raise CleanError("文件中没有可导入的客户积分数据行")

        _mark_duplicate_codes(rows)
        return CustomerCleanResult(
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
) -> CustomerRow:
    def raw(field: str) -> Any:
        indexes = positions.get(field, ())
        if not indexes:
            return None
        index = indexes[0]
        return raw_row[index] if index < len(raw_row) else None

    def text(field: str) -> str:
        return _text(raw(field))

    reasons: list[str] = []

    customer_code = text("客户编码")
    customer_name = text("客户名称")
    district = text("所属区县")
    market_dept = text("市场部")
    manager_name = text("客户经理")
    tier_text = text("档位")
    business_type = text("业态")

    if not customer_code:
        reasons.append("客户编码为空")
    elif not CUSTOMER_CODE_PATTERN.match(customer_code):
        reasons.append(f"客户编码格式错误（{customer_code}）")
    if not customer_name:
        reasons.append("客户名称为空")
    if not district:
        reasons.append("所属区县为空")
    if not market_dept:
        reasons.append("市场部为空")
    if not manager_name:
        reasons.append("客户经理为空")
    if not business_type:
        reasons.append("业态为空")

    tier_value = None
    if not tier_text:
        reasons.append("档位为空")
    else:
        tier_value = parse_tier_value(tier_text)
        if tier_value is None:
            reasons.append(f"档位格式错误（{tier_text}）")
        elif not 1 <= tier_value <= 30:
            reasons.append(f"档位不在 1–30 范围（{tier_text}）")

    earned_points = _points_with_reason(raw("累计获得积分"), "累计获得积分", reasons)
    used_points = _points_with_reason(raw("累计使用积分"), "累计使用积分", reasons)
    expired_points = _points_with_reason(raw("累计过期积分"), "累计过期积分", reasons)
    available_points = _points_with_reason(
        raw("当前可用积分"), "当前可用积分", reasons
    )
    expiring_points = _points_with_reason(
        raw("即将过期积分"), "即将过期积分", reasons
    )

    for label, value in (
        ("累计获得积分", earned_points),
        ("累计使用积分", used_points),
        ("累计过期积分", expired_points),
        ("当前可用积分", available_points),
        ("即将过期积分", expiring_points),
    ):
        if value is not None and value < 0:
            reasons.append(f"{label}为负数")

    if (
        earned_points is not None
        and used_points is not None
        and expired_points is not None
        and available_points is not None
    ):
        expected = earned_points - used_points - expired_points
        if expected != available_points:
            reasons.append(
                "积分勾稽不平"
                f"（获得-使用-过期={expected}，可用={available_points}）"
            )

    if (
        earned_points is not None
        and used_points is not None
        and used_points > earned_points
    ):
        reasons.append("累计使用积分>累计获得积分")
    if (
        earned_points is not None
        and expired_points is not None
        and expired_points > earned_points
    ):
        reasons.append("累计过期积分>累计获得积分")
    if (
        available_points is not None
        and expiring_points is not None
        and expiring_points > available_points
    ):
        reasons.append("即将过期积分>当前可用积分")

    return CustomerRow(
        row_no=row_no,
        customer_code=customer_code,
        customer_name=customer_name,
        district=district,
        market_dept=market_dept,
        manager_name=manager_name,
        tier_text=tier_text,
        tier_value=tier_value,
        business_type=business_type,
        earned_points=earned_points,
        used_points=used_points,
        expired_points=expired_points,
        available_points=available_points,
        expiring_points=expiring_points,
        anomaly_reasons="；".join(reasons),
        review_status="待审核" if reasons else "正常",
    )


def _mark_duplicate_codes(rows: list[CustomerRow]) -> None:
    counts = Counter(row.customer_code for row in rows if row.customer_code)
    for row in rows:
        if row.customer_code and counts[row.customer_code] > 1:
            _append_reason(row, "客户编码在文件内重复")


def _append_reason(row: CustomerRow, reason: str) -> None:
    existing = [item for item in row.anomaly_reasons.split("；") if item]
    if reason in existing:
        return
    existing.append(reason)
    row.anomaly_reasons = "；".join(existing)
    row.review_status = "待审核"


def _points_with_reason(
    value: Any, label: str, reasons: list[str]
) -> int | None:
    parsed, reason = _parse_points(value)
    if reason:
        reasons.append(f"{label}{reason}")
    return parsed


def _parse_points(value: Any) -> tuple[int | None, str]:
    if value is None:
        return None, "缺失"
    if isinstance(value, bool):
        return None, f"非数值（{value}）"
    if isinstance(value, int):
        return value, ""
    if isinstance(value, float):
        if not value.is_integer():
            return None, f"不是整数（{value}）"
        return int(value), ""
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None, "缺失"
        normalized = stripped.replace(",", "").replace("，", "")
        try:
            return int(normalized), ""
        except ValueError:
            try:
                number = float(normalized)
            except ValueError:
                return None, f"非数值（{stripped}）"
            if not number.is_integer():
                return None, f"不是整数（{stripped}）"
            return int(number), ""
    return None, f"非数值（{value}）"


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())
