from __future__ import annotations

import os
import sqlite3
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .archive_cleaner import ArchiveCleanResult
from .filtering import normalize_filter_values
from .storage import (
    DEFAULT_DB_PATH,
    NotFoundError,
    ReviewError,
    VersionExistsError,
    _escape_like,
    _now,
    _values,
)

_ARCHIVE_RECORD_COLUMNS = """
    id, version_id, row_no, license_no, customer_name, customer_code,
    tier_text, tier_value, order_cycle, order_week, terminal_level,
    terminal_category, business_type, market_type, market_subtype,
    market_dept, business_status, is_cloud_pos, business_district,
    national_market_type, national_urban_rural_code,
    national_business_type, national_business_subtype,
    national_business_district, is_national_collection_point,
    gis_lng, gis_lat, anomaly_reasons, review_status, anomaly_cleared,
    reviewed_at
"""

_SORT_COLUMNS = {
    "row_no": "row_no",
    "license_no": "license_no",
    "customer_name": "customer_name",
    "customer_code": "customer_code",
    "tier_value": "tier_value",
    "order_cycle": "order_cycle",
    "order_week": "order_week",
    "terminal_level": "terminal_level",
    "terminal_category": "terminal_category",
    "business_type": "business_type",
    "market_type": "market_type",
    "market_subtype": "market_subtype",
    "market_dept": "market_dept",
    "business_status": "business_status",
    "is_cloud_pos": "is_cloud_pos",
    "business_district": "business_district",
    "review_status": "review_status",
}

_STATUS_CLAUSES = {
    "normal": "review_status = '正常'",
    "pending": "review_status = '待审核'",
    "cleared": "anomaly_cleared = 1",
}

