from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterator

from .formula_engine import FormulaError, evaluate_rounded
from .master_link import get_product_version_records
from .point_formula_storage import (
    DEFAULT_PRICE_CLASS_POINTS,
    DEFAULT_SCHEME,
    PointFormulaStorage,
    scheme_from_snapshot,
    snapshot_json,
)
from .storage import DEFAULT_DB_PATH, NotFoundError, _now

PRICE_CLASS_GROUP = {
    "超一类": "一类烟",
    "高一类": "一类烟",
    "中一类": "一类烟",
    "普一类": "一类烟",
    "二类": "二类烟",
    "三类": "三类烟",
    "四类": "四类烟",
}

CLASS_POINTS = dict(DEFAULT_PRICE_CLASS_POINTS)


def _class_points_map(scheme: dict[str, Any]) -> dict[str, int]:
    raw = scheme.get("price_class_points")
    result = dict(DEFAULT_PRICE_CLASS_POINTS)
    if not isinstance(raw, dict):
        return result
    for key in result:
        value = raw.get(key)
        if isinstance(value, bool):
            continue
        try:
            number = int(value)
            if isinstance(value, float) and float(number) != value:
                continue
        except (TypeError, ValueError):
            continue
        if number >= 0:
            result[key] = number
    return result


class ProductPointError(Exception):
    """商品积分操作校验失败。"""


class ProductPointConflictError(Exception):
    """商品积分小版本已被其他页面更新。"""


_SCHEMA = """
CREATE TABLE IF NOT EXISTS product_point_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_key TEXT NOT NULL UNIQUE,
    price_version_id INTEGER,
    price_version_key TEXT NOT NULL DEFAULT '',
    source_filename TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    item_count INTEGER NOT NULL DEFAULT 0,
    inversion_count INTEGER NOT NULL DEFAULT 0,
    small_version_count INTEGER NOT NULL DEFAULT 0,
    margin_rate REAL NOT NULL DEFAULT 0.025,
    formula_scheme_id INTEGER,
    formula_scheme_name TEXT NOT NULL DEFAULT '',
    formula_revision INTEGER,
    formula_snapshot TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (price_version_id) REFERENCES price_versions(id)
        ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS product_point_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    seq INTEGER NOT NULL,
    price_record_id INTEGER,
    row_no INTEGER NOT NULL,
    barcode TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL DEFAULT '',
    manufacturer TEXT NOT NULL DEFAULT '',
    price_class TEXT NOT NULL DEFAULT '',
    price_subclass TEXT NOT NULL DEFAULT '',
    wholesale_price REAL,
    market_circulation_price REAL,
    spread REAL,
    loss_points INTEGER NOT NULL DEFAULT 0,
    base_points INTEGER NOT NULL DEFAULT 0,
    loss_based_points INTEGER NOT NULL DEFAULT 0,
    class_points INTEGER NOT NULL DEFAULT 0,
    raw_class_points INTEGER NOT NULL DEFAULT 0,
    price_missing INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (version_id) REFERENCES product_point_versions(id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_product_point_items_version
    ON product_point_items(version_id);

CREATE TABLE IF NOT EXISTS product_point_small_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    version_date TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (version_id) REFERENCES product_point_versions(id)
        ON DELETE CASCADE,
    UNIQUE (version_id, version_date)
);

CREATE INDEX IF NOT EXISTS idx_product_point_small_version_big
    ON product_point_small_versions(version_id);

CREATE TABLE IF NOT EXISTS product_point_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    small_version_id INTEGER NOT NULL,
    item_id INTEGER NOT NULL,
    is_enabled INTEGER NOT NULL DEFAULT 0,
    is_manual INTEGER NOT NULL DEFAULT 0,
    previous_points INTEGER NOT NULL DEFAULT 0,
    estimated_points INTEGER NOT NULL DEFAULT 0,
    current_points INTEGER NOT NULL DEFAULT 0,
    priority INTEGER,
    sort_order INTEGER,
    FOREIGN KEY (small_version_id)
        REFERENCES product_point_small_versions(id) ON DELETE CASCADE,
    FOREIGN KEY (item_id) REFERENCES product_point_items(id)
        ON DELETE CASCADE,
    UNIQUE (small_version_id, item_id)
);

CREATE INDEX IF NOT EXISTS idx_product_point_entries_small
    ON product_point_entries(small_version_id);

CREATE TABLE IF NOT EXISTS point_class_overrides (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    barcode TEXT NOT NULL,
    target TEXT NOT NULL,
    origin TEXT NOT NULL DEFAULT 'manual',
    created_at TEXT NOT NULL,
    UNIQUE (version_id, barcode)
);

CREATE INDEX IF NOT EXISTS idx_point_class_overrides_version
    ON point_class_overrides(version_id);
"""

_ITEM_COLUMNS = """
    id, version_id, seq, price_record_id, row_no, barcode, name,
    manufacturer, price_class, price_subclass, wholesale_price,
    market_circulation_price, spread, loss_points, base_points,
    loss_based_points, class_points, raw_class_points, price_missing
"""


def _decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (ArithmeticError, ValueError):
        return None


