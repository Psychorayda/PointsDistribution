from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

from .storage import DEFAULT_DB_PATH, NotFoundError, _now


class VersionCenterError(Exception):
    """版本中心操作校验失败。"""


class VersionDependencyError(VersionCenterError):
    """上游依赖未满足。"""

    def __init__(self, message: str, missing: list[dict[str, Any]]) -> None:
        super().__init__(message)
        self.missing = missing


class CycleNotEmptyError(VersionCenterError):
    """周期内仍有数据版本或下级周期。"""

    def __init__(self, message: str, details: list[dict[str, Any]]) -> None:
        super().__init__(message)
        self.details = details


class VersionReferencedError(VersionCenterError):
    """版本仍被下游引用。"""

    def __init__(self, message: str, references: list[dict[str, Any]]) -> None:
        super().__init__(message)
        self.references = references


# 数据集元信息：table 必须在白名单内，避免动态 SQL 注入。
DATASETS: dict[str, dict[str, str]] = {
    "product": {
        "label": "商品信息",
        "level": "month",
        "table": "versions",
        "date_kind": "timestamp",
        "sort": "uploaded_at",
    },
    "archive": {
        "label": "客户档案",
        "level": "month",
        "table": "archive_versions",
        "date_kind": "timestamp",
        "sort": "uploaded_at",
    },
    "price": {
        "label": "采集价格",
        "level": "month",
        "table": "price_versions",
        "date_kind": "month",
        "sort": "uploaded_at",
    },
    "product_point": {
        "label": "商品积分",
        "level": "month",
        "table": "product_point_versions",
        "date_kind": "month",
        "sort": "created_at",
    },
    "inventory": {
        "label": "商品库存",
        "level": "week",
        "table": "inventory_versions",
        "date_kind": "date",
        "sort": "uploaded_at",
    },
    "customer": {
        "label": "客户积分",
        "level": "week",
        "table": "customer_versions",
        "date_kind": "timestamp",
        "sort": "uploaded_at",
    },
    "product_point_small": {
        "label": "商品积分小版本",
        "level": "week",
        "table": "product_point_small_versions",
        "date_kind": "date",
        "sort": "version_date",
    },
}

MONTH_DATASETS = [
    "product",
    "archive",
    "price",
    "product_point",
]
WEEK_DATASETS = [
    "inventory",
    "customer",
    "product_point_small",
]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS version_cycles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level TEXT NOT NULL,
    period_key TEXT NOT NULL,
    label TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    parent_id INTEGER,
    point_range_version_id INTEGER,
    description TEXT NOT NULL DEFAULT '',
    remark TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (parent_id) REFERENCES version_cycles(id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_version_cycle_month
    ON version_cycles(period_key) WHERE level = 'month';
CREATE UNIQUE INDEX IF NOT EXISTS idx_version_cycle_week
    ON version_cycles(parent_id, period_key) WHERE level = 'week';
CREATE INDEX IF NOT EXISTS idx_version_cycle_parent
    ON version_cycles(parent_id);

CREATE TABLE IF NOT EXISTS version_dependencies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    downstream_table TEXT NOT NULL,
    downstream_id INTEGER NOT NULL,
    upstream_table TEXT NOT NULL,
    upstream_id INTEGER NOT NULL,
    upstream_label TEXT NOT NULL DEFAULT '',
    upstream_key TEXT NOT NULL DEFAULT '',
    upstream_cycle_label TEXT NOT NULL DEFAULT '',
    gate TEXT NOT NULL DEFAULT 'hard',
    source_deleted INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE (downstream_table, downstream_id, upstream_table, upstream_id)
);

CREATE INDEX IF NOT EXISTS idx_version_dependency_down
    ON version_dependencies(downstream_table, downstream_id);
CREATE INDEX IF NOT EXISTS idx_version_dependency_up
    ON version_dependencies(upstream_table, upstream_id);
