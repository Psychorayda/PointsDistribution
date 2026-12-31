from __future__ import annotations

import math
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .point_estimate_engine import ensure_caps, normalize_name, product_order_key

DEFAULT_CARD_CODE = "AHJFK3416"
DEFAULT_CARD_NAME = "徽韵香积分卡"

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
POINTS_EARN_TEMPLATE_PATH = TEMPLATES_DIR / "points_earn_template.xlsx"
CONSUME_ACTIVITY_TEMPLATE_PATH = TEMPLATES_DIR / "consume_activity_template.xlsx"

_TIER_COL_START = 7   # G = 三十档
_TIER_COL_END = 36    # AJ = 一档


def build_product_lookup(
    products: list[dict[str, Any]],
    inner_code_map: dict[str, str],
) -> dict[str, dict[str, tuple[str, str]]]:
    by_code: dict[str, tuple[str, str]] = {}
    by_barcode: dict[str, tuple[str, str]] = {}
    by_name: dict[str, tuple[str, str]] = {}
    for p in products:
        code = str(p.get("code") or "").strip()
        if not code:
            continue
        inner = str(p.get("inner_code") or "").strip() or str(
            inner_code_map.get(code) or ""
        ).strip()
        pair = (code, inner)
        if code not in by_code:
            by_code[code] = pair
        for col in ("pack_barcode", "carton_barcode"):
            bc = str(p.get(col) or "").strip()
            if bc and bc not in by_barcode:
                by_barcode[bc] = pair
        norm = normalize_name(p.get("name"))
        if norm and norm not in by_name:
            by_name[norm] = pair
    return {"by_code": by_code, "by_barcode": by_barcode, "by_name": by_name}


def resolve_product_codes(
    name: str,
    barcode: str,
    inventory_code: str,
    lookup: dict[str, dict[str, tuple[str, str]]],
    inner_code_map: dict[str, str],
) -> tuple[str, str]:
    inv = str(inventory_code or "").strip()
    bc = str(barcode or "").strip()
    norm = normalize_name(name)

    pair = None
    if inv and inv in lookup["by_code"]:
        pair = lookup["by_code"][inv]
    elif bc and bc in lookup["by_barcode"]:
        pair = lookup["by_barcode"][bc]
    elif norm and norm in lookup["by_name"]:
        pair = lookup["by_name"][norm]

    if pair is not None:
        code, inner = pair
        if not inner and code:
            inner = str(inner_code_map.get(code) or "").strip()
        return code, inner

    if inv:
        return inv, str(inner_code_map.get(inv) or "").strip()
    return "", ""


def _set_text_cell(ws, row: int, col: int, value: str | None) -> None:
    cell = ws.cell(row, col)
    cleaned = str(value).strip() if value is not None else ""
    cell.value = cleaned if cleaned else None
    cell.number_format = "@"


