from __future__ import annotations

import copy
from bisect import bisect_left
from typing import Any

from .point_estimate_engine import (
    DEFAULT_GUARD, EstimateError, build_tiers, calculate_scenario,
    ensure_caps, guard_required, ordered_enabled_products, tier_index,
)

PRESET_LABELS = {
    "balanced": {
        "label": "库存均衡方案",
        "description": "以各商品库存/目标为基准，先估算可用积分总量；当目标积分总和超过可用积分时，按统一比例缩放目标。再按优先级逐商品、逐积分段分配上限，使各商品预计消耗尽量接近缩放后的目标，并保留末位商品基础保底，适合首次测算和希望整体均衡覆盖的场景。",
    },
    "priority": {
        "label": "优先级保量方案",
        "description": "严格按激励商品优先级顺序分配积分：高优先级商品优先满足库存/目标，剩余积分再向后续商品传递。若前面商品目标超过保底下可用的最大积分，则按最大可行量分配，同时保留末位商品基础保底，适合政策明确优先推某些品规的场景。",
    },
    "tier_balanced": {
        "label": "分段均衡方案",
        "description": "在尽可能满足各商品库存/目标达成率的基础上，让同一商品在不同积分段之间的单户上限差距尽量小、分布更均匀。系统先求出可达成目标的可用上限，再在各积分段之间交换削减与增加上限，在不降低目标达成率的前提下缩小上限差距，适合希望政策上限平滑统一的场景。",
    },
    "high_tier": {
        "label": "高分段去化方案",
        "description": "目标仍受库存和可用积分约束，但在积分段分配时从最高积分段向低积分段逐段填充，把更多兑换需求分配给高积分段客户，优先消耗高分段沉淀积分，适合降低高积分客户余额的目的。",
    },
    "low_tier": {
        "label": "低分段去化方案",
        "description": "考虑到中低积分段客户数量多、积分总量占比高，在目标需求分配时优先从最低积分段向上填充，让低分段客户更快、更多地消耗手中积分，同时受库存目标和末位商品基础保底约束，适合提升低分段客户积分使用率。",
    },
}


def _normalize_guard(guard):
    src = guard or {}
    try:
        ratio = min(1.0, max(0.0, float(src.get("retention_ratio", DEFAULT_GUARD["retention_ratio"]))))
    except (TypeError, ValueError):
        ratio = float(DEFAULT_GUARD["retention_ratio"])
    try:
        min_units = max(0, int(src.get("min_units", DEFAULT_GUARD["min_units"])))
    except (TypeError, ValueError):
        min_units = int(DEFAULT_GUARD["min_units"])
    return {"retention_ratio": ratio, "min_units": min_units}


class _TierCurve:
    def __init__(self, quantities, max_safe):
        self.values = sorted(quantities)
        self.prefix = [0]
        for v in self.values:
            self.prefix.append(self.prefix[-1] + v)
        self.max_q = self.values[-1] if self.values else 0
        self.max_safe = max(0, min(int(max_safe), self.max_q))

    def demand(self, cap):
        if cap <= 0 or not self.values:
            return 0
        cap = min(int(cap), self.max_q)
        idx = bisect_left(self.values, cap)
        return self.prefix[idx] + (len(self.values) - idx) * cap

    def cap_for_demand(self, desired):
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
        return lower if abs(self.demand(lower) - desired) <= abs(self.demand(upper) - desired) else upper


def _last_potential(indices, remaining, points, last_points, cap):
    total = 0
    for idx in indices:
        value = remaining[idx]
        qty = value // points
        if qty > cap:
            qty = cap
        total += (value - qty * points) // last_points
    return total


def _max_safe_cap(indices, remaining, points, last_points, max_q, required):
    if required <= 0:
        return max_q
    if _last_potential(indices, remaining, points, last_points, 0) < required:
        return 0
    low, high = 0, max_q
    while low < high:
        mid = (low + high + 1) // 2
        if _last_potential(indices, remaining, points, last_points, mid) >= required:
            low = mid
        else:
            high = mid - 1
    return low


