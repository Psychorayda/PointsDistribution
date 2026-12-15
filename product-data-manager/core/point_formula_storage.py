from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .formula_engine import (
    FORMULA_VARIABLES,
    FUNCTION_LABELS,
    ROUNDING_MODES,
    FormulaError,
    validate_formula,
)
from .storage import DEFAULT_DB_PATH, NotFoundError, _now

PRICE_CLASS_KEYS = (
    "超一类",
    "高一类",
    "中一类",
    "普一类",
    "二类",
    "三类",
    "四类",
)

DEFAULT_PRICE_CLASS_POINTS = {
    "超一类": 4,
    "高一类": 4,
    "中一类": 3,
    "普一类": 2,
    "二类": 1,
    "三类": 0,
    "四类": 0,
}

_COMMON_VARS = (
    "wholesale_price",
    "market_circulation_price",
    "spread",
    "abs_spread",
    "loss_spread",
    "premium_spread",
    "margin_rate",
    "consumption_rate",
    "is_inversion",
    "is_flat",
    "is_premium",
)

FORMULA_FIELDS = [
    {
        "key": "nurture_loss_formula",
        "rounding_key": "nurture_loss_rounding",
        "label": "培育 · 亏损积分",
        "default": "max(-spread, 0)",
        "default_rounding": "ceil",
        "variables": _COMMON_VARS,
    },
    {
        "key": "nurture_base_formula",
        "rounding_key": "nurture_base_rounding",
        "label": "培育 · 基础积分",
        "default": "wholesale_price * margin_rate * is_inversion",
        "default_rounding": "ceil",
        "variables": _COMMON_VARS + ("loss_points",),
    },
    {
        "key": "nurture_estimated_manual_formula",
        "rounding_key": "nurture_estimated_manual_rounding",
        "label": "培育 · 人工测算积分",
        "default": "loss_points + base_points",
        "default_rounding": "half_up",
        "variables": _COMMON_VARS
        + ("loss_points", "base_points", "price_class_points", "is_manual"),
    },
    {
        "key": "nurture_estimated_class_formula",
        "rounding_key": "nurture_estimated_class_rounding",
        "label": "培育 · 价类测算积分",
        "default": "price_class_points",
        "default_rounding": "half_up",
        "variables": _COMMON_VARS
        + ("loss_points", "base_points", "price_class_points", "is_manual"),
    },
    {
        "key": "incentive_spread_formula",
        "rounding_key": "incentive_spread_rounding",
        "label": "激励 · 顺价积分",
        "default": "max(spread, 0)",
        "default_rounding": "half_up",
        "variables": _COMMON_VARS,
    },
    {
        "key": "incentive_estimated_formula",
        "rounding_key": "incentive_estimated_rounding",
        "label": "激励 · 测算积分",
        "default": "spread_points * consumption_rate",
        "default_rounding": "half_up",
        "variables": _COMMON_VARS + ("spread_points", "is_manual"),
    },
]

FORMULA_KEYS = tuple(field["key"] for field in FORMULA_FIELDS)
ROUNDING_KEYS = tuple(field["rounding_key"] for field in FORMULA_FIELDS)

DEFAULT_SCHEME: dict[str, Any] = {
    "name": "默认方案",
    "margin_rate": 0.025,
    "consumption_rate": 1.05,
    "price_class_points": dict(DEFAULT_PRICE_CLASS_POINTS),
}
for _field in FORMULA_FIELDS:
    DEFAULT_SCHEME[_field["key"]] = _field["default"]
    DEFAULT_SCHEME[_field["rounding_key"]] = _field["default_rounding"]