"""


def _parse_date(value: Any) -> date | None:
    text = str(value or "").strip()
    if not text:
        return None
    if len(text) >= 14 and text[:14].isdigit():
        try:
            return datetime.strptime(text[:14], "%Y%m%d%H%M%S").date()
        except ValueError:
            return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m", "%Y/%m"):
        try:
            parsed = datetime.strptime(text[:10], fmt)
            return parsed.date()
        except ValueError:
            continue
    return None


def _month_bounds(value: date) -> tuple[date, date]:
    start = value.replace(day=1)
    if start.month == 12:
        next_month = start.replace(year=start.year + 1, month=1)
    else:
        next_month = start.replace(month=start.month + 1)
    return start, next_month - timedelta(days=1)


def _month_key(value: date) -> str:
    return value.strftime("%Y-%m")


def _month_label(value: date) -> str:
    return f"{value.year}年{value.month}月"


def _range_label(start: date, end: date) -> str:
    if start == _month_bounds(start)[0] and end == _month_bounds(start)[1]:
        return _month_label(start)
    if start.year == end.year:
        return f"{start.month}月{start.day}日 ~ {end.month}月{end.day}日"
    return (
        f"{start.year}年{start.month}月{start.day}日 ~ "
        f"{end.year}年{end.month}月{end.day}日"
    )


def _week_bounds(value: date) -> tuple[date, date]:
    start = value - timedelta(days=value.weekday())
    return start, start + timedelta(days=6)


def _week_label(start: date, end: date) -> str:
    return f"{start.strftime('%m-%d')} ~ {end.strftime('%m-%d')}"


class VersionCenterStorage:
    def __init__(self, db_path: str | Path | None = None) -> None:
        configured = db_path or os.environ.get("PDM_DB") or DEFAULT_DB_PATH
        self.db_path = Path(configured)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._migrate_legacy()

    # ---------- infrastructure ----------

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

    def _table_exists(
        self, connection: sqlite3.Connection, table: str
    ) -> bool:
        row = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name = ?",
            (table,),
        ).fetchone()
        return row is not None

    def _init_schema(self) -> None:
        with self._connection() as connection:
            connection.executescript(_SCHEMA)
            self._ensure_cycle_columns(connection)
            for meta in DATASETS.values():
                self._ensure_cycle_column(connection, meta["table"])
        self._migrate_month_period_keys()

    def _ensure_cycle_columns(self, connection: sqlite3.Connection) -> None:
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(version_cycles)"
            ).fetchall()
        }
        for name, ddl in (
            ("description", "TEXT NOT NULL DEFAULT ''"),
            ("remark", "TEXT NOT NULL DEFAULT ''"),
            ("updated_at", "TEXT NOT NULL DEFAULT ''"),
        ):
            if name not in columns:
                connection.execute(
                    f"ALTER TABLE version_cycles ADD COLUMN {name} {ddl}"
                )

    def _migrate_month_period_keys(self) -> None:
        """旧版月度周期用 YYYY-MM 作为 period_key，改为开始日期以支持自定义区间。"""
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT id, period_start FROM version_cycles
                WHERE level = 'month'
                  AND period_key NOT LIKE '____-__-__'
                """
            ).fetchall()
            for row in rows:
                start = _parse_date(row["period_start"])
                if start is None:
                    continue
                connection.execute(
                    "UPDATE version_cycles SET period_key = ? WHERE id = ?",
                    (start.isoformat(), int(row["id"])),
                )

    def _ensure_cycle_column(
        self, connection: sqlite3.Connection, table: str
    ) -> None:
        if not self._table_exists(connection, table):
            return
        columns = {
            row["name"]
            for row in connection.execute(
                f"PRAGMA table_info({table})"
            ).fetchall()
        }
        if "cycle_id" not in columns:
            connection.execute(
                f"ALTER TABLE {table} ADD COLUMN cycle_id INTEGER"
            )
        connection.execute(
            f"CREATE INDEX IF NOT EXISTS idx_{table}_cycle "
            f"ON {table}(cycle_id)"
        )

    def _dataset(self, dataset: str) -> dict[str, str]:
        meta = DATASETS.get(dataset)
        if meta is None:
            raise VersionCenterError(f"未知的数据类型：{dataset}")
        return meta

    # ---------- cycles ----------

    def list_cycles(self, level: str | None = None) -> list[dict[str, Any]]:
        with self._connection() as connection:
            if level:
                rows = connection.execute(
                    """
                    SELECT * FROM version_cycles
                    WHERE level = ?
                    ORDER BY period_start DESC, id DESC
                    """,
                    (level,),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT * FROM version_cycles
                    ORDER BY level ASC, period_start DESC, id DESC
                    """
                ).fetchall()
        return [dict(row) for row in rows]

    def get_cycle(self, cycle_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM version_cycles WHERE id = ?", (cycle_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"版本周期 {cycle_id} 不存在")
        return dict(row)

    def calendar(self, start: str | None, end: str | None) -> dict[str, Any]:
        range_start = _parse_date(start) if start else None
        range_end = _parse_date(end) if end else None
        if range_start is None or range_end is None:
            raise VersionCenterError("日历查询需要有效的起止日期")
        if range_end < range_start:
            raise VersionCenterError("日历结束日期不能早于开始日期")

        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM version_cycles
                WHERE NOT (period_end < ? OR period_start > ?)
                ORDER BY level ASC, period_start ASC, id ASC
                """,
                (range_start.isoformat(), range_end.isoformat()),
            ).fetchall()
            cycles = [dict(row) for row in rows]
            stats: dict[int, dict[str, Any]] = {
                int(cycle["id"]): {
                    "version_count": 0,
                    "pending_rows": 0,
                    "datasets": [],
                }
                for cycle in cycles
            }
            if cycles:
                for dataset, meta in DATASETS.items():
                    if not self._table_exists(connection, meta["table"]):
                        continue
                    columns = {
                        row["name"]
                        for row in connection.execute(
                            f"PRAGMA table_info({meta['table']})"
                        ).fetchall()
                    }
                    pending_expr = (
                        "COALESCE(SUM(pending_rows), 0)"
                        if "pending_rows" in columns
                        else "0"
                    )
                    count_rows = connection.execute(
                        f"""
                        SELECT cycle_id, COUNT(*) AS total,
                               {pending_expr} AS pending
                        FROM {meta['table']}
                        WHERE cycle_id IN (
                            SELECT id FROM version_cycles
                            WHERE NOT (period_end < ? OR period_start > ?)
                        )
                        GROUP BY cycle_id
                        """,
                        (range_start.isoformat(), range_end.isoformat()),
                    ).fetchall()
                    for row in count_rows:
                        cycle_id = int(row["cycle_id"]) if row["cycle_id"] else None
                        if cycle_id is None or cycle_id not in stats:
                            continue
                        total = int(row["total"] or 0)
                        pending = int(row["pending"] or 0)
                        stats[cycle_id]["version_count"] += total
                        stats[cycle_id]["pending_rows"] += pending
                        stats[cycle_id]["datasets"].append(
                            {
                                "dataset": dataset,
                                "label": meta["label"],
                                "count": total,
                                "pending": pending,
                            }
                        )

        for cycle in cycles:
            cycle_stats = stats[int(cycle["id"])]
            if cycle_stats["pending_rows"] > 0:
                cycle_stats["status"] = "anomaly"
            elif cycle_stats["version_count"] > 0:
                cycle_stats["status"] = "ready"
            else:
                cycle_stats["status"] = "empty"
            cycle.update(cycle_stats)
        return {
            "start": range_start.isoformat(),
            "end": range_end.isoformat(),
            "cycles": cycles,
        }

    def create_cycle(
        self,
        level: str,
        *,
        period_start: str | None = None,
        period_end: str | None = None,
        label: str | None = None,
        parent_id: int | None = None,
        description: str | None = None,
        remark: str | None = None,
    ) -> dict[str, Any]:
        if level not in ("month", "week"):
            raise VersionCenterError("周期类型必须为 month 或 week")

        if level == "month":
            start = _parse_date(period_start) if period_start else date.today()
            if start is None:
                raise VersionCenterError("周期开始日期格式必须为 YYYY-MM-DD")
            if period_end:
                end = _parse_date(period_end)
                if end is None:
                    raise VersionCenterError("周期结束日期格式必须为 YYYY-MM-DD")
            else:
                end = _month_bounds(start)[1]
            if end < start:
                raise VersionCenterError("周期结束日期不能早于开始日期")
            period_key = start.isoformat()
            label = (label or "").strip() or _range_label(start, end)
            parent_id = None
            with self._connection() as connection:
                existing = connection.execute(
                    """
                    SELECT * FROM version_cycles
                    WHERE level = 'month' AND period_key = ?
                    """,
                    (period_key,),
                ).fetchone()
                if existing is not None:
                    return dict(existing)
                overlap = connection.execute(
                    """
                    SELECT * FROM version_cycles
                    WHERE level = 'month'
                      AND NOT (period_end < ? OR period_start > ?)
                    """,
                    (start.isoformat(), end.isoformat()),
                ).fetchone()
                if overlap is not None:
                    raise VersionCenterError(
                        f"月度大版本与「{overlap['label']}」时间重叠，请调整起止日期"
                    )
                point_range_id = self._latest_point_range_id(
                    connection, end
                )
                cursor = connection.execute(
                    """
                    INSERT INTO version_cycles (
                        level, period_key, label, period_start,
                        period_end, parent_id, point_range_version_id,
                        description, remark, status, created_at, updated_at
                    ) VALUES ('month', ?, ?, ?, ?, NULL, ?, ?, ?, 'open', ?, ?)
                    """,
                    (
                        period_key,
                        label,
                        start.isoformat(),
                        end.isoformat(),
                        point_range_id,
                        (description or "").strip(),
                        (remark or "").strip(),
                        _now(),
                        _now(),
                    ),
                )
                cycle_id = int(cursor.lastrowid)
        else:
            if parent_id is None:
                raise VersionCenterError("周度周期必须选择所属月度大版本")
            parent = self.get_cycle(parent_id)
            if parent["level"] != "month":
                raise VersionCenterError("周度周期只能挂靠在月度大版本下")
            start = _parse_date(period_start) if period_start else date.today()
            if start is None:
                raise VersionCenterError("周期开始日期格式必须为 YYYY-MM-DD")
            end = (
                _parse_date(period_end)
                if period_end
                else start + timedelta(days=6)
            )
            if end is None or end < start:
                raise VersionCenterError("周期结束日期不能早于开始日期")
            if start < _parse_date(parent["period_start"]) or end > _parse_date(
                parent["period_end"]
            ):
                raise VersionCenterError("周期必须位于所属月度大版本范围内")
            period_key = start.isoformat()
            label = (label or "").strip() or _week_label(start, end)
            with self._connection() as connection:
                existing = connection.execute(
                    """
                    SELECT * FROM version_cycles
                    WHERE level = 'week' AND parent_id = ? AND period_key = ?
                    """,
                    (parent_id, period_key),
                ).fetchone()
                if existing is not None:
                    return dict(existing)
                overlap = connection.execute(
                    """
                    SELECT * FROM version_cycles
                    WHERE level = 'week' AND parent_id = ?
                      AND NOT (period_end < ? OR period_start > ?)
                    """,
                    (parent_id, start.isoformat(), end.isoformat()),
                ).fetchone()
                if overlap is not None:
                    raise VersionCenterError(
                        f"周度周期与「{overlap['label']}」时间重叠，请调整起止日期"
                    )
                cursor = connection.execute(
                    """
                    INSERT INTO version_cycles (
                        level, period_key, label, period_start,
                        period_end, parent_id, point_range_version_id,
                        description, remark, status, created_at, updated_at
                    ) VALUES ('week', ?, ?, ?, ?, ?, NULL, ?, ?, 'open', ?, ?)
                    """,
                    (
                        period_key,
                        label,
                        start.isoformat(),
                        end.isoformat(),
                        parent_id,
                        (description or "").strip(),
                        (remark or "").strip(),
                        _now(),
                        _now(),
                    ),
                )
                cycle_id = int(cursor.lastrowid)

        return self.get_cycle(cycle_id)

    def update_cycle(
        self,
        cycle_id: int,
        *,
        label: str | None = None,
        description: str | None = None,
        remark: str | None = None,
        period_start: str | None = None,
        period_end: str | None = None,
        point_range_version_id: int | None = None,
        update_point_range: bool = False,
    ) -> dict[str, Any]:
        cycle = self.get_cycle(cycle_id)
        level = cycle["level"]
        start = (
            _parse_date(period_start)
            if period_start
            else _parse_date(cycle["period_start"])
        )
        end = (
            _parse_date(period_end)
            if period_end
            else _parse_date(cycle["period_end"])
        )
        if start is None or end is None:
            raise VersionCenterError("周期起止日期格式必须为 YYYY-MM-DD")
        if end < start:
            raise VersionCenterError("周期结束日期不能早于开始日期")

        if level == "week":
            parent = self.get_cycle(int(cycle["parent_id"]))
            if start < _parse_date(parent["period_start"]) or end > _parse_date(
                parent["period_end"]
            ):
                raise VersionCenterError("周期必须位于所属月度大版本范围内")

        with self._connection() as connection:
            overlap = connection.execute(
                """
                SELECT * FROM version_cycles
                WHERE level = ? AND id <> ?
                  AND NOT (period_end < ? OR period_start > ?)
                  AND (? IS NULL OR parent_id = ?)
                """,
                (
                    level,
                    cycle_id,
                    start.isoformat(),
                    end.isoformat(),
                    cycle["parent_id"],
                    cycle["parent_id"],
                ),
            ).fetchone()
            if overlap is not None:
                raise VersionCenterError(
                    f"周期与「{overlap['label']}」时间重叠，请调整起止日期"
                )
            if level == "month":
                children = connection.execute(
                    """
                    SELECT label, period_start, period_end
                    FROM version_cycles WHERE parent_id = ?
                    """,
                    (cycle_id,),
                ).fetchall()
                for child in children:
                    if (
                        child["period_start"] < start.isoformat()
                        or child["period_end"] > end.isoformat()
                    ):
                        raise VersionCenterError(
                            f"周度小版本「{child['label']}」超出新的月度范围，"
                            "请先调整该周度周期"
                        )

            new_label = (label if label is not None else cycle["label"]).strip()
            if not new_label:
                new_label = (
                    _range_label(start, end)
                    if level == "month"
                    else _week_label(start, end)
                )
            new_description = (
                description
                if description is not None
                else cycle.get("description", "")
            )
            new_remark = (
                remark if remark is not None else cycle.get("remark", "")
            )
            sets = [
                "label = ?",
                "period_start = ?",
                "period_end = ?",
                "period_key = ?",
                "description = ?",
                "remark = ?",
                "updated_at = ?",
            ]
            values: list[Any] = [
                new_label,
                start.isoformat(),
                end.isoformat(),
                start.isoformat(),
                (new_description or "").strip(),
                (new_remark or "").strip(),
                _now(),
            ]
            if level == "month" and update_point_range:
                sets.append("point_range_version_id = ?")
                values.append(point_range_version_id)
            values.append(cycle_id)
            connection.execute(
                f"UPDATE version_cycles SET {', '.join(sets)} WHERE id = ?",
                values,
            )
        return self.get_cycle(cycle_id)

    def update_cycle_point_range(
        self, cycle_id: int, point_range_version_id: int | None
    ) -> dict[str, Any]:
        cycle = self.get_cycle(cycle_id)
        if cycle["level"] != "month":
            raise VersionCenterError("只有月度大版本可以引用积分区间")
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE version_cycles
                SET point_range_version_id = ?
                WHERE id = ?
                """,
                (point_range_version_id, cycle_id),
            )
        return self.get_cycle(cycle_id)

    def bind_point_range_from_cycle(
        self, cycle_id: int, point_range_version_id: int | None
    ) -> dict[str, Any]:
        """从指定月度大版本开始，将该月及之后所有月度大版本绑定到积分区间方案。"""
        cycle = self.get_cycle(cycle_id)
        if cycle["level"] != "month":
            raise VersionCenterError("积分区间生效起点必须是月度大版本")
        with self._connection() as connection:
            if point_range_version_id is not None:
                if not self._table_exists(connection, "point_range_versions"):
                    raise VersionCenterError("尚未配置积分区间方案")
                exists = connection.execute(
                    "SELECT 1 FROM point_range_versions WHERE id = ?",
                    (int(point_range_version_id),),
                ).fetchone()
                if exists is None:
                    raise VersionCenterError("积分区间方案不存在")
            cursor = connection.execute(
                """
                UPDATE version_cycles
                SET point_range_version_id = ?, updated_at = ?
                WHERE level = 'month'
                  AND (period_start > ? OR (period_start = ? AND id >= ?))
                """,
                (
                    point_range_version_id,
                    _now(),
                    cycle["period_start"],
                    cycle["period_start"],
                    int(cycle["id"]),
                ),
            )
            updated_count = int(cursor.rowcount)
            rows = connection.execute(
                """
                SELECT * FROM version_cycles
                WHERE level = 'month'
                  AND (period_start > ? OR (period_start = ? AND id >= ?))
                ORDER BY period_start ASC, id ASC
                """,
                (
                    cycle["period_start"],
                    cycle["period_start"],
                    int(cycle["id"]),
                ),
            ).fetchall()
        return {
            "start_cycle": cycle,
            "updated_cycles": [dict(row) for row in rows],
            "updated_count": updated_count,
        }

    def delete_cycle(self, cycle_id: int) -> None:
        cycle = self.get_cycle(cycle_id)
        details: list[dict[str, Any]] = []
        with self._connection() as connection:
            children = connection.execute(
                "SELECT * FROM version_cycles WHERE parent_id = ?",
                (cycle_id,),
            ).fetchall()
            details.extend(
                {
                    "type": "cycle",
                    "id": int(row["id"]),
                    "label": row["label"],
                }
                for row in children
            )
            for dataset, meta in DATASETS.items():
                if not self._table_exists(connection, meta["table"]):
                    continue
                rows = connection.execute(
                    f"""
                    SELECT id FROM {meta['table']}
                    WHERE cycle_id = ?
                    """,
                    (cycle_id,),
                ).fetchall()
                details.extend(
                    {
                        "type": "version",
                        "dataset": dataset,
                        "label": meta["label"],
                        "id": int(row["id"]),
                    }
                    for row in rows
                )
        if details:
            raise CycleNotEmptyError(
                "该周期内仍有数据版本或下级周期，无法删除", details
            )
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM version_cycles WHERE id = ?", (cycle_id,)
            )

    # ---------- versions ----------

    def _version_date(
        self, dataset: str, row: sqlite3.Row | dict[str, Any]
    ) -> date | None:
        meta = self._dataset(dataset)
        data = dict(row)
        if meta["date_kind"] == "timestamp":
            parsed = _parse_date(data.get("version_key"))
            if parsed:
                return parsed
        if meta["date_kind"] == "date":
            parsed = _parse_date(
                data.get("version_key") or data.get("version_date")
            )
            if parsed:
                return parsed
        if meta["date_kind"] == "month":
            parsed = _parse_date(data.get("version_key"))
            if parsed:
                return parsed
        for field in ("uploaded_at", "created_at", "version_date"):
            parsed = _parse_date(data.get(field))
            if parsed:
                return parsed
        return None

    def _version_summary(
        self, dataset: str, row: sqlite3.Row | dict[str, Any]
    ) -> dict[str, Any]:
        data = dict(row)
        meta = self._dataset(dataset)
        version_key = (
            data.get("version_key")
            or data.get("version_date")
            or ""
        )
        uploaded_at = (
            data.get("uploaded_at")
            or data.get("created_at")
            or data.get("updated_at")
            or ""
        )
        total_rows = data.get("total_rows")
        if total_rows is None:
            total_rows = data.get("item_count")
        if total_rows is None:
            total_rows = data.get("entry_count")
        pending_rows = int(data.get("pending_rows") or 0)
        status = "anomaly" if pending_rows > 0 else "ready"
        return {
            "id": int(data["id"]),
            "dataset": dataset,
            "label": meta["label"],
            "version_key": str(version_key),
            "uploaded_at": str(uploaded_at),
            "total_rows": int(total_rows or 0),
            "pending_rows": pending_rows,
            "status": status,
            "source_filename": data.get("source_filename") or "",
        }

    def list_versions(
        self, dataset: str, cycle_id: int
    ) -> list[dict[str, Any]]:
        meta = self._dataset(dataset)
        with self._connection() as connection:
            if not self._table_exists(connection, meta["table"]):
                return []
            rows = connection.execute(
                f"""
                SELECT * FROM {meta['table']}
                WHERE cycle_id = ?
                ORDER BY {meta['sort']} DESC, id DESC
                """,
                (cycle_id,),
            ).fetchall()
        summaries = [self._version_summary(dataset, row) for row in rows]
        if dataset == "product_point_small" and summaries:
            ids = [summary["id"] for summary in summaries]
            placeholders = ",".join("?" for _ in ids)
            with self._connection() as connection:
                if self._table_exists(
                    connection, "product_point_entries"
                ):
                    count_rows = connection.execute(
                        f"""
                        SELECT small_version_id, COUNT(*) AS total
                        FROM product_point_entries
                        WHERE small_version_id IN ({placeholders})
                        GROUP BY small_version_id
                        """,
                        ids,
                    ).fetchall()
                    counts = {
                        int(row["small_version_id"]): int(row["total"])
                        for row in count_rows
                    }
                    for summary in summaries:
                        summary["total_rows"] = counts.get(
                            summary["id"], 0
                        )
        for index, summary in enumerate(summaries):
            summary["is_effective"] = index == 0
        return summaries

    def get_version(
        self, dataset: str, version_id: int
    ) -> dict[str, Any]:
        meta = self._dataset(dataset)
        with self._connection() as connection:
            if not self._table_exists(connection, meta["table"]):
                raise NotFoundError(f"{meta['label']}版本 {version_id} 不存在")
            row = connection.execute(
                f"SELECT * FROM {meta['table']} WHERE id = ?",
                (version_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"{meta['label']}版本 {version_id} 不存在")
        return dict(row)

    def attach_version(
        self, dataset: str, version_id: int, cycle_id: int
    ) -> dict[str, Any]:
        meta = self._dataset(dataset)
        cycle = self.get_cycle(cycle_id)
        if cycle["level"] != meta["level"]:
            raise VersionCenterError(
                f"「{meta['label']}」应挂到"
                f"{'月度大版本' if meta['level'] == 'month' else '周度小版本'}，"
                "当前周期层级不匹配"
            )
        row = self.get_version(dataset, version_id)
        with self._connection() as connection:
            connection.execute(
                f"UPDATE {meta['table']} SET cycle_id = ? WHERE id = ?",
                (cycle_id, version_id),
            )
        self._record_dependencies(dataset, version_id)
        return self.get_version(dataset, version_id)

    def resolve_cycle_for_version(
        self, dataset: str, version_id: int
    ) -> dict[str, Any]:
        """未显式指定周期时，按版本日期自动归档（兼容旧上传入口）。"""
        meta = self._dataset(dataset)
        row = self.get_version(dataset, version_id)
        version_date = self._version_date(dataset, row) or date.today()

        if meta["level"] == "month":
            cycle = self._month_cycle_for_date(version_date)
        else:
            month = self._month_cycle_for_date(version_date)
            cycle = self._week_cycle_for_date(
                int(month["id"]), version_date
            )
        self.attach_version(dataset, version_id, int(cycle["id"]))
        return cycle

    def _month_cycle_for_date(self, value: date) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT * FROM version_cycles
                WHERE level = 'month'
                  AND period_start <= ? AND period_end >= ?
                ORDER BY period_start ASC, id ASC
                LIMIT 1
                """,
                (value.isoformat(), value.isoformat()),
            ).fetchone()
        if row is not None:
            return dict(row)
        start, end = _month_bounds(value)
        return self.create_cycle(
            "month", period_start=start.isoformat(), period_end=end.isoformat()
        )

    def _week_cycle_for_date(
        self, parent_id: int, value: date
    ) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT * FROM version_cycles
                WHERE level = 'week' AND parent_id = ?
                  AND period_start <= ? AND period_end >= ?
                ORDER BY period_start ASC, id ASC
                LIMIT 1
                """,
                (parent_id, value.isoformat(), value.isoformat()),
            ).fetchone()
        if row is not None:
            return dict(row)
        start, end = _week_bounds(value)
        parent = self.get_cycle(parent_id)
        parent_start = _parse_date(parent["period_start"])
        parent_end = _parse_date(parent["period_end"])
        if start < parent_start:
            start = parent_start
        if end > parent_end:
            end = parent_end
        return self.create_cycle(
            "week",
            period_start=start.isoformat(),
            period_end=end.isoformat(),
            label=_week_label(start, end),
            parent_id=parent_id,
        )

    # ---------- dependencies ----------

    def _upstream_requirements(
        self, dataset: str, cycle: dict[str, Any]
    ) -> list[dict[str, Any]]:
        if cycle["level"] == "week":
            if cycle["parent_id"] is None:
                return []
            month_cycle = self.get_cycle(int(cycle["parent_id"]))
        else:
            month_cycle = cycle

        def item(
            upstream_dataset: str, gate: str, cycle_id: int
        ) -> dict[str, Any]:
            return {
                "dataset": upstream_dataset,
                "gate": gate,
                "cycle_id": cycle_id,
            }

        if dataset == "inventory":
            return [item("product", "hard", int(month_cycle["id"]))]
        if dataset == "customer":
            return [
                item("archive", "hard", int(month_cycle["id"])),
                item("point_range", "soft", int(month_cycle["id"])),
            ]
        if dataset == "product_point":
            return [
                item("price", "hard", int(month_cycle["id"])),
                item("product", "soft", int(month_cycle["id"])),
            ]
        if dataset == "product_point_small":
            return [item("product_point", "hard", int(month_cycle["id"]))]
        return []

    def _find_effective(
        self, dataset: str, cycle_id: int
    ) -> dict[str, Any] | None:
        if dataset == "point_range":
            cycle = self.get_cycle(cycle_id)
            point_range_id = cycle.get("point_range_version_id")
            with self._connection() as connection:
                if not self._table_exists(
                    connection, "point_range_versions"
                ):
                    return None
                if point_range_id:
                    row = connection.execute(
                        "SELECT * FROM point_range_versions WHERE id = ?",
                        (int(point_range_id),),
                    ).fetchone()
                else:
                    row = connection.execute(
                        """
                        SELECT * FROM point_range_versions
                        ORDER BY plan_date DESC, id DESC LIMIT 1
                        """
                    ).fetchone()
                if row is None:
                    return None
                data = dict(row)
                boundary_count = 0
                if self._table_exists(connection, "point_range_boundaries"):
                    boundary_count = connection.execute(
                        """
                        SELECT COUNT(*) AS total FROM point_range_boundaries
                        WHERE version_id = ?
                        """,
                        (int(data["id"]),),
                    ).fetchone()["total"]
            return {
                "id": int(data["id"]),
                "dataset": "point_range",
                "label": "积分区间",
                "version_key": str(data["plan_date"]),
                "uploaded_at": str(data.get("updated_at") or ""),
                "total_rows": int(boundary_count),
                "pending_rows": 0,
                "status": "ready",
                "source_filename": "",
            }
        versions = self.list_versions(dataset, cycle_id)
        return versions[0] if versions else None

    def _record_dependencies(
        self, dataset: str, version_id: int
    ) -> None:
        meta = self._dataset(dataset)
        row = self.get_version(dataset, version_id)
        cycle_id = row.get("cycle_id")
        if cycle_id is None:
            return
        cycle = self.get_cycle(int(cycle_id))
        requirements = self._upstream_requirements(dataset, cycle)

        entries: list[dict[str, Any]] = []
        for requirement in requirements:
            upstream_dataset = requirement["dataset"]
            upstream = self._find_effective(
                upstream_dataset, int(requirement["cycle_id"])
            )
            if upstream is None:
                continue
            upstream_table = (
                "point_range_versions"
                if upstream_dataset == "point_range"
                else DATASETS[upstream_dataset]["table"]
            )
            entries.append(
                {
                    "table": upstream_table,
                    "id": upstream["id"],
                    "label": upstream["label"],
                    "key": upstream["version_key"],
                    "cycle_label": cycle["label"],
                    "gate": requirement["gate"],
                }
            )

        with self._connection() as connection:
            connection.execute(
                """
                DELETE FROM version_dependencies
                WHERE downstream_table = ? AND downstream_id = ?
                """,
                (meta["table"], version_id),
            )
            connection.executemany(
                """
                INSERT INTO version_dependencies (
                    downstream_table, downstream_id,
                    upstream_table, upstream_id,
                    upstream_label, upstream_key, upstream_cycle_label,
                    gate, source_deleted, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                [
                    (
                        meta["table"],
                        version_id,
                        entry["table"],
                        entry["id"],
                        entry["label"],
                        entry["key"],
                        entry["cycle_label"],
                        entry["gate"],
                        _now(),
                    )
                    for entry in entries
                ],
            )

    def check_upload(
        self, dataset: str, cycle_id: int
    ) -> dict[str, Any]:
        meta = self._dataset(dataset)
        cycle = self.get_cycle(cycle_id)
        if cycle["level"] != meta["level"]:
            raise VersionCenterError(
                f"「{meta['label']}」应挂到"
                f"{'月度大版本' if meta['level'] == 'month' else '周度小版本'}"
            )
        requirements = self._upstream_requirements(dataset, cycle)
        items: list[dict[str, Any]] = []
        hard_missing: list[dict[str, Any]] = []
        soft_missing: list[dict[str, Any]] = []
        for requirement in requirements:
            upstream = self._find_effective(
                requirement["dataset"], int(requirement["cycle_id"])
            )
            label = (
                "积分区间"
                if requirement["dataset"] == "point_range"
                else DATASETS[requirement["dataset"]]["label"]
            )
            item = {
                "dataset": requirement["dataset"],
                "label": label,
                "gate": requirement["gate"],
                "status": upstream["status"] if upstream else "missing",
                "version_key": upstream["version_key"] if upstream else "",
                "uploaded_at": upstream["uploaded_at"] if upstream else "",
            }
            items.append(item)
            if upstream is None:
                if requirement["gate"] == "hard":
                    hard_missing.append(item)
                else:
                    soft_missing.append(item)
        return {
            "dataset": dataset,
            "label": meta["label"],
            "cycle": cycle,
            "items": items,
            "hard_missing": hard_missing,
            "soft_missing": soft_missing,
            "ok": not hard_missing,
        }

    def assert_upload_allowed(self, dataset: str, cycle_id: int) -> dict[str, Any]:
        result = self.check_upload(dataset, cycle_id)
        if not result["ok"]:
            missing_labels = "、".join(
                item["label"] for item in result["hard_missing"]
            )
            raise VersionDependencyError(
                f"请先完成上游数据：{missing_labels}", result["hard_missing"]
            )
        return result

    def version_references(
        self, dataset: str, version_id: int
    ) -> list[dict[str, Any]]:
        meta = self._dataset(dataset)
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM version_dependencies
                WHERE upstream_table = ? AND upstream_id = ?
                  AND source_deleted = 0
                ORDER BY id ASC
                """,
                (meta["table"], version_id),
            ).fetchall()
        return [
            {
                "table": row["downstream_table"],
                "id": int(row["downstream_id"]),
                "label": self._table_label(row["downstream_table"]),
                "gate": row["gate"],
            }
            for row in rows
        ]

    def on_version_deleted(self, dataset: str, version_id: int) -> None:
        meta = self._dataset(dataset)
        with self._connection() as connection:
            connection.execute(
                """
                DELETE FROM version_dependencies
                WHERE downstream_table = ? AND downstream_id = ?
                """,
                (meta["table"], version_id),
            )
            connection.execute(
                """
                UPDATE version_dependencies
                SET source_deleted = 1
                WHERE upstream_table = ? AND upstream_id = ?
                """,
                (meta["table"], version_id),
            )

    def _table_label(self, table: str) -> str:
        for meta in DATASETS.values():
            if meta["table"] == table:
                return meta["label"]
        if table == "point_range_versions":
            return "积分区间"
        return table

    # ---------- overview / tree ----------

    def _cycle_card(
        self, dataset: str, cycle_id: int
    ) -> dict[str, Any]:
        meta = self._dataset(dataset)
        versions = self.list_versions(dataset, cycle_id)
        effective = versions[0] if versions else None
        if effective is None:
            status = "missing"
        elif effective["pending_rows"] > 0:
            status = "anomaly"
        else:
            status = "ready"
        return {
            "dataset": dataset,
            "label": meta["label"],
            "level": meta["level"],
            "cycle_id": cycle_id,
            "status": status,
            "effective": effective,
            "versions_count": len(versions),
            "pending_rows": effective["pending_rows"] if effective else 0,
            "last_uploaded_at": (
                effective["uploaded_at"] if effective else ""
            ),
        }

    def _completion(self, cards: list[dict[str, Any]]) -> dict[str, Any]:
        total = len(cards)
        ready = sum(1 for card in cards if card["status"] == "ready")
        anomaly = sum(1 for card in cards if card["status"] == "anomaly")
        missing = sum(1 for card in cards if card["status"] == "missing")
        return {
            "total": total,
            "ready": ready,
            "anomaly": anomaly,
            "missing": missing,
            "percent": round((ready + anomaly) / total * 100) if total else 0,
        }

    def overview(
        self,
        month_cycle_id: int | None = None,
        week_cycle_id: int | None = None,
    ) -> dict[str, Any]:
        months = self.list_cycles("month")
        month_cycle = None
        if month_cycle_id is not None:
            month_cycle = self.get_cycle(month_cycle_id)
            if month_cycle["level"] != "month":
                raise VersionCenterError("所选周期不是月度大版本")
        elif months:
            month_cycle = months[0]

        weeks: list[dict[str, Any]] = []
        week_cycle = None
        if month_cycle is not None:
            weeks = self.list_cycles("week")
            weeks = [
                week
                for week in weeks
                if week.get("parent_id") == int(month_cycle["id"])
            ]
            if week_cycle_id is not None:
                week_cycle = self.get_cycle(week_cycle_id)
                if week_cycle["level"] != "week":
                    raise VersionCenterError("所选周期不是周度小版本")
            elif weeks:
                week_cycle = weeks[0]

        point_range = None
        if month_cycle is not None:
            point_range = self._find_effective(
                "point_range", int(month_cycle["id"])
            )

        month_cards: list[dict[str, Any]] = []
        if month_cycle is not None:
            month_cards = [
                self._cycle_card(dataset, int(month_cycle["id"]))
                for dataset in MONTH_DATASETS
            ]
        week_cards: list[dict[str, Any]] = []
        if week_cycle is not None:
            week_cards = [
                self._cycle_card(dataset, int(week_cycle["id"]))
                for dataset in WEEK_DATASETS
            ]

        next_actions = self._next_actions(
            month_cycle, week_cycle, month_cards, week_cards
        )
        return {
            "months": months,
            "weeks": weeks,
            "month_cycle": month_cycle,
            "week_cycle": week_cycle,
            "point_range": point_range,
            "month_cards": month_cards,
            "week_cards": week_cards,
            "month_completion": self._completion(month_cards),
            "week_completion": self._completion(week_cards),
            "next_actions": next_actions,
        }

    def _next_actions(
        self,
        month_cycle: dict[str, Any] | None,
        week_cycle: dict[str, Any] | None,
        month_cards: list[dict[str, Any]],
        week_cards: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        actions: list[dict[str, Any]] = []
        if month_cycle is None:
            return [
                {
                    "action": "create_month",
                    "label": "新建月度大版本",
                    "detail": "先建立本月数据基线，再上传商品信息、客户档案和采集价格",
                    "priority": 0,
                }
            ]

        month_by_key = {card["dataset"]: card for card in month_cards}
        for dataset in MONTH_DATASETS:
            if dataset == "product_point":
                # 商品积分由采集价格自动生成，不需要用户单独上传。
                continue
            card = month_by_key[dataset]
            if card["status"] == "missing":
                actions.append(
                    {
                        "action": "upload",
                        "dataset": dataset,
                        "cycle_id": int(month_cycle["id"]),
                        "label": f"上传{card['label']}",
                        "detail": "月度基线数据尚未上传",
                        "priority": 10,
                    }
                )
            elif card["status"] == "anomaly":
                actions.append(
                    {
                        "action": "review",
                        "dataset": dataset,
                        "cycle_id": int(month_cycle["id"]),
                        "label": f"处理{card['label']}异常",
                        "detail": f"还有 {card['pending_rows']} 条待审核",
                        "priority": 30,
                    }
                )

        if week_cycle is None:
            actions.append(
                {
                    "action": "create_week",
                    "cycle_id": int(month_cycle["id"]),
                    "label": "新建周度小版本",
                    "detail": "月度基线已建立，可以开始本周库存、客户积分和商品积分更新",
                    "priority": 5,
                }
            )
            return actions

        week_by_key = {card["dataset"]: card for card in week_cards}
        for dataset in WEEK_DATASETS:
            card = week_by_key[dataset]
            if dataset == "product_point_small":
                if card["status"] != "ready":
                    actions.append(
                        {
                            "action": "edit_points",
                            "dataset": dataset,
                            "cycle_id": int(week_cycle["id"]),
                            "label": "维护商品积分小版本",
                            "detail": "商品积分小版本在商品积分页面保存本期后生成",
                            "priority": 25,
                        }
                    )
                continue
            if card["status"] == "missing":
                actions.append(
                    {
                        "action": "upload",
                        "dataset": dataset,
                        "cycle_id": int(week_cycle["id"]),
                        "label": f"上传{card['label']}",
                        "detail": "本周数据尚未上传",
                        "priority": 20,
                    }
                )
            elif card["status"] == "anomaly":
                actions.append(
                    {
                        "action": "review",
                        "dataset": dataset,
                        "cycle_id": int(week_cycle["id"]),
                        "label": f"处理{card['label']}异常",
                        "detail": f"还有 {card['pending_rows']} 条待审核",
                        "priority": 40,
                    }
                )

        actions.sort(key=lambda item: (item["priority"], item["label"]))
        return actions[:6]

    def tree(self, month_cycle_id: int) -> dict[str, Any]:
        month_cycle = self.get_cycle(month_cycle_id)
        if month_cycle["level"] != "month":
            raise VersionCenterError("版本树根节点必须是月度大版本")
        weeks = [
            week
            for week in self.list_cycles("week")
            if week.get("parent_id") == month_cycle_id
        ]
        month_nodes = []
        for dataset in MONTH_DATASETS:
            versions = self.list_versions(dataset, month_cycle_id)
            month_nodes.append(
                {
                    "dataset": dataset,
                    "label": DATASETS[dataset]["label"],
                    "versions": versions,
                }
            )
        week_nodes = []
        for week in weeks:
            nodes = []
            for dataset in WEEK_DATASETS:
                nodes.append(
                    {
                        "dataset": dataset,
                        "label": DATASETS[dataset]["label"],
                        "versions": self.list_versions(
                            dataset, int(week["id"])
                        ),
                    }
                )
            week_nodes.append({**week, "datasets": nodes})
        return {
            "month_cycle": month_cycle,
            "month_datasets": month_nodes,
            "weeks": week_nodes,
        }

    def version_center_node(self, dataset: str, version_id: int) -> dict[str, Any]:
        meta = self._dataset(dataset)
        row = self.get_version(dataset, version_id)
        summary = self._version_summary(dataset, row)
        summary["cycle_id"] = row.get("cycle_id")
        if summary["cycle_id"] is not None:
            summary["cycle"] = self.get_cycle(int(summary["cycle_id"]))
        with self._connection() as connection:
            deps = connection.execute(
                """
                SELECT * FROM version_dependencies
                WHERE downstream_table = ? AND downstream_id = ?
                ORDER BY id ASC
                """,
                (meta["table"], version_id),
            ).fetchall()
        summary["dependencies"] = [
            {
                "label": row["upstream_label"],
                "version_key": row["upstream_key"],
                "gate": row["gate"],
                "source_deleted": bool(row["source_deleted"]),
            }
            for row in deps
        ]
        return summary

    # ---------- legacy migration ----------

    def _latest_point_range_id(
        self, connection: sqlite3.Connection, before: date
    ) -> int | None:
        if not self._table_exists(connection, "point_range_versions"):
            return None
        row = connection.execute(
            """
            SELECT id FROM point_range_versions
            WHERE plan_date <= ?
            ORDER BY plan_date DESC, id DESC LIMIT 1
            """,
            (before.isoformat(),),
        ).fetchone()
        if row is None:
            row = connection.execute(
                """
                SELECT id FROM point_range_versions
                ORDER BY plan_date DESC, id DESC LIMIT 1
                """
            ).fetchone()
        return int(row["id"]) if row is not None else None

    def _migrate_legacy(self) -> None:
        for dataset, meta in DATASETS.items():
            with self._connection() as connection:
                if not self._table_exists(connection, meta["table"]):
                    continue
                rows = connection.execute(
                    f"""
                    SELECT * FROM {meta['table']}
                    WHERE cycle_id IS NULL
                    ORDER BY id ASC
                    """
                ).fetchall()
            for row in rows:
                try:
                    self.resolve_cycle_for_version(dataset, int(row["id"]))
                except Exception:
                    # 历史数据异常不应阻塞应用启动。
                    continue

        with self._connection() as connection:
            if not self._table_exists(connection, "point_range_versions"):
                return
            cycles = connection.execute(
                """
                SELECT * FROM version_cycles
                WHERE level = 'month' AND point_range_version_id IS NULL
                """
            ).fetchall()
            for cycle in cycles:
                point_range_id = self._latest_point_range_id(
                    connection, _parse_date(cycle["period_end"]) or date.today()
                )
                if point_range_id is None:
                    continue
                connection.execute(
                    """
                    UPDATE version_cycles
                    SET point_range_version_id = ?
                    WHERE id = ?
                    """,
                    (point_range_id, int(cycle["id"])),
                )
