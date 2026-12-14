from __future__ import annotations

from collections import Counter
from typing import Any, Iterable


def canonical_value(value: Any) -> str:
    """把字段值统一成筛选选项使用的字符串。"""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return format(value, "g")
    return str(value).strip()


def normalize_filter_values(value: Any) -> list[str]:
    """把筛选参数统一成值列表；显式传入空字符串时表示筛选空值。"""
    if value is None:
        return []
    if isinstance(value, dict):
        value = value.get("values", [])
    if isinstance(value, (list, tuple, set)):
        return [canonical_value(item) for item in value]
    text = canonical_value(value)
    return [text] if text else []


def _match_status(item: dict[str, Any], values: list[str]) -> bool:
    selected = set(values)
    if "all" in selected:
        return True
    if "normal" in selected and item.get("review_status") == "正常":
        return True
    if "pending" in selected and item.get("review_status") == "待审核":
        return True
    if "cleared" in selected and int(item.get("anomaly_cleared") or 0) == 1:
        return True
    return False


def _match_relation(item: dict[str, Any], relation: str) -> bool:
    if relation == "inversion":
        return item.get("price_relation") == "倒挂"
    if relation == "premium":
        return item.get("price_relation") == "溢价"
    if relation == "flat":
        return item.get("price_relation") == "持平"
    if relation == "retail_below":
        diff = item.get("retail_wholesale_diff")
        return diff is not None and diff < 0
    return True


def apply_filters(
    items: Iterable[dict[str, Any]],
    filters: dict[str, Any] | None,
    *,
    kind: str = "",
) -> list[dict[str, Any]]:
    """按字段值列表筛选记录，同时兼容状态、积分档位、价格关系等业务字段。"""
    result = list(items)
    for key, raw in (filters or {}).items():
        values = normalize_filter_values(raw)
        if not values:
            continue
        if key == "status":
            result = [item for item in result if _match_status(item, values)]
            continue
        if key == "point_tiers" and kind == "customer":
            selected = set(values)
            result = [
                item
                for item in result
                if canonical_value(item.get("point_tier")) in selected
            ]
            continue
        if key == "relation" and kind == "price":
            result = [
                item
                for item in result
                if any(_match_relation(item, value) for value in values)
            ]
            continue
        field = "tag" if key == "tags" and kind == "product" else key
        selected = set(values)
        result = [
            item
            for item in result
            if canonical_value(item.get(field)) in selected
        ]
    return result


def build_filter_options(
    items: Iterable[dict[str, Any]],
    field: str,
    search: str = "",
    limit: int = 200,
) -> dict[str, Any]:
    """统计字段可选值，供表头多选筛选使用。"""
    counts: Counter[str] = Counter()
    for item in items:
        counts[canonical_value(item.get(field))] += 1

    entries = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    keyword = (search or "").strip().lower()
    if keyword:
        entries = [
            pair
            for pair in entries
            if keyword in pair[0].lower()
            or (pair[0] == "" and keyword in "（空值）")
        ]

    total = len(entries)
    capped = min(max(1, int(limit or 200)), 500)
    options = [
        {
            "value": value,
            "label": "（空值）" if value == "" else value,
            "count": count,
        }
        for value, count in entries[:capped]
    ]
    return {"options": options, "total": total}
