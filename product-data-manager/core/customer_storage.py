from __future__ import annotations

import os
import sqlite3
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .customer_cleaner import CustomerCleanResult
from .storage import (
    DEFAULT_DB_PATH,
    NotFoundError,
    ReviewError,
    VersionExistsError,
    _escape_like,
    _now,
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
        district: str = "",
        tier_text: str = "",
        business_type: str = "",
        status: str = "all",
        sort: str = "row_no",
        order: str = "asc",
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        self.get_version(version_id)

        where = ["version_id = ?"]
        params: list[Any] = [version_id]

        if search.strip():
            keyword = f"%{_escape_like(search.strip())}%"
            where.append(
                """(
                    customer_code LIKE ? ESCAPE '\\'
                    OR customer_name LIKE ? ESCAPE '\\'
                    OR district LIKE ? ESCAPE '\\'
                    OR market_dept LIKE ? ESCAPE '\\'
                    OR manager_name LIKE ? ESCAPE '\\'
                )"""
            )
            params.extend([keyword] * 5)

        if district.strip():
            where.append("district = ?")
            params.append(district.strip())
        if tier_text.strip():
            where.append("tier_text = ?")
            params.append(tier_text.strip())
        if business_type.strip():
            where.append("business_type = ?")
            params.append(business_type.strip())

        status_clause = _STATUS_CLAUSES.get(status)
        if status_clause:
            where.append(status_clause)

        sort_column = _SORT_COLUMNS.get(sort, "row_no")
        direction = "DESC" if order.lower() == "desc" else "ASC"
        if sort_column.endswith("_points") or sort_column == "tier_value":
            order_by = f"({sort_column} IS NULL) ASC, {sort_column} {direction}"
        else:
            order_by = f"{sort_column} {direction}"

        where_sql = " AND ".join(where)
        page = max(1, page)
        page_size = min(max(1, page_size), 500)
        offset = (page - 1) * page_size

        with self._connection() as connection:
            total = connection.execute(
                f"SELECT COUNT(*) AS total FROM customer_records WHERE {where_sql}",
                params,
            ).fetchone()["total"]
            rows = connection.execute(
                f"""
                SELECT {_CUSTOMER_RECORD_COLUMNS}
                FROM customer_records
                WHERE {where_sql}
                ORDER BY {order_by}, id ASC
                LIMIT ? OFFSET ?
                """,
                [*params, page_size, offset],
            ).fetchall()

        return {
            "items": [dict(row) for row in rows],
            "total": int(total),
            "page": page,
            "page_size": page_size,
        }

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
        return [dict(row) for row in rows]

    def get_record(self, record_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                f"SELECT {_CUSTOMER_RECORD_COLUMNS} FROM customer_records WHERE id = ?",
                (record_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"客户记录 {record_id} 不存在")
        return dict(row)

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

        reason_counter: Counter[str] = Counter()
        for row in pending_reasons:
            for reason in str(row["anomaly_reasons"]).split("；"):
                reason = reason.strip()
                if reason:
                    reason_counter[reason] += 1

        return {
            **version,
            "manager_count": int(manager_count),
            "districts": [dict(row) for row in districts],
            "tiers": [dict(row) for row in tiers],
            "business_types": [dict(row) for row in business_types],
            "reason_counts": [
                {"reason": reason, "count": count}
                for reason, count in reason_counter.most_common()
            ],
        }
