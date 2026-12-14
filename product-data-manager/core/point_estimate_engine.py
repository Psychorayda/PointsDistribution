from __future__ import annotations

import copy
import math
from bisect import bisect_right
from decimal import Decimal
from typing import Any, Iterator

CARTONS_PER_BOX = 250

# 画像中的 9 个品规基准上限矩阵（行：积分段，列：品规顺序）。
PROFILE_BOUNDARIES = [0, 10, 100, 300, 500, 1000, 2000, 2500, 3000, 5000]
PROFILE_PRODUCT_CAPS: dict[str, list[int]] = {
    "熊猫（经典细支）89S硬盒": [0, 0, 0, 0, 0, 1, 1, 1, 1, 1],
    "黄鹤楼（漫天游十年）90S硬盒": [0, 0, 0, 0, 0, 0, 0, 1, 1, 1],
    "大前门软盒": [0, 0, 0, 0, 1, 1, 2, 2, 3, 3],
    "利群新版硬盒": [0, 0, 0, 0, 0, 1, 1, 1, 1, 1],
    "南京(炫赫门)97S硬盒": [0, 0, 0, 0, 10, 20, 30, 30, 50, 50],
    "黄山(新制皖烟)硬盒": [2, 2, 5, 30, 40, 60, 60, 60, 60, 60],
    "红双喜硬盒": [0, 0, 0, 0, 0, 1, 2, 2, 4, 4],
    "黄山(硬记忆)硬盒": [3, 3, 3, 5, 10, 20, 40, 40, 50, 50],
    "黄山硬盒": [30, 30, 40, 40, 40, 50, 60, 60, 60, 60],
}

DEFAULT_GUARD = {"retention_ratio": 0.25, "min_units": 1}


class EstimateError(Exception):
    """积分测算计算或参数校验失败。"""


def box_to_carton(box: Any) -> float:
    if box is None or box == "":
        return 0.0
    try:
        value = Decimal(str(box)) * Decimal(CARTONS_PER_BOX)
    except (ArithmeticError, ValueError):
        return 0.0
    return float(value)


def carton_to_box(carton: Any) -> float:
    if carton is None or carton == "":
        return 0.0
    try:
        value = Decimal(str(carton)) / Decimal(CARTONS_PER_BOX)
    except (ArithmeticError, ValueError):
        return 0.0
    return float(value.quantize(Decimal("0.000001")))


def normalize_name(value: Any) -> str:
    import unicodedata

    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.replace(" ", "").replace("\u3000", "")
    return text.strip().lower()


def build_tiers(boundaries: list[int]) -> list[dict[str, Any]]:
    values = [int(item) for item in boundaries]
    tiers: list[dict[str, Any]] = []
    for index, lower in enumerate(values):
        upper = values[index + 1] if index + 1 < len(values) else None
        label = f"{lower}以上" if upper is None else f"{lower}–{upper - 1}"
        tiers.append(
            {
                "seq": index + 1,
                "lower": lower,
                "upper": upper,
                "label": label,
            }
        )
    return tiers


def tier_index(points: int, boundaries: list[int]) -> int:
    return max(0, bisect_right(boundaries, int(points or 0)) - 1)


def product_order_key(product: dict[str, Any]) -> tuple[int, int, int, int]:
    priority = product.get("priority")
    sort_order = product.get("sort_order")
    return (
        int(priority) if priority is not None else 10**9,
        int(sort_order) if sort_order is not None else 10**9,
        int(product.get("seq") or 0),
        int(product.get("id") or 0),
    )


def ordered_enabled_products(detail: dict[str, Any]) -> list[dict[str, Any]]:
    products = [
        product for product in detail.get("products", []) if product.get("enabled")
    ]
    return sorted(products, key=product_order_key)


def ensure_caps(product: dict[str, Any], tier_count: int) -> list[int]:
    caps = product.get("caps") or []
    result: list[int] = []
    for index in range(tier_count):
        value = caps[index] if index < len(caps) else 0
        try:
            result.append(max(0, int(value)))
        except (TypeError, ValueError):
            result.append(0)
    return result


def _normalize_guard(guard: dict[str, Any] | None) -> dict[str, Any]:
    source = guard or {}
    try:
        ratio = float(source.get("retention_ratio", DEFAULT_GUARD["retention_ratio"]))
    except (TypeError, ValueError):
        ratio = float(DEFAULT_GUARD["retention_ratio"])
    ratio = min(1.0, max(0.0, ratio))
    try:
        min_units = int(source.get("min_units", DEFAULT_GUARD["min_units"]))
    except (TypeError, ValueError):
        min_units = int(DEFAULT_GUARD["min_units"])
    min_units = max(0, min_units)
    return {"retention_ratio": ratio, "min_units": min_units}


