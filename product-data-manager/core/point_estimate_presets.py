from __future__ import annotations

import copy
from bisect import bisect_left
from typing import Any

from .point_estimate_engine import (
    DEFAULT_GUARD,
    EstimateError,
    build_tiers,
    calculate_scenario,
    ensure_caps,
    guard_required,
    normalize_name,
    ordered_enabled_products,
    profile_caps_for_detail,
    tier_index,
)

PRESET_LABELS = {
    "balanced": {
        "label": "库存均衡方案",
        "description": "以库存/目标为基准，若目标积分总量超过可用积分则等比例缩放，争取各商品覆盖均衡，并保留末位商品基础保底。",
    },
    "priority": {
        "label": "优先级保量方案",
        "description": "严格按优先级顺序优先满足高优先级商品目标，剩余积分再分配给后续商品，同时保留末位商品基础保底。",
    },
    "tail_guard": {
        "label": "末位保底方案",
        "description": "提高末位商品在各积分段的可兑潜力保留率（默认不低于 80%），再分配前面优先级商品，避免末位商品在某积分段断档。",
    },
    "high_tier": {
        "label": "高分段去化方案",
        "description": "目标仍受库存约束，但把更多需求分配给高积分段客户，优先消耗高积分客户的沉淀积分。",
    },
    "history": {
        "label": "历史/画像基准方案",
        "description": "启用商品与画像 9 品规一致且积分段一致时加载画像基准上限矩阵；否则加载上一套历史方案，否则保留当前上限。",
    },
}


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
    return {"retention_ratio": ratio, "min_units": max(0, min_units)}


class _TierCurve:
    """某积分段某商品的“上限 -> 需求”曲线。"""

    def __init__(self, quantities: list[int], max_safe: int) -> None:
        self.values = sorted(quantities)
        self.prefix = [0]
        for value in self.values:
            self.prefix.append(self.prefix[-1] + value)
        self.max_q = self.values[-1] if self.values else 0
        self.max_safe = max(0, min(int(max_safe), self.max_q))

    def demand(self, cap: int) -> int:
        if cap <= 0 or not self.values:
            return 0
        cap = min(int(cap), self.max_q)
        index = bisect_left(self.values, cap)
        return self.prefix[index] + (len(self.values) - index) * cap

    def marginal(self, cap: int) -> int:
        """从 cap 增加 1 条上限时新增的需求。"""
        if not self.values or cap < 0:
            return 0
        target = cap + 1
        index = bisect_left(self.values, target)
        return len(self.values) - index

    def loss(self, cap: int) -> int:
        if cap <= 0 or not self.values:
            return 0
        index = bisect_left(self.values, cap)
        return len(self.values) - index

    def cap_for_demand(self, desired: float) -> int:
        if desired <= 0 or self.max_safe <= 0:
            return 0
        if self.demand(self.max_safe) <= desired:
            return self.max_safe
        low, high = 0, self.max_safe
        while low < high:
            mid = (low + high) // 2
            if self.demand(mid) >= desired:
                high = mid
            else:
                low = mid + 1
        upper = low
        lower = max(0, upper - 1)
        if abs(self.demand(lower) - desired) <= abs(self.demand(upper) - desired):
            return lower
        return upper


def _last_potential(
    indices: list[int],
    remaining: list[int],
    points: int,
    last_points: int,
    cap: int,
) -> int:
    total = 0
    for index in indices:
        value = remaining[index]
        qty = value // points
        if qty > cap:
            qty = cap
        total += (value - qty * points) // last_points
    return total


def _max_safe_cap(
    indices: list[int],
    remaining: list[int],
    points: int,
    last_points: int,
    max_q: int,
    required: int,
) -> int:
    if required <= 0:
        return max_q
    if _last_potential(indices, remaining, points, last_points, 0) < required:
        return 0
    low, high = 0, max_q
    while low < high:
        mid = (low + high + 1) // 2
        if _last_potential(
            indices, remaining, points, last_points, mid
        ) >= required:
            low = mid
        else:
            high = mid - 1
    return low


