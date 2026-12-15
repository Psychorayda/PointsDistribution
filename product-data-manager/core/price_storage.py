from __future__ import annotations

import os
import sqlite3
from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any, Iterator

from .filtering import apply_filters
from .master_link import get_product_version_records
from .price_cleaner import (
    BARCODE_PATTERN,
    HIGH_END_CLASSES,
    HIGH_PRICE_CLASSES,
    PRICE_CLASSES,
    PriceCleanResult,
)
from .storage import (
    DEFAULT_DB_PATH,
    NotFoundError,
    ReviewError,
    VersionExistsError,
    _now,
    _values,
)

_RECORD_COLUMNS = """
    id, version_id, row_no, manufacturer, name, barcode, price_class,
    is_high_end, is_high_price, wholesale_price, suggested_retail_price,
    market_retail_price, market_circulation_price,
    anomaly_reasons, review_status, anomaly_cleared, reviewed_at
"""

_SORTABLE = {
    "row_no",
    "manufacturer",
    "name",
    "barcode",
    "price_class",
    "wholesale_price",
    "suggested_retail_price",
    "market_retail_price",
    "market_circulation_price",
    "retail_wholesale_diff",
    "circulation_wholesale_diff",
    "price_relation",
    "review_status",
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS price_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_key TEXT NOT NULL UNIQUE,
    source_filename TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    total_rows INTEGER NOT NULL,
    normal_rows INTEGER NOT NULL,
    pending_rows INTEGER NOT NULL,
    cleared_rows INTEGER NOT NULL,
    sku_count INTEGER NOT NULL,
    manufacturer_count INTEGER NOT NULL,
    price_class_count INTEGER NOT NULL,
    avg_wholesale_price REAL NOT NULL DEFAULT 0,
    avg_suggested_retail_price REAL NOT NULL DEFAULT 0,
    avg_market_retail_price REAL NOT NULL DEFAULT 0,
    avg_market_circulation_price REAL NOT NULL DEFAULT 0,
    avg_retail_wholesale_diff REAL NOT NULL DEFAULT 0,
    inversion_count INTEGER NOT NULL DEFAULT 0,
    premium_count INTEGER NOT NULL DEFAULT 0,
    flat_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS price_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    row_no INTEGER NOT NULL,
    manufacturer TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL DEFAULT '',
    barcode TEXT NOT NULL DEFAULT '',
    price_class TEXT NOT NULL DEFAULT '',
    is_high_end TEXT NOT NULL DEFAULT '',
    is_high_price TEXT NOT NULL DEFAULT '',
    wholesale_price REAL,
    suggested_retail_price REAL,
    market_retail_price REAL,
    market_circulation_price REAL,
    anomaly_reasons TEXT NOT NULL DEFAULT '',
    review_status TEXT NOT NULL DEFAULT '正常',
    anomaly_cleared INTEGER NOT NULL DEFAULT 0,
    reviewed_at TEXT,
    FOREIGN KEY (version_id) REFERENCES price_versions(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_price_records_version
    ON price_records(version_id);
CREATE INDEX IF NOT EXISTS idx_price_records_version_barcode
    ON price_records(version_id, barcode);
CREATE INDEX IF NOT EXISTS idx_price_records_version_status
    ON price_records(version_id, review_status);
"""


class PriceStorage:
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
            self._migrate_retail_rule(connection)
            version_ids = [
                row["id"]
                for row in connection.execute(
                    "SELECT id FROM price_versions"
                ).fetchall()
            ]
            for version_id in version_ids:
                self._ensure_missing_products(connection, version_id)
                self._refresh_stats(connection, version_id)

    def ensure_missing_products(self, version_id: int) -> int:
        """把商品信息中缺失采集价格的商品补齐为“缺失”记录。"""
        with self._connection() as connection:
            added = self._ensure_missing_products(connection, version_id)
            if added:
                self._refresh_stats(connection, version_id)
            return added

    def _ensure_missing_products(
        self, connection: sqlite3.Connection, version_id: int
    ) -> int:
        version_row = connection.execute(
            "SELECT * FROM price_versions WHERE id = ?",
            (version_id,),
        ).fetchone()
        if version_row is None:
            return 0
        product_version, products = get_product_version_records(
            connection, dict(version_row).get("cycle_id")
        )
        if product_version is None or not products:
            return 0
        existing = {
            str(row["barcode"] or "").strip()
            for row in connection.execute(
                "SELECT barcode FROM price_records WHERE version_id = ?",
                (version_id,),
            ).fetchall()
        }
        max_row_row = connection.execute(
            "SELECT COALESCE(MAX(row_no), 0) AS row_no FROM price_records "
            "WHERE version_id = ?",
            (version_id,),
        ).fetchone()
        next_row_no = int(max_row_row["row_no"] or 0) + 1
        values = []
        for product in products:
            barcode = str(
                product.get("carton_barcode")
                or product.get("pack_barcode")
                or product.get("code")
                or ""
            ).strip()
            if not barcode or barcode in existing:
                continue
            existing.add(barcode)
            values.append(
                (
                    version_id,
                    next_row_no,
                    str(product.get("manufacturer") or "").strip(),
                    str(product.get("name") or "").strip(),
                    barcode,
                    str(product.get("price_class") or "").strip(),
                    "",
                    "",
                    None,
                    None,
                    None,
                    None,
                    "",
                    "缺失",
                )
            )
            next_row_no += 1
        if values:
            connection.executemany(
                """
                INSERT INTO price_records (
                    version_id, row_no, manufacturer, name, barcode,
                    price_class, is_high_end, is_high_price,
                    wholesale_price, suggested_retail_price,
                    market_retail_price, market_circulation_price,
                    anomaly_reasons, review_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                values,
            )
        return len(values)

    def _migrate_retail_rule(self, connection: sqlite3.Connection) -> None:
        """零售价低于批发价不再视为异常，清理历史原因标记。"""
        reason = "当月零售价低于批发价"
        rows = connection.execute(
            """
            SELECT id, anomaly_reasons, review_status
            FROM price_records
            WHERE anomaly_reasons LIKE ?
            """,
            (f"%{reason}%",),
        ).fetchall()
        for row in rows:
            parts = [
                item.strip()
                for item in str(row["anomaly_reasons"]).split("；")
                if item.strip() and item.strip() != reason
            ]
            new_reasons = "；".join(parts)
            new_status = row["review_status"]
            if not parts and new_status == "待审核":
                new_status = "正常"
            connection.execute(
                """
                UPDATE price_records
                SET anomaly_reasons = ?, review_status = ?
                WHERE id = ?
                """,
                (new_reasons, new_status, int(row["id"])),
            )

    # ---------- versions ----------

    def version_exists(self, version_key: str) -> bool:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM price_versions WHERE version_key = ?",
                (version_key,),
            ).fetchone()
            return row is not None

    def _strip_retired_reason(self, row: Any) -> Any:
        reason = "当月零售价低于批发价"
        reasons = str(row.anomaly_reasons or "")
        if reason not in reasons:
            return row
        parts = [
            item.strip()
            for item in reasons.split("；")
            if item.strip() and item.strip() != reason
        ]
        status = row.review_status
        if not parts and status == "待审核":
            status = "正常"
        return replace(
            row,
            anomaly_reasons="；".join(parts),
            review_status=status,
        )

    def create_version(self, result: PriceCleanResult) -> dict[str, Any]:
        rows = [self._strip_retired_reason(row) for row in result.rows]
        total = len(rows)
        pending = sum(1 for row in rows if row.review_status == "待审核")
        normal = total - pending
        try:
            with self._connection() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO price_versions (
                        version_key, source_filename, uploaded_at,
                        total_rows, normal_rows, pending_rows,
                        cleared_rows, sku_count, manufacturer_count,
                        price_class_count, avg_wholesale_price,
                        avg_suggested_retail_price, avg_market_retail_price,
                        avg_market_circulation_price,
                        avg_retail_wholesale_diff, inversion_count,
                        premium_count, flat_count
                    ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        result.version_key,
                        result.source_filename,
                        _now(),
                        total,
                        normal,
                        pending,
                        result.sku_count,
                        result.manufacturer_count,
                        result.price_class_count,
                        result.avg_wholesale_price,
                        result.avg_suggested_retail_price,
                        result.avg_market_retail_price,
                        result.avg_market_circulation_price,
                        result.avg_retail_wholesale_diff,
                        result.inversion_count,
                        result.premium_count,
                        result.flat_count,
                    ),
                )
                version_id = int(cursor.lastrowid)
                connection.executemany(
                    """
                    INSERT INTO price_records (
                        version_id, row_no, manufacturer, name, barcode,
                        price_class, is_high_end, is_high_price,
                        wholesale_price, suggested_retail_price,
                        market_retail_price, market_circulation_price,
                        anomaly_reasons, review_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            version_id,
                            row.row_no,
                            row.manufacturer,
                            row.name,
                            row.barcode,
                            row.price_class,
                            row.is_high_end,
                            row.is_high_price,
                            row.wholesale_price,
                            row.suggested_retail_price,
                            row.market_retail_price,
                            row.market_circulation_price,
                            row.anomaly_reasons,
                            row.review_status,
                        )
                        for row in rows
                    ],
                )
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc).upper():
                raise VersionExistsError(
                    f"价格版本 {result.version_key} 已存在，请勿重复上传"
                ) from exc
            raise
        return self.get_version(version_id)

    def list_versions(self) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM price_versions ORDER BY version_key DESC"
            ).fetchall()
            return [dict(row) for row in rows]

    def get_version(self, version_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM price_versions WHERE id = ?", (version_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"价格版本 {version_id} 不存在")
        return dict(row)

    def delete_version(self, version_id: int) -> None:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM price_versions WHERE id = ?", (version_id,)
            )
            if cursor.rowcount == 0:
                raise NotFoundError(f"价格版本 {version_id} 不存在")

    # ---------- records ----------

    def query_records(
        self,
        version_id: int,
        *,
        search: str = "",
        manufacturer: str = "",
        price_class: str = "",
        relation: str = "",
        status: str = "all",
        filters: dict[str, Any] | None = None,
        sort: str = "row_no",
        order: str = "asc",
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        self.get_version(version_id)
        with self._connection() as connection:
            if self._ensure_missing_products(connection, version_id):
                self._refresh_stats(connection, version_id)
            records = [
                dict(row)
                for row in connection.execute(
                    f"""
                    SELECT {_RECORD_COLUMNS}
                    FROM price_records
                    WHERE version_id = ?
                    ORDER BY row_no ASC, id ASC
                    """,
                    (version_id,),
                ).fetchall()
            ]

        items = self._enrich(records)

        keyword = search.strip().lower()
        extra = dict(filters or {})
        manufacturers = _values(extra.get("manufacturer", manufacturer))
        price_classes = _values(extra.get("price_class", price_class))
        relations = _values(extra.get("relation", relation))
        statuses = _values(extra.get("status", status))
        remaining = {
            key: value
            for key, value in extra.items()
            if key not in {"manufacturer", "price_class", "relation", "status"}
        }
        filtered: list[dict[str, Any]] = []
        for item in items:
            if keyword and not (
                keyword in str(item["barcode"]).lower()
                or keyword in str(item["name"]).lower()
                or keyword in str(item["manufacturer"]).lower()
            ):
                continue
            if manufacturers and item["manufacturer"] not in manufacturers:
                continue
            if price_classes and item["price_class"] not in price_classes:
                continue
            if relations and not any(
                _match_relation(item, value) for value in relations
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

        filtered = apply_filters(filtered, remaining, kind="price")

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
        self.get_version(version_id)
        with self._connection() as connection:
            if self._ensure_missing_products(connection, version_id):
                self._refresh_stats(connection, version_id)
            records = [
                dict(row)
                for row in connection.execute(
                    f"""
                    SELECT {_RECORD_COLUMNS}
                    FROM price_records
                    WHERE version_id = ?
                    ORDER BY row_no ASC, id ASC
                    """,
                    (version_id,),
                ).fetchall()
            ]
        return self._enrich(records)

    def get_record(self, record_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                f"SELECT {_RECORD_COLUMNS} FROM price_records WHERE id = ?",
                (record_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"价格记录 {record_id} 不存在")
        return self._enrich([dict(row)])[0]

    def add_record(
        self, version_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        version = self.get_version(version_id)
        values = _normalize_price_payload(payload)
        reasons, status = _evaluate_price_record(values)
        with self._connection() as connection:
            max_row = connection.execute(
                "SELECT COALESCE(MAX(row_no), 0) AS row_no FROM price_records "
                "WHERE version_id = ?",
                (version_id,),
            ).fetchone()
            cursor = connection.execute(
                """
                INSERT INTO price_records (
                    version_id, row_no, manufacturer, name, barcode,
                    price_class, is_high_end, is_high_price,
                    wholesale_price, suggested_retail_price,
                    market_retail_price, market_circulation_price,
                    anomaly_reasons, review_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    version_id,
                    int(max_row["row_no"] or 0) + 1,
                    values["manufacturer"],
                    values["name"],
                    values["barcode"],
                    values["price_class"],
                    values["is_high_end"],
                    values["is_high_price"],
                    values["wholesale_price"],
                    values["suggested_retail_price"],
                    values["market_retail_price"],
                    values["market_circulation_price"],
                    reasons,
                    status,
                ),
            )
            record_id = int(cursor.lastrowid)
            self._refresh_stats(connection, version_id)
        return {"record": self.get_record(record_id), "version": self.get_version(version_id)}

    def update_record(
        self, record_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                f"SELECT {_RECORD_COLUMNS} FROM price_records WHERE id = ?",
                (record_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"价格记录 {record_id} 不存在")
            current = dict(row)
            merged = {key: current.get(key) for key in (
                "manufacturer", "name", "barcode", "price_class",
                "is_high_end", "is_high_price", "wholesale_price",
                "suggested_retail_price", "market_retail_price",
                "market_circulation_price",
            )}
            for key in merged:
                if key in payload:
                    merged[key] = payload.get(key)
            values = _normalize_price_payload(merged)
            reasons, status = _evaluate_price_record(values)
            connection.execute(
                """
                UPDATE price_records SET
                    manufacturer = ?, name = ?, barcode = ?,
                    price_class = ?, is_high_end = ?, is_high_price = ?,
                    wholesale_price = ?, suggested_retail_price = ?,
                    market_retail_price = ?, market_circulation_price = ?,
                    anomaly_reasons = ?, review_status = ?
                WHERE id = ?
                """,
                (
                    values["manufacturer"],
                    values["name"],
                    values["barcode"],
                    values["price_class"],
                    values["is_high_end"],
                    values["is_high_price"],
                    values["wholesale_price"],
                    values["suggested_retail_price"],
                    values["market_retail_price"],
                    values["market_circulation_price"],
                    reasons,
                    status,
                    record_id,
                ),
            )
            version_id = int(current["version_id"])
            self._refresh_stats(connection, version_id)
        return {
            "record": self.get_record(record_id),
            "version": self.get_version(version_id),
        }

    def get_history(self, barcode: str) -> list[dict[str, Any]]:
        barcode = str(barcode or "").strip()
        if not barcode:
            return []
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT
                    v.version_key AS version_key,
                    r.wholesale_price AS wholesale_price,
                    r.suggested_retail_price AS suggested_retail_price,
                    r.market_retail_price AS market_retail_price,
                    r.market_circulation_price AS market_circulation_price
                FROM price_records AS r
                JOIN price_versions AS v ON v.id = r.version_id
                WHERE r.barcode = ?
                ORDER BY v.version_key ASC
                """,
                (barcode,),
            ).fetchall()

        points: list[dict[str, Any]] = []
        seen: set[str] = set()
        for row in rows:
            version_key = str(row["version_key"])
            if version_key in seen:
                continue
            seen.add(version_key)
            points.append(dict(row))
        return points

    # ---------- review ----------

    def review_record(self, record_id: int, action: str) -> dict[str, Any]:
        if action not in ("clear", "restore"):
            raise ReviewError("不支持的操作类型")

        with self._connection() as connection:
            row = connection.execute(
                "SELECT id, version_id, anomaly_reasons "
                "FROM price_records WHERE id = ?",
                (record_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"价格记录 {record_id} 不存在")
            if not row["anomaly_reasons"]:
                raise ReviewError("该记录没有异常标记，无需审核")

            if action == "clear":
                connection.execute(
                    """
                    UPDATE price_records
                    SET review_status = '正常', anomaly_cleared = 1,
                        reviewed_at = ?
                    WHERE id = ?
                    """,
                    (_now(), record_id),
                )
            else:
                connection.execute(
                    """
                    UPDATE price_records
                    SET review_status = '待审核', anomaly_cleared = 0,
                        reviewed_at = NULL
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
                FROM price_records WHERE id IN ({placeholders})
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
                        UPDATE price_records
                        SET review_status = '正常', anomaly_cleared = 1,
                            reviewed_at = ?
                        WHERE id = ?
                        """,
                        [(now, record_id) for record_id in eligible],
                    )
                else:
                    connection.executemany(
                        """
                        UPDATE price_records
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
                SELECT DISTINCT version_id FROM price_records
                WHERE id IN ({placeholders})
                """,
                ids,
            ).fetchall()
            cursor = connection.execute(
                f"DELETE FROM price_records WHERE id IN ({placeholders})",
                ids,
            )
            for row in rows:
                self._refresh_stats(connection, int(row["version_id"]))
        return {"deleted": cursor.rowcount}

    # ---------- summary ----------

    def get_summary(self, version_id: int) -> dict[str, Any]:
        version = self.get_version(version_id)
        with self._connection() as connection:
            if self._ensure_missing_products(connection, version_id):
                self._refresh_stats(connection, version_id)
                version = self.get_version(version_id)
            missing_count = connection.execute(
                """
                SELECT COUNT(*) AS count FROM price_records
                WHERE version_id = ? AND review_status = '缺失'
                """,
                (version_id,),
            ).fetchone()["count"]
            pending_reasons = connection.execute(
                """
                SELECT anomaly_reasons FROM price_records
                WHERE version_id = ? AND review_status = '待审核'
                """,
                (version_id,),
            ).fetchall()
            manufacturers = connection.execute(
                """
                SELECT manufacturer AS name, COUNT(*) AS count
                FROM price_records
                WHERE version_id = ? AND manufacturer <> ''
                GROUP BY manufacturer
                ORDER BY count DESC, name ASC
                """,
                (version_id,),
            ).fetchall()
            price_classes = connection.execute(
                """
                SELECT price_class AS name, COUNT(*) AS count
                FROM price_records
                WHERE version_id = ? AND price_class <> ''
                GROUP BY price_class
                ORDER BY count DESC, name ASC
                """,
                (version_id,),
            ).fetchall()
            combos = connection.execute(
                """
                SELECT manufacturer, price_class, COUNT(*) AS count
                FROM price_records
                WHERE version_id = ?
                GROUP BY manufacturer, price_class
                ORDER BY count DESC
                """,
                (version_id,),
            ).fetchall()

        reason_counter: Counter[str] = Counter()
        for row in pending_reasons:
            for reason in str(row["anomaly_reasons"]).split("；"):
                reason = reason.strip()
                if reason:
                    reason_counter[reason] += 1

        return {
            **version,
            "missing_count": int(missing_count or 0),
            "manufacturers": [dict(row) for row in manufacturers],
            "price_classes": [dict(row) for row in price_classes],
            "filter_options": [dict(row) for row in combos],
            "reason_counts": [
                {"reason": reason, "count": count}
                for reason, count in reason_counter.most_common()
            ],
        }

    # ---------- helpers ----------

    def _enrich(
        self, records: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        enriched: list[dict[str, Any]] = []
        for record in records:
            item = dict(record)
            retail_diff = _diff(
                item.get("market_retail_price"), item.get("wholesale_price")
            )
            circulation_diff = _diff(
                item.get("market_circulation_price"),
                item.get("wholesale_price"),
            )
            suggested_diff = _diff(
                item.get("market_retail_price"),
                item.get("suggested_retail_price"),
            )
            item["retail_wholesale_diff"] = retail_diff
            item["circulation_wholesale_diff"] = circulation_diff
            item["circulation_wholesale_pct"] = _pct(
                circulation_diff, item.get("wholesale_price")
            )
            item["retail_suggested_diff"] = suggested_diff
            item["retail_suggested_pct"] = _pct(
                suggested_diff, item.get("suggested_retail_price")
            )
            item["price_relation"] = _relation_label(circulation_diff)
            item["retail_relation"] = _retail_relation_label(suggested_diff)
            enriched.append(item)
        return enriched

    def _refresh_stats(
        self, connection: sqlite3.Connection, version_id: int
    ) -> None:
        connection.execute(
            """
            UPDATE price_versions SET
                total_rows = (
                    SELECT COUNT(*) FROM price_records
                    WHERE version_id = :version_id
                ),
                normal_rows = (
                    SELECT COUNT(*) FROM price_records
                    WHERE version_id = :version_id
                      AND review_status = '正常'
                ),
                pending_rows = (
                    SELECT COUNT(*) FROM price_records
                    WHERE version_id = :version_id
                      AND review_status = '待审核'
                ),
                cleared_rows = (
                    SELECT COUNT(*) FROM price_records
                    WHERE version_id = :version_id
                      AND anomaly_cleared = 1
                ),
                sku_count = (
                    SELECT COUNT(DISTINCT barcode) FROM price_records
                    WHERE version_id = :version_id AND barcode <> ''
                ),
                manufacturer_count = (
                    SELECT COUNT(DISTINCT manufacturer) FROM price_records
                    WHERE version_id = :version_id AND manufacturer <> ''
                ),
                price_class_count = (
                    SELECT COUNT(DISTINCT price_class) FROM price_records
                    WHERE version_id = :version_id AND price_class <> ''
                ),
                avg_wholesale_price = (
                    SELECT COALESCE(ROUND(AVG(wholesale_price), 2), 0)
                    FROM price_records WHERE version_id = :version_id
                ),
                avg_suggested_retail_price = (
                    SELECT COALESCE(
                        ROUND(AVG(suggested_retail_price), 2), 0
                    )
                    FROM price_records WHERE version_id = :version_id
                ),
                avg_market_retail_price = (
                    SELECT COALESCE(
                        ROUND(AVG(market_retail_price), 2), 0
                    )
                    FROM price_records WHERE version_id = :version_id
                ),
                avg_market_circulation_price = (
                    SELECT COALESCE(
                        ROUND(AVG(market_circulation_price), 2), 0
                    )
                    FROM price_records WHERE version_id = :version_id
                ),
                avg_retail_wholesale_diff = (
                    SELECT COALESCE(
                        ROUND(
                            AVG(market_retail_price - wholesale_price), 2
                        ),
                        0
                    )
                    FROM price_records
                    WHERE version_id = :version_id
                      AND market_retail_price IS NOT NULL
                      AND wholesale_price IS NOT NULL
                ),
                inversion_count = (
                    SELECT COUNT(*) FROM price_records
                    WHERE version_id = :version_id
                      AND market_circulation_price IS NOT NULL
                      AND wholesale_price IS NOT NULL
                      AND ROUND(
                          market_circulation_price - wholesale_price, 2
                      ) < 0
                ),
                premium_count = (
                    SELECT COUNT(*) FROM price_records
                    WHERE version_id = :version_id
                      AND market_circulation_price IS NOT NULL
                      AND wholesale_price IS NOT NULL
                      AND ROUND(
                          market_circulation_price - wholesale_price, 2
                      ) > 0
                ),
                flat_count = (
                    SELECT COUNT(*) FROM price_records
                    WHERE version_id = :version_id
                      AND market_circulation_price IS NOT NULL
                      AND wholesale_price IS NOT NULL
                      AND ROUND(
                          market_circulation_price - wholesale_price, 2
                      ) = 0
                )
            WHERE id = :version_id
            """,
            {"version_id": version_id},
        )


def _diff(left: Any, right: Any) -> float | None:
    if left is None or right is None:
        return None
    return round(float(left) - float(right), 2)


def _pct(diff: float | None, base: Any) -> float | None:
    if diff is None or base is None:
        return None
    base_value = float(base)
    if base_value == 0:
        return None
    return round(diff / base_value * 100, 2)


def _relation_label(diff: float | None) -> str | None:
    if diff is None:
        return "未知"
    if diff < 0:
        return "倒挂"
    if diff > 0:
        return "溢价"
    return "持平"


def _parse_optional_price(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return round(float(value), 6)
    except (TypeError, ValueError):
        return None


def _normalize_price_payload(payload: dict[str, Any]) -> dict[str, Any]:
    def text(key: str) -> str:
        value = payload.get(key)
        return "" if value is None else str(value).strip()

    return {
        "manufacturer": text("manufacturer"),
        "name": text("name"),
        "barcode": text("barcode"),
        "price_class": text("price_class"),
        "is_high_end": text("is_high_end"),
        "is_high_price": text("is_high_price"),
        "wholesale_price": _parse_optional_price(payload.get("wholesale_price")),
        "suggested_retail_price": _parse_optional_price(
            payload.get("suggested_retail_price")
        ),
        "market_retail_price": _parse_optional_price(
            payload.get("market_retail_price")
        ),
        "market_circulation_price": _parse_optional_price(
            payload.get("market_circulation_price")
        ),
    }


def _evaluate_price_record(values: dict[str, Any]) -> tuple[str, str]:
    required_prices = (
        values["wholesale_price"],
        values["suggested_retail_price"],
        values["market_retail_price"],
        values["market_circulation_price"],
    )
    if any(value is None for value in required_prices):
        return "", "缺失"

    reasons: list[str] = []
    if not values["manufacturer"]:
        reasons.append("工业企业为空")
    if not values["name"]:
        reasons.append("名称为空")
    barcode = values["barcode"]
    if not barcode:
        reasons.append("条码为空")
    elif not BARCODE_PATTERN.match(barcode):
        reasons.append(f"条码格式错误（{barcode}）")
    price_class = values["price_class"]
    if not price_class:
        reasons.append("价类为空")
    elif price_class not in PRICE_CLASSES:
        reasons.append(f"价类不在标准范围（{price_class}）")

    for label, key in (
        ("批发价", "wholesale_price"),
        ("建议零售价", "suggested_retail_price"),
        ("当月零售价", "market_retail_price"),
        ("当月流通价", "market_circulation_price"),
    ):
        if values[key] is not None and float(values[key]) <= 0:
            reasons.append(f"{label}为非正数")

    if (
        values["suggested_retail_price"] is not None
        and values["wholesale_price"] is not None
        and float(values["suggested_retail_price"])
        < float(values["wholesale_price"])
    ):
        reasons.append("建议零售价低于批发价")
    if (
        values["market_retail_price"] is not None
        and values["market_circulation_price"] is not None
        and float(values["market_circulation_price"])
        > float(values["market_retail_price"])
    ):
        reasons.append("当月流通价高于零售价")

    if price_class in PRICE_CLASSES:
        is_high_end = values["is_high_end"] or (
            "是" if price_class in HIGH_END_CLASSES else "否"
        )
        is_high_price = values["is_high_price"] or (
            "是" if price_class in HIGH_PRICE_CLASSES else "否"
        )
        values["is_high_end"] = is_high_end
        values["is_high_price"] = is_high_price
        if (is_high_end == "是") != (price_class in HIGH_END_CLASSES):
            reasons.append("高端烟标记与价类不一致")
        if (is_high_price == "是") != (price_class in HIGH_PRICE_CLASSES):
            reasons.append("高价位烟标记与价类不一致")

    return "；".join(dict.fromkeys(reasons)), "待审核" if reasons else "正常"


def _retail_relation_label(diff: float | None) -> str | None:
    if diff is None:
        return None
    if diff < 0:
        return "低于建议"
    if diff > 0:
        return "高于建议"
    return "等于建议"


def _match_relation(item: dict[str, Any], relation: str) -> bool:
    if not relation or relation == "all":
        return True
    if relation == "inversion":
        return item["price_relation"] == "倒挂"
    if relation == "premium":
        return item["price_relation"] == "溢价"
    if relation == "flat":
        return item["price_relation"] == "持平"
    if relation == "unknown":
        return item["price_relation"] == "未知"
    if relation == "retail_below":
        diff = item.get("retail_wholesale_diff")
        return diff is not None and diff < 0
    return True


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
