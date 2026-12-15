from __future__ import annotations

import os
import sqlite3
from bisect import bisect_right
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .customer_cleaner import CustomerCleanResult
from .filtering import apply_filters
from .storage import (
    DEFAULT_DB_PATH,
    NotFoundError,
    ReviewError,
    VersionExistsError,
    _escape_like,
    _now,
    _values,
)

_CUSTOMER_RECORD_COLUMNS = """
    id, version_id, row_no, customer_code, customer_name, district,
    market_dept, manager_name, tier_text, tier_value, business_type,
    earned_points, used_points, expired_points, available_points,
    expiring_points, anomaly_reasons, review_status, anomaly_cleared,
    reviewed_at
"""

_SORT_COLUMNS = {
    "row_no": "row_no",
    "customer_code": "customer_code",
    "customer_name": "customer_name",
    "district": "district",
    "market_dept": "market_dept",
    "manager_name": "manager_name",
    "tier_value": "tier_value",
    "business_type": "business_type",
    "earned_points": "earned_points",
    "used_points": "used_points",
    "expired_points": "expired_points",
    "available_points": "available_points",
    "expiring_points": "expiring_points",
    "review_status": "review_status",
    "point_tier": "point_tier",
    "point_range_label": "point_range_label",
}

_STATUS_CLAUSES = {
    "normal": "review_status = '正常'",
    "pending": "review_status = '待审核'",
    "cleared": "anomaly_cleared = 1",
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS customer_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_key TEXT NOT NULL UNIQUE,
    source_filename TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    total_rows INTEGER NOT NULL,
    normal_rows INTEGER NOT NULL,
    pending_rows INTEGER NOT NULL,
    cleared_rows INTEGER NOT NULL,
    district_count INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS customer_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    row_no INTEGER NOT NULL,
    customer_code TEXT NOT NULL DEFAULT '',
    customer_name TEXT NOT NULL DEFAULT '',
    district TEXT NOT NULL DEFAULT '',
    market_dept TEXT NOT NULL DEFAULT '',
    manager_name TEXT NOT NULL DEFAULT '',
    tier_text TEXT NOT NULL DEFAULT '',
    tier_value INTEGER,
    business_type TEXT NOT NULL DEFAULT '',
    earned_points INTEGER,
    used_points INTEGER,
    expired_points INTEGER,
    available_points INTEGER,
    expiring_points INTEGER,
    anomaly_reasons TEXT NOT NULL DEFAULT '',
    review_status TEXT NOT NULL DEFAULT '正常',
    anomaly_cleared INTEGER NOT NULL DEFAULT 0,
    reviewed_at TEXT,
    FOREIGN KEY (version_id) REFERENCES customer_versions(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_customer_records_version
    ON customer_records(version_id);
CREATE INDEX IF NOT EXISTS idx_customer_records_version_code
    ON customer_records(version_id, customer_code);
CREATE INDEX IF NOT EXISTS idx_customer_records_version_status
    ON customer_records(version_id, review_status);
"""


class CustomerStorage:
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
                    "SELECT id FROM customer_versions"
                ).fetchall()
            ]
            for version_id in version_ids:
                self._refresh_stats(connection, version_id)

    # ---------- versions ----------

    def version_exists(self, version_key: str) -> bool:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM customer_versions WHERE version_key = ?",
                (version_key,),
            ).fetchone()
            return row is not None

    def create_version(self, result: CustomerCleanResult) -> dict[str, Any]:
        total = result.total_rows
        pending = result.pending_rows
        normal = total - pending
        try:
            with self._connection() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO customer_versions (
                        version_key, source_filename, uploaded_at,
                        total_rows, normal_rows, pending_rows,
                        cleared_rows, district_count
                    ) VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                    """,
                    (
                        result.version_key,
                        result.source_filename,
                        _now(),
                        total,
                        normal,
                        pending,
                        result.district_count,
                    ),
                )
                version_id = int(cursor.lastrowid)
                connection.executemany(
                    """
                    INSERT INTO customer_records (
                        version_id, row_no, customer_code, customer_name,
                        district, market_dept, manager_name, tier_text,
                        tier_value, business_type, earned_points, used_points,
                        expired_points, available_points, expiring_points,
                        anomaly_reasons, review_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            version_id,
                            row.row_no,
                            row.customer_code,
                            row.customer_name,
                            row.district,
                            row.market_dept,
                            row.manager_name,
                            row.tier_text,
                            row.tier_value,
                            row.business_type,
                            row.earned_points,
                            row.used_points,
                            row.expired_points,
                            row.available_points,
                            row.expiring_points,
                            row.anomaly_reasons,
                            row.review_status,
                        )
                        for row in result.rows
                    ],
                )
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc).upper():
                raise VersionExistsError(
                    f"客户积分版本 {result.version_key} 已存在，请勿重复上传"
                ) from exc
            raise
        return self.get_version(version_id)

    def list_versions(self) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM customer_versions ORDER BY version_key DESC"
            ).fetchall()
            return [dict(row) for row in rows]

    def get_version(self, version_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM customer_versions WHERE id = ?",
                (version_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"客户积分版本 {version_id} 不存在")
        return dict(row)

    def delete_version(self, version_id: int) -> None:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM customer_versions WHERE id = ?",
                (version_id,),
            )
            if cursor.rowcount == 0:
                raise NotFoundError(f"客户积分版本 {version_id} 不存在")

    # ---------- records ----------

    def query_records(
        self,
        version_id: int,
        *,
        search: str = "",
        district: Any = "",
        tier_text: Any = "",
        business_type: Any = "",
        point_tiers: Any = "",
        status: Any = "all",
        filters: dict[str, Any] | None = None,
        sort: str = "row_no",
        order: str = "asc",
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        self.get_version(version_id)

        extra = dict(filters or {})
        districts = _values(extra.get("district", district))
        tiers = _values(extra.get("tier_text", tier_text))
        business_types = _values(extra.get("business_type", business_type))
        tier_values = _values(extra.get("point_tiers", point_tiers))
        statuses = _values(extra.get("status", status))
        remaining = {
            key: value
            for key, value in extra.items()
            if key
            not in {
                "district",
                "tier_text",
                "business_type",
                "point_tiers",
                "status",
            }
        }
        keyword = search.strip().lower()

        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT {_CUSTOMER_RECORD_COLUMNS}
                FROM customer_records
                WHERE version_id = ?
                ORDER BY row_no ASC, id ASC
                """,
                (version_id,),
            ).fetchall()
            ranges = self._point_ranges(connection, version_id)
        boundaries = [item["lower"] for item in ranges]

        items: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            points = item.get("available_points")
            seq = None
            label = "—"
            if points is not None and ranges:
                index = bisect_right(boundaries, int(points)) - 1
                index = min(max(index, 0), len(ranges) - 1)
                seq = int(ranges[index]["seq"])
                lower = ranges[index]["lower"]
                upper = ranges[index]["upper"]
                label = (
                    f"{lower}以上" if upper is None else f"{lower}-{upper}"
                )
            item["point_tier"] = seq
            item["point_range_label"] = label

            if keyword and not any(
                keyword in str(item.get(field) or "").lower()
                for field in (
                    "customer_code",
                    "customer_name",
                    "district",
                    "market_dept",
                    "manager_name",
                )
            ):
                continue
            if districts and item["district"] not in districts:
                continue
            if tiers and item["tier_text"] not in tiers:
                continue
            if business_types and item["business_type"] not in business_types:
                continue
            if tier_values and str(seq) not in tier_values:
                continue
            if statuses and "all" not in statuses:
                matched = False
                if "normal" in statuses and item["review_status"] == "正常":
                    matched = True
                if "pending" in statuses and item["review_status"] == "待审核":
                    matched = True
                if "cleared" in statuses and int(
                    item["anomaly_cleared"] or 0
                ) == 1:
                    matched = True
                if not matched:
                    continue
            items.append(item)

        items = apply_filters(items, remaining, kind="customer")

        field = (
            sort
            if sort in _SORT_COLUMNS or sort == "point_range_label"
            else "row_no"
        )
        descending = order.lower() == "desc"

        def sort_key(item: dict[str, Any]) -> Any:
            value = item.get(field)
            if field == "point_range_label":
                value = item.get("point_tier")
            if isinstance(value, str):
                return value.lower()
            return value

        non_null = [item for item in items if item.get(field) is not None]
        nulls = [item for item in items if item.get(field) is None]
        non_null.sort(key=sort_key, reverse=descending)
        items = non_null + nulls

        total = len(items)
        page = max(1, page)
        page_size = min(max(1, page_size), 500)
        if total and (page - 1) * page_size >= total:
            page = max(1, (total + page_size - 1) // page_size)
        start = (page - 1) * page_size

        return {
            "items": items[start : start + page_size],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    def _point_ranges(
        self, connection: sqlite3.Connection, version_id: int
    ) -> list[dict[str, Any]]:
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        if "version_cycles" not in tables or "point_range_versions" not in tables:
            return []
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(customer_versions)"
            ).fetchall()
        }
        if "cycle_id" not in columns:
            return []
        row = connection.execute(
            "SELECT cycle_id FROM customer_versions WHERE id = ?",
            (version_id,),
        ).fetchone()
        cycle_id = row["cycle_id"] if row is not None else None
        point_range_id = None
        if cycle_id is not None:
            cycle = connection.execute(
                """
                SELECT id, level, parent_id, point_range_version_id
                FROM version_cycles WHERE id = ?
                """,
                (int(cycle_id),),
            ).fetchone()
            if cycle is not None:
                if cycle["level"] == "week" and cycle["parent_id"]:
                    month = connection.execute(
                        """
                        SELECT point_range_version_id FROM version_cycles
                        WHERE id = ?
                        """,
                        (int(cycle["parent_id"]),),
                    ).fetchone()
                    point_range_id = (
                        month["point_range_version_id"] if month else None
                    )
                else:
                    point_range_id = cycle["point_range_version_id"]
        if point_range_id is None:
            latest = connection.execute(
                """
                SELECT id FROM point_range_versions
                ORDER BY plan_date DESC, id DESC LIMIT 1
                """
            ).fetchone()
            point_range_id = latest["id"] if latest else None
        if point_range_id is None:
            return []
        boundaries = [
            int(item["value"])
            for item in connection.execute(
                """
                SELECT value FROM point_range_boundaries
                WHERE version_id = ? ORDER BY ordinal
                """,
                (int(point_range_id),),
            ).fetchall()
        ]
        ranges = []
        for index, lower in enumerate(boundaries):
            upper = boundaries[index + 1] if index + 1 < len(boundaries) else None
            ranges.append(
                {"seq": index + 1, "lower": lower, "upper": upper}
            )
        return ranges

    def get_all_records(self, version_id: int) -> list[dict[str, Any]]:
        self.get_version(version_id)
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT {_CUSTOMER_RECORD_COLUMNS}
                FROM customer_records
                WHERE version_id = ?
                ORDER BY row_no ASC, id ASC
                """,
                (version_id,),
            ).fetchall()
            ranges = self._point_ranges(connection, version_id)
        boundaries = [item["lower"] for item in ranges]
        records: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            points = item.get("available_points")
            seq = None
            label = "—"
            if points is not None and ranges:
                index = bisect_right(boundaries, int(points)) - 1
                index = min(max(index, 0), len(ranges) - 1)
                seq = int(ranges[index]["seq"])
                lower = ranges[index]["lower"]
                upper = ranges[index]["upper"]
                label = (
                    f"{lower}以上" if upper is None else f"{lower}-{upper}"
                )
            item["point_tier"] = seq
            item["point_range_label"] = label
            records.append(item)
        return records

    def get_record(self, record_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                f"SELECT {_CUSTOMER_RECORD_COLUMNS} FROM customer_records WHERE id = ?",
                (record_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"客户记录 {record_id} 不存在")
        return dict(row)

    def add_record(
        self, version_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        self.get_version(version_id)
        code = str(payload.get("customer_code") or "").strip()
        name = str(payload.get("customer_name") or "").strip()
        if not code or not name:
            raise ValueError("客户编码和客户名称为必填项")

        def text(key: str) -> str:
            value = payload.get(key)
            return "" if value is None else str(value).strip()

        def integer(key: str) -> int | None:
            value = payload.get(key)
            if value is None or value == "":
                return None
            try:
                return int(float(value))
            except (TypeError, ValueError):
                return None

        with self._connection() as connection:
            max_row = connection.execute(
                "SELECT COALESCE(MAX(row_no), 0) AS row_no FROM customer_records "
                "WHERE version_id = ?",
                (version_id,),
            ).fetchone()
            cursor = connection.execute(
                """
                INSERT INTO customer_records (
                    version_id, row_no, customer_code, customer_name,
                    district, market_dept, manager_name, tier_text,
                    tier_value, business_type, earned_points, used_points,
                    expired_points, available_points, expiring_points,
                    anomaly_reasons, review_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '正常')
                """,
                (
                    version_id,
                    int(max_row["row_no"] or 0) + 1,
                    code,
                    name,
                    text("district"),
                    text("market_dept"),
                    text("manager_name"),
                    text("tier_text"),
                    integer("tier_value"),
                    text("business_type"),
                    integer("earned_points"),
                    integer("used_points"),
                    integer("expired_points"),
                    integer("available_points"),
                    integer("expiring_points"),
                ),
            )
            record_id = int(cursor.lastrowid)
            self._refresh_stats(connection, version_id)
        return {
            "record": self.get_record(record_id),
            "version": self.get_version(version_id),
        }

    # ---------- review ----------

    def review_record(self, record_id: int, action: str) -> dict[str, Any]:
        if action not in ("clear", "restore"):
            raise ReviewError("不支持的操作类型")

        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT id, version_id, anomaly_reasons
                FROM customer_records WHERE id = ?
                """,
                (record_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"客户记录 {record_id} 不存在")
            if not row["anomaly_reasons"]:
                raise ReviewError("该记录没有异常标记，无需审核")

            if action == "clear":
                connection.execute(
                    """
                    UPDATE customer_records
                    SET review_status = '正常', anomaly_cleared = 1, reviewed_at = ?
                    WHERE id = ?
                    """,
                    (_now(), record_id),
                )
            else:
                connection.execute(
                    """
                    UPDATE customer_records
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
                FROM customer_records WHERE id IN ({placeholders})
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
                        UPDATE customer_records
                        SET review_status = '正常', anomaly_cleared = 1,
                            reviewed_at = ?
                        WHERE id = ?
                        """,
                        [(now, record_id) for record_id in eligible],
                    )
                else:
                    connection.executemany(
                        """
                        UPDATE customer_records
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
                SELECT DISTINCT version_id FROM customer_records
                WHERE id IN ({placeholders})
                """,
                ids,
            ).fetchall()
            cursor = connection.execute(
                f"DELETE FROM customer_records WHERE id IN ({placeholders})",
                ids,
            )
            for row in rows:
                self._refresh_stats(connection, int(row["version_id"]))
        return {"deleted": cursor.rowcount}

    def _refresh_stats(self, connection: sqlite3.Connection, version_id: int) -> None:
        connection.execute(
            """
            UPDATE customer_versions SET
                total_rows = (
                    SELECT COUNT(*) FROM customer_records
                    WHERE version_id = :version_id
                ),
                normal_rows = (
                    SELECT COUNT(*) FROM customer_records
                    WHERE version_id = :version_id
                      AND review_status = '正常'
                ),
                pending_rows = (
                    SELECT COUNT(*) FROM customer_records
                    WHERE version_id = :version_id
                      AND review_status = '待审核'
                ),
                cleared_rows = (
                    SELECT COUNT(*) FROM customer_records
                    WHERE version_id = :version_id
                      AND anomaly_cleared = 1
                ),
                district_count = (
                    SELECT COUNT(DISTINCT district) FROM customer_records
                    WHERE version_id = :version_id AND district <> ''
                )
            WHERE id = :version_id
            """,
            {"version_id": version_id},
        )

    # ---------- summary ----------

    def get_summary(self, version_id: int) -> dict[str, Any]:
        version = self.get_version(version_id)
        with self._connection() as connection:
            districts = connection.execute(
                """
                SELECT district AS name, COUNT(*) AS count
                FROM customer_records
                WHERE version_id = ? AND district <> ''
                GROUP BY district
                ORDER BY count DESC, district ASC
                """,
                (version_id,),
            ).fetchall()
            tiers = connection.execute(
                """
                SELECT tier_text AS name, tier_value, COUNT(*) AS count
                FROM customer_records
                WHERE version_id = ? AND tier_text <> ''
                GROUP BY tier_text, tier_value
                ORDER BY (tier_value IS NULL) ASC, tier_value ASC
                """,
                (version_id,),
            ).fetchall()
            business_types = connection.execute(
                """
                SELECT business_type AS name, COUNT(*) AS count
                FROM customer_records
                WHERE version_id = ? AND business_type <> ''
                GROUP BY business_type
                ORDER BY count DESC, business_type ASC
                """,
                (version_id,),
            ).fetchall()
            manager_count = connection.execute(
                """
                SELECT COUNT(DISTINCT manager_name) AS count
                FROM customer_records
                WHERE version_id = ? AND manager_name <> ''
                """,
                (version_id,),
            ).fetchone()["count"]
            pending_reasons = connection.execute(
                """
                SELECT anomaly_reasons FROM customer_records
                WHERE version_id = ? AND review_status = '待审核'
                """,
                (version_id,),
            ).fetchall()
            combos = connection.execute(
                """
                SELECT district, business_type, tier_text, COUNT(*) AS count
                FROM customer_records
                WHERE version_id = ?
                GROUP BY district, business_type, tier_text
                ORDER BY count DESC, district ASC
                """,
                (version_id,),
            ).fetchall()
            ranges = self._point_ranges(connection, version_id)
            points_rows = connection.execute(
                "SELECT available_points FROM customer_records WHERE version_id = ?",
                (version_id,),
            ).fetchall()
            points_totals = connection.execute(
                """
                SELECT
                    COALESCE(SUM(earned_points), 0) AS earned_total,
                    COALESCE(SUM(available_points), 0) AS available_total,
                    COALESCE(SUM(
                        CASE WHEN COALESCE(available_points, 0) > 0
                             THEN 1 ELSE 0 END
                    ), 0) AS credit_customer_count
                FROM customer_records WHERE version_id = ?
                """,
                (version_id,),
            ).fetchone()
            archive_row = None
            table_names = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            if "archive_versions" in table_names:
                if "version_dependencies" in table_names:
                    archive_row = connection.execute(
                        """
                        SELECT a.total_rows, a.version_key
                        FROM version_dependencies d
                        JOIN archive_versions a ON a.id = d.upstream_id
                        WHERE d.downstream_table = 'customer_versions'
                          AND d.downstream_id = ?
                          AND d.upstream_table = 'archive_versions'
                        ORDER BY d.id DESC
                        LIMIT 1
                        """,
                        (version_id,),
                    ).fetchone()
                cycle_id = version.get("cycle_id")
                if archive_row is None and cycle_id is not None:
                    archive_columns = {
                        row["name"]
                        for row in connection.execute(
                            "PRAGMA table_info(archive_versions)"
                        ).fetchall()
                    }
                    if "cycle_id" in archive_columns:
                        archive_row = connection.execute(
                            """
                            SELECT total_rows, version_key
                            FROM archive_versions
                            WHERE cycle_id = ?
                            ORDER BY uploaded_at DESC, id DESC
                            LIMIT 1
                            """,
                            (int(cycle_id),),
                        ).fetchone()
                if archive_row is None:
                    archive_row = connection.execute(
                        """
                        SELECT total_rows, version_key
                        FROM archive_versions
                        ORDER BY version_key DESC, id DESC
                        LIMIT 1
                        """
                    ).fetchone()

        tier_counter: Counter[int] = Counter()
        if ranges:
            boundaries = [item["lower"] for item in ranges]
            for row in points_rows:
                value = row["available_points"]
                if value is None:
                    continue
                index = bisect_right(boundaries, int(value)) - 1
                index = min(max(index, 0), len(ranges) - 1)
                tier_counter[int(ranges[index]["seq"])] += 1

        reason_counter: Counter[str] = Counter()
        for row in pending_reasons:
            for reason in str(row["anomaly_reasons"]).split("；"):
                reason = reason.strip()
                if reason:
                    reason_counter[reason] += 1

        point_ranges = []
        for item in ranges:
            upper = item["upper"]
            point_ranges.append(
                {
                    "seq": item["seq"],
                    "lower": item["lower"],
                    "upper": upper,
                    "label": (
                        f"{item['lower']}以上"
                        if upper is None
                        else f"{item['lower']}-{upper}"
                    ),
                    "count": tier_counter.get(int(item["seq"]), 0),
                }
            )

        return {
            **version,
            "manager_count": int(manager_count),
            "earned_points_total": int(points_totals["earned_total"] or 0),
            "available_points_total": int(
                points_totals["available_total"] or 0
            ),
            "credit_customer_count": int(
                points_totals["credit_customer_count"] or 0
            ),
            "archive_total_rows": (
                int(archive_row["total_rows"])
                if archive_row is not None
                else None
            ),
            "archive_version_key": (
                str(archive_row["version_key"])
                if archive_row is not None
                else None
            ),
            "districts": [dict(row) for row in districts],
            "tiers": [dict(row) for row in tiers],
            "business_types": [dict(row) for row in business_types],
            "filter_options": [dict(row) for row in combos],
            "point_ranges": point_ranges,
            "reason_counts": [
                {"reason": reason, "count": count}
                for reason, count in reason_counter.most_common()
            ],
        }