def guard_required(base_potential: int, guard: dict[str, Any]) -> int:
    if base_potential <= 0:
        return 0
    ratio = float(guard.get("retention_ratio") or 0)
    min_units = int(guard.get("min_units") or 0)
    scaled = math.ceil(base_potential * ratio - 1e-9)
    return max(min_units, scaled, 1 if base_potential > 0 and min_units > 0 else 0)


def calculate_scenario(
    detail: dict[str, Any],
    customers: list[dict[str, Any]],
) -> dict[str, Any]:
    boundaries = [int(item) for item in detail.get("boundaries") or []]
    if not boundaries:
        raise EstimateError("积分区间方案为空，无法测算")
    tiers_meta = build_tiers(boundaries)
    tier_count = len(tiers_meta)
    guard = _normalize_guard(detail.get("guard"))

    products = ordered_enabled_products(detail)
    for product in products:
        try:
            points = int(product.get("points") or 0)
        except (TypeError, ValueError) as exc:
            raise EstimateError(f"商品「{product.get('name')}」本期积分无效") from exc
        if points <= 0:
            raise EstimateError(
                f"商品「{product.get('name')}」本期积分必须大于 0"
            )
    caps_matrix = [ensure_caps(product, tier_count) for product in products]
    points_list = [int(product["points"]) for product in products]
    product_count = len(products)

    tier_customer_count = [0] * tier_count
    tier_total_points = [0] * tier_count
    tier_remaining_points = [0] * tier_count
    tier_total_used = [0] * tier_count
    tier_demand = [[0] * product_count for _ in range(tier_count)]
    tier_used = [[0] * product_count for _ in range(tier_count)]
    tier_base_last = [0] * tier_count
    tier_before_last = [0] * tier_count

    product_demand = [0] * product_count
    product_used = [0] * product_count

    total_points = 0
    total_used = 0
    total_remaining = 0
    zero_points_count = 0
    redeemed_count = 0
    unredeemed_count = 0
    min_points = min(points_list) if points_list else 0
    below_min_count = 0
    last_points = points_list[-1] if points_list else 0

    for customer in customers:
        initial = int(customer.get("available_points") or 0)
        tier = tier_index(initial, boundaries)
        remaining = initial
        used_total = 0
        tier_customer_count[tier] += 1
        tier_total_points[tier] += initial
        total_points += initial
        if initial == 0:
            zero_points_count += 1
        if product_count and initial < min_points:
            below_min_count += 1
        if product_count:
            tier_base_last[tier] += initial // last_points

        for index, product in enumerate(products):
            points = points_list[index]
            if index == product_count - 1:
                tier_before_last[tier] += remaining // last_points
            cap = caps_matrix[index][tier]
            theoretical = remaining // points
            actual = theoretical if theoretical < cap else cap
            used = actual * points
            if used:
                remaining -= used
                used_total += used
                product_demand[index] += actual
                product_used[index] += used
                tier_demand[tier][index] += actual
                tier_used[tier][index] += used

        final_remaining = remaining
        tier_remaining_points[tier] += final_remaining
        tier_total_used[tier] += used_total
        total_used += used_total
        total_remaining += final_remaining
        if used_total > 0:
            redeemed_count += 1
        else:
            unredeemed_count += 1

    total_demand_units = sum(product_demand)
    total_demand_box = round(total_demand_units / CARTONS_PER_BOX, 3)
    total_demand_carton = float(total_demand_units)

    tier_policy: list[list[dict[str, int]]] = []
    for tier in range(tier_count):
        cumulative = 0
        row: list[dict[str, int]] = []
        for index, product in enumerate(products):
            single = points_list[index] * caps_matrix[index][tier]
            cumulative += single
            row.append(
                {
                    "policy_points": single,
                    "policy_cumulative_points": cumulative,
                }
            )
        tier_policy.append(row)

    tier_results: list[dict[str, Any]] = []
    for tier in range(tier_count):
        meta = tiers_meta[tier]
        per_product = []
        for index, product in enumerate(products):
            per_product.append(
                {
                    "product_id": product.get("id"),
                    "name": product.get("name"),
                    "demand_units": tier_demand[tier][index],
                    "demand_box": round(
                        tier_demand[tier][index] / CARTONS_PER_BOX, 3
                    ),
                    "used_points": tier_used[tier][index],
                    "policy_points": tier_policy[tier][index]["policy_points"],
                    "policy_cumulative_points": tier_policy[tier][index][
                        "policy_cumulative_points"
                    ],
                    "cap": caps_matrix[index][tier],
                }
            )
        base_last = tier_base_last[tier]
        before_last = tier_before_last[tier]
        required = guard_required(base_last, guard)
        retention = (
            (before_last / base_last) if base_last > 0 else 1.0
        )
        guard_ok = True if product_count <= 1 else before_last >= required
        tier_results.append(
            {
                **meta,
                "customer_count": tier_customer_count[tier],
                "total_points": tier_total_points[tier],
                "avg_points": round(
                    tier_total_points[tier] / tier_customer_count[tier], 2
                )
                if tier_customer_count[tier]
                else 0,
                "total_demand_units": sum(tier_demand[tier]),
                "total_demand_box": round(
                    sum(tier_demand[tier]) / CARTONS_PER_BOX, 3
                ),
                "total_used_points": tier_total_used[tier],
                "remaining_points": tier_remaining_points[tier],
                "usage_rate": round(
                    tier_total_used[tier] / tier_total_points[tier] * 100, 2
                )
                if tier_total_points[tier]
                else 0,
                "remaining_ratio": round(
                    tier_remaining_points[tier] / tier_total_points[tier] * 100, 2
                )
                if tier_total_points[tier]
                else 0,
                "per_product": per_product,
                "last_base_potential": base_last,
                "last_before_potential": before_last,
                "last_guard_required": required,
                "last_retention_rate": round(retention * 100, 2)
                if base_last > 0
                else 100.0,
                "last_guard_ok": guard_ok,
                "last_actual_units": (
                    tier_demand[tier][product_count - 1]
                    if product_count
                    else 0
                ),
            }
        )

    product_results: list[dict[str, Any]] = []
    total_stock_box = 0.0
    total_stock_carton = 0.0
    total_target_box = 0.0
    total_target_carton = 0.0
    warnings: list[dict[str, Any]] = []
    for index, product in enumerate(products):
        points = points_list[index]
        demand_units = product_demand[index]
        demand_box = round(demand_units / CARTONS_PER_BOX, 3)
        used_points = product_used[index]
        stock_box = float(product.get("stock_box") or 0)
        stock_carton = float(product.get("stock_carton") or 0)
        target_carton = float(product.get("target_carton") or 0)
        target_box = float(
            product.get("target_box")
            if product.get("target_box") is not None
            else carton_to_box(target_carton)
        )
        total_stock_box += stock_box
        total_stock_carton += stock_carton
        total_target_box += target_box
        total_target_carton += target_carton
        standalone_units = sum(
            int(customer.get("available_points") or 0) // points
            for customer in customers
        )
        gap_target_units = demand_units - target_carton
        gap_target_box = round(gap_target_units / CARTONS_PER_BOX, 3)
        gap_stock_box = round((demand_units - stock_carton) / CARTONS_PER_BOX, 3)
        target_achievement = (
            round(demand_units / target_carton * 100, 2)
            if target_carton > 0
            else None
        )
        coverage_rate = (
            round(demand_units / stock_carton * 100, 2)
            if stock_carton > 0
            else None
        )
        result = {
            "id": product.get("id"),
            "item_id": product.get("item_id"),
            "name": product.get("name"),
            "barcode": product.get("barcode"),
            "manufacturer": product.get("manufacturer"),
            "inventory_code": product.get("inventory_code"),
            "points": points,
            "priority_rank": index + 1,
            "priority": product.get("priority"),
            "sort_order": product.get("sort_order"),
            "match_status": product.get("match_status"),
            "match_note": product.get("match_note"),
            "stock_box": stock_box,
            "stock_carton": stock_carton,
            "target_box": target_box,
            "target_carton": target_carton,
            "demand_units": demand_units,
            "demand_carton": float(demand_units),
            "demand_box": demand_box,
            "used_points": used_points,
            "used_share": round(used_points / total_used * 100, 2)
            if total_used
            else 0,
            "gap_target_units": round(gap_target_units, 3),
            "gap_target_box": gap_target_box,
            "gap_stock_box": gap_stock_box,
            "target_achievement": target_achievement,
            "coverage_rate": coverage_rate,
            "standalone_demand_units": standalone_units,
            "standalone_demand_box": round(standalone_units / CARTONS_PER_BOX, 3),
            "caps": caps_matrix[index],
        }
        product_results.append(result)

        if str(product.get("match_status") or "") in {
            "not_found",
            "manual_missing",
            "missing_version",
        }:
            warnings.append(
                {
                    "level": "danger",
                    "type": "inventory_match",
                    "product_id": product.get("id"),
                    "message": f"「{product.get('name')}」未匹配到库存，请手工指定库存编码或在库存模块确认该商品",
                }
            )
        if target_carton > 0 and demand_units > target_carton + 0.001:
            warnings.append(
                {
                    "level": "warning",
                    "type": "over_target",
                    "product_id": product.get("id"),
                    "message": f"「{product.get('name')}」预计消耗 {demand_box:.3f} 箱，超出目标 {abs(gap_target_box):.3f} 箱",
                }
            )
        elif target_carton > 0 and demand_units + 0.5 < target_carton:
            warnings.append(
                {
                    "level": "info",
                    "type": "under_target",
                    "product_id": product.get("id"),
                    "message": f"「{product.get('name')}」预计消耗 {demand_box:.3f} 箱，低于目标 {abs(gap_target_box):.3f} 箱",
                }
            )
        if stock_carton > 0 and demand_units > stock_carton + 0.001:
            warnings.append(
                {
                    "level": "warning",
                    "type": "over_stock",
                    "product_id": product.get("id"),
                    "message": f"「{product.get('name')}」预计消耗超过当前库存 {abs(gap_stock_box):.3f} 箱",
                }
            )

    if not products:
        warnings.append(
            {
                "level": "danger",
                "type": "no_product",
                "message": "当前没有启用的激励商品，无法测算",
            }
        )

    for tier in tier_results:
        if not tier["last_guard_ok"]:
            warnings.append(
                {
                    "level": "danger",
                    "type": "tier_guard",
                    "tier_seq": tier["seq"],
                    "message": f"积分段 {tier['label']} 末位商品保底不足：保留率 {tier['last_retention_rate']:.2f}%（要求至少 {tier['last_guard_required']} 条可兑潜力）",
                }
            )

    summary = {
        "customer_count": len(customers),
        "total_points": total_points,
        "total_used_points": total_used,
        "remaining_points": total_remaining,
        "usage_rate": round(total_used / total_points * 100, 2)
        if total_points
        else 0,
        "remaining_ratio": round(total_remaining / total_points * 100, 2)
        if total_points
        else 0,
        "total_demand_units": total_demand_units,
        "total_demand_carton": total_demand_carton,
        "total_demand_box": total_demand_box,
        "total_stock_box": round(total_stock_box, 3),
        "total_stock_carton": round(total_stock_carton, 3),
        "total_target_box": round(total_target_box, 3),
        "total_target_carton": round(total_target_carton, 3),
        "gap_to_stock_box": round(
            total_demand_box - total_stock_box, 3
        ),
        "gap_to_target_box": round(
            total_demand_box - total_target_box, 3
        ),
        "coverage_rate": round(
            total_demand_carton / total_stock_carton * 100, 2
        )
        if total_stock_carton
        else None,
        "target_achievement": round(
            total_demand_carton / total_target_carton * 100, 2
        )
        if total_target_carton
        else None,
        "zero_points_count": zero_points_count,
        "below_min_points_count": below_min_count,
        "redeemed_count": redeemed_count,
        "unredeemed_count": unredeemed_count,
        "enabled_product_count": product_count,
    }

    return {
        "summary": summary,
        "tiers": tier_results,
        "products": product_results,
        "warnings": warnings,
        "guard": guard,
        "bounds": {
            "cartons_per_box": CARTONS_PER_BOX,
            "boundaries": boundaries,
            "tier_count": tier_count,
        },
    }