def _choose_caps(
    curves: list[_TierCurve],
    weights: list[float],
    target: float,
) -> list[int]:
    """在分段上限为整数、边际需求离散的情况下，尽量贴近目标需求。

    逐个“1 条上限”增量搜索，但优先选择不超过目标且最接近目标的增量，
    避免因某段一次性增加过多需求而大幅 overshoot。
    """
    tier_count = len(curves)
    if target <= 0:
        return [0] * tier_count
    target_int = int(round(target))
    caps = [0] * tier_count
    demand_total = 0
    best_caps = list(caps)
    best_diff = abs(demand_total - target_int)
    # 权重只用于从未命中时挑选同增益下的偏好段，不改变精确贴近目标的原则。
    order_bias = [
        weights[tier] if tier < len(weights) and weights[tier] > 0 else 0.0
        for tier in range(tier_count)
    ]

    max_steps = sum(curve.max_safe for curve in curves)
    for _ in range(max_steps + 1):
        feasible: list[tuple[int, int]] = []
        overshoot: list[tuple[int, int]] = []
        for tier, curve in enumerate(curves):
            if caps[tier] >= curve.max_safe:
                continue
            # 上限按积分段尽量单调不减；但若更高积分段已无可用空间，则不强求。
            if (
                tier + 1 < tier_count
                and caps[tier] >= caps[tier + 1]
                and caps[tier + 1] < curves[tier + 1].max_safe
            ):
                continue
            current = curve.demand(caps[tier])
            new_total = demand_total - current + curve.demand(caps[tier] + 1)
            if new_total <= target_int:
                feasible.append((new_total, tier))
            else:
                overshoot.append((new_total, tier))
        if not feasible and not overshoot:
            break
        if feasible:
            max_total = max(item[0] for item in feasible)
            candidates = [item for item in feasible if item[0] == max_total]
            _, tier = max(
                candidates, key=lambda item: (order_bias[item[1]], -item[1])
            )
            caps[tier] += 1
            demand_total = max_total
        else:
            # 所有增量都会超过目标：选择最接近目标的那个增量作为最终尝试。
            new_total, tier = min(
                overshoot,
                key=lambda item: (
                    abs(item[0] - target_int),
                    -order_bias[item[1]],
                    item[1],
                ),
            )
            caps[tier] += 1
            demand_total = new_total
        diff = abs(demand_total - target_int)
        if diff < best_diff:
            best_diff = diff
            best_caps = list(caps)
        if diff == 0:
            break
        if not feasible:
            # 已超过目标且所有后续增量只会增大需求，直接结束。
            break

    return best_caps