def _choose_caps(curves, weights, target, direction="none"):
    n = len(curves)
    if target <= 0:
        return [0] * n
    target_int = int(round(target))
    caps = [0] * n
    demand_total = 0
    best_caps = [0] * n
    best_diff = target_int
    bias = [weights[i] if i < len(weights) and weights[i] > 0 else 0.0 for i in range(n)]
    for _ in range(sum(c.max_safe for c in curves) + 1):
        feasible, overshoot, all_feasible, all_overshoot = [], [], [], []
        for tier, curve in enumerate(curves):
            if caps[tier] >= curve.max_safe:
                continue
            blocked = False
            if direction == "desc":
                if tier > 0 and caps[tier] >= caps[tier - 1] and caps[tier - 1] < curves[tier - 1].max_safe:
                    blocked = True
            elif direction == "asc":
                if tier + 1 < n and caps[tier] >= caps[tier + 1] and caps[tier + 1] < curves[tier + 1].max_safe:
                    blocked = True
            current = curve.demand(caps[tier])
            new_total = demand_total - current + curve.demand(caps[tier] + 1)
            target_bucket = feasible if new_total <= target_int else overshoot
            all_bucket = all_feasible if new_total <= target_int else all_overshoot
            if not blocked:
                target_bucket.append((new_total, tier))
            all_bucket.append((new_total, tier))
        if not all_feasible and not all_overshoot:
            break
        use = feasible or all_feasible
        if use:
            max_total = max(x[0] for x in use)
            cands = [x for x in use if x[0] == max_total]
            _, tier = max(cands, key=lambda x: (bias[x[1]], -x[1]))
            caps[tier] += 1
            demand_total = max_total
            feasible = use
        else:
            pool = overshoot or all_overshoot
            new_total, tier = min(pool, key=lambda x: (abs(x[0] - target_int), -bias[x[1]], x[1]))
            caps[tier] += 1
            demand_total = new_total
            feasible = []
        diff = abs(demand_total - target_int)
        if diff < best_diff:
            best_diff = diff
            best_caps = list(caps)
        if diff == 0 or not feasible:
            break
    return best_caps


def _even_caps(curves, caps, target):
    """在目标达成率不降低的前提下，通过段间交换缩小各段上限差距。"""
    n = len(curves)
    target_int = int(round(target))
    caps = list(caps)
    demand_total = sum(curves[i].demand(caps[i]) for i in range(n))

    def spread(vec):
        active = [vec[i] for i in range(n) if vec[i] > 0]
        return (max(active) - min(active)) if active else 0

    for _ in range(200):
        best = None
        cur_diff = abs(demand_total - target_int)
        cur_spread = spread(caps)
        for hi in range(n):
            if caps[hi] <= 0:
                continue
            for lo in range(n):
                if lo == hi or caps[lo] >= curves[lo].max_safe:
                    continue
                if caps[lo] + 1 > caps[hi] - 1:
                    continue
                new_hi = caps[hi] - 1
                new_lo = caps[lo] + 1
                new_total = (
                    demand_total - curves[hi].demand(caps[hi]) + curves[hi].demand(new_hi)
                    - curves[lo].demand(caps[lo]) + curves[lo].demand(new_lo)
                )
                new_diff = abs(new_total - target_int)
                if new_diff > cur_diff:
                    continue
                trial = list(caps)
                trial[hi] = new_hi
                trial[lo] = new_lo
                new_spread = spread(trial)
                if new_spread >= cur_spread:
                    continue
                score = (new_diff, new_spread)
                if best is None or score < best[0]:
                    best = (score, trial, new_total, new_spread)
        if best is None:
            break
        _, caps, demand_total, cur_spread = best
    return caps