def simulate_customer_steps(
    customer: dict[str, Any],
    boundaries: list[int],
    products: list[dict[str, Any]],
    caps_matrix: list[list[int]],
) -> dict[str, Any]:
    initial = int(customer.get("available_points") or 0)
    tier = tier_index(initial, boundaries)
    remaining = initial
    steps = []
    total_used = 0
    for index, product in enumerate(products):
        points = int(product["points"])
        cap = caps_matrix[index][tier]
        theoretical = remaining // points
        actual = theoretical if theoretical < cap else cap
        used = actual * points
        if used:
            remaining -= used
            total_used += used
        steps.append(
            {
                "product_id": product.get("id"),
                "name": product.get("name"),
                "points": points,
                "theoretical": theoretical,
                "cap": cap,
                "actual": actual,
                "used": used,
                "remaining": remaining,
            }
        )
    return {
        "customer_code": customer.get("customer_code", ""),
        "customer_name": customer.get("customer_name", ""),
        "district": customer.get("district", ""),
        "tier_text": customer.get("tier_text", ""),
        "available_points": initial,
        "tier_seq": tier + 1,
        "tier_label": build_tiers(boundaries)[tier]["label"],
        "steps": steps,
        "total_used": total_used,
        "final_remaining": remaining,
        "usage_rate": round(total_used / initial * 100, 2) if initial else 0,
        "redeemed": total_used > 0,
    }


