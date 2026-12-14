from __future__ import annotations

import copy
import math
from bisect import bisect_right
from decimal import Decimal
from typing import Any, Iterator

CARTONS_PER_BOX = 250
DEFAULT_GUARD = {"retention_ratio": 0.25, "min_units": 1}


class EstimateError(Exception):
    """积分测算计算或参数校验失败。"""


def box_to_carton(box: Any) -> float:
    try:
        return float(Decimal(str(box)) * Decimal(CARTONS_PER_BOX)) if box not in (None, "") else 0.0
    except (ArithmeticError, ValueError):
        return 0.0


def carton_to_box(carton: Any) -> float:
    try:
        if carton in (None, ""):
            return 0.0
        return float((Decimal(str(carton)) / Decimal(CARTONS_PER_BOX)).quantize(Decimal("0.000001")))
    except (ArithmeticError, ValueError):
        return 0.0


def normalize_name(value: Any) -> str:
    import unicodedata
    text = unicodedata.normalize("NFKC", str(value or ""))
    return text.replace(" ", "").replace("\u3000", "").strip().lower()


def build_tiers(boundaries: list[int]) -> list[dict[str, Any]]:
    values = [int(x) for x in boundaries]
    tiers = []
    for i, lower in enumerate(values):
        upper = values[i + 1] if i + 1 < len(values) else None
        tiers.append({
            "seq": i + 1, "lower": lower, "upper": upper,
            "label": f"{lower}以上" if upper is None else f"{lower}–{upper - 1}",
        })
    return tiers


def tier_index(points: int, boundaries: list[int]) -> int:
    return max(0, bisect_right(boundaries, int(points or 0)) - 1)


def product_order_key(p: dict[str, Any]) -> tuple[int, int, int, int]:
    return (
        int(p["priority"]) if p.get("priority") is not None else 10**9,
        int(p["sort_order"]) if p.get("sort_order") is not None else 10**9,
        int(p.get("seq") or 0), int(p.get("id") or 0),
    )