_FILTER_COLUMNS = {
    "row_no",
    "license_no",
    "customer_name",
    "customer_code",
    "tier_text",
    "tier_value",
    "order_cycle",
    "order_week",
    "terminal_level",
    "terminal_category",
    "business_type",
    "market_type",
    "market_subtype",
    "market_dept",
    "business_status",
    "is_cloud_pos",
    "business_district",
    "national_market_type",
    "national_urban_rural_code",
    "national_business_type",
    "national_business_subtype",
    "national_business_district",
    "is_national_collection_point",
    "gis_lng",
    "gis_lat",
    "review_status",
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS archive_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_key TEXT NOT NULL UNIQUE,
    source_filename TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    total_rows INTEGER NOT NULL,
    normal_rows INTEGER NOT NULL,
    pending_rows INTEGER NOT NULL,
    cleared_rows INTEGER NOT NULL,
    market_dept_count INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS archive_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    row_no INTEGER NOT NULL,
    license_no TEXT NOT NULL DEFAULT '',
    customer_name TEXT NOT NULL DEFAULT '',
    customer_code TEXT NOT NULL DEFAULT '',
    tier_text TEXT NOT NULL DEFAULT '',
    tier_value INTEGER,
    order_cycle TEXT NOT NULL DEFAULT '',
    order_week TEXT NOT NULL DEFAULT '',
    terminal_level TEXT NOT NULL DEFAULT '',
    terminal_category TEXT NOT NULL DEFAULT '',
    business_type TEXT NOT NULL DEFAULT '',
    market_type TEXT NOT NULL DEFAULT '',
    market_subtype TEXT NOT NULL DEFAULT '',
    market_dept TEXT NOT NULL DEFAULT '',
    business_status TEXT NOT NULL DEFAULT '',
    is_cloud_pos TEXT NOT NULL DEFAULT '',
    business_district TEXT NOT NULL DEFAULT '',
    national_market_type TEXT NOT NULL DEFAULT '',
    national_urban_rural_code TEXT NOT NULL DEFAULT '',
    national_business_type TEXT NOT NULL DEFAULT '',
    national_business_subtype TEXT NOT NULL DEFAULT '',
    national_business_district TEXT NOT NULL DEFAULT '',
    is_national_collection_point TEXT NOT NULL DEFAULT '',
    gis_lng TEXT NOT NULL DEFAULT '',
    gis_lat TEXT NOT NULL DEFAULT '',
    anomaly_reasons TEXT NOT NULL DEFAULT '',
    review_status TEXT NOT NULL DEFAULT '正常',
    anomaly_cleared INTEGER NOT NULL DEFAULT 0,
    reviewed_at TEXT,
    FOREIGN KEY (version_id) REFERENCES archive_versions(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_archive_records_version
    ON archive_records(version_id);
CREATE INDEX IF NOT EXISTS idx_archive_records_version_license
    ON archive_records(version_id, license_no);
CREATE INDEX IF NOT EXISTS idx_archive_records_version_code
    ON archive_records(version_id, customer_code);
CREATE INDEX IF NOT EXISTS idx_archive_records_version_status
    ON archive_records(version_id, review_status);
CREATE INDEX IF NOT EXISTS idx_archive_records_version_dept
    ON archive_records(version_id, market_dept);
"""


class ArchiveStorage:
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
                    "SELECT id FROM archive_versions"
                ).fetchall()
            ]
            for version_id in version_ids:
                self._refresh_stats(connection, version_id)

    # ---------- versions ----------

    def version_exists(self, version_key: str) -> bool:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM archive_versions WHERE version_key = ?",
                (version_key,),
            ).fetchone()
            return row is not None

    def create_version(self, result: ArchiveCleanResult) -> dict[str, Any]:
        total = result.total_rows
        pending = result.pending_rows
        normal = total - pending
        try:
            with self._connection() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO archive_versions (
                        version_key, source_filename, uploaded_at,
                        total_rows, normal_rows, pending_rows,
                        cleared_rows, market_dept_count
                    ) VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                    """,
                    (
                        result.version_key,
                        result.source_filename,
                        _now(),
                        total,
                        normal,
                        pending,
                        result.market_dept_count,
                    ),
                )
                version_id = int(cursor.lastrowid)
                connection.executemany(
                    """
                    INSERT INTO archive_records (
                        version_id, row_no, license_no, customer_name,
                        customer_code, tier_text, tier_value, order_cycle,
                        order_week, terminal_level, terminal_category,
                        business_type, market_type, market_subtype,
                        market_dept, business_status, is_cloud_pos,
                        business_district, national_market_type,
                        national_urban_rural_code, national_business_type,
                        national_business_subtype, national_business_district,
                        is_national_collection_point, gis_lng, gis_lat,
                        anomaly_reasons, review_status
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    """,
                    [
                        (
                            version_id,
                            row.row_no,
                            row.license_no,
                            row.customer_name,
                            row.customer_code,
                            row.tier_text,
                            row.tier_value,
                            row.order_cycle,
                            row.order_week,
                            row.terminal_level,
                            row.terminal_category,
                            row.business_type,
                            row.market_type,
                            row.market_subtype,
                            row.market_dept,
                            row.business_status,
                            row.is_cloud_pos,
                            row.business_district,
                            row.national_market_type,
                            row.national_urban_rural_code,
                            row.national_business_type,
                            row.national_business_subtype,
                            row.national_business_district,
                            row.is_national_collection_point,
                            row.gis_lng,
                            row.gis_lat,
                            row.anomaly_reasons,
                            row.review_status,
                        )
                        for row in result.rows
                    ],
                )
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc).upper():
                raise VersionExistsError(
                    f"客户档案版本 {result.version_key} 已存在，请勿重复上传"
                ) from exc
            raise
        return self.get_version(version_id)

    def list_versions(self) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM archive_versions ORDER BY version_key DESC"
            ).fetchall()
            return [dict(row) for row in rows]

    def get_version(self, version_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM archive_versions WHERE id = ?",
                (version_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"客户档案版本 {version_id} 不存在")
        return dict(row)

    def delete_version(self, version_id: int) -> None:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM archive_versions WHERE id = ?",
                (version_id,),
            )
            if cursor.rowcount == 0:
                raise NotFoundError(f"客户档案版本 {version_id} 不存在")

    # ---------- records ----------

    def query_records(
        self,
        version_id: int,
        *,
        search: str = "",
        market_dept: Any = "",
        business_type: Any = "",
        terminal_category: Any = "",
        business_district: Any = "",
        status: Any = "all",
        filters: dict[str, Any] | None = None,
        sort: str = "row_no",
        order: str = "asc",
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        self.get_version(version_id)

        extra = dict(filters or {})
        where = ["version_id = ?"]
        params: list[Any] = [version_id]

        if search.strip():
            keyword = f"%{_escape_like(search.strip())}%"
            where.append(
                """(
                    license_no LIKE ? ESCAPE '\\'
                    OR customer_name LIKE ? ESCAPE '\\'
                    OR customer_code LIKE ? ESCAPE '\\'
                    OR market_dept LIKE ? ESCAPE '\\'
                    OR business_type LIKE ? ESCAPE '\\'
                    OR terminal_category LIKE ? ESCAPE '\\'
                )"""
            )
            params.extend([keyword] * 6)

        handled = {
            "market_dept",
            "business_type",
            "terminal_category",
            "business_district",
            "status",
        }
        for column, value in (
            ("market_dept", extra.get("market_dept", market_dept)),
            ("business_type", extra.get("business_type", business_type)),
            (
                "terminal_category",
                extra.get("terminal_category", terminal_category),
            ),
            (
                "business_district",
                extra.get("business_district", business_district),
            ),
        ):
            values = _values(value)
            if values:
                where.append(
                    f"{column} IN ({','.join('?' for _ in values)})"
                )
                params.extend(values)

        for column, value in extra.items():
            if column in handled or column not in _FILTER_COLUMNS:
                continue
            values = normalize_filter_values(value)
            if values:
                where.append(
                    f"{column} IN ({','.join('?' for _ in values)})"
                )
                params.extend(values)

        statuses = _values(extra.get("status", status))
        if statuses and "all" not in statuses:
            clauses = [
                _STATUS_CLAUSES[item]
                for item in statuses
                if item in _STATUS_CLAUSES
            ]
            if clauses:
                where.append("(" + " OR ".join(clauses) + ")")

        sort_column = _SORT_COLUMNS.get(sort, "row_no")
        direction = "DESC" if order.lower() == "desc" else "ASC"
        if sort_column == "tier_value":
            order_by = f"({sort_column} IS NULL) ASC, {sort_column} {direction}"
        else:
            order_by = f"{sort_column} {direction}"

        where_sql = " AND ".join(where)
        page = max(1, page)
        page_size = min(max(1, page_size), 500)
        offset = (page - 1) * page_size

        with self._connection() as connection:
            total = connection.execute(
                f"SELECT COUNT(*) AS total FROM archive_records WHERE {where_sql}",
                params,
            ).fetchone()["total"]
            rows = connection.execute(
                f"""
                SELECT {_ARCHIVE_RECORD_COLUMNS}
                FROM archive_records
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
                SELECT {_ARCHIVE_RECORD_COLUMNS}
                FROM archive_records
                WHERE version_id = ?
                ORDER BY row_no ASC, id ASC
                """,
                (version_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_record(self, record_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                f"SELECT {_ARCHIVE_RECORD_COLUMNS} FROM archive_records WHERE id = ?",
                (record_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"客户档案记录 {record_id} 不存在")
        return dict(row)

    def add_record(
        self, version_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        self.get_version(version_id)
        name = str(payload.get("customer_name") or "").strip()
        if not name:
            raise ValueError("客户名称为必填项")

        def text(key: str) -> str:
            value = payload.get(key)
            return "" if value is None else str(value).strip()

        tier_value = payload.get("tier_value")
        if tier_value is None or tier_value == "":
            parsed_tier = None
        else:
            try:
                parsed_tier = int(float(tier_value))
            except (TypeError, ValueError):
                parsed_tier = None

        columns = [
            "license_no",
            "customer_name",
            "customer_code",
            "tier_text",
            "tier_value",
            "order_cycle",
            "order_week",
            "terminal_level",
            "terminal_category",
            "business_type",
            "market_type",
            "market_subtype",
            "market_dept",
            "business_status",
            "is_cloud_pos",
            "business_district",
            "national_market_type",
            "national_urban_rural_code",
            "national_business_type",
            "national_business_subtype",
            "national_business_district",
            "is_national_collection_point",
            "gis_lng",
            "gis_lat",
        ]
        values = []
        for column in columns:
            if column == "tier_value":
                values.append(parsed_tier)
            else:
                values.append(text(column))
        with self._connection() as connection:
            max_row = connection.execute(
                "SELECT COALESCE(MAX(row_no), 0) AS row_no FROM archive_records "
                "WHERE version_id = ?",
                (version_id,),
            ).fetchone()
            placeholders = ", ".join("?" for _ in columns)
            cursor = connection.execute(
                f"""
                INSERT INTO archive_records (
                    version_id, row_no, {", ".join(columns)},
                    anomaly_reasons, review_status
                ) VALUES (?, ?, {placeholders}, '', '正常')
                """,
                (version_id, int(max_row["row_no"] or 0) + 1, *values),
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
                FROM archive_records WHERE id = ?
                """,
                (record_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"客户档案记录 {record_id} 不存在")
            if not row["anomaly_reasons"]:
                raise ReviewError("该记录没有异常标记，无需审核")

            if action == "clear":
                connection.execute(
                    """
                    UPDATE archive_records
                    SET review_status = '正常', anomaly_cleared = 1, reviewed_at = ?
                    WHERE id = ?
                    """,
                    (_now(), record_id),
                )
            else:
                connection.execute(
                    """
                    UPDATE archive_records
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
                FROM archive_records WHERE id IN ({placeholders})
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
                        UPDATE archive_records
                        SET review_status = '正常', anomaly_cleared = 1,
                            reviewed_at = ?
                        WHERE id = ?
                        """,
                        [(now, record_id) for record_id in eligible],
                    )
                else:
                    connection.executemany(
                        """
                        UPDATE archive_records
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
                SELECT DISTINCT version_id FROM archive_records
                WHERE id IN ({placeholders})
                """,
                ids,
            ).fetchall()
            cursor = connection.execute(
                f"DELETE FROM archive_records WHERE id IN ({placeholders})",
                ids,
            )
            for row in rows:
                self._refresh_stats(connection, int(row["version_id"]))
        return {"deleted": cursor.rowcount}

    def _refresh_stats(self, connection: sqlite3.Connection, version_id: int) -> None:
        connection.execute(
            """
            UPDATE archive_versions SET
                total_rows = (
                    SELECT COUNT(*) FROM archive_records
                    WHERE version_id = :version_id
                ),
                normal_rows = (
                    SELECT COUNT(*) FROM archive_records
                    WHERE version_id = :version_id
                      AND review_status = '正常'
                ),
                pending_rows = (
                    SELECT COUNT(*) FROM archive_records
                    WHERE version_id = :version_id
                      AND review_status = '待审核'
                ),
                cleared_rows = (
                    SELECT COUNT(*) FROM archive_records
                    WHERE version_id = :version_id
                      AND anomaly_cleared = 1
                ),
                market_dept_count = (
                    SELECT COUNT(DISTINCT market_dept) FROM archive_records
                    WHERE version_id = :version_id AND market_dept <> ''
                )
            WHERE id = :version_id
            """,
            {"version_id": version_id},
        )

    # ---------- summary ----------

    def get_summary(self, version_id: int) -> dict[str, Any]:
        version = self.get_version(version_id)
        with self._connection() as connection:
            market_depts = connection.execute(
                """
                SELECT market_dept AS name, COUNT(*) AS count
                FROM archive_records
                WHERE version_id = ? AND market_dept <> ''
                GROUP BY market_dept
                ORDER BY count DESC, market_dept ASC
                """,
                (version_id,),
            ).fetchall()
            business_types = connection.execute(
                """
                SELECT business_type AS name, COUNT(*) AS count
                FROM archive_records
                WHERE version_id = ? AND business_type <> ''
                GROUP BY business_type
                ORDER BY count DESC, business_type ASC
                """,
                (version_id,),
            ).fetchall()
            terminal_categories = connection.execute(
                """
                SELECT terminal_category AS name, COUNT(*) AS count
                FROM archive_records
                WHERE version_id = ? AND terminal_category <> ''
                GROUP BY terminal_category
                ORDER BY count DESC, terminal_category ASC
                """,
                (version_id,),
            ).fetchall()
            business_districts = connection.execute(
                """
                SELECT business_district AS name, COUNT(*) AS count
                FROM archive_records
                WHERE version_id = ? AND business_district <> ''
                GROUP BY business_district
                ORDER BY count DESC, business_district ASC
                """,
                (version_id,),
            ).fetchall()
            cloud_pos_count = connection.execute(
                """
                SELECT COUNT(*) AS count FROM archive_records
                WHERE version_id = ? AND is_cloud_pos = '是'
                """,
                (version_id,),
            ).fetchone()["count"]
            national_collection_point_count = connection.execute(
                """
                SELECT COUNT(*) AS count FROM archive_records
                WHERE version_id = ?
                  AND TRIM(is_national_collection_point) = '是'
                """,
                (version_id,),
            ).fetchone()["count"]
            combos = connection.execute(
                """
                SELECT market_dept, business_type, terminal_category,
                       business_district, COUNT(*) AS count
                FROM archive_records
                WHERE version_id = ?
                GROUP BY market_dept, business_type,
                         terminal_category, business_district
                ORDER BY count DESC
                """,
                (version_id,),
            ).fetchall()
            pending_reasons = connection.execute(
                """
                SELECT anomaly_reasons FROM archive_records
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
            "cloud_pos_count": int(cloud_pos_count),
            "national_collection_point_count": int(
                national_collection_point_count
            ),
            "market_depts": [dict(row) for row in market_depts],
            "business_types": [dict(row) for row in business_types],
            "terminal_categories": [dict(row) for row in terminal_categories],
            "business_districts": [dict(row) for row in business_districts],
            "filter_options": [dict(row) for row in combos],
            "reason_counts": [
                {"reason": reason, "count": count}
                for reason, count in reason_counter.most_common()
            ],
        }