def iter_customer_details(
    customers: list[dict[str, Any]],
    detail: dict[str, Any],
) -> Iterator[dict[str, Any]]:
    boundaries = [int(item) for item in detail.get("boundaries") or []]
    tier_count = len(boundaries)
    products = ordered_enabled_products(detail)
    caps_matrix = [ensure_caps(product, tier_count) for product in products]
    for customer in customers:
        yield simulate_customer_steps(
            customer, boundaries, products, caps_matrix
        )


def apply_estimate_overrides(
    detail: dict[str, Any], payload: dict[str, Any] | None
) -> dict[str, Any]:
    """把前端未保存的配置覆盖到方案副本上，用于实时计算/预设预览。"""
    if not payload:
        return detail
    candidate = copy.deepcopy(detail)
    guard_payload = payload.get("guard")
    if guard_payload:
        guard = _normalize_guard(candidate.get("guard"))
        try:
            guard["retention_ratio"] = min(
                1.0,
                max(
                    0.0,
                    float(
                        guard_payload.get(
                            "retention_ratio", guard["retention_ratio"]
                        )
                    ),
                ),
            )
        except (TypeError, ValueError):
            pass
        try:
            guard["min_units"] = max(
                0,
                int(guard_payload.get("min_units", guard["min_units"])),
            )
        except (TypeError, ValueError):
            pass
        candidate["guard"] = guard

    product_map = {
        int(product["id"]): product
        for product in candidate.get("products", [])
    }
    for item in payload.get("products") or []:
        product = product_map.get(int(item.get("id")))
        if product is None:
            continue
        if item.get("priority") is not None:
            product["priority"] = int(item["priority"])
        if item.get("sort_order") is not None:
            product["sort_order"] = int(item["sort_order"])
        if item.get("points") is not None:
            product["points"] = max(0, int(item["points"]))
        if item.get("enabled") is not None:
            product["enabled"] = bool(item["enabled"])
        if item.get("inventory_code") is not None:
            product["inventory_code"] = str(item["inventory_code"])
        if item.get("target_carton") is not None:
            try:
                target_carton = max(0.0, float(item["target_carton"]))
            except (TypeError, ValueError):
                target_carton = float(product.get("target_carton") or 0)
            product["target_carton"] = round(target_carton, 6)
            product["target_box"] = carton_to_box(target_carton)
        elif item.get("target_box") is not None:
            try:
                target_box = max(0.0, float(item["target_box"]))
            except (TypeError, ValueError):
                target_box = float(product.get("target_box") or 0)
            product["target_box"] = round(target_box, 6)
            product["target_carton"] = round(box_to_carton(target_box), 6)

    tier_count = len(candidate.get("boundaries") or [])
    for product in candidate.get("products", []):
        if not isinstance(product.get("caps"), list):
            product["caps"] = ensure_caps(product, tier_count)
    for item in payload.get("caps") or []:
        product = product_map.get(int(item.get("product_id")))
        if product is None:
            continue
        tier_seq = int(item.get("tier_seq") or 0)
        if not (1 <= tier_seq <= tier_count):
            continue
        caps = product.get("caps")
        if not isinstance(caps, list) or len(caps) < tier_count:
            caps = ensure_caps(product, tier_count)
            product["caps"] = caps
        try:
            caps[tier_seq - 1] = max(0, int(item.get("cap") or 0))
        except (TypeError, ValueError):
            caps[tier_seq - 1] = 0
    return candidate


def has_profile_products(detail: dict[str, Any]) -> bool:
    products = ordered_enabled_products(detail)
    names = [normalize_name(product.get("name")) for product in products]
    profile_names = [normalize_name(name) for name in PROFILE_PRODUCT_CAPS]
    return len(names) == len(profile_names) and set(names) == set(profile_names)


def profile_caps_for_detail(detail: dict[str, Any]) -> dict[int, list[int]] | None:
    if not has_profile_products(detail):
        return None
    boundaries = [int(item) for item in detail.get("boundaries") or []]
    if boundaries != PROFILE_BOUNDARIES:
        return None
    normalized_profile = {
        normalize_name(name): caps
        for name, caps in PROFILE_PRODUCT_CAPS.items()
    }
    products = ordered_enabled_products(detail)
    result: dict[int, list[int]] = {}
    for product in products:
        caps = normalized_profile.get(normalize_name(product.get("name")))
        if caps is None:
            return None
        result[int(product["id"])] = list(caps)
    return result
