from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator

from .storage import DEFAULT_DB_PATH, NotFoundError, _now

DEFAULT_PLAN_DATE = "2026-11-30"
DEFAULT_BOUNDARIES: tuple[int, ...] = (
    0,
    10,
    100,
    300,
    500,
    1000,
    2000,
    2500,
    3000,
    5000,
)
POINT_RANGE_METRIC = "available_points"
MAX_BOUNDARIES = 100


class PointRangeError(Exception):
    """积分区间方案校验失败。"""


class PointRangeConflictError(Exception):
    """方案已被其他页面更新。"""


class PointRangeUnchangedError(Exception):
    """新方案与当前方案一致。"""


_SCHEMA = """
CREATE TABLE IF NOT EXISTS point_range_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_date TEXT NOT NULL UNIQUE,
    revision INTEGER NOT NULL DEFAULT 1,
    metric TEXT NOT NULL DEFAULT 'available_points',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS point_range_boundaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    ordinal INTEGER NOT NULL,
    value INTEGER NOT NULL,
    FOREIGN KEY (version_id) REFERENCES point_range_versions(id) ON DELETE CASCADE,
    UNIQUE (version_id, ordinal),
    UNIQUE (version_id, value)
);
"""


def today_text() -> str:
    return date.today().isoformat()


def normalize_plan_date(value: str | None) -> str:
    if value is None:
        return today_text()
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except (TypeError, ValueError) as exc:
        raise PointRangeError("方案日期格式必须为 YYYY-MM-DD") from exc
    return value

def validate_boundaries(
    boundaries: list[int] | tuple[int, ...],
) -> list[int]:
    if not isinstance(boundaries, (list, tuple)):
        raise PointRangeError("分界点必须为整数列表")
    values = list(boundaries)
    if not values:
        raise PointRangeError("至少保留一个积分区间")
    if len(values) > MAX_BOUNDARIES:
        raise PointRangeError(f"积分区间数量不能超过 {MAX_BOUNDARIES} 个")
    for value in values:
        if isinstance(value, bool) or not isinstance(value, int):
            raise PointRangeError("分界点必须为整数")
        if value < 0:
            raise PointRangeError("分界点不能小于 0")
    if values[0] != 0:
        raise PointRangeError("第一个分界点必须为 0")
    for previous, current in zip(values, values[1:]):
        if current <= previous:
            raise PointRangeError("分界点必须严格递增，不能重复")
    return values


def ranges_from_boundaries(
    boundaries: list[int],
) -> list[dict[str, int | None]]:
    ranges: list[dict[str, int | None]] = []
    for index, lower in enumerate(boundaries):
        upper = boundaries[index + 1] if index + 1 < len(boundaries) else None
        ranges.append({"seq": index + 1, "lower": lower, "upper": upper})
    return ranges