def ordered_enabled_products(detail: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted([p for p in detail.get("products", []) if p.get("enabled")], key=product_order_key)


def ensure_caps(product: dict[str, Any], tier_count: int) -> list[int]:
    caps = product.get("caps") or []
    out = []
    for i in range(tier_count):
        try:
            out.append(max(0, int(caps[i] if i < len(caps) else 0)))
        except (TypeError, ValueError):
            out.append(0)
    return out


def _normalize_guard(guard: dict[str, Any] | None) -> dict[str, Any]:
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


def guard_required(base_potential: int, guard: dict[str, Any]) -> int:
    if base_potential <= 0:
        return 0
    ratio = float(guard.get("retention_ratio") or 0)
    min_units = int(guard.get("min_units") or 0)
    return max(min_units, math.ceil(base_potential * ratio - 1e-9), 1 if min_units > 0 else 0)


def calculate_scenario(detail: dict[str, Any], customers: list[dict[str, Any]]) -> dict[str, Any]:
    boundaries = [int(x) for x in detail.get("boundaries") or []]
    if not boundaries:
        raise EstimateError("积分区间方案为空，无法测算")
    tiers_meta = build_tiers(boundaries)
    n_tiers = len(tiers_meta)
    guard = _normalize_guard(detail.get("guard"))
    products = ordered_enabled_products(detail)
    for p in products:
        try:
            pts = int(p.get("points") or 0)
        except (TypeError, ValueError) as exc:
            raise EstimateError(f"商品「{p.get('name')}」本期积分无效") from exc
        if pts <= 0:
            raise EstimateError(f"商品「{p.get('name')}」本期积分必须大于 0")

    caps = [ensure_caps(p, n_tiers) for p in products]
    points_list = [int(p["points"]) for p in products]
    n_products = len(products)
    tier_count = [0] * n_tiers
    tier_total = [0] * n_tiers
    tier_used = [0] * n_tiers
    tier_remaining = [0] * n_tiers
    tier_demand = [[0] * n_products for _ in range(n_tiers)]
    tier_product_used = [[0] * n_products for _ in range(n_tiers)]
    tier_base_last = [0] * n_tiers
    tier_before_last = [0] * n_tiers
    product_demand = [0] * n_products
    product_used = [0] * n_products
    total_points = total_used = total_remaining = 0
    zero_points = redeemed = unredeemed = below_min = 0
    min_points = min(points_list) if points_list else 0
    last_points = points_list[-1] if points_list else 0

    for customer in customers:
        initial = int(customer.get("available_points") or 0)
        tier = tier_index(initial, boundaries)
        remaining = initial
        used_total = 0
        tier_count[tier] += 1
        tier_total[tier] += initial
        total_points += initial
        if initial == 0:
            zero_points += 1
        if n_products and initial < min_points:
            below_min += 1
        if n_products:
            tier_base_last[tier] += initial // last_points
        for i, p in enumerate(products):
            pts = points_list[i]
            if i == n_products - 1:
                tier_before_last[tier] += remaining // last_points
            cap = caps[i][tier]
            theoretical = remaining // pts
            actual = theoretical if theoretical < cap else cap
            used = actual * pts
            if used:
                remaining -= used
                used_total += used
                product_demand[i] += actual
                product_used[i] += used
                tier_demand[tier][i] += actual
                tier_product_used[tier][i] += used
        tier_used[tier] += used_total
        tier_remaining[tier] += remaining
        total_used += used_total
        total_remaining += remaining
        if used_total > 0:
            redeemed += 1
        else:
            unredeemed += 1

    tier_policy = []
    for t in range(n_tiers):
        cumulative = 0
        row = []
        for i in range(n_products):
            single = points_list[i] * caps[i][t]
            cumulative += single
            row.append({"policy_points": single, "policy_cumulative_points": cumulative})
        tier_policy.append(row)

    tier_results = []
    for t in range(n_tiers):
        per_product = []
        for i, p in enumerate(products):
            per_product.append({
                "product_id": p.get("id"), "name": p.get("name"),
                "demand_units": tier_demand[t][i],
                "demand_box": round(tier_demand[t][i] / CARTONS_PER_BOX, 3),
                "used_points": tier_product_used[t][i],
                "policy_points": tier_policy[t][i]["policy_points"],
                "policy_cumulative_points": tier_policy[t][i]["policy_cumulative_points"],
                "cap": caps[i][t],
            })
        base_last = tier_base_last[t]
        before_last = tier_before_last[t]
        required = guard_required(base_last, guard)
        retention = (before_last / base_last) if base_last > 0 else 1.0
        tier_results.append({
            **tiers_meta[t],
            "customer_count": tier_count[t],
            "total_points": tier_total[t],
            "avg_points": round(tier_total[t] / tier_count[t], 2) if tier_count[t] else 0,
            "total_demand_units": sum(tier_demand[t]),
            "total_demand_box": round(sum(tier_demand[t]) / CARTONS_PER_BOX, 3),
            "total_used_points": tier_used[t],
            "remaining_points": tier_remaining[t],
            "usage_rate": round(tier_used[t] / tier_total[t] * 100, 2) if tier_total[t] else 0,
            "remaining_ratio": round(tier_remaining[t] / tier_total[t] * 100, 2) if tier_total[t] else 0,
            "per_product": per_product,
            "last_base_potential": base_last,
            "last_before_potential": before_last,
            "last_guard_required": required,
            "last_retention_rate": round(retention * 100, 2) if base_last > 0 else 100.0,
            "last_guard_ok": True if n_products <= 1 else before_last >= required,
            "last_actual_units": tier_demand[t][n_products - 1] if n_products else 0,
        })

    product_results = []
    warnings = []
    total_stock_box = total_stock_carton = total_target_box = total_target_carton = 0.0
    for i, p in enumerate(products):
        pts = points_list[i]
        demand_units = product_demand[i]
        demand_box = round(demand_units / CARTONS_PER_BOX, 3)
        used_points = product_used[i]
        stock_box = float(p.get("stock_box") or 0)
        stock_carton = float(p.get("stock_carton") or 0)
        target_carton = float(p.get("target_carton") or 0)
        target_box = float(p.get("target_box") if p.get("target_box") is not None else carton_to_box(target_carton))
        total_stock_box += stock_box
        total_stock_carton += stock_carton
        total_target_box += target_box
        total_target_carton += target_carton
        standalone_units = sum(int(c.get("available_points") or 0) // pts for c in customers)
        gap_target_units = demand_units - target_carton
        gap_target_box = round(gap_target_units / CARTONS_PER_BOX, 3)
        gap_stock_box = round((demand_units - stock_carton) / CARTONS_PER_BOX, 3)
        target_achievement = round(demand_units / target_carton * 100, 2) if target_carton > 0 else None
        coverage_rate = round(demand_units / stock_carton * 100, 2) if stock_carton > 0 else None
        match_status = str(p.get("match_status") or "")
        product_results.append({
            "id": p.get("id"), "item_id": p.get("item_id"), "name": p.get("name"),
            "barcode": p.get("barcode"), "manufacturer": p.get("manufacturer"),
            "inventory_code": p.get("inventory_code"), "points": pts,
            "priority_rank": i + 1, "priority": p.get("priority"),
            "sort_order": p.get("sort_order"), "match_status": match_status,
            "match_note": p.get("match_note"), "stock_box": stock_box,
            "stock_carton": stock_carton, "target_box": target_box,
            "target_carton": target_carton, "demand_units": demand_units,
            "demand_carton": float(demand_units), "demand_box": demand_box,
            "used_points": used_points,
            "used_share": round(used_points / total_used * 100, 2) if total_used else 0,
            "gap_target_units": round(gap_target_units, 3),
            "gap_target_box": gap_target_box, "gap_stock_box": gap_stock_box,
            "target_achievement": target_achievement, "coverage_rate": coverage_rate,
            "standalone_demand_units": standalone_units,
            "standalone_demand_box": round(standalone_units / CARTONS_PER_BOX, 3),
            "caps": caps[i],
        })
        if match_status in {"not_found", "manual_missing", "missing_version"}:
            warnings.append({
                "level": "danger", "type": "inventory_unmatched",
                "product_id": p.get("id"),
                "message": f"「{p.get('name')}」未匹配到库存记录（缺少有效库存编码），不等同于库存为 0，请核对商品主数据或库存数据",
            })
        if target_carton > 0 and demand_units > target_carton + 0.001:
            warnings.append({
                "level": "warning", "type": "over_target", "product_id": p.get("id"),
                "message": f"「{p.get('name')}」超出目标 {abs(gap_target_box):.3f} 箱",
            })
        elif target_carton > 0 and demand_units + 0.5 < target_carton:
            warnings.append({
                "level": "info", "type": "under_target", "product_id": p.get("id"),
                "message": f"「{p.get('name')}」低于目标 {abs(gap_target_box):.3f} 箱",
            })
        if stock_carton > 0 and demand_units > stock_carton + 0.001:
            warnings.append({
                "level": "warning", "type": "over_stock", "product_id": p.get("id"),
                "message": f"「{p.get('name')}」超过当前库存 {abs(gap_stock_box):.3f} 箱",
            })

    if not products:
        warnings.append({"level": "danger", "type": "no_product", "message": "当前没有启用的激励商品"})
    for tier in tier_results:
        if not tier["last_guard_ok"]:
            warnings.append({
                "level": "danger", "type": "tier_guard", "tier_seq": tier["seq"],
                "message": f"积分段 {tier['label']} 末位保底不足（保留率 {tier['last_retention_rate']:.2f}%）",
            })

    total_demand_units = sum(product_demand)
    total_demand_box = round(total_demand_units / CARTONS_PER_BOX, 3)
    summary = {
        "customer_count": len(customers), "total_points": total_points,
        "total_used_points": total_used, "remaining_points": total_remaining,
        "usage_rate": round(total_used / total_points * 100, 2) if total_points else 0,
        "remaining_ratio": round(total_remaining / total_points * 100, 2) if total_points else 0,
        "total_demand_units": total_demand_units, "total_demand_carton": float(total_demand_units),
        "total_demand_box": total_demand_box,
        "total_stock_box": round(total_stock_box, 3),
        "total_stock_carton": round(total_stock_carton, 3),
        "total_target_box": round(total_target_box, 3),
        "total_target_carton": round(total_target_carton, 3),
        "gap_to_stock_box": round(total_demand_box - total_stock_box, 3),
        "gap_to_target_box": round(total_demand_box - total_target_box, 3),
        "coverage_rate": round(total_demand_units / total_stock_carton * 100, 2) if total_stock_carton else None,
        "target_achievement": round(total_demand_units / total_target_carton * 100, 2) if total_target_carton else None,
        "zero_points_count": zero_points, "below_min_points_count": below_min,
        "redeemed_count": redeemed, "unredeemed_count": unredeemed,
        "enabled_product_count": n_products,
    }
    return {
        "summary": summary, "tiers": tier_results, "products": product_results,
        "warnings": warnings, "guard": guard,
        "bounds": {"cartons_per_box": CARTONS_PER_BOX, "boundaries": boundaries, "tier_count": n_tiers},
    }


def simulate_customer_steps(
    customer: dict[str, Any], boundaries: list[int],
    products: list[dict[str, Any]], caps_matrix: list[list[int]],
) -> dict[str, Any]:
    initial = int(customer.get("available_points") or 0)
    tier = tier_index(initial, boundaries)
    remaining = initial
    steps = []
    total_used = 0
    for i, p in enumerate(products):
        pts = int(p["points"])
        cap = caps_matrix[i][tier]
        theoretical = remaining // pts
        actual = theoretical if theoretical < cap else cap
        used = actual * pts
        if used:
            remaining -= used
            total_used += used
        steps.append({
            "product_id": p.get("id"), "name": p.get("name"), "points": pts,
            "theoretical": theoretical, "cap": cap, "actual": actual,
            "used": used, "remaining": remaining,
        })
    return {
        "customer_code": customer.get("customer_code", ""),
        "customer_name": customer.get("customer_name", ""),
        "district": customer.get("district", ""),
        "tier_text": customer.get("tier_text", ""),
        "available_points": initial, "tier_seq": tier + 1,
        "tier_label": build_tiers(boundaries)[tier]["label"],
        "steps": steps, "total_used": total_used, "final_remaining": remaining,
        "usage_rate": round(total_used / initial * 100, 2) if initial else 0,
        "redeemed": total_used > 0,
    }


def iter_customer_details(customers: list[dict[str, Any]], detail: dict[str, Any]) -> Iterator[dict[str, Any]]:
    boundaries = [int(x) for x in detail.get("boundaries") or []]
    tier_count = len(boundaries)
    products = ordered_enabled_products(detail)
    caps_matrix = [ensure_caps(p, tier_count) for p in products]
    for customer in customers:
        yield simulate_customer_steps(customer, boundaries, products, caps_matrix)


def apply_estimate_overrides(detail: dict[str, Any], payload: dict[str, Any] | None) -> dict[str, Any]:
    if not payload:
        return detail
    candidate = copy.deepcopy(detail)
    gp = payload.get("guard")
    if gp:
        guard = _normalize_guard(candidate.get("guard"))
        try:
            guard["retention_ratio"] = min(1.0, max(0.0, float(gp.get("retention_ratio", guard["retention_ratio"]))))
        except (TypeError, ValueError):
            pass
        try:
            guard["min_units"] = max(0, int(gp.get("min_units", guard["min_units"])))
        except (TypeError, ValueError):
            pass
        candidate["guard"] = guard
    product_map = {int(p["id"]): p for p in candidate.get("products", [])}
    for item in payload.get("products") or []:
        p = product_map.get(int(item.get("id")))
        if p is None:
            continue
        if item.get("priority") is not None:
            p["priority"] = int(item["priority"])
        if item.get("sort_order") is not None:
            p["sort_order"] = int(item["sort_order"])
        if item.get("points") is not None:
            p["points"] = max(0, int(item["points"]))
        if item.get("enabled") is not None:
            p["enabled"] = bool(item["enabled"])
        if item.get("inventory_code") is not None:
            p["inventory_code"] = str(item["inventory_code"])
        if item.get("target_carton") is not None:
            try:
                tc = max(0.0, float(item["target_carton"]))
            except (TypeError, ValueError):
                tc = float(p.get("target_carton") or 0)
            p["target_carton"] = round(tc, 6)
            p["target_box"] = carton_to_box(tc)
        elif item.get("target_box") is not None:
            try:
                tb = max(0.0, float(item["target_box"]))
            except (TypeError, ValueError):
                tb = float(p.get("target_box") or 0)
            p["target_box"] = round(tb, 6)
            p["target_carton"] = round(box_to_carton(tb), 6)
    n_tiers = len(candidate.get("boundaries") or [])
    for p in candidate.get("products", []):
        if not isinstance(p.get("caps"), list):
            p["caps"] = ensure_caps(p, n_tiers)
    for item in payload.get("caps") or []:
        p = product_map.get(int(item.get("product_id")))
        if p is None:
            continue
        seq = int(item.get("tier_seq") or 0)
        if not (1 <= seq <= n_tiers):
            continue
        caps = p.get("caps")
        if not isinstance(caps, list) or len(caps) < n_tiers:
            caps = ensure_caps(p, n_tiers)
            p["caps"] = caps
        try:
            caps[seq - 1] = max(0, int(item.get("cap") or 0))
        except (TypeError, ValueError):
            caps[seq - 1] = 0
    return candidate
