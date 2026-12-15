from __future__ import annotations

import sqlite3
from typing import Any


def _has_table(connection: sqlite3.Connection, name: str) -> bool:
    row = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (name,),
    ).fetchone()
    return row is not None


def resolve_month_cycle_id(
    connection: sqlite3.Connection, cycle_id: int | None
) -> int | None:
    if cycle_id is None:
        return None
    if not _has_table(connection, "version_cycles"):
        return int(cycle_id)
    row = connection.execute(
        "SELECT id, level, parent_id FROM version_cycles WHERE id = ?",
        (int(cycle_id),),
    ).fetchone()
    if row is None:
        return int(cycle_id)
    if str(row["level"] or "") == "month":
        return int(row["id"])
    parent_id = row["parent_id"]
    return int(parent_id) if parent_id is not None else int(cycle_id)


def resolve_product_version(
    connection: sqlite3.Connection, cycle_id: int | None
) -> dict[str, Any] | None:
    """定位与给定周期对应的商品信息版本，优先同月，其次最新版本。"""
    if not _has_table(connection, "versions") or not _has_table(
        connection, "products"
    ):
        return None
    month_id = resolve_month_cycle_id(connection, cycle_id)
    if month_id is not None:
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(versions)"
            ).fetchall()
        }
        if "cycle_id" in columns:
            row = connection.execute(
                """
                SELECT * FROM versions
                WHERE cycle_id = ?
                ORDER BY version_key DESC, id DESC
                LIMIT 1
                """,
                (int(month_id),),
            ).fetchone()
            if row is not None:
                return dict(row)
    row = connection.execute(
        "SELECT * FROM versions ORDER BY version_key DESC, id DESC LIMIT 1"
    ).fetchone()
    return dict(row) if row is not None else None


def get_product_version_records(
    connection: sqlite3.Connection, cycle_id: int | None
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    version = resolve_product_version(connection, cycle_id)
    if version is None:
        return None, []
    rows = connection.execute(
        """
        SELECT id, version_id, row_no, code, name, manufacturer, brand,
               pack_barcode, carton_barcode, transfer_price,
               wholesale_price, retail_price, price_class,
               anomaly_reasons, review_status, anomaly_cleared, reviewed_at
        FROM products
        WHERE version_id = ?
        ORDER BY row_no ASC, id ASC
        """,
        (int(version["id"]),),
    ).fetchall()
    return version, [dict(row) for row in rows]