def filter_points_earn_entries(
    entries: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    eligible: list[dict[str, Any]] = []
    for entry in entries:
        if not entry.get("is_enabled"):
            continue
        try:
            pts = float(entry.get("current_points") or 0)
        except (TypeError, ValueError):
            pts = 0.0
        if pts > 0:
            eligible.append(entry)
    return eligible


def preview_points_earn_export(
    entries: list[dict[str, Any]],
    products: list[dict[str, Any]],
    inner_code_map: dict[str, str],
) -> dict[str, Any]:
    lookup = build_product_lookup(products, inner_code_map)
    eligible = filter_points_earn_entries(entries)
    missing: list[dict[str, Any]] = []
    for idx, entry in enumerate(eligible, start=1):
        name = str(entry.get("name") or "")
        barcode = str(entry.get("barcode") or "")
        code, inner_code = resolve_product_codes(
            name, barcode, "", lookup, inner_code_map
        )
        if not inner_code:
            missing.append(
                {
                    "seq": entry.get("seq") or idx,
                    "code": code,
                    "name": name,
                }
            )
    return {
        "default_card_code": DEFAULT_CARD_CODE,
        "default_card_name": DEFAULT_CARD_NAME,
        "eligible_count": len(eligible),
        "missing_inner_code_items": missing,
    }


def build_points_earn_template_export(
    entries: list[dict[str, Any]],
    products: list[dict[str, Any]],
    inner_code_map: dict[str, str],
    card_code: str | None = None,
    card_name: str | None = None,
) -> bytes:
    resolved_card_code = (
        str(card_code or "").strip() or DEFAULT_CARD_CODE
    )
    resolved_card_name = (
        str(card_name or "").strip() or DEFAULT_CARD_NAME
    )
    lookup = build_product_lookup(products, inner_code_map)
    eligible = filter_points_earn_entries(entries)

    wb = load_workbook(POINTS_EARN_TEMPLATE_PATH)
    try:
        ws = wb["积分卡积分设置"]
        if ws.max_row >= 3:
            ws.delete_rows(3, ws.max_row - 2)
        for offset, entry in enumerate(eligible):
            row_idx = 3 + offset
            name = str(entry.get("name") or "")
            barcode = str(entry.get("barcode") or "")
            code, inner_code = resolve_product_codes(
                name, barcode, "", lookup, inner_code_map
            )
            pts = round(float(entry.get("current_points") or 0), 2)
            _set_text_cell(ws, row_idx, 1, code)
            _set_text_cell(ws, row_idx, 2, inner_code)
            ws.cell(row_idx, 3, name)
            _set_text_cell(ws, row_idx, 4, resolved_card_code)
            ws.cell(row_idx, 5, resolved_card_name)
            ws.cell(row_idx, 6, pts)
        buf = BytesIO()
        wb.save(buf)
        return buf.getvalue()
    finally:
        wb.close()


def format_consume_tiers(boundaries: list[int]) -> list[dict[str, str]]:
    values = [int(x) for x in boundaries]
    tiers: list[dict[str, str]] = []
    for i, lower in enumerate(values):
        if i + 1 < len(values):
            label = f"{lower}-{values[i + 1]}"
        else:
            label = f"{lower}"
        tiers.append({"code": str(i + 1), "label": label})
    return tiers


def _ordered_enabled(detail: dict[str, Any]) -> list[dict[str, Any]]:
    items = [p for p in (detail.get("products") or []) if p.get("enabled")]
    return sorted(items, key=product_order_key)


def preview_consume_activity_export(
    detail: dict[str, Any],
    products: list[dict[str, Any]],
    inner_code_map: dict[str, str],
) -> dict[str, Any]:
    lookup = build_product_lookup(products, inner_code_map)
    enabled = _ordered_enabled(detail)
    tiers = format_consume_tiers(list(detail.get("boundaries") or []))
    missing: list[dict[str, Any]] = []
    for idx, p in enumerate(enabled, start=1):
        name = str(p.get("name") or "")
        code, inner_code = resolve_product_codes(
            name,
            str(p.get("barcode") or ""),
            str(p.get("inventory_code") or ""),
            lookup,
            inner_code_map,
        )
        if not inner_code:
            missing.append({"seq": idx, "code": code, "name": name})
    return {
        "enabled_product_count": len(enabled),
        "tiers": tiers,
        "missing_inner_code_items": missing,
    }


def build_consume_activity_template_export(
    detail: dict[str, Any],
    products: list[dict[str, Any]],
    inner_code_map: dict[str, str],
) -> bytes:
    lookup = build_product_lookup(products, inner_code_map)
    enabled = _ordered_enabled(detail)
    tiers = format_consume_tiers(list(detail.get("boundaries") or []))
    tier_count = len(tiers)

    wb = load_workbook(CONSUME_ACTIVITY_TEMPLATE_PATH)
    try:
        ws_caps = wb["单户兑换上限"]
        if ws_caps.max_row >= 4:
            ws_caps.delete_rows(4, ws_caps.max_row - 3)

        ws_totals = wb["单条消耗积分及总量上限"]
        if ws_totals.max_row >= 3:
            ws_totals.delete_rows(3, ws_totals.max_row - 2)

        caps_row_idx = 4
        global_seq = 1
        for prod_idx, p in enumerate(enabled, start=1):
            name = str(p.get("name") or "")
            code, inner_code = resolve_product_codes(
                name,
                str(p.get("barcode") or ""),
                str(p.get("inventory_code") or ""),
                lookup,
                inner_code_map,
            )
            caps = ensure_caps(p, tier_count)

            # Sheet 1: 单户兑换上限 (one row per product x tier)
            for t_idx, tier in enumerate(tiers):
                cap_val = int(caps[t_idx]) if t_idx < len(caps) else 0
                ws_caps.cell(caps_row_idx, 1, global_seq)
                _set_text_cell(ws_caps, caps_row_idx, 2, code)
                _set_text_cell(ws_caps, caps_row_idx, 3, inner_code)
                ws_caps.cell(caps_row_idx, 4, name)
                _set_text_cell(ws_caps, caps_row_idx, 5, tier["code"])
                _set_text_cell(ws_caps, caps_row_idx, 6, tier["label"])
                for col in range(_TIER_COL_START, _TIER_COL_END + 1):
                    ws_caps.cell(caps_row_idx, col, cap_val)
                caps_row_idx += 1
                global_seq += 1

            # Sheet 2: 单条消耗积分及总量上限
            totals_row_idx = 2 + prod_idx
            pts_val = round(float(p.get("points") or 0), 2)
            if pts_val.is_integer():
                pts_num: int | float = int(pts_val)
            else:
                pts_num = pts_val
            total_cap = math.ceil(float(p.get("target_carton") or 0))
            ws_totals.cell(totals_row_idx, 1, prod_idx)
            _set_text_cell(ws_totals, totals_row_idx, 2, code)
            _set_text_cell(ws_totals, totals_row_idx, 3, inner_code)
            ws_totals.cell(totals_row_idx, 4, name)
            ws_totals.cell(totals_row_idx, 5, pts_num)
            ws_totals.cell(totals_row_idx, 6, total_cap)

        buf = BytesIO()
        wb.save(buf)
        return buf.getvalue()
    finally:
        wb.close()