def _solve_caps(
    customers: list[dict[str, Any]],
    boundaries: list[int],
    products: list[dict[str, Any]],
    targets: list[int],
    guard: dict[str, Any],
    tier_weight_mode: str,
) -> dict[int, list[int]]:
    tier_meta = build_tiers(boundaries)
    tier_count = len(tier_meta)
    customer_points = [
        int(customer.get("available_points") or 0) for customer in customers
    ]
    customer_tiers = [
        tier_index(points, boundaries) for points in customer_points
    ]
    tier_indices: list[list[int]] = [[] for _ in range(tier_count)]
    for index, tier in enumerate(customer_tiers):
        tier_indices[tier].append(index)

    points_list = [int(product["points"]) for product in products]
    last_points = points_list[-1]
    base_last = [0] * tier_count
    for index, tier in enumerate(customer_tiers):
        base_last[tier] += customer_points[index] // last_points
    required_last = [
        guard_required(value, guard) for value in base_last
    ]

    remaining = list(customer_points)
    caps_by_product: dict[int, list[int]] = {}
    product_count = len(products)

    for product_index, product in enumerate(products):
        points = points_list[product_index]
        quantities_by_tier: list[list[int]] = [[] for _ in range(tier_count)]
        for index, tier in enumerate(customer_tiers):
            quantities_by_tier[tier].append(remaining[index] // points)

        is_last = product_index == product_count - 1
        max_safes: list[int] = []
        for tier in range(tier_count):
            quantities = quantities_by_tier[tier]
            max_q = max(quantities) if quantities else 0
            if is_last or points == last_points:
                max_safes.append(max_q)
            else:
                max_safes.append(
                    _max_safe_cap(
                        tier_indices[tier],
                        remaining,
                        points,
                        last_points,
                        max_q,
                        required_last[tier],
                    )
                )
        curves = [
            _TierCurve(quantities_by_tier[tier], max_safes[tier])
            for tier in range(tier_count)
        ]

        if tier_weight_mode == "high_tier":
            weights = [
                float(sum(remaining[index] for index in tier_indices[tier]))
                * (1 + 2 * tier)
                for tier in range(tier_count)
            ]
        else:
            weights = [
                float(sum(remaining[index] for index in tier_indices[tier]))
                for tier in range(tier_count)
            ]

        target = max(0, int(targets[product_index]))
        max_demand = sum(curve.demand(curve.max_safe) for curve in curves)
        if target >= max_demand:
            caps = [curve.max_safe for curve in curves]
        elif target <= 0:
            caps = [0] * tier_count
        elif tier_weight_mode == "high_tier":
            # 高分段去化：优先把需求分配给高积分段，再逐段向下。
            caps = [0] * tier_count
            remaining_target = float(target)
            for tier in range(tier_count - 1, -1, -1):
                if remaining_target <= 0:
                    break
                curve = curves[tier]
                max_demand_tier = curve.demand(curve.max_safe)
                if max_demand_tier <= 0:
                    continue
                desired = min(remaining_target, max_demand_tier)
                cap = curve.cap_for_demand(desired)
                if (
                    tier + 1 < tier_count
                    and caps[tier + 1] > 0
                    and cap > caps[tier + 1]
                ):
                    cap = caps[tier + 1]
                caps[tier] = min(cap, curve.max_safe)
                remaining_target -= curve.demand(caps[tier])
        else:
            caps = _choose_caps(curves, weights, float(target))

        for tier in range(tier_count - 2, -1, -1):
            if caps[tier + 1] > 0 and caps[tier] > caps[tier + 1]:
                caps[tier] = caps[tier + 1]

        caps_by_product[int(product["id"])] = caps
        for index, tier in enumerate(customer_tiers):
            qty = remaining[index] // points
            if qty > caps[tier]:
                qty = caps[tier]
            remaining[index] -= qty * points

    return caps_by_product


def _target_units(products: list[dict[str, Any]]) -> list[int]:
    targets = []
    for product in products:
        try:
            value = float(product.get("target_carton") or 0)
        except (TypeError, ValueError):
            value = 0.0
        targets.append(max(0, int(round(value))))
    return targets


def _scale_targets(
    customers: list[dict[str, Any]],
    boundaries: list[int],
    products: list[dict[str, Any]],
    guard: dict[str, Any],
) -> list[int]:
    targets = _target_units(products)
    points_list = [int(product["points"]) for product in products]
    total_points = sum(
        int(customer.get("available_points") or 0) for customer in customers
    )
    tier_meta = build_tiers(boundaries)
    tier_count = len(tier_meta)
    last_points = points_list[-1]
    base_last = [0] * tier_count
    for customer in customers:
        initial = int(customer.get("available_points") or 0)
        tier = tier_index(initial, boundaries)
        base_last[tier] += initial // last_points
    reserve_points = sum(
        guard_required(value, guard) * last_points for value in base_last
    )
    available = max(0, total_points - reserve_points)
    total_target_points = sum(
        targets[index] * points_list[index]
        for index in range(len(products))
    )
    if total_target_points > available and total_target_points > 0:
        factor = available / total_target_points
        targets = [
            max(0, int(round(target * factor))) for target in targets
        ]
    return targets


def _with_caps(
    detail: dict[str, Any],
    caps_by_product: dict[int, list[int]],
    guard: dict[str, Any],
) -> dict[str, Any]:
    candidate = copy.deepcopy(detail)
    candidate["guard"] = guard
    for product in candidate.get("products", []):
        pid = int(product.get("id"))
        if pid in caps_by_product:
            product["caps"] = list(caps_by_product[pid])
    return candidate


def _caps_change_count(
    detail: dict[str, Any],
    caps_by_product: dict[int, list[int]],
) -> int:
    changes = 0
    tier_count = len(detail.get("boundaries") or [])
    for product in detail.get("products", []):
        if not product.get("enabled"):
            continue
        pid = int(product.get("id"))
        if pid not in caps_by_product:
            continue
        old = ensure_caps(product, tier_count)
        new = caps_by_product[pid]
        changes += sum(
            1 for left, right in zip(old, new) if int(left) != int(right)
        )
    return changes


def _history_caps(
    detail: dict[str, Any],
    history_detail: dict[str, Any] | None,
) -> tuple[dict[int, list[int]], str]:
    profile = profile_caps_for_detail(detail)
    if profile is not None:
        return profile, "启用商品与积分段与画像一致，已加载画像 9 品规基准上限矩阵。"
    if history_detail is None:
        current = {}
        tier_count = len(detail.get("boundaries") or [])
        for product in detail.get("products", []):
            if product.get("enabled"):
                current[int(product["id"])] = ensure_caps(product, tier_count)
        return current, "当前没有可用的历史方案，已保留当前上限设置。"
    history_boundaries = [int(item) for item in history_detail.get("boundaries") or []]
    current_boundaries = [int(item) for item in detail.get("boundaries") or []]
    history_products = {
        normalize_name(product.get("name")): product
        for product in history_detail.get("products", [])
        if product.get("enabled")
    }
    history_tier_count = len(history_boundaries)
    current_tier_count = len(current_boundaries)
    result: dict[int, list[int]] = {}
    for product in detail.get("products", []):
        if not product.get("enabled"):
            continue
        source = history_products.get(normalize_name(product.get("name")))
        if source is None:
            result[int(product["id"])] = [0] * current_tier_count
            continue
        source_caps = ensure_caps(source, history_tier_count)
        caps = [0] * current_tier_count
        for index in range(current_tier_count):
            lower = current_boundaries[index]
            if lower in history_boundaries:
                source_index = history_boundaries.index(lower)
                caps[index] = source_caps[source_index]
            elif index < len(source_caps):
                caps[index] = source_caps[index]
        result[int(product["id"])] = caps
    return result, (
        f"已加载历史方案「{history_detail.get('name', '')}」的商品上限设置。"
    )


def generate_preset(
    detail: dict[str, Any],
    customers: list[dict[str, Any]],
    preset_key: str,
    guard_override: dict[str, Any] | None = None,
    history_detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if preset_key not in PRESET_LABELS:
        raise EstimateError(f"未知的预设方案：{preset_key}")
    meta = PRESET_LABELS[preset_key]
    boundaries = [int(item) for item in detail.get("boundaries") or []]
    products = ordered_enabled_products(detail)
    if not products:
        raise EstimateError("当前方案没有已启用的激励商品，无法生成预设方案")
    for product in products:
        points = int(product.get("points") or 0)
        if points <= 0:
            raise EstimateError(
                f"商品「{product.get('name')}」本期积分必须大于 0"
            )

    guard = _normalize_guard(
        guard_override if guard_override is not None else detail.get("guard")
    )
    if preset_key == "tail_guard":
        guard["retention_ratio"] = max(guard["retention_ratio"], 0.8)
        guard["min_units"] = max(guard["min_units"], 1)

    note = ""
    if preset_key == "history":
        caps_by_product, note = _history_caps(detail, history_detail)
        guard = _normalize_guard(guard)
    else:
        if preset_key in {"balanced", "high_tier"}:
            targets = _scale_targets(customers, boundaries, products, guard)
        else:
            targets = _target_units(products)
        mode = "high_tier" if preset_key == "high_tier" else "balanced"
        caps_by_product = _solve_caps(
            customers, boundaries, products, targets, guard, mode
        )
        note = meta["description"]

    candidate_detail = _with_caps(detail, caps_by_product, guard)
    result = calculate_scenario(candidate_detail, customers)
    return {
        "preset_key": preset_key,
        "label": meta["label"],
        "description": meta["description"],
        "note": note,
        "guard": guard,
        "caps": [
            {
                "product_id": int(product["id"]),
                "name": product.get("name"),
                "caps": caps_by_product[int(product["id"])],
            }
            for product in products
        ],
        "change_count": _caps_change_count(detail, caps_by_product),
        "result": result,
        "candidate": {
            "guard": guard,
            "caps": [
                {
                    "product_id": int(product["id"]),
                    "caps": caps_by_product[int(product["id"])],
                }
                for product in products
            ],
        },
    }