def _solve_caps(customers, boundaries, products, targets, guard, mode):
    n_tiers = len(build_tiers(boundaries))
    points = [int(c.get("available_points") or 0) for c in customers]
    tiers = [tier_index(p, boundaries) for p in points]
    tier_indices = [[] for _ in range(n_tiers)]
    for idx, t in enumerate(tiers):
        tier_indices[t].append(idx)
    pts_list = [int(p["points"]) for p in products]
    last_points = pts_list[-1]
    base_last = [0] * n_tiers
    for idx, t in enumerate(tiers):
        base_last[t] += points[idx] // last_points
    required_last = [guard_required(v, guard) for v in base_last]
    remaining = list(points)
    result = {}
    n_products = len(products)
    for pi, product in enumerate(products):
        pts = pts_list[pi]
        qty_by_tier = [[] for _ in range(n_tiers)]
        for idx, t in enumerate(tiers):
            qty_by_tier[t].append(remaining[idx] // pts)
        is_last = pi == n_products - 1
        max_safes = []
        for t in range(n_tiers):
            qs = qty_by_tier[t]
            max_q = max(qs) if qs else 0
            if is_last or pts == last_points:
                max_safes.append(max_q)
            else:
                max_safes.append(_max_safe_cap(tier_indices[t], remaining, pts, last_points, max_q, required_last[t]))
        curves = [_TierCurve(qty_by_tier[t], max_safes[t]) for t in range(n_tiers)]
        weights = [float(sum(remaining[i] for i in tier_indices[t])) for t in range(n_tiers)]
        target = max(0, int(targets[pi]))
        max_demand = sum(c.demand(c.max_safe) for c in curves)
        if target >= max_demand:
            caps = [c.max_safe for c in curves]
        elif target <= 0:
            caps = [0] * n_tiers
        elif mode in {"high_tier", "low_tier"}:
            caps = [0] * n_tiers
            left = float(target)
            order = range(n_tiers - 1, -1, -1) if mode == "high_tier" else range(n_tiers)
            for t in order:
                if left <= 0:
                    break
                curve = curves[t]
                max_d = curve.demand(curve.max_safe)
                if max_d <= 0:
                    continue
                cap = curve.cap_for_demand(min(left, max_d))
                if mode == "high_tier" and t + 1 < n_tiers and caps[t + 1] > 0 and cap > caps[t + 1]:
                    cap = caps[t + 1]
                caps[t] = min(cap, curve.max_safe)
                left -= curve.demand(caps[t])
        else:
            caps = _choose_caps(curves, weights, float(target), "asc")
            if mode == "tier_balanced":
                caps = _even_caps(curves, caps, target)
        if mode not in {"high_tier", "low_tier"}:
            for t in range(n_tiers - 2, -1, -1):
                if caps[t + 1] > 0 and caps[t] > caps[t + 1]:
                    caps[t] = caps[t + 1]
        result[int(product["id"])] = caps
        for idx, t in enumerate(tiers):
            qty = remaining[idx] // pts
            if qty > caps[t]:
                qty = caps[t]
            remaining[idx] -= qty * pts
    return result


def _scale_targets(customers, boundaries, products, guard):
    targets = []
    for p in products:
        try:
            targets.append(max(0, int(round(float(p.get("target_carton") or 0)))))
        except (TypeError, ValueError):
            targets.append(0)
    pts_list = [int(p["points"]) for p in products]
    total_points = sum(int(c.get("available_points") or 0) for c in customers)
    n_tiers = len(build_tiers(boundaries))
    last_points = pts_list[-1]
    base_last = [0] * n_tiers
    for c in customers:
        initial = int(c.get("available_points") or 0)
        base_last[tier_index(initial, boundaries)] += initial // last_points
    reserve = sum(guard_required(v, guard) * last_points for v in base_last)
    available = max(0, total_points - reserve)
    total_target_points = sum(targets[i] * pts_list[i] for i in range(len(products)))
    if total_target_points > available and total_target_points > 0:
        factor = available / total_target_points
        targets = [max(0, int(round(t * factor))) for t in targets]
    return targets


def generate_preset(detail, customers, preset_key, guard_override=None, history_detail=None):
    if preset_key not in PRESET_LABELS:
        raise EstimateError(f"未知的预设方案：{preset_key}")
    meta = PRESET_LABELS[preset_key]
    boundaries = [int(x) for x in detail.get("boundaries") or []]
    products = ordered_enabled_products(detail)
    if not products:
        raise EstimateError("当前方案没有已启用的激励商品，无法生成预设方案")
    for p in products:
        if int(p.get("points") or 0) <= 0:
            raise EstimateError(f"商品「{p.get('name')}」本期积分必须大于 0")
    guard = _normalize_guard(guard_override if guard_override is not None else detail.get("guard"))
    if preset_key in {"balanced", "tier_balanced", "high_tier", "low_tier"}:
        targets = _scale_targets(customers, boundaries, products, guard)
    else:
        targets = [max(0, int(round(float(p.get("target_carton") or 0)))) for p in products]
    mode = preset_key if preset_key in {"high_tier", "low_tier", "tier_balanced"} else "balanced"
    caps_by_product = _solve_caps(customers, boundaries, products, targets, guard, mode)
    candidate = copy.deepcopy(detail)
    candidate["guard"] = guard
    tier_count = len(boundaries)
    change_count = 0
    for p in candidate.get("products", []):
        pid = int(p.get("id"))
        if pid in caps_by_product:
            old = ensure_caps(p, tier_count)
            p["caps"] = list(caps_by_product[pid])
            if p.get("enabled"):
                change_count += sum(1 for a, b in zip(old, p["caps"]) if int(a) != int(b))
    result = calculate_scenario(candidate, customers)
    return {
        "preset_key": preset_key, "label": meta["label"],
        "description": meta["description"], "note": meta["description"],
        "guard": guard,
        "caps": [{"product_id": int(p["id"]), "name": p.get("name"), "caps": caps_by_product[int(p["id"])]} for p in products],
        "change_count": change_count, "result": result,
    }


def distribute_column(detail, customers, product_id, direction):
    """单列通用设置：在满足该商品目标达成率基础上，按积分段正序/逆序分布上限。"""
    products = ordered_enabled_products(detail)
    target_index = next((i for i, p in enumerate(products) if int(p["id"]) == int(product_id)), None)
    if target_index is None:
        raise EstimateError("商品未启用或不属于当前方案")
    if direction not in {"asc", "desc"}:
        raise EstimateError("积分段分布方向必须是正序或逆序")
    boundaries = [int(x) for x in detail.get("boundaries") or []]
    n_tiers = len(build_tiers(boundaries))
    guard = _normalize_guard(detail.get("guard"))
    points = [int(c.get("available_points") or 0) for c in customers]
    tiers = [tier_index(p, boundaries) for p in points]
    remaining = list(points)
    products_pts = [int(p["points"]) for p in products]
    last_points = products_pts[-1]
    base_last = [0] * n_tiers
    for idx, t in enumerate(tiers):
        base_last[t] += points[idx] // last_points
    required_last = [guard_required(v, guard) for v in base_last]
    target_caps = [0] * n_tiers
    for pi, p in enumerate(products):
        pts = products_pts[pi]
        caps = ensure_caps(p, n_tiers)
        if pi == target_index:
            qty_by_tier = [[] for _ in range(n_tiers)]
            for idx, t in enumerate(tiers):
                qty_by_tier[t].append(remaining[idx] // pts)
            is_last = pi == len(products) - 1
            max_safes = []
            for t in range(n_tiers):
                qs = qty_by_tier[t]
                max_q = max(qs) if qs else 0
                if is_last or pts == last_points:
                    max_safes.append(max_q)
                else:
                    max_safes.append(_max_safe_cap([i for i, tt in enumerate(tiers) if tt == t], remaining, pts, last_points, max_q, required_last[t]))
            curves = [_TierCurve(qty_by_tier[t], max_safes[t]) for t in range(n_tiers)]
            target = max(0, int(round(float(p.get("target_carton") or 0))))
            max_demand = sum(c.demand(c.max_safe) for c in curves)
            if target >= max_demand:
                caps = [c.max_safe for c in curves]
            elif target <= 0:
                caps = [0] * n_tiers
            else:
                caps = _choose_caps(curves, [1.0] * n_tiers, float(target), direction)
            target_caps = list(caps)
            for idx, t in enumerate(tiers):
                qty = remaining[idx] // pts
                if qty > caps[t]:
                    qty = caps[t]
                remaining[idx] -= qty * pts
        else:
            for idx, t in enumerate(tiers):
                qty = remaining[idx] // pts
                if qty > caps[t]:
                    qty = caps[t]
                remaining[idx] -= qty * pts
    return target_caps