_SCHEME_COLUMNS = ", ".join(
    [
        "id",
        "name",
        "is_active",
        "margin_rate",
        "consumption_rate",
        "price_class_points",
        *FORMULA_KEYS,
        *ROUNDING_KEYS,
        "revision",
        "created_at",
        "updated_at",
    ]
)

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS point_formula_schemes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    is_active INTEGER NOT NULL DEFAULT 0,
    margin_rate REAL NOT NULL DEFAULT 0.025,
    consumption_rate REAL NOT NULL DEFAULT 1.05,
    price_class_points TEXT NOT NULL DEFAULT '',
    nurture_loss_formula TEXT NOT NULL,
    nurture_loss_rounding TEXT NOT NULL,
    nurture_base_formula TEXT NOT NULL,
    nurture_base_rounding TEXT NOT NULL,
    nurture_estimated_manual_formula TEXT NOT NULL,
    nurture_estimated_manual_rounding TEXT NOT NULL,
    nurture_estimated_class_formula TEXT NOT NULL,
    nurture_estimated_class_rounding TEXT NOT NULL,
    incentive_spread_formula TEXT NOT NULL,
    incentive_spread_rounding TEXT NOT NULL,
    incentive_estimated_formula TEXT NOT NULL,
    incentive_estimated_rounding TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS point_formula_scheme_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scheme_id INTEGER NOT NULL,
    revision INTEGER NOT NULL,
    snapshot TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (scheme_id) REFERENCES point_formula_schemes(id)
        ON DELETE CASCADE,
    UNIQUE (scheme_id, revision)
);

CREATE INDEX IF NOT EXISTS idx_point_formula_scheme_versions
    ON point_formula_scheme_versions(scheme_id);