class ProductPointStorage:
    def __init__(self, db_path: str | Path | None = None) -> None:
        configured = db_path or os.environ.get("PDM_DB") or DEFAULT_DB_PATH
        self.db_path = Path(configured)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.formula_store = PointFormulaStorage(self.db_path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _init_schema(self) -> None:
        with self._connection() as connection:
            connection.executescript(_SCHEMA)
            self._ensure_columns(
                connection,
                "product_point_entries",
                {"priority": "INTEGER", "sort_order": "INTEGER"},
            )
            added_item_columns = self._ensure_columns(
                connection,
                "product_point_items",
                {"raw_class_points": "INTEGER NOT NULL DEFAULT 0"},
            )
            if "raw_class_points" in added_item_columns:
                connection.execute(
                    """
                    UPDATE product_point_items
                    SET raw_class_points = class_points
                    WHERE class_points <> 0
                    """
                )
            self._ensure_columns(
                connection,
                "product_point_versions",
                {
                    "formula_scheme_id": "INTEGER",
                    "formula_scheme_name": "TEXT NOT NULL DEFAULT ''",
                    "formula_revision": "INTEGER",
                    "formula_snapshot": "TEXT NOT NULL DEFAULT ''",
                },
            )
            version_ids = [
                int(row["id"])
                for row in connection.execute(
                    "SELECT id FROM product_point_versions"
                ).fetchall()
            ]
            for version_id in version_ids:
                self._sync_version_items(connection, version_id)

    def _ensure_columns(
        self,
        connection: sqlite3.Connection,
        table: str,
        definitions: dict[str, str],
    ) -> set[str]:
        columns = {
            row["name"]
            for row in connection.execute(
                f"PRAGMA table_info({table})"
            ).fetchall()
        }
        added: set[str] = set()
        for name, definition in definitions.items():
            if name not in columns:
                connection.execute(
                    f"ALTER TABLE {table} ADD COLUMN {name} {definition}"
                )
                added.add(name)
        return added

    # ---------- classification overrides ----------

    def _natural_module(self, entry: dict[str, Any]) -> str:
        if entry.get("price_missing"):
            return ""
        spread = entry.get("spread")
        if spread is None:
            return ""
        value = float(spread)
        if value > 0:
            return "incentive"
        if value < 0:
            return "nurture"
        return ""

    def get_class_overrides(self, version_id: int) -> dict[str, dict[str, str]]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT barcode, target, origin
                FROM point_class_overrides
                WHERE version_id = ?
                """,
                (int(version_id),),
            ).fetchall()
        return {
            str(row["barcode"] or "").strip(): {
                "target": str(row["target"] or ""),
                "origin": str(row["origin"] or ""),
            }
            for row in rows
            if str(row["barcode"] or "").strip()
        }

    def set_class_override(
        self,
        version_id: int,
        barcode: str,
        target: str,
        origin: str = "manual",
    ) -> dict[str, Any]:
        self.get_version(version_id)
        code = str(barcode or "").strip()
        if not code:
            raise ProductPointError("商品条码不能为空")
        if target not in ("nurture", "incentive"):
            raise ProductPointError("逆转目标必须为培育或激励")
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO point_class_overrides (
                    version_id, barcode, target, origin, created_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(version_id, barcode) DO UPDATE SET
                    target = excluded.target,
                    origin = excluded.origin,
                    created_at = excluded.created_at
                """,
                (int(version_id), code, target, origin, _now()),
            )
        return {
            "version_id": int(version_id),
            "barcode": code,
            "target": target,
            "origin": origin,
        }

    def clear_class_override(
        self, version_id: int, barcode: str
    ) -> dict[str, Any]:
        self.get_version(version_id)
        code = str(barcode or "").strip()
        with self._connection() as connection:
            cursor = connection.execute(
                """
                DELETE FROM point_class_overrides
                WHERE version_id = ? AND barcode = ?
                """,
                (int(version_id), code),
            )
        return {
            "version_id": int(version_id),
            "barcode": code,
            "deleted": int(cursor.rowcount or 0),
        }

    def _decorate_entries(
        self, version_id: int, entries: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        overrides = self.get_class_overrides(version_id)
        for entry in entries:
            barcode = str(entry.get("barcode") or "").strip()
            override = overrides.get(barcode, {}).get("target", "")
            natural = self._natural_module(entry)
            entry["class_override"] = override
            entry["override_origin"] = overrides.get(barcode, {}).get(
                "origin", ""
            )
            entry["natural_module"] = natural
            entry["effective_module"] = override or natural
            entry["is_reversed"] = bool(override)
        return entries

    # ---------- generation ----------

    def _scheme_for_version(self, version_row: dict[str, Any]) -> dict[str, Any]:
        snapshot = str(version_row.get("formula_snapshot") or "").strip()
        if snapshot:
            try:
                return scheme_from_snapshot(snapshot)
            except Exception:  # noqa: BLE001
                pass
        try:
            return self.formula_store.get_active_scheme()
        except Exception:  # noqa: BLE001
            return dict(DEFAULT_SCHEME)

    def sync_for_price_version(self, price_version_id: int) -> int:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT id FROM product_point_versions "
                "WHERE price_version_id = ?",
                (int(price_version_id),),
            ).fetchall()
        added = 0
        for row in rows:
            added += self.sync_with_sources(int(row["id"]))
        return added

    def create_small_version(
        self,
        version_id: int,
        *,
        version_date: str,
        cycle_id: int | None = None,
    ) -> dict[str, Any]:
        self.get_version(version_id)
        with self._connection() as connection:
            existing = connection.execute(
                """
                SELECT * FROM product_point_small_versions
                WHERE version_id = ? AND version_date = ?
                """,
                (version_id, version_date),
            ).fetchone()
            if existing is not None:
                return dict(existing)
        detail = self.save_version(
            version_id,
            [],
            version_date=version_date,
            base_date=version_date,
        )
        return detail.get("current_small_version") or {}

    def sync_with_sources(self, version_id: int | None = None) -> int:
        with self._connection() as connection:
            if version_id is None:
                version_ids = [
                    int(row["id"])
                    for row in connection.execute(
                        "SELECT id FROM product_point_versions"
                    ).fetchall()
                ]
            else:
                version_ids = [int(version_id)]
            added = 0
            for item_version_id in version_ids:
                added += self._sync_version_items(connection, item_version_id)
            return added

    def _sync_version_items(
        self, connection: sqlite3.Connection, version_id: int
    ) -> int:
        version_row = connection.execute(
            "SELECT * FROM product_point_versions WHERE id = ?",
            (version_id,),
        ).fetchone()
        if version_row is None:
            return 0
        version = dict(version_row)
        scheme = self._scheme_for_version(version)

        item_rows = connection.execute(
            "SELECT * FROM product_point_items WHERE version_id = ? "
            "ORDER BY seq ASC, id ASC",
            (version_id,),
        ).fetchall()
        items_by_id = {int(row["id"]): dict(row) for row in item_rows}
        items_by_price_record = {
            int(row["price_record_id"]): int(row["id"])
            for row in item_rows
            if row["price_record_id"] is not None
        }
        barcode_counts: dict[str, int] = {}
        for row in item_rows:
            barcode = str(row["barcode"] or "").strip()
            barcode_counts[barcode] = barcode_counts.get(barcode, 0) + 1
        items_by_barcode = {
            str(row["barcode"] or "").strip(): int(row["id"])
            for row in item_rows
            if str(row["barcode"] or "").strip()
        }

        max_seq_row = connection.execute(
            "SELECT COALESCE(MAX(seq), 0) AS seq FROM product_point_items "
            "WHERE version_id = ?",
            (version_id,),
        ).fetchone()
        next_seq = int(max_seq_row["seq"] or 0) + 1
        new_item_ids: list[int] = []
        changed_item_ids: set[int] = set()

        def upsert_from_record(record: dict[str, Any]) -> int:
            nonlocal next_seq
            price_record_id = record.get("id")
            barcode = str(record.get("barcode") or "").strip()
            item_id = None
            if price_record_id is not None:
                item_id = items_by_price_record.get(int(price_record_id))
            if item_id is None and barcode and barcode_counts.get(barcode) == 1:
                item_id = items_by_barcode.get(barcode)
            if item_id is not None:
                existing = items_by_id.get(item_id)
                if existing is not None:
                    item = self._build_item(
                        int(existing["seq"]), record, scheme
                    )
                    if (
                        existing.get("price_record_id") is None
                        and price_record_id is not None
                    ):
                        existing["price_record_id"] = price_record_id
                    comparable_keys = (
                        "wholesale_price",
                        "market_circulation_price",
                        "spread",
                        "loss_points",
                        "base_points",
                        "loss_based_points",
                        "class_points",
                        "raw_class_points",
                        "price_missing",
                    )
                    changed = any(
                        existing.get(key) != item.get(key)
                        for key in comparable_keys
                    ) or existing.get("price_record_id") is None
                    connection.execute(
                        """
                        UPDATE product_point_items SET
                            seq = ?, price_record_id = ?, row_no = ?,
                            barcode = ?, name = ?, manufacturer = ?,
                            price_class = ?, price_subclass = ?,
                            wholesale_price = ?,
                            market_circulation_price = ?, spread = ?,
                            loss_points = ?, base_points = ?,
                            loss_based_points = ?, class_points = ?,
                            raw_class_points = ?, price_missing = ?
                        WHERE id = ?
                        """,
                        (
                            int(existing["seq"]),
                            existing.get("price_record_id"),
                            item["row_no"],
                            item["barcode"] or existing.get("barcode"),
                            item["name"] or existing.get("name"),
                            item["manufacturer"]
                            or existing.get("manufacturer"),
                            item["price_class"],
                            item["price_subclass"],
                            item["wholesale_price"],
                            item["market_circulation_price"],
                            item["spread"],
                            item["loss_points"],
                            item["base_points"],
                            item["loss_based_points"],
                            item["class_points"],
                            item["raw_class_points"],
                            item["price_missing"],
                            item_id,
                        ),
                    )
                    if changed:
                        changed_item_ids.add(item_id)
                    return item_id
            seq = next_seq
            next_seq += 1
            item = self._build_item(seq, record, scheme)
            cursor = connection.execute(
                """
                INSERT INTO product_point_items (
                    version_id, seq, price_record_id, row_no, barcode, name,
                    manufacturer, price_class, price_subclass,
                    wholesale_price, market_circulation_price, spread,
                    loss_points, base_points, loss_based_points,
                    class_points, raw_class_points, price_missing
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    version_id,
                    item["seq"],
                    item["price_record_id"],
                    item["row_no"],
                    item["barcode"],
                    item["name"],
                    item["manufacturer"],
                    item["price_class"],
                    item["price_subclass"],
                    item["wholesale_price"],
                    item["market_circulation_price"],
                    item["spread"],
                    item["loss_points"],
                    item["base_points"],
                    item["loss_based_points"],
                    item["class_points"],
                    item["raw_class_points"],
                    item["price_missing"],
                ),
            )
            new_id = int(cursor.lastrowid)
            items_by_id[new_id] = {**item, "id": new_id}
            if price_record_id is not None:
                items_by_price_record[int(price_record_id)] = new_id
            if barcode:
                barcode_counts[barcode] = barcode_counts.get(barcode, 0) + 1
                if barcode_counts[barcode] == 1:
                    items_by_barcode[barcode] = new_id
            new_item_ids.append(new_id)
            changed_item_ids.add(new_id)
            return new_id

        price_version_id = version.get("price_version_id")
        if price_version_id is not None:
            price_rows = connection.execute(
                """
                SELECT id, row_no, manufacturer, name, barcode, price_class,
                       wholesale_price, market_circulation_price
                FROM price_records
                WHERE version_id = ?
                ORDER BY row_no ASC, id ASC
                """,
                (int(price_version_id),),
            ).fetchall()
            for row in price_rows:
                upsert_from_record(dict(row))

        product_version, products = get_product_version_records(
            connection, version.get("cycle_id")
        )
        if product_version is not None and products:
            for product in products:
                barcode = str(
                    product.get("carton_barcode")
                    or product.get("pack_barcode")
                    or product.get("code")
                    or ""
                ).strip()
                if not barcode:
                    continue
                if barcode in items_by_barcode:
                    continue
                synthetic = {
                    "id": None,
                    "row_no": product.get("row_no") or next_seq,
                    "barcode": barcode,
                    "name": product.get("name") or "",
                    "manufacturer": product.get("manufacturer") or "",
                    "price_class": product.get("price_class") or "",
                    "wholesale_price": None,
                    "market_circulation_price": None,
                }
                upsert_from_record(synthetic)

        if new_item_ids:
            self._ensure_entries_for_items(connection, version_id, new_item_ids)
        if changed_item_ids:
            self._refresh_entries_for_items(
                connection, version_id, changed_item_ids
            )

        item_count = connection.execute(
            "SELECT COUNT(*) AS count FROM product_point_items "
            "WHERE version_id = ?",
            (version_id,),
        ).fetchone()["count"]
        inversion_count = connection.execute(
            """
            SELECT COUNT(*) AS count FROM product_point_items
            WHERE version_id = ? AND spread IS NOT NULL AND spread < 0
            """,
            (version_id,),
        ).fetchone()["count"]
        connection.execute(
            """
            UPDATE product_point_versions
            SET item_count = ?, inversion_count = ?
            WHERE id = ?
            """,
            (int(item_count), int(inversion_count), version_id),
        )
        return len(new_item_ids)

    def _ensure_entries_for_items(
        self,
        connection: sqlite3.Connection,
        version_id: int,
        item_ids: list[int],
    ) -> None:
        if not item_ids:
            return
        item_rows = {
            int(row["id"]): dict(row)
            for row in connection.execute(
                "SELECT * FROM product_point_items WHERE version_id = ?",
                (version_id,),
            ).fetchall()
        }
        small_rows = connection.execute(
            "SELECT id FROM product_point_small_versions WHERE version_id = ?",
            (version_id,),
        ).fetchall()
        for small in small_rows:
            small_id = int(small["id"])
            existing = {
                int(row["item_id"])
                for row in connection.execute(
                    "SELECT item_id FROM product_point_entries "
                    "WHERE small_version_id = ?",
                    (small_id,),
                ).fetchall()
            }
            values = []
            for item_id in item_ids:
                if item_id in existing:
                    continue
                item = item_rows.get(item_id)
                if item is None:
                    continue
                estimated = int(item["class_points"] or 0)
                values.append(
                    (
                        small_id,
                        item_id,
                        0,
                        0,
                        0,
                        estimated,
                        estimated,
                        None,
                        None,
                    )
                )
            if values:
                connection.executemany(
                    """
                    INSERT OR IGNORE INTO product_point_entries (
                        small_version_id, item_id, is_enabled, is_manual,
                        previous_points, estimated_points, current_points,
                        priority, sort_order
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    values,
                )

    def _refresh_entries_for_items(
        self,
        connection: sqlite3.Connection,
        version_id: int,
        item_ids: set[int],
    ) -> None:
        if not item_ids:
            return
        item_rows = {
            int(row["id"]): dict(row)
            for row in connection.execute(
                "SELECT * FROM product_point_items WHERE version_id = ?",
                (version_id,),
            ).fetchall()
        }
        entries = connection.execute(
            """
            SELECT e.*
            FROM product_point_entries e
            JOIN product_point_small_versions s
                ON s.id = e.small_version_id
            WHERE s.version_id = ?
            """,
            (version_id,),
        ).fetchall()
        for entry in entries:
            item_id = int(entry["item_id"])
            if item_id not in item_ids:
                continue
            item = item_rows.get(item_id)
            if item is None:
                continue
            is_manual = bool(entry["is_manual"])
            estimated = int(
                item["loss_based_points"]
                if is_manual
                else item["class_points"]
            )
            current = (
                int(entry["current_points"]) if is_manual else estimated
            )
            connection.execute(
                """
                UPDATE product_point_entries
                SET estimated_points = ?, current_points = ?
                WHERE id = ?
                """,
                (estimated, current, int(entry["id"])),
            )

    def create_from_price_version(
        self,
        price_version: dict[str, Any],
        records: list[dict[str, Any]],
    ) -> dict[str, Any]:
        version_key = str(price_version.get("version_key") or "").strip()
        if not version_key:
            raise ProductPointError("价格版本缺少版本号，无法生成商品积分")

        scheme = self.formula_store.get_active_scheme()
        formula_snapshot = snapshot_json(scheme)
        items = [
            self._build_item(index, record, scheme)
            for index, record in enumerate(records, start=1)
        ]
        item_count = len(items)
        inversion_count = sum(
            1
            for item in items
            if item["spread"] is not None and item["spread"] < 0
        )

        with self._connection() as connection:
            existing = connection.execute(
                "SELECT * FROM product_point_versions WHERE version_key = ?",
                (version_key,),
            ).fetchone()

            if existing is not None:
                version_id = int(existing["id"])
                small_count = connection.execute(
                    """
                    SELECT COUNT(*) AS total
                    FROM product_point_small_versions
                    WHERE version_id = ?
                    """,
                    (version_id,),
                ).fetchone()["total"]
                connection.execute(
                    """
                    UPDATE product_point_versions
                    SET price_version_id = ?, price_version_key = ?,
                        source_filename = ?
                    WHERE id = ?
                    """,
                    (
                        price_version.get("id"),
                        version_key,
                        str(price_version.get("source_filename") or ""),
                        version_id,
                    ),
                )
                if small_count == 0:
                    connection.execute(
                        "DELETE FROM product_point_items WHERE version_id = ?",
                        (version_id,),
                    )
                    self._insert_items(connection, version_id, items)
                    connection.execute(
                        """
                        UPDATE product_point_versions
                        SET item_count = ?, inversion_count = ?,
                            margin_rate = ?, formula_scheme_id = ?,
                            formula_scheme_name = ?, formula_revision = ?,
                            formula_snapshot = ?
                        WHERE id = ?
                        """,
                        (
                            item_count,
                            inversion_count,
                            float(scheme.get("margin_rate") or 0),
                            scheme.get("id"),
                            str(scheme.get("name") or ""),
                            int(scheme.get("revision") or 1),
                            formula_snapshot,
                            version_id,
                        ),
                    )
            else:
                cursor = connection.execute(
                    """
                    INSERT INTO product_point_versions (
                        version_key, price_version_id, price_version_key,
                        source_filename, created_at, item_count,
                        inversion_count, small_version_count, margin_rate,
                        formula_scheme_id, formula_scheme_name,
                        formula_revision, formula_snapshot
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
                    """,
                    (
                        version_key,
                        price_version.get("id"),
                        version_key,
                        str(price_version.get("source_filename") or ""),
                        _now(),
                        item_count,
                        inversion_count,
                        float(scheme.get("margin_rate") or 0),
                        scheme.get("id"),
                        str(scheme.get("name") or ""),
                        int(scheme.get("revision") or 1),
                        formula_snapshot,
                    ),
                )
                version_id = int(cursor.lastrowid)
                self._insert_items(connection, version_id, items)

        return self.get_version(version_id)

    def _compute_scores(
        self,
        wholesale: Decimal | None,
        circulation: Decimal | None,
        subclass: str,
        scheme: dict[str, Any],
    ) -> dict[str, Any]:
        spread: float | None = None
        spread_decimal = Decimal(0)
        price_missing = 0

        if wholesale is None or circulation is None:
            price_missing = 1
        else:
            spread_decimal = (circulation - wholesale).quantize(
                Decimal("0.01")
            )
            spread = float(spread_decimal)

        raw_class_points = _class_points_map(scheme).get(subclass, 0)
        context = {
            "wholesale_price": wholesale or Decimal(0),
            "market_circulation_price": circulation or Decimal(0),
            "spread": spread_decimal,
            "abs_spread": abs(spread_decimal),
            "loss_spread": max(-spread_decimal, Decimal(0)),
            "premium_spread": max(spread_decimal, Decimal(0)),
            "margin_rate": Decimal(str(scheme.get("margin_rate") or 0)),
            "consumption_rate": Decimal(
                str(scheme.get("consumption_rate") or 0)
            ),
            "is_inversion": 1 if spread_decimal < 0 else 0,
            "is_flat": 1 if spread_decimal == 0 else 0,
            "is_premium": 1 if spread_decimal > 0 else 0,
            "price_class_points": raw_class_points,
            "is_manual": 0,
        }

        loss_points = self._evaluate_point(
            scheme,
            "nurture_loss_formula",
            "nurture_loss_rounding",
            context,
            "培育亏损积分",
        )
        context["loss_points"] = loss_points
        base_points = self._evaluate_point(
            scheme,
            "nurture_base_formula",
            "nurture_base_rounding",
            context,
            "培育基础积分",
        )
        context["base_points"] = base_points
        context["is_manual"] = 1
        loss_based_points = self._evaluate_point(
            scheme,
            "nurture_estimated_manual_formula",
            "nurture_estimated_manual_rounding",
            context,
            "培育人工测算积分",
        )
        context["is_manual"] = 0
        class_points = self._evaluate_point(
            scheme,
            "nurture_estimated_class_formula",
            "nurture_estimated_class_rounding",
            context,
            "培育价类测算积分",
        )
        return {
            "spread": spread,
            "loss_points": loss_points,
            "base_points": base_points,
            "loss_based_points": loss_based_points,
            "class_points": class_points,
            "raw_class_points": raw_class_points,
            "price_missing": price_missing,
        }

    def _build_item(
        self,
        seq: int,
        record: dict[str, Any],
        scheme: dict[str, Any],
    ) -> dict[str, Any]:
        wholesale = _decimal(record.get("wholesale_price"))
        circulation = _decimal(record.get("market_circulation_price"))
        subclass = str(record.get("price_class") or "").strip()
        scores = self._compute_scores(
            wholesale, circulation, subclass, scheme
        )
        return {
            "seq": seq,
            "price_record_id": record.get("id"),
            "row_no": int(record.get("row_no") or seq),
            "barcode": str(record.get("barcode") or "").strip(),
            "name": str(record.get("name") or "").strip(),
            "manufacturer": str(record.get("manufacturer") or "").strip(),
            "price_class": PRICE_CLASS_GROUP.get(subclass, subclass),
            "price_subclass": subclass,
            "wholesale_price": (
                float(wholesale) if wholesale is not None else None
            ),
            "market_circulation_price": (
                float(circulation) if circulation is not None else None
            ),
            **scores,
        }

    def recalculate_latest_with_scheme(
        self, scheme: dict[str, Any]
    ) -> dict[str, Any] | None:
        now = _now()
        with self._connection() as connection:
            version_row = connection.execute(
                """
                SELECT * FROM product_point_versions
                ORDER BY version_key DESC, id DESC
                LIMIT 1
                """
            ).fetchone()
            if version_row is None:
                return None
            version_id = int(version_row["id"])
            item_rows = connection.execute(
                "SELECT * FROM product_point_items "
                "WHERE version_id = ? ORDER BY seq, id",
                (version_id,),
            ).fetchall()
            scores_by_item: dict[int, dict[str, Any]] = {}
            for row in item_rows:
                scores = self._compute_scores(
                    _decimal(row["wholesale_price"]),
                    _decimal(row["market_circulation_price"]),
                    str(row["price_subclass"] or "").strip(),
                    scheme,
                )
                item_id = int(row["id"])
                scores_by_item[item_id] = scores
                connection.execute(
                    """
                    UPDATE product_point_items SET
                        spread = ?, loss_points = ?, base_points = ?,
                        loss_based_points = ?, class_points = ?,
                        raw_class_points = ?, price_missing = ?
                    WHERE id = ?
                    """,
                    (
                        scores["spread"],
                        scores["loss_points"],
                        scores["base_points"],
                        scores["loss_based_points"],
                        scores["class_points"],
                        scores["raw_class_points"],
                        scores["price_missing"],
                        item_id,
                    ),
                )
            connection.execute(
                """
                UPDATE product_point_versions SET
                    margin_rate = ?, formula_scheme_id = ?,
                    formula_scheme_name = ?, formula_revision = ?,
                    formula_snapshot = ?
                WHERE id = ?
                """,
                (
                    float(scheme.get("margin_rate") or 0),
                    scheme.get("id"),
                    str(scheme.get("name") or ""),
                    int(scheme.get("revision") or 1),
                    snapshot_json(scheme),
                    version_id,
                ),
            )
            today = date.today().isoformat()
            small = connection.execute(
                """
                SELECT * FROM product_point_small_versions
                WHERE version_id = ? AND version_date = ?
                """,
                (version_id, today),
            ).fetchone()
            updated_entries = 0
            if small is not None:
                small_id = int(small["id"])
                entries = connection.execute(
                    "SELECT * FROM product_point_entries "
                    "WHERE small_version_id = ?",
                    (small_id,),
                ).fetchall()
                for entry in entries:
                    scores = scores_by_item.get(int(entry["item_id"]))
                    if scores is None:
                        continue
                    is_manual = bool(entry["is_manual"])
                    estimated = (
                        scores["loss_based_points"]
                        if is_manual
                        else scores["class_points"]
                    )
                    current = (
                        int(entry["current_points"])
                        if is_manual
                        else estimated
                    )
                    connection.execute(
                        """
                        UPDATE product_point_entries SET
                            estimated_points = ?, current_points = ?
                        WHERE id = ?
                        """,
                        (estimated, current, int(entry["id"])),
                    )
                    updated_entries += 1
                connection.execute(
                    """
                    UPDATE product_point_small_versions
                    SET revision = revision + 1, updated_at = ?
                    WHERE id = ?
                    """,
                    (now, small_id),
                )
            return {
                "version_id": version_id,
                "version_key": version_row["version_key"],
                "item_count": len(item_rows),
                "updated_entries": updated_entries,
            }

    def _evaluate_point(
        self,
        scheme: dict[str, Any],
        formula_key: str,
        rounding_key: str,
        context: dict[str, Any],
        label: str,
    ) -> int:
        try:
            value = evaluate_rounded(
                str(scheme.get(formula_key) or ""),
                context,
                str(scheme.get(rounding_key) or ""),
            )
        except FormulaError as exc:
            raise ProductPointError(f"{label}公式计算失败：{exc}") from exc
        return max(0, value)

    def _insert_items(
        self,
        connection: sqlite3.Connection,
        version_id: int,
        items: list[dict[str, Any]],
    ) -> None:
        connection.executemany(
            """
            INSERT INTO product_point_items (
                version_id, seq, price_record_id, row_no, barcode, name,
                manufacturer, price_class, price_subclass,
                wholesale_price, market_circulation_price, spread,
                loss_points, base_points, loss_based_points, class_points,
                raw_class_points, price_missing
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    version_id,
                    item["seq"],
                    item["price_record_id"],
                    item["row_no"],
                    item["barcode"],
                    item["name"],
                    item["manufacturer"],
                    item["price_class"],
                    item["price_subclass"],
                    item["wholesale_price"],
                    item["market_circulation_price"],
                    item["spread"],
                    item["loss_points"],
                    item["base_points"],
                    item["loss_based_points"],
                    item["class_points"],
                    item["raw_class_points"],
                    item["price_missing"],
                )
                for item in items
            ],
        )

    # ---------- versions ----------

    def list_versions(self) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT v.*,
                    (
                        SELECT COUNT(*) FROM product_point_small_versions s
                        WHERE s.version_id = v.id
                    ) AS small_version_count
                FROM product_point_versions v
                ORDER BY v.version_key DESC
                """
            ).fetchall()
            versions = []
            for row in rows:
                data = dict(row)
                data["price_version_deleted"] = (
                    data.get("price_version_id") is None
                )
                versions.append(data)
            return versions

    def get_version(self, version_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM product_point_versions WHERE id = ?",
                (version_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"商品积分版本 {version_id} 不存在")
        data = dict(row)
        data["price_version_deleted"] = data.get("price_version_id") is None
        return data

    def get_version_detail(
        self, version_id: int, base_date: str | None = None
    ) -> dict[str, Any]:
        version = self.get_version(version_id)
        small_versions = self._small_versions(version_id)
        with self._connection() as connection:
            latest_key = connection.execute(
                "SELECT MAX(version_key) AS key FROM product_point_versions"
            ).fetchone()["key"]
        is_latest = str(version["version_key"]) == str(latest_key or "")
        today = base_date or date.today().isoformat()

        if is_latest:
            target_small = next(
                (
                    item
                    for item in small_versions
                    if item["version_date"] == today
                ),
                None,
            )
            if target_small is not None:
                mode = (
                    "today"
                    if today == date.today().isoformat()
                    else "saved"
                )
                current_small = target_small
                entries = self._entries_for_small(int(target_small["id"]))
            else:
                mode = "draft"
                current_small = None
                entries = self._build_draft_entries(version, today)
        else:
            mode = "history"
            current_small = small_versions[0] if small_versions else None
            if current_small is not None:
                entries = self._entries_for_small(
                    int(current_small["id"])
                )
            else:
                mode = "empty"
                entries = self._build_draft_entries(version, today)

        entries = self._decorate_entries(int(version["id"]), entries)
        reference_small_id = (
            int(current_small["id"])
            if current_small is not None
            else (
                int(small_versions[0]["id"]) if small_versions else None
            )
        )
        product_total = self._product_total(version)
        summary = self._summarize(
            version, entries, len(small_versions)
        )
        summary["product_total"] = product_total
        return {
            "version": version,
            "is_latest": is_latest,
            "mode": mode,
            "current_small_version": current_small,
            "small_versions": small_versions,
            "entries": entries,
            "incentive_enabled_barcodes": (
                self._incentive_enabled_barcodes(reference_small_id)
            ),
            "summary": summary,
        }

    def get_small_version(self, small_version_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT s.*, v.version_key, v.price_version_key,
                       v.source_filename, v.item_count, v.inversion_count
                FROM product_point_small_versions s
                JOIN product_point_versions v ON v.id = s.version_id
                WHERE s.id = ?
                """,
                (small_version_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(
                f"商品积分小版本 {small_version_id} 不存在"
            )
        with self._connection() as connection:
            latest_key = connection.execute(
                "SELECT MAX(version_key) AS key FROM product_point_versions"
            ).fetchone()["key"]
        entries = self._decorate_entries(
            int(row["version_id"]), self._entries_for_small(small_version_id)
        )
        version = self.get_version(int(row["version_id"]))
        summary = self._summarize(version, entries, 0)
        summary["product_total"] = self._product_total(version)
        return {
            "small_version": dict(row),
            "version": version,
            "is_latest": str(row["version_key"]) == str(latest_key or ""),
            "entries": entries,
            "incentive_enabled_barcodes": (
                self._incentive_enabled_barcodes(small_version_id)
            ),
            "summary": summary,
        }

    # ---------- entries ----------

    def _small_versions(self, version_id: int) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT s.*,
                    COALESCE(COUNT(e.id), 0) AS entry_count,
                    COALESCE(SUM(CASE WHEN e.is_enabled = 1 THEN 1 ELSE 0 END), 0)
                        AS enabled_count,
                    COALESCE(SUM(CASE WHEN e.is_enabled = 1
                        THEN e.estimated_points ELSE 0 END), 0)
                        AS enabled_estimated_total,
                    COALESCE(SUM(CASE WHEN e.is_enabled = 1
                        THEN e.current_points ELSE 0 END), 0)
                        AS enabled_current_total
                FROM product_point_small_versions s
                LEFT JOIN product_point_entries e
                    ON e.small_version_id = s.id
                WHERE s.version_id = ?
                GROUP BY s.id
                ORDER BY s.version_date DESC, s.revision DESC, s.id DESC
                """,
                (version_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def _entries_for_small(
        self, small_version_id: int
    ) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT
                    e.id AS entry_id, e.item_id, e.small_version_id,
                    e.is_enabled, e.is_manual, e.previous_points,
                    e.estimated_points, e.current_points,
                    e.priority, e.sort_order,
                    i.seq, i.price_record_id, i.row_no, i.barcode, i.name,
                    i.manufacturer, i.price_class, i.price_subclass,
                    i.wholesale_price, i.market_circulation_price, i.spread,
                    i.loss_points, i.base_points, i.loss_based_points,
                    i.class_points, i.raw_class_points, i.price_missing
                FROM product_point_entries e
                JOIN product_point_items i ON i.id = e.item_id
                WHERE e.small_version_id = ?
                ORDER BY i.seq ASC, i.id ASC
                """,
                (small_version_id,),
            ).fetchall()
            return [self._entry_dict(row) for row in rows]

    def _build_draft_entries(
        self, version: dict[str, Any], today: str
    ) -> list[dict[str, Any]]:
        with self._connection() as connection:
            item_rows = connection.execute(
                f"""
                SELECT {_ITEM_COLUMNS}
                FROM product_point_items
                WHERE version_id = ?
                ORDER BY seq ASC, id ASC
                """,
                (version["id"],),
            ).fetchall()
            previous_id = self._previous_small_version(
                connection,
                str(version["version_key"]),
                today,
            )
            previous_entries = (
                self._entries_for_small(previous_id)
                if previous_id is not None
                else []
            )

        previous_by_name = {
            (entry["barcode"], entry["name"]): entry
            for entry in previous_entries
        }
        previous_by_barcode: dict[str, dict[str, Any]] = {}
        barcode_counts: dict[str, int] = {}
        for entry in previous_entries:
            barcode_counts[entry["barcode"]] = (
                barcode_counts.get(entry["barcode"], 0) + 1
            )
            previous_by_barcode[entry["barcode"]] = entry

        entries: list[dict[str, Any]] = []
        for row in item_rows:
            item = dict(row)
            previous = previous_by_name.get(
                (item["barcode"], item["name"])
            )
            if previous is None and barcode_counts.get(item["barcode"]) == 1:
                previous = previous_by_barcode.get(item["barcode"])

            is_enabled = (
                bool(previous["is_enabled"]) if previous else False
            )
            is_manual = bool(previous["is_manual"]) if previous else False
            previous_points = (
                int(previous["current_points"]) if previous else 0
            )
            estimated = (
                int(item["loss_based_points"])
                if is_manual
                else int(item["class_points"])
            )
            if is_manual:
                current = (
                    previous_points if previous is not None else estimated
                )
            else:
                current = estimated

            entries.append(
                {
                    **item,
                    "item_id": int(item["id"]),
                    "entry_id": None,
                    "is_enabled": is_enabled,
                    "is_manual": is_manual,
                    "previous_points": previous_points,
                    "estimated_points": estimated,
                    "current_points": current,
                    "priority": previous.get("priority") if previous else None,
                    "sort_order": (
                        previous.get("sort_order") if previous else None
                    ),
                    "price_missing": bool(item["price_missing"]),
                }
            )
        return entries

    def _previous_small_version(
        self,
        connection: sqlite3.Connection,
        version_key: str,
        before_date: str,
    ) -> int | None:
        row = connection.execute(
            """
            SELECT s.id
            FROM product_point_small_versions s
            JOIN product_point_versions v ON v.id = s.version_id
            WHERE v.version_key < ?
               OR (v.version_key = ? AND s.version_date < ?)
            ORDER BY v.version_key DESC, s.version_date DESC,
                     s.revision DESC, s.id DESC
            LIMIT 1
            """,
            (version_key, version_key, before_date),
        ).fetchone()
        return int(row["id"]) if row is not None else None

    # ---------- save ----------

    def save_version(
        self,
        version_id: int,
        entries_payload: list[dict[str, Any]],
        *,
        base_date: str | None = None,
        base_revision: int | None = None,
        version_date: str | None = None,
    ) -> dict[str, Any]:
        version = self.get_version(version_id)
        with self._connection() as connection:
            latest_key = connection.execute(
                "SELECT MAX(version_key) AS key FROM product_point_versions"
            ).fetchone()["key"]
        if str(version["version_key"]) != str(latest_key or ""):
            raise ProductPointError("历史大版本只读，不能保存")

        today = version_date or date.today().isoformat()
        if version_date is None and base_date and base_date != today:
            raise ProductPointConflictError(
                "系统日期已变化，请刷新后重新填写本期积分"
            )

        payload = {int(item["item_id"]): item for item in entries_payload}
        with self._connection() as connection:
            item_rows = connection.execute(
                "SELECT * FROM product_point_items WHERE version_id = ?",
                (version_id,),
            ).fetchall()
            if not item_rows:
                raise ProductPointError("该商品积分版本没有品规明细")

            item_ids = {int(row["id"]) for row in item_rows}
            unknown = set(payload) - item_ids
            if unknown:
                raise ProductPointError("提交的商品不属于当前大版本")

            today_row = connection.execute(
                """
                SELECT * FROM product_point_small_versions
                WHERE version_id = ? AND version_date = ?
                """,
                (version_id, today),
            ).fetchone()

            if today_row is not None:
                if (
                    base_revision is not None
                    and int(base_revision) != int(today_row["revision"])
                ):
                    raise ProductPointConflictError(
                        "当天小版本已被其他页面更新，请刷新后重试"
                    )
                small_version_id = int(today_row["id"])
                self._update_entries(
                    connection,
                    small_version_id,
                    item_rows,
                    payload,
                )
                connection.execute(
                    """
                    UPDATE product_point_small_versions
                    SET revision = revision + 1, updated_at = ?
                    WHERE id = ?
                    """,
                    (_now(), small_version_id),
                )
            else:
                previous_id = self._previous_small_version(
                    connection,
                    str(version["version_key"]),
                    today,
                )
                previous_entries = (
                    self._entries_for_small(previous_id)
                    if previous_id is not None
                    else []
                )
                cursor = connection.execute(
                    """
                    INSERT INTO product_point_small_versions (
                        version_id, version_date, revision,
                        created_at, updated_at
                    ) VALUES (?, ?, 1, ?, ?)
                    """,
                    (version_id, today, _now(), _now()),
                )
                small_version_id = int(cursor.lastrowid)
                self._insert_entries(
                    connection,
                    small_version_id,
                    item_rows,
                    payload,
                    previous_entries,
                )

            connection.execute(
                """
                UPDATE product_point_versions
                SET small_version_count = (
                    SELECT COUNT(*) FROM product_point_small_versions
                    WHERE version_id = ?
                )
                WHERE id = ?
                """,
                (version_id, version_id),
            )

        detail = self.get_version_detail(version_id)
        saved = next(
            (
                item
                for item in detail["small_versions"]
                if int(item["id"]) == small_version_id
            ),
            None,
        )
        if saved is not None:
            detail["current_small_version"] = saved
            detail["mode"] = (
                "today" if today == date.today().isoformat() else "saved"
            )
            detail["entries"] = self._decorate_entries(
                version_id, self._entries_for_small(small_version_id)
            )
            detail["summary"] = self._summarize(
                version, detail["entries"], len(detail["small_versions"])
            )
        return detail

    def _parse_priority(self, value: Any) -> int | None:
        if value is None or value == "":
            return None
        if isinstance(value, bool):
            raise ProductPointError("优先级必须为非负整数")
        try:
            number = int(value)
        except (TypeError, ValueError) as exc:
            raise ProductPointError("优先级必须为非负整数") from exc
        if number < 0:
            raise ProductPointError("优先级不能为负数")
        return number

    def _entry_values(
        self,
        item: sqlite3.Row,
        submission: dict[str, Any] | None,
        default_manual: bool,
        default_enabled: bool,
        previous_points: int,
        default_priority: int | None = None,
        default_sort_order: int | None = None,
    ) -> tuple[int, int, int, int, int | None, int | None]:
        is_manual = (
            bool(submission.get("is_manual"))
            if submission is not None
            else default_manual
        )
        is_enabled = (
            bool(submission.get("is_enabled"))
            if submission is not None
            else default_enabled
        )
        estimated = (
            int(item["loss_based_points"])
            if is_manual
            else int(item["class_points"])
        )
        if submission is not None:
            current = int(submission.get("current_points") or 0)
        elif is_manual:
            current = previous_points
        else:
            current = estimated
        if current < 0:
            raise ProductPointError("本期积分不能为负数")
        if submission is not None:
            priority = self._parse_priority(submission.get("priority"))
            sort_order = self._parse_priority(submission.get("sort_order"))
        else:
            priority = default_priority
            sort_order = default_sort_order
        return (
            1 if is_enabled else 0,
            1 if is_manual else 0,
            estimated,
            current,
            priority,
            sort_order,
        )

    def _update_entries(
        self,
        connection: sqlite3.Connection,
        small_version_id: int,
        item_rows: list[sqlite3.Row],
        payload: dict[int, dict[str, Any]],
    ) -> None:
        existing = {
            int(row["item_id"]): row
            for row in connection.execute(
                """
                SELECT * FROM product_point_entries
                WHERE small_version_id = ?
                """,
                (small_version_id,),
            ).fetchall()
        }
        for item in item_rows:
            item_id = int(item["id"])
            old = existing.get(item_id)
            submission = payload.get(item_id)
            if submission is None and old is not None:
                enabled = int(old["is_enabled"])
                manual = int(old["is_manual"])
                estimated = int(old["estimated_points"])
                current = int(old["current_points"])
                priority = old["priority"]
                sort_order = old["sort_order"]
            else:
                (
                    enabled,
                    manual,
                    estimated,
                    current,
                    priority,
                    sort_order,
                ) = self._entry_values(
                    item,
                    submission,
                    bool(old["is_manual"]) if old else False,
                    bool(old["is_enabled"]) if old else False,
                    int(old["previous_points"]) if old else 0,
                    old["priority"] if old else None,
                    old["sort_order"] if old else None,
                )
            if old is None:
                connection.execute(
                    """
                    INSERT INTO product_point_entries (
                        small_version_id, item_id, is_enabled, is_manual,
                        previous_points, estimated_points, current_points,
                        priority, sort_order
                    ) VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?)
                    """,
                    (
                        small_version_id,
                        item_id,
                        enabled,
                        manual,
                        estimated,
                        current,
                        priority,
                        sort_order,
                    ),
                )
            else:
                connection.execute(
                    """
                    UPDATE product_point_entries
                    SET is_enabled = ?, is_manual = ?,
                        estimated_points = ?, current_points = ?,
                        priority = ?, sort_order = ?
                    WHERE id = ?
                    """,
                    (
                        enabled,
                        manual,
                        estimated,
                        current,
                        priority,
                        sort_order,
                        int(old["id"]),
                    ),
                )

    def _insert_entries(
        self,
        connection: sqlite3.Connection,
        small_version_id: int,
        item_rows: list[sqlite3.Row],
        payload: dict[int, dict[str, Any]],
        previous_entries: list[dict[str, Any]],
    ) -> None:
        previous_by_name = {
            (entry["barcode"], entry["name"]): entry
            for entry in previous_entries
        }
        barcode_counts: dict[str, int] = {}
        previous_by_barcode: dict[str, dict[str, Any]] = {}
        for entry in previous_entries:
            barcode_counts[entry["barcode"]] = (
                barcode_counts.get(entry["barcode"], 0) + 1
            )
            previous_by_barcode[entry["barcode"]] = entry

        values = []
        for item in item_rows:
            item_id = int(item["id"])
            previous = previous_by_name.get(
                (item["barcode"], item["name"])
            )
            if previous is None and barcode_counts.get(item["barcode"]) == 1:
                previous = previous_by_barcode.get(item["barcode"])
            previous_points = (
                int(previous["current_points"]) if previous else 0
            )
            (
                enabled,
                manual,
                estimated,
                current,
                priority,
                sort_order,
            ) = self._entry_values(
                item,
                payload.get(item_id),
                bool(previous["is_manual"]) if previous else False,
                bool(previous["is_enabled"]) if previous else False,
                previous_points,
                previous.get("priority") if previous else None,
                previous.get("sort_order") if previous else None,
            )
            values.append(
                (
                    small_version_id,
                    item_id,
                    enabled,
                    manual,
                    previous_points,
                    estimated,
                    current,
                    priority,
                    sort_order,
                )
            )
        connection.executemany(
            """
            INSERT INTO product_point_entries (
                small_version_id, item_id, is_enabled, is_manual,
                previous_points, estimated_points, current_points,
                priority, sort_order
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )

    # ---------- export / delete ----------

    def get_export_data(
        self, version_id: int, small_version_id: int | None = None
    ) -> dict[str, Any]:
        version = self.get_version(version_id)
        if small_version_id is not None:
            small = self.get_small_version(small_version_id)
            if int(small["version"]["id"]) != version_id:
                raise ProductPointError("小版本不属于当前大版本")
            return {
                "version": version,
                "small_version": small["small_version"],
                "entries": small["entries"],
            }

        detail = self.get_version_detail(version_id)
        return {
            "version": version,
            "small_version": detail["current_small_version"],
            "entries": detail["entries"],
        }

    def delete_version(self, version_id: int) -> None:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM product_point_versions WHERE id = ?",
                (version_id,),
            )
            if cursor.rowcount == 0:
                raise NotFoundError(f"商品积分版本 {version_id} 不存在")

    def delete_small_version(self, small_version_id: int) -> None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT version_id FROM product_point_small_versions
                WHERE id = ?
                """,
                (small_version_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(
                    f"商品积分小版本 {small_version_id} 不存在"
                )
            version_id = int(row["version_id"])
            connection.execute(
                "DELETE FROM product_point_small_versions WHERE id = ?",
                (small_version_id,),
            )
            connection.execute(
                """
                UPDATE product_point_versions
                SET small_version_count = (
                    SELECT COUNT(*) FROM product_point_small_versions
                    WHERE version_id = ?
                )
                WHERE id = ?
                """,
                (version_id, version_id),
            )

    # ---------- helpers ----------

    def get_previous_plan(
        self, version_id: int, before_date: str | None = None
    ) -> dict[str, Any]:
        version = self.get_version(version_id)
        target_date = before_date or date.today().isoformat()
        with self._connection() as connection:
            previous_id = self._previous_small_version(
                connection,
                str(version["version_key"]),
                target_date,
            )
            if previous_id is None:
                raise ProductPointError("暂无上期小版本可沿用")
            small_row = connection.execute(
                """
                SELECT s.*, v.version_key, v.id AS version_id
                FROM product_point_small_versions s
                JOIN product_point_versions v ON v.id = s.version_id
                WHERE s.id = ?
                """,
                (previous_id,),
            ).fetchone()
        entries = self._entries_for_small(previous_id)
        if small_row is not None:
            entries = self._decorate_entries(
                int(small_row["version_id"]), entries
            )
        return {
            "small_version": dict(small_row) if small_row else None,
            "entries": entries,
        }

    def _product_total(self, version: dict[str, Any]) -> int:
        with self._connection() as connection:
            product_version, products = get_product_version_records(
                connection, version.get("cycle_id")
            )
            if product_version is not None and products:
                return len(products)
            count = connection.execute(
                "SELECT COUNT(*) AS count FROM product_point_items "
                "WHERE version_id = ?",
                (version.get("id"),),
            ).fetchone()["count"]
            return int(count or 0)

    def _incentive_enabled_barcodes(
        self, small_version_id: int | None
    ) -> list[str]:
        if small_version_id is None:
            return []
        try:
            with self._connection() as connection:
                rows = connection.execute(
                    """
                    SELECT i.barcode
                    FROM incentive_point_small_versions s
                    JOIN incentive_point_entries e
                        ON e.small_version_id = s.id
                    JOIN incentive_point_items i ON i.id = e.item_id
                    WHERE s.nurture_small_version_id = ?
                      AND e.is_enabled = 1
                    """,
                    (int(small_version_id),),
                ).fetchall()
        except sqlite3.OperationalError:
            return []
        return [
            str(row["barcode"] or "").strip()
            for row in rows
            if str(row["barcode"] or "").strip()
        ]

    def _entry_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["is_enabled"] = bool(data["is_enabled"])
        data["is_manual"] = bool(data["is_manual"])
        data["price_missing"] = bool(data["price_missing"])
        return data

    def _summarize(
        self,
        version: dict[str, Any],
        entries: list[dict[str, Any]],
        small_count: int,
    ) -> dict[str, Any]:
        enabled = [entry for entry in entries if entry["is_enabled"]]
        return {
            "item_count": len(entries) or int(version.get("item_count") or 0),
            "inversion_count": sum(
                1
                for entry in entries
                if entry["spread"] is not None and entry["spread"] < 0
            ),
            "enabled_count": len(enabled),
            "enabled_estimated_total": sum(
                int(entry["estimated_points"]) for entry in enabled
            ),
            "enabled_current_total": sum(
                int(entry["current_points"]) for entry in enabled
            ),
            "small_version_count": small_count,
        }
