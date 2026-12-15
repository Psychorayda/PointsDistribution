from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterator

from .formula_engine import FormulaError, evaluate_rounded
from .master_link import get_product_version_records
from .point_formula_storage import (
    DEFAULT_SCHEME,
    PointFormulaStorage,
    scheme_from_snapshot,
    snapshot_json,
)
from .product_point_storage import PRICE_CLASS_GROUP
from .storage import DEFAULT_DB_PATH, NotFoundError, _now


class IncentivePointError(Exception):
    """激励商品积分操作校验失败。"""


class IncentivePointConflictError(Exception):
    """激励商品积分小版本已被其他页面更新。"""


_SCHEMA = """
CREATE TABLE IF NOT EXISTS incentive_point_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    enabled_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS incentive_point_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nurture_version_id INTEGER NOT NULL UNIQUE,
    version_key TEXT NOT NULL UNIQUE,
    price_version_id INTEGER,
    price_version_key TEXT NOT NULL DEFAULT '',
    source_filename TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    item_count INTEGER NOT NULL DEFAULT 0,
    small_version_count INTEGER NOT NULL DEFAULT 0,
    subsidy_rate REAL NOT NULL DEFAULT 1.05,
    formula_scheme_id INTEGER,
    formula_scheme_name TEXT NOT NULL DEFAULT '',
    formula_revision INTEGER,
    formula_snapshot TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (nurture_version_id) REFERENCES product_point_versions(id)
        ON DELETE CASCADE,
    FOREIGN KEY (price_version_id) REFERENCES price_versions(id)
        ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS incentive_point_items (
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
    spread_points INTEGER NOT NULL DEFAULT 0,
    estimated_points INTEGER NOT NULL DEFAULT 0,
    price_review_status TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (version_id) REFERENCES incentive_point_versions(id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_incentive_point_items_version
    ON incentive_point_items(version_id);

CREATE TABLE IF NOT EXISTS incentive_point_small_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    nurture_small_version_id INTEGER NOT NULL UNIQUE,
    version_date TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (version_id) REFERENCES incentive_point_versions(id)
        ON DELETE CASCADE,
    FOREIGN KEY (nurture_small_version_id)
        REFERENCES product_point_small_versions(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_incentive_point_small_version_big
    ON incentive_point_small_versions(version_id);

CREATE TABLE IF NOT EXISTS incentive_point_entries (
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
        REFERENCES incentive_point_small_versions(id) ON DELETE CASCADE,
    FOREIGN KEY (item_id) REFERENCES incentive_point_items(id)
        ON DELETE CASCADE,
    UNIQUE (small_version_id, item_id)
);

CREATE INDEX IF NOT EXISTS idx_incentive_point_entries_small
    ON incentive_point_entries(small_version_id);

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


def _decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (ArithmeticError, ValueError):
        return None


class IncentivePointStorage:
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
                "incentive_point_entries",
                {"priority": "INTEGER", "sort_order": "INTEGER"},
            )
            self._ensure_columns(
                connection,
                "incentive_point_versions",
                {
                    "formula_scheme_id": "INTEGER",
                    "formula_scheme_name": "TEXT NOT NULL DEFAULT ''",
                    "formula_revision": "INTEGER",
                    "formula_snapshot": "TEXT NOT NULL DEFAULT ''",
                },
            )
            connection.execute(
                """
                INSERT INTO incentive_point_settings (id, enabled_at)
                SELECT 1, ? WHERE NOT EXISTS (
                    SELECT 1 FROM incentive_point_settings WHERE id = 1
                )
                """,
                (_now(),),
            )
            version_ids = [
                int(row["id"])
                for row in connection.execute(
                    "SELECT id FROM incentive_point_versions"
                ).fetchall()
            ]
            for version_id in version_ids:
                self._sync_version_items(connection, version_id)

    def _ensure_columns(
        self,
        connection: sqlite3.Connection,
        table: str,
        definitions: dict[str, str],
    ) -> None:
        columns = {
            row["name"]
            for row in connection.execute(
                f"PRAGMA table_info({table})"
            ).fetchall()
        }
        for name, definition in definitions.items():
            if name not in columns:
                connection.execute(
                    f"ALTER TABLE {table} ADD COLUMN {name} {definition}"
                )

    # ---------- generation ----------

    def ensure_for_nurture_small_version(
        self,
        nurture_small_version_id: int,
        *,
        strict: bool = False,
    ) -> dict[str, Any] | None:
        with self._connection() as connection:
            nurture = self._nurture_small(connection, nurture_small_version_id)
            enabled_at = connection.execute(
                "SELECT enabled_at FROM incentive_point_settings WHERE id = 1"
            ).fetchone()["enabled_at"]
            if str(nurture["created_at"]) < str(enabled_at):
                if strict:
                    raise IncentivePointError(
                        "该培育期早于激励功能上线，不会自动生成激励商品积分"
                    )
                return None

            version_id = self._ensure_version(connection, nurture)
            self._ensure_period(connection, version_id, nurture)

        return self.get_detail(int(nurture["version_id"]))

    def ensure_latest(self, nurture_version_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT id FROM product_point_small_versions
                WHERE version_id = ?
                ORDER BY version_date DESC, revision DESC, id DESC
                LIMIT 1
                """,
                (nurture_version_id,),
            ).fetchone()
        if row is None:
            raise IncentivePointError(
                "当前培育大版本还没有小版本，无法生成激励商品积分"
            )
        detail = self.ensure_for_nurture_small_version(
            int(row["id"]), strict=True
        )
        if detail is None:
            raise IncentivePointError("激励商品积分未能生成")
        return detail

    def _nurture_small(
        self, connection: sqlite3.Connection, small_version_id: int
    ) -> dict[str, Any]:
        row = connection.execute(
            """
            SELECT s.id, s.version_id, s.version_date, s.revision,
                   s.created_at, v.version_key, v.price_version_id,
                   v.price_version_key, v.source_filename,
                   v.formula_scheme_id, v.formula_scheme_name,
                   v.formula_revision, v.formula_snapshot
            FROM product_point_small_versions s
            JOIN product_point_versions v ON v.id = s.version_id
            WHERE s.id = ?
            """,
            (small_version_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"培育小版本 {small_version_id} 不存在")
        return dict(row)

    def _scheme_for_nurture(
        self, nurture: dict[str, Any]
    ) -> dict[str, Any]:
        snapshot = nurture.get("formula_snapshot")
        if snapshot:
            return scheme_from_snapshot(snapshot)
        return dict(DEFAULT_SCHEME)

    def _ensure_version(
        self,
        connection: sqlite3.Connection,
        nurture: dict[str, Any],
    ) -> int:
        existing = connection.execute(
            "SELECT * FROM incentive_point_versions WHERE nurture_version_id = ?",
            (nurture["version_id"],),
        ).fetchone()
        scheme = self._scheme_for_nurture(nurture)
        formula_snapshot = snapshot_json(scheme)

        if existing is None:
            price_version_id = nurture["price_version_id"]
            if price_version_id is None:
                raise IncentivePointError(
                    "来源价格版本已删除，无法生成激励商品积分"
                )
            items = self._build_items(
                connection, int(nurture["version_id"]), scheme
            )
            cursor = connection.execute(
                """
                INSERT INTO incentive_point_versions (
                    nurture_version_id, version_key, price_version_id,
                    price_version_key, source_filename, created_at,
                    item_count, small_version_count, subsidy_rate,
                    formula_scheme_id, formula_scheme_name,
                    formula_revision, formula_snapshot
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
                """,
                (
                    nurture["version_id"],
                    nurture["version_key"],
                    price_version_id,
                    nurture["price_version_key"],
                    nurture["source_filename"],
                    _now(),
                    len(items),
                    float(scheme.get("consumption_rate") or 0),
                    scheme.get("id"),
                    str(scheme.get("name") or ""),
                    int(scheme.get("revision") or 1),
                    formula_snapshot,
                ),
            )
            version_id = int(cursor.lastrowid)
            self._insert_items(connection, version_id, items)
            return version_id

        version_id = int(existing["id"])
        small_count = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM incentive_point_small_versions
            WHERE version_id = ?
            """,
            (version_id,),
        ).fetchone()["total"]
        connection.execute(
            """
            UPDATE incentive_point_versions
            SET price_version_id = ?, price_version_key = ?,
                source_filename = ?
            WHERE id = ?
            """,
            (
                nurture["price_version_id"],
                nurture["price_version_key"],
                nurture["source_filename"],
                version_id,
            ),
        )
        if small_count == 0:
            items = self._build_items(
                connection, int(nurture["version_id"]), scheme
            )
            connection.execute(
                "DELETE FROM incentive_point_items WHERE version_id = ?",
                (version_id,),
            )
            self._insert_items(connection, version_id, items)
            connection.execute(
                """
                UPDATE incentive_point_versions
                SET item_count = ?, subsidy_rate = ?,
                    formula_scheme_id = ?, formula_scheme_name = ?,
                    formula_revision = ?, formula_snapshot = ?
                WHERE id = ?
                """,
                (
                    len(items),
                    float(scheme.get("consumption_rate") or 0),
                    scheme.get("id"),
                    str(scheme.get("name") or ""),
                    int(scheme.get("revision") or 1),
                    formula_snapshot,
                    version_id,
                ),
            )
        else:
            self._sync_version_items(connection, version_id)
        return version_id

    def _scheme_for_version_row(
        self, connection: sqlite3.Connection, version_row: dict[str, Any]
    ) -> dict[str, Any]:
        snapshot = str(version_row.get("formula_snapshot") or "").strip()
        if snapshot:
            try:
                return scheme_from_snapshot(snapshot)
            except Exception:  # noqa: BLE001
                pass
        try:
            nurture_row = connection.execute(
                "SELECT * FROM product_point_versions WHERE id = ?",
                (version_row.get("nurture_version_id"),),
            ).fetchone()
            if nurture_row is not None and "formula_snapshot" in nurture_row.keys() and str(
                nurture_row["formula_snapshot"] or ""
            ).strip():
                return scheme_from_snapshot(str(nurture_row["formula_snapshot"]))
        except Exception:  # noqa: BLE001
            pass
        try:
            return self.formula_store.get_active_scheme()
        except Exception:  # noqa: BLE001
            return dict(DEFAULT_SCHEME)

    def sync_with_nurture(self, nurture_version_id: int) -> int:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT id FROM incentive_point_versions "
                "WHERE nurture_version_id = ?",
                (nurture_version_id,),
            ).fetchall()
            added = 0
            for row in rows:
                added += self._sync_version_items(connection, int(row["id"]))
            return added

    def _sync_version_items(
        self, connection: sqlite3.Connection, version_id: int
    ) -> int:
        version_row = connection.execute(
            "SELECT * FROM incentive_point_versions WHERE id = ?",
            (version_id,),
        ).fetchone()
        if version_row is None:
            return 0
        version = dict(version_row)
        scheme = self._scheme_for_version_row(connection, version)
        built_items = self._build_items(
            connection, int(version["nurture_version_id"]), scheme
        )
        existing_rows = connection.execute(
            "SELECT * FROM incentive_point_items WHERE version_id = ? "
            "ORDER BY seq ASC, id ASC",
            (version_id,),
        ).fetchall()
        existing_by_id = {int(row["id"]): dict(row) for row in existing_rows}
        existing_by_price_record = {
            int(row["price_record_id"]): int(row["id"])
            for row in existing_rows
            if row["price_record_id"] is not None
        }
        barcode_counts: dict[str, int] = {}
        for row in existing_rows:
            barcode = str(row["barcode"] or "").strip()
            barcode_counts[barcode] = barcode_counts.get(barcode, 0) + 1
        existing_by_barcode = {
            str(row["barcode"] or "").strip(): int(row["id"])
            for row in existing_rows
            if str(row["barcode"] or "").strip()
        }
        max_seq_row = connection.execute(
            "SELECT COALESCE(MAX(seq), 0) AS seq FROM incentive_point_items "
            "WHERE version_id = ?",
            (version_id,),
        ).fetchone()
        next_seq = int(max_seq_row["seq"] or 0) + 1
        new_item_ids: list[int] = []
        changed_item_ids: set[int] = set()
        matched_existing: set[int] = set()

        for item in built_items:
            price_record_id = item.get("price_record_id")
            barcode = str(item.get("barcode") or "").strip()
            item_id = None
            if price_record_id is not None:
                item_id = existing_by_price_record.get(int(price_record_id))
            if item_id is None and barcode and barcode_counts.get(barcode) == 1:
                item_id = existing_by_barcode.get(barcode)
            if item_id is not None and item_id not in matched_existing:
                matched_existing.add(item_id)
                existing = existing_by_id.get(item_id)
                if existing is None:
                    continue
                key_fields = (
                    "wholesale_price",
                    "market_circulation_price",
                    "spread",
                    "spread_points",
                    "estimated_points",
                    "price_review_status",
                )
                changed = any(
                    existing.get(key) != item.get(key) for key in key_fields
                )
                connection.execute(
                    """
                    UPDATE incentive_point_items SET
                        price_record_id = ?, row_no = ?, barcode = ?,
                        name = ?, manufacturer = ?, price_class = ?,
                        price_subclass = ?, wholesale_price = ?,
                        market_circulation_price = ?, spread = ?,
                        spread_points = ?, estimated_points = ?,
                        price_review_status = ?
                    WHERE id = ?
                    """,
                    (
                        item["price_record_id"] if item["price_record_id"] is not None else existing.get("price_record_id"),
                        item["row_no"],
                        item["barcode"] or existing.get("barcode"),
                        item["name"] or existing.get("name"),
                        item["manufacturer"] or existing.get("manufacturer"),
                        item["price_class"],
                        item["price_subclass"],
                        item["wholesale_price"],
                        item["market_circulation_price"],
                        item["spread"],
                        item["spread_points"],
                        item["estimated_points"],
                        item["price_review_status"],
                        item_id,
                    ),
                )
                if changed:
                    changed_item_ids.add(item_id)
                continue
            seq = next_seq
            next_seq += 1
            cursor = connection.execute(
                """
                INSERT INTO incentive_point_items (
                    version_id, seq, price_record_id, row_no, barcode, name,
                    manufacturer, price_class, price_subclass,
                    wholesale_price, market_circulation_price, spread,
                    spread_points, estimated_points, price_review_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    version_id,
                    seq,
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
                    item["spread_points"],
                    item["estimated_points"],
                    item["price_review_status"],
                ),
            )
            new_id = int(cursor.lastrowid)
            existing_by_id[new_id] = {**item, "id": new_id}
            if price_record_id is not None:
                existing_by_price_record[int(price_record_id)] = new_id
            if barcode:
                barcode_counts[barcode] = barcode_counts.get(barcode, 0) + 1
                if barcode_counts[barcode] == 1:
                    existing_by_barcode[barcode] = new_id
            new_item_ids.append(new_id)
            changed_item_ids.add(new_id)

        keep_ids = matched_existing | set(new_item_ids)
        for existing_id in list(existing_by_id.keys()):
            if existing_id not in keep_ids:
                connection.execute(
                    "DELETE FROM incentive_point_items WHERE id = ?",
                    (existing_id,),
                )
                existing_by_id.pop(existing_id, None)

        if new_item_ids:
            self._ensure_entries_for_items(connection, version_id, new_item_ids)
        if changed_item_ids:
            self._refresh_entries_for_items(
                connection, version_id, changed_item_ids
            )
        item_count = connection.execute(
            "SELECT COUNT(*) AS count FROM incentive_point_items "
            "WHERE version_id = ?",
            (version_id,),
        ).fetchone()["count"]
        connection.execute(
            "UPDATE incentive_point_versions SET item_count = ? WHERE id = ?",
            (int(item_count or 0), version_id),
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
                "SELECT * FROM incentive_point_items WHERE version_id = ?",
                (version_id,),
            ).fetchall()
        }
        periods = connection.execute(
            "SELECT id FROM incentive_point_small_versions WHERE version_id = ?",
            (version_id,),
        ).fetchall()
        for period in periods:
            period_id = int(period["id"])
            existing = {
                int(row["item_id"])
                for row in connection.execute(
                    "SELECT item_id FROM incentive_point_entries "
                    "WHERE small_version_id = ?",
                    (period_id,),
                ).fetchall()
            }
            values = []
            for item_id in item_ids:
                if item_id in existing:
                    continue
                item = item_rows.get(item_id)
                if item is None:
                    continue
                estimated = int(item["estimated_points"] or 0)
                values.append(
                    (
                        period_id,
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
                    INSERT OR IGNORE INTO incentive_point_entries (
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
                "SELECT * FROM incentive_point_items WHERE version_id = ?",
                (version_id,),
            ).fetchall()
        }
        entries = connection.execute(
            """
            SELECT e.*
            FROM incentive_point_entries e
            JOIN incentive_point_small_versions s ON s.id = e.small_version_id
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
            estimated = int(item["estimated_points"] or 0)
            current = int(entry["current_points"]) if is_manual else estimated
            connection.execute(
                """
                UPDATE incentive_point_entries
                SET estimated_points = ?, current_points = ?
                WHERE id = ?
                """,
                (estimated, current, int(entry["id"])),
            )

    def _build_items(
        self,
        connection: sqlite3.Connection,
        nurture_version_id: int,
        scheme: dict[str, Any],
    ) -> list[dict[str, Any]]:
        rows = connection.execute(
            """
            SELECT i.id AS source_item_id, i.seq AS source_seq,
                   i.price_record_id, i.row_no, i.barcode, i.name,
                   i.manufacturer, i.price_class AS item_price_class,
                   i.price_subclass, i.wholesale_price,
                   i.market_circulation_price, i.spread, i.price_missing,
                   COALESCE(o.target, '') AS class_override,
                   COALESCE(
                       r.review_status,
                       CASE WHEN i.price_missing = 1 THEN '缺失' ELSE '' END
                   ) AS price_review_status
            FROM product_point_items i
            LEFT JOIN price_records r ON r.id = i.price_record_id
            LEFT JOIN point_class_overrides o
                ON o.version_id = i.version_id AND o.barcode = i.barcode
            WHERE i.version_id = ?
              AND (
                  i.price_missing = 1
                  OR i.spread IS NULL
                  OR i.spread >= 0
                  OR COALESCE(o.target, '') = 'incentive'
              )
            ORDER BY i.seq ASC, i.id ASC
            """,
            (nurture_version_id,),
        ).fetchall()

        items: list[dict[str, Any]] = []
        for row in rows:
            wholesale = _decimal(row["wholesale_price"])
            circulation = _decimal(row["market_circulation_price"])
            subclass = str(row["price_subclass"] or "").strip()
            display_class = PRICE_CLASS_GROUP.get(
                subclass, str(row["item_price_class"] or subclass)
            )
            price_missing = bool(row["price_missing"]) or (
                wholesale is None or circulation is None
            )
            override = str(row["class_override"] or "").strip()
            spread: Decimal | None = None
            spread_points = 0
            estimated_points = 0
            if not price_missing:
                spread = (circulation - wholesale).quantize(Decimal("0.01"))
                if spread < 0 and override != "incentive":
                    continue
                context = {
                    "wholesale_price": wholesale,
                    "market_circulation_price": circulation,
                    "spread": spread,
                    "abs_spread": abs(spread),
                    "loss_spread": max(-spread, Decimal(0)),
                    "premium_spread": max(spread, Decimal(0)),
                    "margin_rate": Decimal(
                        str(scheme.get("margin_rate") or 0)
                    ),
                    "consumption_rate": Decimal(
                        str(scheme.get("consumption_rate") or 0)
                    ),
                    "is_inversion": 1 if spread < 0 else 0,
                    "is_flat": 1 if spread == 0 else 0,
                    "is_premium": 1 if spread > 0 else 0,
                    "is_manual": 0,
                }
                spread_points = self._evaluate_point(
                    scheme,
                    "incentive_spread_formula",
                    "incentive_spread_rounding",
                    context,
                    "激励顺价积分",
                )
                context["spread_points"] = spread_points
                estimated_points = self._evaluate_point(
                    scheme,
                    "incentive_estimated_formula",
                    "incentive_estimated_rounding",
                    context,
                    "激励测算积分",
                )
            items.append(
                {
                    "seq": len(items) + 1,
                    "price_record_id": row["price_record_id"],
                    "row_no": int(row["row_no"] or 0),
                    "barcode": str(row["barcode"] or "").strip(),
                    "name": str(row["name"] or "").strip(),
                    "manufacturer": str(row["manufacturer"] or "").strip(),
                    "price_class": display_class,
                    "price_subclass": subclass,
                    "wholesale_price": (
                        float(wholesale) if wholesale is not None else None
                    ),
                    "market_circulation_price": (
                        float(circulation)
                        if circulation is not None
                        else None
                    ),
                    "spread": float(spread) if spread is not None else None,
                    "spread_points": spread_points,
                    "estimated_points": estimated_points,
                    "price_review_status": (
                        "缺失"
                        if price_missing
                        else str(row["price_review_status"] or "")
                    ),
                }
            )
        return items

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
            raise IncentivePointError(f"{label}公式计算失败：{exc}") from exc
        return max(0, value)

    def _insert_items(
        self,
        connection: sqlite3.Connection,
        version_id: int,
        items: list[dict[str, Any]],
    ) -> None:
        connection.executemany(
            """
            INSERT INTO incentive_point_items (
                version_id, seq, price_record_id, row_no, barcode, name,
                manufacturer, price_class, price_subclass,
                wholesale_price, market_circulation_price, spread,
                spread_points, estimated_points, price_review_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                    item["spread_points"],
                    item["estimated_points"],
                    item["price_review_status"],
                )
                for item in items
            ],
        )

    def _ensure_period(
        self,
        connection: sqlite3.Connection,
        version_id: int,
        nurture: dict[str, Any],
    ) -> int:
        existing = connection.execute(
            """
            SELECT id FROM incentive_point_small_versions
            WHERE nurture_small_version_id = ?
            """,
            (nurture["id"],),
        ).fetchone()
        if existing is not None:
            return int(existing["id"])

        previous_id = self._previous_period(
            connection,
            str(nurture["version_key"]),
            str(nurture["version_date"]),
        )
        previous_entries = (
            self._entries_for_period(connection, previous_id)
            if previous_id is not None
            else []
        )
        cursor = connection.execute(
            """
            INSERT INTO incentive_point_small_versions (
                version_id, nurture_small_version_id, version_date,
                revision, created_at, updated_at
            ) VALUES (?, ?, ?, 1, ?, ?)
            """,
            (
                version_id,
                nurture["id"],
                nurture["version_date"],
                _now(),
                _now(),
            ),
        )
        period_id = int(cursor.lastrowid)
        self._insert_entries(
            connection, period_id, version_id, previous_entries
        )
        connection.execute(
            """
            UPDATE incentive_point_versions
            SET small_version_count = (
                SELECT COUNT(*) FROM incentive_point_small_versions
                WHERE version_id = ?
            )
            WHERE id = ?
            """,
            (version_id, version_id),
        )
        return period_id

    def _previous_period(
        self,
        connection: sqlite3.Connection,
        version_key: str,
        version_date: str,
    ) -> int | None:
        row = connection.execute(
            """
            SELECT s.id
            FROM incentive_point_small_versions s
            JOIN incentive_point_versions v ON v.id = s.version_id
            WHERE v.version_key < ?
               OR (v.version_key = ? AND s.version_date < ?)
            ORDER BY v.version_key DESC, s.version_date DESC,
                     s.revision DESC, s.id DESC
            LIMIT 1
            """,
            (version_key, version_key, version_date),
        ).fetchone()
        return int(row["id"]) if row is not None else None

    def _insert_entries(
        self,
        connection: sqlite3.Connection,
        period_id: int,
        version_id: int,
        previous_entries: list[dict[str, Any]],
    ) -> None:
        item_rows = connection.execute(
            """
            SELECT * FROM incentive_point_items
            WHERE version_id = ?
            ORDER BY seq ASC, id ASC
            """,
            (version_id,),
        ).fetchall()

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
            estimated = int(item["estimated_points"])
            current = (
                previous_points
                if is_manual and previous is not None
                else estimated
            )
            values.append(
                (
                    period_id,
                    int(item["id"]),
                    1 if is_enabled else 0,
                    1 if is_manual else 0,
                    previous_points,
                    estimated,
                    current,
                    previous.get("priority") if previous else None,
                    previous.get("sort_order") if previous else None,
                )
            )
        if values:
            connection.executemany(
                """
                INSERT INTO incentive_point_entries (
                    small_version_id, item_id, is_enabled, is_manual,
                    previous_points, estimated_points, current_points,
                    priority, sort_order
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                values,
            )

    # ---------- detail ----------

    def get_detail(
        self, nurture_version_id: int, period_id: int | None = None
    ) -> dict[str, Any]:
        with self._connection() as connection:
            nurture_row = connection.execute(
                "SELECT * FROM product_point_versions WHERE id = ?",
                (nurture_version_id,),
            ).fetchone()
            nurture_version = (
                {
                    key: nurture_row[key]
                    for key in (
                        "id",
                        "version_key",
                        "price_version_id",
                        "price_version_key",
                        "source_filename",
                        "created_at",
                        "item_count",
                    )
                    if key in nurture_row.keys()
                }
                | {
                    "cycle_id": (
                        nurture_row["cycle_id"]
                        if "cycle_id" in nurture_row.keys()
                        else None
                    ),
                    "formula_snapshot": (
                        nurture_row["formula_snapshot"]
                        if "formula_snapshot" in nurture_row.keys()
                        else ""
                    ),
                }
                if nurture_row is not None
                else None
            )
            if nurture_version is None:
                raise NotFoundError(
                    f"商品积分版本 {nurture_version_id} 不存在"
                )
            max_key = connection.execute(
                "SELECT MAX(version_key) AS key FROM product_point_versions"
            ).fetchone()["key"]
            is_latest_big = str(nurture_version["version_key"]) == str(
                max_key or ""
            )
            latest_nurture_small = connection.execute(
                """
                SELECT id, version_date, revision, created_at
                FROM product_point_small_versions
                WHERE version_id = ?
                ORDER BY version_date DESC, revision DESC, id DESC
                LIMIT 1
                """,
                (nurture_version_id,),
            ).fetchone()
            incentive_version = connection.execute(
                "SELECT * FROM incentive_point_versions WHERE nurture_version_id = ?",
                (nurture_version_id,),
            ).fetchone()

            product_total = self._product_total(
                connection,
                nurture_version["cycle_id"],
                int(nurture_version["item_count"] or 0),
            )
            if incentive_version is None:
                enabled_at = connection.execute(
                    "SELECT enabled_at FROM incentive_point_settings WHERE id = 1"
                ).fetchone()["enabled_at"]
                can_retry = bool(
                    is_latest_big
                    and latest_nurture_small is not None
                    and str(latest_nurture_small["created_at"]) >= str(enabled_at)
                )
                summary = self._empty_summary()
                summary["product_total"] = product_total
                return {
                    "has_version": False,
                    "nurture_version": dict(nurture_version),
                    "incentive_version": None,
                    "is_latest_big": is_latest_big,
                    "current_period": None,
                    "periods": [],
                    "entries": [],
                    "summary": summary,
                    "editable": False,
                    "can_retry": can_retry,
                    "message": (
                        "暂无激励期。激励期只会在新的培育小版本保存后生成。"
                    ),
                }

            periods = self._periods(
                connection, int(incentive_version["id"])
            )
            latest_period = None
            if latest_nurture_small is not None:
                latest_period = next(
                    (
                        period
                        for period in periods
                        if period["nurture_small_version_id"]
                        == latest_nurture_small["id"]
                    ),
                    None,
                )

            preferred_period = None
            if period_id is not None:
                preferred_period = next(
                    (
                        period
                        for period in periods
                        if int(period["id"]) == int(period_id)
                    ),
                    None,
                )
            current_period = preferred_period or latest_period or (
                periods[0] if periods else None
            )
            entries = (
                self._entries_for_period(
                    connection, int(current_period["id"])
                )
                if current_period is not None
                else []
            )
            entries = self._decorate_entries(
                int(nurture_version["id"]), entries
            )
            editable = bool(
                is_latest_big
                and (
                    latest_period is not None
                    or preferred_period is not None
                )
            )
            enabled_at = connection.execute(
                "SELECT enabled_at FROM incentive_point_settings WHERE id = 1"
            ).fetchone()["enabled_at"]
            can_retry = bool(
                is_latest_big
                and latest_nurture_small is not None
                and latest_period is None
                and str(latest_nurture_small["created_at"]) >= str(enabled_at)
            )
            message = ""
            if (
                latest_period is None
                and current_period is not None
                and preferred_period is None
            ):
                message = (
                    "最新培育期尚未生成激励期，当前显示的是上一激励期，只读。"
                )
            elif current_period is None:
                message = "暂无激励期。"

            reference_small_id = (
                int(current_period["nurture_small_version_id"])
                if current_period is not None
                else (
                    int(latest_nurture_small["id"])
                    if latest_nurture_small is not None
                    else None
                )
            )
            summary = self._summarize(
                incentive_version, entries, len(periods)
            )
            summary["product_total"] = product_total
            return {
                "has_version": True,
                "nurture_version": dict(nurture_version),
                "incentive_version": dict(incentive_version),
                "is_latest_big": is_latest_big,
                "current_period": current_period,
                "periods": periods,
                "entries": entries,
                "nurture_enabled_barcodes": (
                    self._nurture_enabled_barcodes(
                        connection, reference_small_id
                    )
                ),
                "summary": summary,
                "editable": editable,
                "can_retry": can_retry,
                "message": message,
            }

    def get_period(self, period_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT s.*, v.version_key, v.price_version_key,
                       v.source_filename, v.item_count,
                       v.nurture_version_id,
                       n.version_key AS nurture_version_key
                FROM incentive_point_small_versions s
                JOIN incentive_point_versions v ON v.id = s.version_id
                JOIN product_point_versions n
                    ON n.id = v.nurture_version_id
                WHERE s.id = ?
                """,
                (period_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"激励期 {period_id} 不存在")
            periods = self._periods(connection, int(row["version_id"]))
            entries = self._entries_for_period(connection, period_id)
            incentive_version = connection.execute(
                "SELECT * FROM incentive_point_versions WHERE id = ?",
                (row["version_id"],),
            ).fetchone()
            nurture_row = connection.execute(
                "SELECT * FROM product_point_versions WHERE id = ?",
                (row["nurture_version_id"],),
            ).fetchone()
            nurture_version = (
                dict(nurture_row) if nurture_row is not None else {}
            )
            product_total = self._product_total(
                connection,
                nurture_version.get("cycle_id"),
                int(nurture_version.get("item_count") or 0),
            )
            nurture_enabled = self._nurture_enabled_barcodes(
                connection, int(row["nurture_small_version_id"])
            )
            entries = self._decorate_entries(
                int(row["nurture_version_id"]), entries
            )

        summary = self._summarize(incentive_version, entries, len(periods))
        summary["product_total"] = product_total
        return {
            "period": dict(row),
            "incentive_version": dict(incentive_version),
            "nurture_version": nurture_version,
            "periods": periods,
            "entries": entries,
            "nurture_enabled_barcodes": nurture_enabled,
            "summary": summary,
            "editable": False,
        }

    # ---------- save ----------

    def save_period(
        self,
        period_id: int,
        entries_payload: list[dict[str, Any]],
        *,
        base_revision: int | None = None,
        version_date: str | None = None,
    ) -> dict[str, Any]:
        with self._connection() as connection:
            period = connection.execute(
                """
                SELECT s.*, v.nurture_version_id, v.id AS version_id,
                       v.version_key
                FROM incentive_point_small_versions s
                JOIN incentive_point_versions v ON v.id = s.version_id
                WHERE s.id = ?
                """,
                (period_id,),
            ).fetchone()
            if period is None:
                raise NotFoundError(f"激励期 {period_id} 不存在")

            target = period
            if version_date and str(version_date) != str(period["version_date"]):
                nurture_small = connection.execute(
                    """
                    SELECT * FROM product_point_small_versions
                    WHERE version_id = ? AND version_date = ?
                    ORDER BY revision DESC, id DESC
                    LIMIT 1
                    """,
                    (period["nurture_version_id"], version_date),
                ).fetchone()
                if nurture_small is None:
                    raise IncentivePointError(
                        "目标周度小版本尚未生成培育小版本，请先在培育商品积分保存该周期"
                    )
                target_row = connection.execute(
                    """
                    SELECT s.*, v.nurture_version_id, v.id AS version_id,
                           v.version_key
                    FROM incentive_point_small_versions s
                    JOIN incentive_point_versions v ON v.id = s.version_id
                    WHERE s.nurture_small_version_id = ?
                    """,
                    (int(nurture_small["id"]),),
                ).fetchone()
                if target_row is None:
                    new_period_id = self._ensure_period(
                        connection,
                        int(period["version_id"]),
                        {
                            "id": int(nurture_small["id"]),
                            "version_key": period["version_key"],
                            "version_date": version_date,
                        },
                    )
                    target_row = connection.execute(
                        """
                        SELECT s.*, v.nurture_version_id, v.id AS version_id,
                               v.version_key
                        FROM incentive_point_small_versions s
                        JOIN incentive_point_versions v ON v.id = s.version_id
                        WHERE s.id = ?
                        """,
                        (new_period_id,),
                    ).fetchone()
                target = target_row

            target_period_id = int(target["id"])
            if (
                base_revision is not None
                and target_period_id == int(period["id"])
                and int(base_revision) != int(period["revision"])
            ):
                raise IncentivePointConflictError(
                    "激励期已被其他页面更新，请刷新后重试"
                )

            max_key = connection.execute(
                "SELECT MAX(version_key) AS key FROM product_point_versions"
            ).fetchone()["key"]
            if str(target["version_key"]) != str(max_key or ""):
                raise IncentivePointError("历史激励期只读，不能保存")

            item_rows = connection.execute(
                """
                SELECT * FROM incentive_point_items
                WHERE version_id = ?
                """,
                (target["version_id"],),
            ).fetchall()
            item_ids = {int(row["id"]) for row in item_rows}
            payload = {
                int(item["item_id"]): item for item in entries_payload
            }
            if set(payload) - item_ids:
                raise IncentivePointError("提交的商品不属于当前激励大版本")

            existing = {
                int(row["item_id"]): row
                for row in connection.execute(
                    """
                    SELECT * FROM incentive_point_entries
                    WHERE small_version_id = ?
                    """,
                    (target_period_id,),
                ).fetchall()
            }
            for item in item_rows:
                item_id = int(item["id"])
                old = existing.get(item_id)
                submission = payload.get(item_id)
                if submission is None:
                    continue
                is_enabled = 1 if submission.get("is_enabled") else 0
                is_manual = 1 if submission.get("is_manual") else 0
                estimated = int(item["estimated_points"])
                if is_manual:
                    current = int(
                        submission.get("current_points") or 0
                    )
                    if current < 0:
                        raise IncentivePointError(
                            "本期积分不能为负数"
                        )
                else:
                    current = estimated
                priority = old["priority"] if old else None
                sort_order = old["sort_order"] if old else None
                if "priority" in submission:
                    priority = self._parse_priority(
                        submission.get("priority")
                    )
                if "sort_order" in submission:
                    sort_order = self._parse_priority(
                        submission.get("sort_order")
                    )
                if old is None:
                    connection.execute(
                        """
                        INSERT INTO incentive_point_entries (
                            small_version_id, item_id, is_enabled,
                            is_manual, previous_points,
                            estimated_points, current_points,
                            priority, sort_order
                        ) VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?)
                        """,
                        (
                            target_period_id,
                            item_id,
                            is_enabled,
                            is_manual,
                            estimated,
                            current,
                            priority,
                            sort_order,
                        ),
                    )
                else:
                    connection.execute(
                        """
                        UPDATE incentive_point_entries
                        SET is_enabled = ?, is_manual = ?,
                            estimated_points = ?, current_points = ?,
                            priority = ?, sort_order = ?
                        WHERE id = ?
                        """,
                        (
                            is_enabled,
                            is_manual,
                            estimated,
                            current,
                            priority,
                            sort_order,
                            int(old["id"]),
                        ),
                    )

            connection.execute(
                """
                UPDATE incentive_point_small_versions
                SET revision = revision + 1, updated_at = ?
                WHERE id = ?
                """,
                (_now(), target_period_id),
            )
            nurture_version_id = int(period["nurture_version_id"])

        return self.get_detail(nurture_version_id, period_id=target_period_id)

    # ---------- export ----------

    def _parse_priority(self, value: Any) -> int | None:
        if value is None or value == "":
            return None
        if isinstance(value, bool):
            raise IncentivePointError("优先级必须为非负整数")
        try:
            number = int(value)
        except (TypeError, ValueError) as exc:
            raise IncentivePointError("优先级必须为非负整数") from exc
        if number < 0:
            raise IncentivePointError("优先级不能为负数")
        return number

    def get_export_data(self, period_id: int) -> dict[str, Any]:
        data = self.get_period(period_id)
        return {
            "period": data["period"],
            "version": data["incentive_version"],
            "entries": data["entries"],
        }

    # ---------- helpers ----------

    def get_previous_plan(
        self, nurture_version_id: int, before_date: str | None = None
    ) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT version_key FROM product_point_versions WHERE id = ?",
                (nurture_version_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(
                    f"商品积分版本 {nurture_version_id} 不存在"
                )
            previous_id = self._previous_period(
                connection,
                str(row["version_key"]),
                before_date or "",
            )
            if previous_id is None:
                raise IncentivePointError("暂无上期激励期可沿用")
            period = connection.execute(
                """
                SELECT s.*, v.version_key
                FROM incentive_point_small_versions s
                JOIN incentive_point_versions v ON v.id = s.version_id
                WHERE s.id = ?
                """,
                (previous_id,),
            ).fetchone()
            entries = self._entries_for_period(connection, previous_id)
            entries = self._decorate_entries(nurture_version_id, entries)
        return {
            "period": dict(period) if period is not None else None,
            "entries": entries,
        }

    def _product_total(
        self,
        connection: sqlite3.Connection,
        cycle_id: Any,
        fallback: int,
    ) -> int:
        try:
            product_version, products = get_product_version_records(
                connection, cycle_id
            )
            if product_version is not None and products:
                return len(products)
        except sqlite3.OperationalError:
            pass
        return int(fallback or 0)

    def _nurture_enabled_barcodes(
        self,
        connection: sqlite3.Connection,
        nurture_small_version_id: int | None,
    ) -> list[str]:
        if nurture_small_version_id is None:
            return []
        try:
            rows = connection.execute(
                """
                SELECT i.barcode
                FROM product_point_entries e
                JOIN product_point_items i ON i.id = e.item_id
                WHERE e.small_version_id = ? AND e.is_enabled = 1
                """,
                (int(nurture_small_version_id),),
            ).fetchall()
        except sqlite3.OperationalError:
            return []
        return [
            str(row["barcode"] or "").strip()
            for row in rows
            if str(row["barcode"] or "").strip()
        ]

    def _decorate_entries(
        self, nurture_version_id: int, entries: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        try:
            with self._connection() as connection:
                override_rows = connection.execute(
                    """
                    SELECT barcode, target, origin
                    FROM point_class_overrides WHERE version_id = ?
                    """,
                    (int(nurture_version_id),),
                ).fetchall()
        except sqlite3.OperationalError:
            override_rows = []
        overrides = {
            str(row["barcode"] or "").strip(): {
                "target": str(row["target"] or ""),
                "origin": str(row["origin"] or ""),
            }
            for row in override_rows
            if str(row["barcode"] or "").strip()
        }
        for entry in entries:
            barcode = str(entry.get("barcode") or "").strip()
            override = overrides.get(barcode, {}).get("target", "")
            natural = ""
            if str(entry.get("price_review_status") or "") != "缺失":
                spread = entry.get("spread")
                if spread is not None:
                    value = float(spread)
                    if value > 0:
                        natural = "incentive"
                    elif value < 0:
                        natural = "nurture"
            entry["class_override"] = override
            entry["override_origin"] = overrides.get(barcode, {}).get(
                "origin", ""
            )
            entry["natural_module"] = natural
            entry["effective_module"] = override or natural
            entry["is_reversed"] = bool(override)
        return entries

    def _periods(
        self, connection: sqlite3.Connection, version_id: int
    ) -> list[dict[str, Any]]:
        rows = connection.execute(
            """
            SELECT s.*,
                COALESCE(COUNT(e.id), 0) AS entry_count,
                COALESCE(SUM(CASE WHEN e.is_enabled = 1 THEN 1 ELSE 0 END), 0)
                    AS enabled_count,
                COALESCE(SUM(CASE WHEN e.is_enabled = 1
                    THEN e.previous_points ELSE 0 END), 0)
                    AS enabled_previous_total,
                COALESCE(SUM(CASE WHEN e.is_enabled = 1
                    THEN e.estimated_points ELSE 0 END), 0)
                    AS enabled_estimated_total,
                COALESCE(SUM(CASE WHEN e.is_enabled = 1
                    THEN e.current_points ELSE 0 END), 0)
                    AS enabled_current_total
            FROM incentive_point_small_versions s
            LEFT JOIN incentive_point_entries e
                ON e.small_version_id = s.id
            WHERE s.version_id = ?
            GROUP BY s.id
            ORDER BY s.version_date DESC, s.revision DESC, s.id DESC
            """,
            (version_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def _entries_for_period(
        self,
        connection: sqlite3.Connection,
        period_id: int,
    ) -> list[dict[str, Any]]:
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
                i.spread_points, i.price_review_status
            FROM incentive_point_entries e
            JOIN incentive_point_items i ON i.id = e.item_id
            WHERE e.small_version_id = ?
            ORDER BY i.seq ASC, i.id ASC
            """,
            (period_id,),
        ).fetchall()
        result = []
        for row in rows:
            data = dict(row)
            data["is_enabled"] = bool(data["is_enabled"])
            data["is_manual"] = bool(data["is_manual"])
            result.append(data)
        return result

    def _empty_summary(self) -> dict[str, Any]:
        return {
            "item_count": 0,
            "enabled_count": 0,
            "enabled_spread_total": 0,
            "enabled_estimated_total": 0,
            "enabled_current_total": 0,
            "period_count": 0,
        }

    def _summarize(
        self,
        version: sqlite3.Row,
        entries: list[dict[str, Any]],
        period_count: int,
    ) -> dict[str, Any]:
        enabled = [entry for entry in entries if entry["is_enabled"]]
        return {
            "item_count": len(entries)
            or int(version["item_count"] or 0),
            "enabled_count": len(enabled),
            "enabled_spread_total": sum(
                int(entry["spread_points"]) for entry in enabled
            ),
            "enabled_estimated_total": sum(
                int(entry["estimated_points"]) for entry in enabled
            ),
            "enabled_current_total": sum(
                int(entry["current_points"]) for entry in enabled
            ),
            "period_count": period_count,
        }