"""


class PointFormulaError(Exception):
    """积分公式方案校验失败。"""


class PointFormulaConflictError(Exception):
    """积分公式方案已被其他页面更新。"""


def _coerce_class_points(
    value: Any,
    *,
    base: dict[str, int] | None = None,
    strict: bool = False,
) -> dict[str, int]:
    fallback = dict(DEFAULT_PRICE_CLASS_POINTS if base is None else base)
    if value is None or value == "":
        return fallback
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (TypeError, ValueError):
            if strict:
                raise PointFormulaError("价类基础分格式无效")
            return fallback
    if not isinstance(value, dict):
        if strict:
            raise PointFormulaError("价类基础分格式无效")
        return fallback
    result: dict[str, int] = {}
    for key in PRICE_CLASS_KEYS:
        raw = value.get(key, fallback.get(key, 0))
        if isinstance(raw, bool):
            if strict:
                raise PointFormulaError(f"{key} 价类基础分必须为非负整数")
            raw = fallback.get(key, 0)
        try:
            if isinstance(raw, float) and not raw.is_integer():
                raise ValueError
            number = int(raw)
            if isinstance(raw, float) and float(number) != raw:
                raise ValueError
        except (TypeError, ValueError) as exc:
            if strict:
                raise PointFormulaError(
                    f"{key} 价类基础分必须为非负整数"
                ) from exc
            number = int(fallback.get(key, 0))
        if number < 0:
            if strict:
                raise PointFormulaError(f"{key} 价类基础分不能为负数")
            number = int(fallback.get(key, 0))
        result[key] = number
    return result


def _default_scheme() -> dict[str, Any]:
    data = dict(DEFAULT_SCHEME)
    data["price_class_points"] = dict(DEFAULT_PRICE_CLASS_POINTS)
    return data


def _snapshot_payload(scheme: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": scheme.get("id"),
        "name": scheme.get("name") or DEFAULT_SCHEME["name"],
        "revision": int(scheme.get("revision") or 1),
        "margin_rate": float(scheme.get("margin_rate") or 0),
        "consumption_rate": float(scheme.get("consumption_rate") or 0),
        "price_class_points": _coerce_class_points(
            scheme.get("price_class_points")
        ),
    }
    for key in FORMULA_KEYS + ROUNDING_KEYS:
        data[key] = scheme.get(key)
    return data


def snapshot_json(scheme: dict[str, Any]) -> str:
    return json.dumps(_snapshot_payload(scheme), ensure_ascii=False)


def scheme_from_snapshot(value: Any) -> dict[str, Any]:
    if not value:
        return _default_scheme()
    try:
        data = json.loads(value) if isinstance(value, str) else dict(value)
    except (TypeError, ValueError):
        return _default_scheme()
    merged = _default_scheme()
    merged.update(data)
    merged["price_class_points"] = _coerce_class_points(
        data.get("price_class_points")
    )
    return merged



class PointFormulaStorage:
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
            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(point_formula_schemes)"
                ).fetchall()
            }
            if "price_class_points" not in columns:
                connection.execute(
                    "ALTER TABLE point_formula_schemes "
                    "ADD COLUMN price_class_points TEXT NOT NULL DEFAULT ''"
                )
            connection.execute(
                """
                UPDATE point_formula_schemes
                SET price_class_points = ?
                WHERE price_class_points IS NULL
                   OR TRIM(price_class_points) = ''
                """,
                (
                    json.dumps(
                        DEFAULT_PRICE_CLASS_POINTS, ensure_ascii=False
                    ),
                ),
            )
            total = connection.execute(
                "SELECT COUNT(*) AS total FROM point_formula_schemes"
            ).fetchone()["total"]
            if total == 0:
                self._insert_scheme(connection, _default_scheme(), active=1)

    # ---------- validation ----------

    def _normalize(
        self,
        data: dict[str, Any],
        *,
        scheme_id: int | None = None,
        existing: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        name = str(data.get("name") or "").strip()
        if not name:
            raise PointFormulaError("方案名称不能为空")
        if len(name) > 60:
            raise PointFormulaError("方案名称不能超过 60 个字符")

        try:
            margin_rate = float(data.get("margin_rate", 0))
        except (TypeError, ValueError) as exc:
            raise PointFormulaError("盈利率必须为数字") from exc
        try:
            consumption_rate = float(data.get("consumption_rate", 0))
        except (TypeError, ValueError) as exc:
            raise PointFormulaError("消耗率必须为数字") from exc
        if not (0 <= margin_rate <= 100):
            raise PointFormulaError("盈利率必须在 0% 到 10000% 之间")
        if not (0 <= consumption_rate <= 100):
            raise PointFormulaError("消耗率必须在 0% 到 10000% 之间")

        class_base = (
            existing.get("price_class_points")
            if existing is not None
            else None
        )
        class_points = _coerce_class_points(
            data.get("price_class_points"),
            base=class_base,
            strict=True,
        )

        normalized: dict[str, Any] = {
            "name": name,
            "margin_rate": margin_rate,
            "consumption_rate": consumption_rate,
            "price_class_points": class_points,
        }
        for field in FORMULA_FIELDS:
            key = field["key"]
            rounding_key = field["rounding_key"]
            formula = str(data.get(key) or "").strip()
            rounding = str(data.get(rounding_key) or "").strip()
            if rounding not in ROUNDING_MODES:
                raise PointFormulaError(
                    f"{field['label']} 的取整方式无效"
                )
            try:
                validate_formula(formula, field["variables"])
            except FormulaError as exc:
                raise PointFormulaError(
                    f"{field['label']}：{exc}"
                ) from exc
            normalized[key] = formula
            normalized[rounding_key] = rounding
        return normalized

    # ---------- read ----------

    def _row_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["is_active"] = bool(data.get("is_active"))
        data["price_class_points"] = _coerce_class_points(
            data.get("price_class_points")
        )
        return data

    def list_schemes(self) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT {_SCHEME_COLUMNS},
                    (
                        SELECT COUNT(*) FROM point_formula_scheme_versions h
                        WHERE h.scheme_id = s.id
                    ) AS version_count
                FROM point_formula_schemes s
                ORDER BY s.is_active DESC, s.name ASC, s.id ASC
                """
            ).fetchall()
            return [self._row_dict(row) for row in rows]

    def get_scheme(self, scheme_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                f"SELECT {_SCHEME_COLUMNS} FROM point_formula_schemes "
                "WHERE id = ?",
                (scheme_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"积分公式方案 {scheme_id} 不存在")
            return self._row_dict(row)

    def get_active_scheme(self) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                f"SELECT {_SCHEME_COLUMNS} FROM point_formula_schemes "
                "WHERE is_active = 1 ORDER BY id ASC LIMIT 1"
            ).fetchone()
            if row is None:
                row = connection.execute(
                    f"SELECT {_SCHEME_COLUMNS} FROM point_formula_schemes "
                    "ORDER BY id ASC LIMIT 1"
                ).fetchone()
            if row is None:
                self._insert_scheme(connection, _default_scheme(), active=1)
                row = connection.execute(
                    f"SELECT {_SCHEME_COLUMNS} FROM point_formula_schemes "
                    "WHERE is_active = 1 ORDER BY id ASC LIMIT 1"
                ).fetchone()
            return self._row_dict(row)

    def get_history(self, scheme_id: int) -> list[dict[str, Any]]:
        with self._connection() as connection:
            self._require_scheme(connection, scheme_id)
            rows = connection.execute(
                """
                SELECT revision, snapshot, created_at
                FROM point_formula_scheme_versions
                WHERE scheme_id = ?
                ORDER BY revision DESC
                """,
                (scheme_id,),
            ).fetchall()
        history = []
        for row in rows:
            item = scheme_from_snapshot(row["snapshot"])
            item["revision"] = int(row["revision"])
            item["created_at"] = row["created_at"]
            history.append(item)
        return history

    # ---------- write ----------

    def _require_scheme(
        self, connection: sqlite3.Connection, scheme_id: int
    ) -> sqlite3.Row:
        row = connection.execute(
            "SELECT * FROM point_formula_schemes WHERE id = ?",
            (scheme_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"积分公式方案 {scheme_id} 不存在")
        return row

    def _insert_history(
        self,
        connection: sqlite3.Connection,
        scheme_id: int,
        scheme: dict[str, Any],
        created_at: str,
    ) -> None:
        connection.execute(
            """
            INSERT INTO point_formula_scheme_versions (
                scheme_id, revision, snapshot, created_at
            ) VALUES (?, ?, ?, ?)
            """,
            (
                scheme_id,
                int(scheme["revision"]),
                snapshot_json(scheme),
                created_at,
            ),
        )

    def _insert_scheme(
        self,
        connection: sqlite3.Connection,
        data: dict[str, Any],
        *,
        active: bool,
    ) -> int:
        now = _now()
        scheme = _default_scheme()
        scheme.update(data)
        scheme["price_class_points"] = _coerce_class_points(
            data.get("price_class_points")
        )
        scheme["revision"] = 1
        columns = [
            "name",
            "is_active",
            "margin_rate",
            "consumption_rate",
            "price_class_points",
            *FORMULA_KEYS,
            *ROUNDING_KEYS,
            "revision",
            "created_at",
            "updated_at",
        ]
        values = [
            scheme["name"],
            1 if active else 0,
            scheme["margin_rate"],
            scheme["consumption_rate"],
            json.dumps(
                scheme["price_class_points"], ensure_ascii=False
            ),
            *[scheme[key] for key in FORMULA_KEYS],
            *[scheme[key] for key in ROUNDING_KEYS],
            1,
            now,
            now,
        ]
        cursor = connection.execute(
            f"""
            INSERT INTO point_formula_schemes ({", ".join(columns)})
            VALUES ({", ".join("?" for _ in columns)})
            """,
            values,
        )
        scheme_id = int(cursor.lastrowid)
        scheme["id"] = scheme_id
        self._insert_history(connection, scheme_id, scheme, now)
        return scheme_id

    def create_scheme(self, data: dict[str, Any]) -> dict[str, Any]:
        normalized = self._normalize(data)
        with self._connection() as connection:
            existing = connection.execute(
                "SELECT id FROM point_formula_schemes WHERE name = ?",
                (normalized["name"],),
            ).fetchone()
            if existing is not None:
                raise PointFormulaError("方案名称已存在")
            active_count = connection.execute(
                "SELECT COUNT(*) AS total FROM point_formula_schemes "
                "WHERE is_active = 1"
            ).fetchone()["total"]
            scheme_id = self._insert_scheme(
                connection, normalized, active=active_count == 0
            )
        return self.get_scheme(scheme_id)

    def update_scheme(
        self,
        scheme_id: int,
        data: dict[str, Any],
        *,
        base_revision: int | None = None,
    ) -> dict[str, Any]:
        now = _now()
        with self._connection() as connection:
            row = self._require_scheme(connection, scheme_id)
            if (
                base_revision is not None
                and int(base_revision) != int(row["revision"])
            ):
                raise PointFormulaConflictError(
                    "积分公式方案已被其他页面更新，请刷新后重试"
                )
            existing = self._row_dict(row)
            normalized = self._normalize(
                data, scheme_id=scheme_id, existing=existing
            )
            duplicate = connection.execute(
                "SELECT id FROM point_formula_schemes "
                "WHERE name = ? AND id <> ?",
                (normalized["name"], scheme_id),
            ).fetchone()
            if duplicate is not None:
                raise PointFormulaError("方案名称已存在")

            formula_changed = any(
                normalized[key] != existing.get(key)
                for key in (
                    "name",
                    "margin_rate",
                    "consumption_rate",
                    *FORMULA_KEYS,
                    *ROUNDING_KEYS,
                )
            )
            revision = (
                int(row["revision"]) + 1
                if formula_changed
                else int(row["revision"])
            )
            assignments = [
                "name = ?",
                "margin_rate = ?",
                "consumption_rate = ?",
                "price_class_points = ?",
                *[f"{key} = ?" for key in FORMULA_KEYS],
                *[f"{key} = ?" for key in ROUNDING_KEYS],
                "revision = ?",
                "updated_at = ?",
            ]
            values = [
                normalized["name"],
                normalized["margin_rate"],
                normalized["consumption_rate"],
                json.dumps(
                    normalized["price_class_points"], ensure_ascii=False
                ),
                *[normalized[key] for key in FORMULA_KEYS],
                *[normalized[key] for key in ROUNDING_KEYS],
                revision,
                now,
                scheme_id,
                int(row["revision"]),
            ]
            cursor = connection.execute(
                f"UPDATE point_formula_schemes SET {', '.join(assignments)} "
                "WHERE id = ? AND revision = ?",
                values,
            )
            if cursor.rowcount == 0:
                raise PointFormulaConflictError(
                    "积分公式方案已被其他页面更新，请刷新后重试"
                )
            scheme = dict(normalized)
            scheme["id"] = scheme_id
            scheme["revision"] = revision
            if formula_changed:
                self._insert_history(connection, scheme_id, scheme, now)
            else:
                updated = connection.execute(
                    """
                    UPDATE point_formula_scheme_versions
                    SET snapshot = ?, created_at = ?
                    WHERE scheme_id = ? AND revision = ?
                    """,
                    (
                        snapshot_json(scheme),
                        now,
                        scheme_id,
                        revision,
                    ),
                )
                if updated.rowcount == 0:
                    self._insert_history(
                        connection, scheme_id, scheme, now
                    )
        return self.get_scheme(scheme_id)

    def activate_scheme(self, scheme_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            self._require_scheme(connection, scheme_id)
            connection.execute(
                "UPDATE point_formula_schemes SET is_active = 0 "
                "WHERE is_active = 1"
            )
            connection.execute(
                "UPDATE point_formula_schemes SET is_active = 1 WHERE id = ?",
                (scheme_id,),
            )
        return self.get_scheme(scheme_id)

    def delete_scheme(self, scheme_id: int) -> None:
        with self._connection() as connection:
            row = self._require_scheme(connection, scheme_id)
            if bool(row["is_active"]):
                raise PointFormulaError("启用中的方案不能删除")
            total = connection.execute(
                "SELECT COUNT(*) AS total FROM point_formula_schemes"
            ).fetchone()["total"]
            if int(total) <= 1:
                raise PointFormulaError("至少保留一套积分公式方案")
            connection.execute(
                "DELETE FROM point_formula_schemes WHERE id = ?",
                (scheme_id,),
            )

    # ---------- metadata ----------

    @staticmethod
    def metadata() -> dict[str, Any]:
        return {
            "variables": FORMULA_VARIABLES,
            "rounding_modes": [
                {"value": key, "label": label}
                for key, label in ROUNDING_MODES.items()
            ],
            "functions": FUNCTION_LABELS,
            "price_classes": [
                {
                    "key": key,
                    "label": key,
                    "default": DEFAULT_PRICE_CLASS_POINTS[key],
                }
                for key in PRICE_CLASS_KEYS
            ],
            "formula_fields": [
                {
                    "key": field["key"],
                    "rounding_key": field["rounding_key"],
                    "label": field["label"],
                    "default": field["default"],
                    "default_rounding": field["default_rounding"],
                    "variables": list(field["variables"]),
                }
                for field in FORMULA_FIELDS
            ],
        }