class PointRangeStorage:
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
            total = connection.execute(
                "SELECT COUNT(*) AS total FROM point_range_versions"
            ).fetchone()["total"]
            if total == 0:
                seed_time = f"{DEFAULT_PLAN_DATE} 00:00:00"
                self._insert_version(
                    connection,
                    plan_date=DEFAULT_PLAN_DATE,
                    boundaries=list(DEFAULT_BOUNDARIES),
                    created_at=seed_time,
                    updated_at=seed_time,
                )

    def _insert_version(
        self,
        connection: sqlite3.Connection,
        *,
        plan_date: str,
        boundaries: list[int],
        created_at: str,
        updated_at: str,
    ) -> int:
        cursor = connection.execute(
            """
            INSERT INTO point_range_versions (
                plan_date, revision, metric, created_at, updated_at
            ) VALUES (?, 1, ?, ?, ?)
            """,
            (plan_date, POINT_RANGE_METRIC, created_at, updated_at),
        )
        version_id = int(cursor.lastrowid)
        connection.executemany(
            """
            INSERT INTO point_range_boundaries (version_id, ordinal, value)
            VALUES (?, ?, ?)
            """,
            [
                (version_id, index, value)
                for index, value in enumerate(boundaries)
            ],
        )
        return version_id

    def _boundaries(
        self, connection: sqlite3.Connection, version_id: int
    ) -> list[int]:
        rows = connection.execute(
            """
            SELECT value FROM point_range_boundaries
            WHERE version_id = ?
            ORDER BY ordinal
            """,
            (version_id,),
        ).fetchall()
        return [int(row["value"]) for row in rows]

    def _version_dict(
        self, connection: sqlite3.Connection, row: sqlite3.Row
    ) -> dict[str, Any]:
        boundaries = self._boundaries(connection, int(row["id"]))
        data = dict(row)
        data["boundaries"] = boundaries
        data["ranges"] = ranges_from_boundaries(boundaries)
        data["segment_count"] = len(boundaries)
        return data

    def _latest_row(
        self, connection: sqlite3.Connection
    ) -> sqlite3.Row | None:
        return connection.execute(
            """
            SELECT * FROM point_range_versions
            ORDER BY plan_date DESC
            LIMIT 1
            """
        ).fetchone()

    def _row_by_date(
        self, connection: sqlite3.Connection, plan_date: str
    ) -> sqlite3.Row | None:
        return connection.execute(
            "SELECT * FROM point_range_versions WHERE plan_date = ?",
            (plan_date,),
        ).fetchone()

    def list_versions(self) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM point_range_versions
                ORDER BY plan_date DESC
                """
            ).fetchall()
            return [self._version_dict(connection, row) for row in rows]

    def get_version(self, version_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM point_range_versions WHERE id = ?",
                (version_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"积分区间方案 {version_id} 不存在")
            return self._version_dict(connection, row)

    def get_current(self, plan_date: str | None = None) -> dict[str, Any] | None:
        target_date = normalize_plan_date(plan_date)
        with self._connection() as connection:
            row = self._row_by_date(connection, target_date)
            if row is None:
                row = self._latest_row(connection)
            if row is None:
                return None
            return self._version_dict(connection, row)

    def save_version(
        self,
        boundaries: list[int] | tuple[int, ...],
        *,
        base_version_id: int | None = None,
        base_revision: int | None = None,
        plan_date: str | None = None,
    ) -> dict[str, Any]:
        values = validate_boundaries(boundaries)
        target_date = normalize_plan_date(plan_date)
        now = _now()

        try:
            with self._connection() as connection:
                latest = self._latest_row(connection)
                if latest is not None and target_date < latest["plan_date"]:
                    raise PointRangeError(
                        "系统日期早于最新方案日期，无法保存，请检查系统时间"
                    )

                today_row = self._row_by_date(connection, target_date)
                target = today_row or latest
                if target is not None:
                    if (
                        base_version_id is not None
                        and base_version_id != int(target["id"])
                    ):
                        raise PointRangeConflictError(
                            "方案已被其他页面更新，请刷新后重试"
                        )
                    if (
                        base_revision is not None
                        and base_revision != int(target["revision"])
                    ):
                        raise PointRangeConflictError(
                            "方案已被其他页面更新，请刷新后重试"
                        )
                    target_boundaries = self._boundaries(
                        connection, int(target["id"])
                    )
                    if values == target_boundaries:
                        raise PointRangeUnchangedError(
                            "与当前方案一致，无需保存"
                        )

                if today_row is not None:
                    version_id = int(today_row["id"])
                    cursor = connection.execute(
                        """
                        UPDATE point_range_versions
                        SET revision = revision + 1, updated_at = ?
                        WHERE id = ? AND revision = ?
                        """,
                        (now, version_id, int(today_row["revision"])),
                    )
                    if cursor.rowcount == 0:
                        raise PointRangeConflictError(
                            "方案已被其他页面更新，请刷新后重试"
                        )
                    connection.execute(
                        "DELETE FROM point_range_boundaries WHERE version_id = ?",
                        (version_id,),
                    )
                    connection.executemany(
                        """
                        INSERT INTO point_range_boundaries (
                            version_id, ordinal, value
                        ) VALUES (?, ?, ?)
                        """,
                        [
                            (version_id, index, value)
                            for index, value in enumerate(values)
                        ],
                    )
                else:
                    version_id = self._insert_version(
                        connection,
                        plan_date=target_date,
                        boundaries=values,
                        created_at=now,
                        updated_at=now,
                    )
        except sqlite3.IntegrityError as exc:
            raise PointRangeConflictError(
                "方案已被其他页面更新，请刷新后重试"
            ) from exc

        return self.get_version(version_id)
