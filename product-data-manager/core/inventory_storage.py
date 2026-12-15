from __future__ import annotations

import os
import sqlite3
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .filtering import apply_filters
from .inventory_cleaner import InventoryCleanResult
from .master_link import get_product_version_records
from .storage import (
    DEFAULT_DB_PATH,
    NotFoundError,
    ReviewError,
    VersionExistsError,
    _now,
    _values,
)

_RECORD_COLUMNS = """
    id, version_id, row_no, code, name, qty,
    anomaly_reasons, review_status, anomaly_cleared, reviewed_at
"""

_SORTABLE = {
    "row_no",
    "code",
    "name",
    "qty",
    "rank",
    "share_pct",
    "prev_qty",
    "delta",
    "delta_pct",
    "review_status",
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS inventory_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_key TEXT NOT NULL UNIQUE,
    source_filename TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    total_rows INTEGER NOT NULL,
    normal_rows INTEGER NOT NULL,
    pending_rows INTEGER NOT NULL,
    cleared_rows INTEGER NOT NULL,
    sku_count INTEGER NOT NULL,
    total_qty REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS inventory_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    row_no INTEGER NOT NULL,
    code TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL DEFAULT '',
    qty REAL,
    anomaly_reasons TEXT NOT NULL DEFAULT '',
    review_status TEXT NOT NULL DEFAULT '正常',
    anomaly_cleared INTEGER NOT NULL DEFAULT 0,
    reviewed_at TEXT,
    FOREIGN KEY (version_id) REFERENCES inventory_versions(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_inventory_records_version
    ON inventory_records(version_id);
CREATE INDEX IF NOT EXISTS idx_inventory_records_version_code
    ON inventory_records(version_id, code);
CREATE INDEX IF NOT EXISTS idx_inventory_records_version_status
    ON inventory_records(version_id, review_status);
"""


class InventoryStorage:
    def __init__(self, db_path: str | Path | None = None) -> None:
        configured = db_path or os.environ.get("PDM_DB") or DEFAULT_DB_PATH
        self.db_path = Path(configured)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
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
            version_ids = [
                row["id"]
                for row in connection.execute(
                    "SELECT id FROM inventory_versions"
                ).fetchall()
            ]
            for version_id in version_ids:
                self._refresh_stats(connection, version_id)

    # ---------- versions ----------

    def version_exists(self, version_key: str) -> bool:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM inventory_versions WHERE version_key = ?",
                (version_key,),
            ).fetchone()
            return row is not None

    def create_version(self, result: InventoryCleanResult) -> dict[str, Any]:
        total = result.total_rows
        pending = result.pending_rows
        normal = total - pending
        try:
            with self._connection() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO inventory_versions (
                        version_key, source_filename, uploaded_at,
                        total_rows, normal_rows, pending_rows,
                        cleared_rows, sku_count, total_qty
                    ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (
                        result.version_key,
                        result.source_filename,
                        _now(),
                        total,
                        normal,
                        pending,
                        result.sku_count,
                        result.total_qty,
                    ),
                )
                version_id = int(cursor.lastrowid)
                connection.executemany(
                    """
                    INSERT INTO inventory_records (
                        version_id, row_no, code, name, qty,
                        anomaly_reasons, review_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            version_id,
                            row.row_no,
                            row.code,
                            row.name,
                            row.qty,
                            row.anomaly_reasons,
                            row.review_status,
                        )
                        for row in result.rows
                    ],
                )
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc).upper():
                raise VersionExistsError(
                    f"库存版本 {result.version_key} 已存在，请勿重复上传"
                ) from exc
            raise
        return self.get_version(version_id)

    def list_versions(self) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM inventory_versions ORDER BY version_key DESC"
            ).fetchall()
            return [dict(row) for row in rows]

    def get_version(self, version_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM inventory_versions WHERE id = ?", (version_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"库存版本 {version_id} 不存在")
        return dict(row)

    def delete_version(self, version_id: int) -> None:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM inventory_versions WHERE id = ?", (version_id,)
            )
            if cursor.rowcount == 0:
                raise NotFoundError(f"库存版本 {version_id} 不存在")

    # ---------- records ----------

    def query_records(
        self,
        version_id: int,
        *,
        search: str = "",
        status: str = "all",
        filters: dict[str, Any] | None = None,
        sort: str = "row_no",
        order: str = "asc",
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        version = self.get_version(version_id)
        with self._connection() as connection:
            records = [
                dict(row)
                for row in connection.execute(
                    f"""
                    SELECT {_RECORD_COLUMNS}
                    FROM inventory_records
                    WHERE version_id = ?
                    ORDER BY row_no ASC, id ASC
                    """,
                    (version_id,),
                ).fetchall()
            ]
            records = self._merge_with_master(connection, version, records)
            previous = self._previous_version(connection, version)
            prev_map = (
                self._qty_map(connection, previous["id"]) if previous else {}
            )

        items = self._enrich(
            records, version["total_qty"], prev_map, previous is not None
        )

        keyword = search.strip().lower()
        extra = dict(filters or {})
        statuses = _values(extra.get("status", status))
        remaining = {
            key: value for key, value in extra.items() if key != "status"
        }
        filtered: list[dict[str, Any]] = []
        for item in items:
            if keyword and (
                keyword not in str(item["code"]).lower()
                and keyword not in str(item["name"]).lower()
            ):
                continue
            if statuses and "all" not in statuses:
                matched = False
                if "normal" in statuses and item["review_status"] == "正常":
                    matched = True
                if "pending" in statuses and item["review_status"] == "待审核":
                    matched = True
                if "missing" in statuses and item["review_status"] == "缺失":
                    matched = True
                if "cleared" in statuses and item["anomaly_cleared"]:
                    matched = True
                if not matched:
                    continue
            filtered.append(item)

        filtered = apply_filters(filtered, remaining, kind="inventory")

        field = sort if sort in _SORTABLE else "row_no"
        filtered = _sort_items(filtered, field, order)

        total = len(filtered)
        page = max(1, page)
        page_size = min(max(1, page_size), 500)
        if total and (page - 1) * page_size >= total:
            page = max(1, (total + page_size - 1) // page_size)
        start = (page - 1) * page_size

        return {
            "items": filtered[start : start + page_size],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    def get_all_records(self, version_id: int) -> list[dict[str, Any]]:
        version = self.get_version(version_id)
        with self._connection() as connection:
            records = [
                dict(row)
                for row in connection.execute(
                    f"""
                    SELECT {_RECORD_COLUMNS}
                    FROM inventory_records
                    WHERE version_id = ?
                    ORDER BY row_no ASC, id ASC
                    """,
                    (version_id,),
                ).fetchall()
            ]
            records = self._merge_with_master(connection, version, records)
            previous = self._previous_version(connection, version)
            prev_map = (
                self._qty_map(connection, previous["id"]) if previous else {}
            )
        return self._enrich(
            records, version["total_qty"], prev_map, previous is not None
        )

    def get_record(self, record_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                f"SELECT {_RECORD_COLUMNS} FROM inventory_records WHERE id = ?",
                (record_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"库存记录 {record_id} 不存在")
        return dict(row)

    def add_record(
        self, version_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        self.get_version(version_id)
        code = str(payload.get("code") or "").strip()
        name = str(payload.get("name") or "").strip()
        if not code or not name:
            raise ValueError("卷烟编码和卷烟名称为必填项")
        raw_qty = payload.get("qty")
        if raw_qty is None or raw_qty == "":
            qty = 0.0
        else:
            try:
                qty = float(raw_qty)
            except (TypeError, ValueError) as exc:
                raise ValueError("总可用数必须为数字") from exc
        with self._connection() as connection:
            max_row = connection.execute(
                "SELECT COALESCE(MAX(row_no), 0) AS row_no FROM inventory_records "
                "WHERE version_id = ?",
                (version_id,),
            ).fetchone()
            cursor = connection.execute(
                """
                INSERT INTO inventory_records (
                    version_id, row_no, code, name, qty,
                    anomaly_reasons, review_status
                ) VALUES (?, ?, ?, ?, ?, '', '正常')
                """,
                (version_id, int(max_row["row_no"] or 0) + 1, code, name, qty),
            )
            record_id = int(cursor.lastrowid)
            self._refresh_stats(connection, version_id)
        return {
            "record": self.get_record(record_id),
            "version": self.get_version(version_id),
        }

    def get_history(self, code: str) -> list[dict[str, Any]]:
        code = str(code or "").strip()
        if not code:
            return []
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT v.version_key AS version_key, r.qty AS qty
                FROM inventory_records AS r
                JOIN inventory_versions AS v ON v.id = r.version_id
                WHERE r.code = ?
                ORDER BY v.version_key ASC
                """,
                (code,),
            ).fetchall()

        points: list[dict[str, Any]] = []
        seen: set[str] = set()
        for row in rows:
            version_key = str(row["version_key"])
            if version_key in seen:
                continue
            seen.add(version_key)
            points.append({"version_key": version_key, "qty": row["qty"]})
        return points

    # ---------- review ----------

    def review_record(self, record_id: int, action: str) -> dict[str, Any]:
        if action not in ("clear", "restore"):
            raise ReviewError("不支持的操作类型")

        with self._connection() as connection:
            row = connection.execute(
                "SELECT id, version_id, anomaly_reasons FROM inventory_records WHERE id = ?",
                (record_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"库存记录 {record_id} 不存在")
            if not row["anomaly_reasons"]:
                raise ReviewError("该记录没有异常标记，无需审核")

            if action == "clear":
                connection.execute(
                    """
                    UPDATE inventory_records
                    SET review_status = '正常', anomaly_cleared = 1, reviewed_at = ?
                    WHERE id = ?
                    """,
                    (_now(), record_id),
                )
            else:
                connection.execute(
                    """
                    UPDATE inventory_records
                    SET review_status = '待审核', anomaly_cleared = 0, reviewed_at = NULL
                    WHERE id = ?
                    """,
                    (record_id,),
                )
            version_id = int(row["version_id"])
            self._refresh_stats(connection, version_id)

        return {
            "record": self.get_record(record_id),
            "version": self.get_version(version_id),
        }

    def batch_review(self, record_ids: list[int], action: str) -> dict[str, Any]:
        if action not in ("clear", "restore"):
            raise ReviewError("不支持的操作类型")
        ids = [int(value) for value in record_ids if value is not None]
        if not ids:
            return {"updated": 0, "skipped": 0}
        placeholders = ",".join("?" for _ in ids)
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT id, version_id, anomaly_reasons
                FROM inventory_records WHERE id IN ({placeholders})
                """,
                ids,
            ).fetchall()
            version_ids = {int(row["version_id"]) for row in rows}
            eligible = [
                int(row["id"]) for row in rows if row["anomaly_reasons"]
            ]
            if eligible:
                now = _now()
                if action == "clear":
                    connection.executemany(
                        """
                        UPDATE inventory_records
                        SET review_status = '正常', anomaly_cleared = 1,
                            reviewed_at = ?
                        WHERE id = ?
                        """,
                        [(now, record_id) for record_id in eligible],
                    )
                else:
                    connection.executemany(
                        """
                        UPDATE inventory_records
                        SET review_status = '待审核', anomaly_cleared = 0,
                            reviewed_at = NULL
                        WHERE id = ?
                        """,
                        [(record_id,) for record_id in eligible],
                    )
            for version_id in version_ids:
                self._refresh_stats(connection, version_id)
        return {
            "updated": len(eligible),
            "skipped": len(ids) - len(eligible),
        }

    def delete_records(self, record_ids: list[int]) -> dict[str, Any]:
        ids = [int(value) for value in record_ids if value is not None]
        if not ids:
            return {"deleted": 0}
        placeholders = ",".join("?" for _ in ids)
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT DISTINCT version_id FROM inventory_records
                WHERE id IN ({placeholders})
                """,
                ids,
            ).fetchall()
            cursor = connection.execute(
                f"DELETE FROM inventory_records WHERE id IN ({placeholders})",
                ids,
            )
            for row in rows:
                self._refresh_stats(connection, int(row["version_id"]))
        return {"deleted": cursor.rowcount}

    # ---------- summary ----------

    def get_summary(self, version_id: int) -> dict[str, Any]:
        version = self.get_version(version_id)
        with self._connection() as connection:
            previous = self._previous_version(connection, version)
            current_codes = {
                row["code"]
                for row in connection.execute(
                    """
                    SELECT code FROM inventory_records
                    WHERE version_id = ? AND code <> ''
                    """,
                    (version_id,),
                ).fetchall()
            }
            prev_codes = (
                {
                    row["code"]
                    for row in connection.execute(
                        """
                        SELECT code FROM inventory_records
                        WHERE version_id = ? AND code <> ''
                        """,
                        (previous["id"],),
                    ).fetchall()
                }
                if previous
                else set()
            )
            pending_reasons = connection.execute(
                """
                SELECT anomaly_reasons FROM inventory_records
                WHERE version_id = ? AND review_status = '待审核'
                """,
                (version_id,),
            ).fetchall()
            in_stock_count = connection.execute(
                """
                SELECT COUNT(*) AS count FROM inventory_records
                WHERE version_id = ? AND qty > 0
                """,
                (version_id,),
            ).fetchone()["count"]
            try:
                product_version, products = get_product_version_records(
                    connection, version.get("cycle_id")
                )
            except sqlite3.OperationalError:
                product_version, products = None, []
            missing_count = 0
            product_total = int(version.get("total_rows") or 0)
            if product_version is not None and products:
                product_total = len(products)
                record_codes = {
                    str(row["code"] or "").strip()
                    for row in connection.execute(
                        "SELECT code FROM inventory_records WHERE version_id = ?",
                        (version_id,),
                    ).fetchall()
                }
                missing_count = sum(
                    1
                    for product in products
                    if str(product.get("code") or "").strip()
                    and str(product.get("code") or "").strip()
                    not in record_codes
                )

        reason_counter: Counter[str] = Counter()
        for row in pending_reasons:
            for reason in str(row["anomaly_reasons"]).split("；"):
                reason = reason.strip()
                if reason:
                    reason_counter[reason] += 1

        total_qty = float(version["total_qty"] or 0)
        prev_total = float(previous["total_qty"]) if previous else None
        delta_total = (
            round(total_qty - prev_total, 6) if prev_total is not None else None
        )
        delta_total_pct = (
            (delta_total / prev_total * 100)
            if (delta_total is not None and prev_total)
            else None
        )

        return {
            **version,
            "prev_version_key": previous["version_key"] if previous else None,
            "prev_total_qty": prev_total,
            "delta_total": delta_total,
            "delta_total_pct": delta_total_pct,
            "new_sku_count": (
                len(current_codes - prev_codes) if previous else 0
            ),
            "removed_sku_count": (
                len(prev_codes - current_codes) if previous else 0
            ),
            "in_stock_count": int(in_stock_count or 0),
            "missing_count": int(missing_count),
            "product_total": int(product_total or 0),
            "reason_counts": [
                {"reason": reason, "count": count}
                for reason, count in reason_counter.most_common()
            ],
        }

    # ---------- helpers ----------

    def _merge_with_master(
        self,
        connection: sqlite3.Connection,
        version: dict[str, Any],
        records: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        try:
            product_version, products = get_product_version_records(
                connection, version.get("cycle_id")
            )
        except sqlite3.OperationalError:
            product_version, products = None, []
        if product_version is None or not products:
            return records
        existing_codes = {
            str(record.get("code") or "").strip()
            for record in records
            if str(record.get("code") or "").strip()
        }
        max_row = max(
            [int(record.get("row_no") or 0) for record in records] or [0]
        )
        merged = list(records)
        for product in products:
            code = str(product.get("code") or "").strip()
            if not code or code in existing_codes:
                continue
            existing_codes.add(code)
            max_row += 1
            merged.append(
                {
                    "id": -int(product.get("id") or 0),
                    "version_id": version.get("id"),
                    "row_no": max_row,
                    "code": code,
                    "name": str(product.get("name") or ""),
                    "qty": 0,
                    "anomaly_reasons": "",
                    "review_status": "缺失",
                    "anomaly_cleared": 0,
                    "reviewed_at": None,
                    "is_missing": True,
                }
            )
        return merged

    def _previous_version(
        self, connection: sqlite3.Connection, current: dict[str, Any]
    ) -> dict[str, Any] | None:
        row = connection.execute(
            """
            SELECT id, version_key, total_qty
            FROM inventory_versions
            WHERE version_key < ?
            ORDER BY version_key DESC
            LIMIT 1
            """,
            (current["version_key"],),
        ).fetchone()
        return dict(row) if row else None

    def _qty_map(
        self, connection: sqlite3.Connection, version_id: int
    ) -> dict[str, float | None]:
        rows = connection.execute(
            "SELECT code, qty FROM inventory_records WHERE version_id = ?",
            (version_id,),
        ).fetchall()
        return {row["code"]: row["qty"] for row in rows if row["code"]}

    def _enrich(
        self,
        records: list[dict[str, Any]],
        total_qty: float,
        prev_map: dict[str, float | None],
        has_prev: bool,
    ) -> list[dict[str, Any]]:
        ranked = sorted(
            (row for row in records if row["qty"] is not None),
            key=lambda row: (-float(row["qty"]), row["row_no"]),
        )
        rank_by_id = {
            row["id"]: position for position, row in enumerate(ranked, start=1)
        }
        total = float(total_qty or 0)

        enriched: list[dict[str, Any]] = []
        for record in records:
            item = dict(record)
            qty = item["qty"]
            item["rank"] = rank_by_id.get(item["id"])
            item["share_pct"] = (
                (float(qty) / total * 100)
                if (qty is not None and total > 0)
                else None
            )
            item["has_prev"] = has_prev
            item["is_missing"] = bool(
                item.get("is_missing")
                or item.get("review_status") == "缺失"
            )
            prev_qty = (
                prev_map.get(item["code"])
                if has_prev and item["code"]
                else None
            )
            item["prev_qty"] = prev_qty
            item["is_new"] = bool(
                has_prev and item["code"] and item["code"] not in prev_map
            )
            if qty is not None and prev_qty is not None:
                delta = float(qty) - float(prev_qty)
                item["delta"] = round(delta, 6)
                item["delta_pct"] = (
                    (delta / float(prev_qty) * 100) if prev_qty else None
                )
            else:
                item["delta"] = None
                item["delta_pct"] = None
            enriched.append(item)
        return enriched

    def _refresh_stats(
        self, connection: sqlite3.Connection, version_id: int
    ) -> None:
        connection.execute(
            """
            UPDATE inventory_versions SET
                total_rows = (
                    SELECT COUNT(*) FROM inventory_records
                    WHERE version_id = :version_id
                ),
                normal_rows = (
                    SELECT COUNT(*) FROM inventory_records
                    WHERE version_id = :version_id
                      AND review_status = '正常'
                ),
                pending_rows = (
                    SELECT COUNT(*) FROM inventory_records
                    WHERE version_id = :version_id
                      AND review_status = '待审核'
                ),
                cleared_rows = (
                    SELECT COUNT(*) FROM inventory_records
                    WHERE version_id = :version_id
                      AND anomaly_cleared = 1
                ),
                sku_count = (
                    SELECT COUNT(DISTINCT code) FROM inventory_records
                    WHERE version_id = :version_id AND code <> ''
                ),
                total_qty = (
                    SELECT COALESCE(SUM(qty), 0) FROM inventory_records
                    WHERE version_id = :version_id
                )
            WHERE id = :version_id
            """,
            {"version_id": version_id},
        )


def _sort_items(
    items: list[dict[str, Any]], field: str, order: str
) -> list[dict[str, Any]]:
    descending = order.lower() == "desc"
    non_null = [item for item in items if item.get(field) is not None]
    nulls = [item for item in items if item.get(field) is None]

    def key(item: dict[str, Any]) -> Any:
        value = item[field]
        return value.lower() if isinstance(value, str) else value

    non_null.sort(key=key, reverse=descending)
    return non_null + nulls
