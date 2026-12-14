from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .point_estimate_engine import (
    DEFAULT_GUARD,
    box_to_carton,
    build_tiers,
    carton_to_box,
    normalize_name,
    product_order_key,
)
from .storage import DEFAULT_DB_PATH, NotFoundError, _now


class PointEstimateError(Exception):
    """积分测算方案校验失败。"""


class PointEstimateConflictError(Exception):
    """积分测算方案已被其他页面更新。"""


_SCHEMA = """
CREATE TABLE IF NOT EXISTS point_estimate_scenarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    cycle_id INTEGER NOT NULL,
    cycle_label TEXT NOT NULL DEFAULT '',
    cycle_start TEXT NOT NULL DEFAULT '',
    cycle_end TEXT NOT NULL DEFAULT '',
    customer_version_id INTEGER,
    customer_version_key TEXT NOT NULL DEFAULT '',
    inventory_version_id INTEGER,
    inventory_version_key TEXT NOT NULL DEFAULT '',
    incentive_period_id INTEGER,
    incentive_version_key TEXT NOT NULL DEFAULT '',
    incentive_period_date TEXT NOT NULL DEFAULT '',
    point_range_version_id INTEGER,
    point_range_plan_date TEXT NOT NULL DEFAULT '',
    product_version_id INTEGER,
    product_version_key TEXT NOT NULL DEFAULT '',
    boundaries_json TEXT NOT NULL DEFAULT '[]',
    guard_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'draft',
    revision INTEGER NOT NULL DEFAULT 1,
    source_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    confirmed_at TEXT
);

CREATE TABLE IF NOT EXISTS point_estimate_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id INTEGER NOT NULL,
    item_id INTEGER,
    seq INTEGER NOT NULL DEFAULT 0,
    name TEXT NOT NULL DEFAULT '',
    barcode TEXT NOT NULL DEFAULT '',
    manufacturer TEXT NOT NULL DEFAULT '',
    inventory_code TEXT NOT NULL DEFAULT '',
    points INTEGER NOT NULL DEFAULT 0,
    priority INTEGER,
    sort_order INTEGER,
    stock_box REAL NOT NULL DEFAULT 0,
    stock_carton REAL NOT NULL DEFAULT 0,
    target_box REAL NOT NULL DEFAULT 0,
    target_carton REAL NOT NULL DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1,
    match_status TEXT NOT NULL DEFAULT '',
    match_note TEXT NOT NULL DEFAULT '',
    target_follows_stock INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (scenario_id)
        REFERENCES point_estimate_scenarios(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_point_estimate_products_scenario
    ON point_estimate_products(scenario_id);

CREATE TABLE IF NOT EXISTS point_estimate_caps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    tier_seq INTEGER NOT NULL,
    tier_lower INTEGER NOT NULL DEFAULT 0,
    cap INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (scenario_id)
        REFERENCES point_estimate_scenarios(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id)
        REFERENCES point_estimate_products(id) ON DELETE CASCADE,
    UNIQUE (product_id, tier_seq)
);

CREATE INDEX IF NOT EXISTS idx_point_estimate_caps_scenario
    ON point_estimate_caps(scenario_id);

CREATE TABLE IF NOT EXISTS point_estimate_revisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id INTEGER NOT NULL,
    revision INTEGER NOT NULL,
    action TEXT NOT NULL DEFAULT 'save',
    note TEXT NOT NULL DEFAULT '',
    snapshot_json TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (scenario_id)
        REFERENCES point_estimate_scenarios(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_point_estimate_revisions_scenario
    ON point_estimate_revisions(scenario_id);
"""


def _int_or_none(value: Any) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise PointEstimateError("优先级必须为非负整数")
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise PointEstimateError("优先级必须为非负整数") from exc
    if number < 0:
        raise PointEstimateError("优先级不能为负数")
    return number


class PointEstimateStorage:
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
            self._ensure_incentive_columns(connection)

    def _table_exists(self, connection: sqlite3.Connection, table: str) -> bool:
        row = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table,),
        ).fetchone()
        return row is not None

    def _table_columns(
        self, connection: sqlite3.Connection, table: str
    ) -> set[str]:
        if not self._table_exists(connection, table):
            return set()
        return {
            row["name"]
            for row in connection.execute(f"PRAGMA table_info({table})")
        }

    def _ensure_incentive_columns(self, connection: sqlite3.Connection) -> None:
        columns = self._table_columns(connection, "incentive_point_entries")
        if not columns:
            return
        if "priority" not in columns:
            connection.execute(
                "ALTER TABLE incentive_point_entries ADD COLUMN priority INTEGER"
            )
        if "sort_order" not in columns:
            connection.execute(
                "ALTER TABLE incentive_point_entries ADD COLUMN sort_order INTEGER"
            )

    # ---------- context ----------

    def _cycle_row(self, connection: sqlite3.Connection, cycle_id: int) -> dict:
        row = connection.execute(
            "SELECT * FROM version_cycles WHERE id = ?", (cycle_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"周期 {cycle_id} 不存在")
        return dict(row)

    def _resolve_sources(
        self, connection: sqlite3.Connection, cycle_id: int | None
    ) -> dict[str, Any]:
        if cycle_id is None:
            row = connection.execute(
                """
                SELECT * FROM version_cycles
                WHERE level = 'week'
                ORDER BY period_start DESC, id DESC
                LIMIT 1
                """
            ).fetchone()
            if row is None:
                raise PointEstimateError("尚未创建周度小版本，无法进行积分测算")
            cycle = dict(row)
        else:
            cycle = self._cycle_row(connection, int(cycle_id))
            if cycle.get("level") != "week":
                raise PointEstimateError("积分测算只能选择周度小版本")

        parent = None
        if cycle.get("parent_id"):
            parent_row = connection.execute(
                "SELECT * FROM version_cycles WHERE id = ?",
                (cycle["parent_id"],),
            ).fetchone()
            if parent_row is not None:
                parent = dict(parent_row)

        customer_row = connection.execute(
            """
            SELECT * FROM customer_versions
            WHERE cycle_id = ?
            ORDER BY uploaded_at DESC, id DESC
            LIMIT 1
            """,
            (cycle["id"],),
        ).fetchone()
        inventory_row = connection.execute(
            """
            SELECT * FROM inventory_versions
            WHERE cycle_id = ?
            ORDER BY uploaded_at DESC, id DESC
            LIMIT 1
            """,
            (cycle["id"],),
        ).fetchone()

        point_range_id = cycle.get("point_range_version_id") or (
            parent.get("point_range_version_id") if parent else None
        )
        point_range_row = None
        if point_range_id:
            point_range_row = connection.execute(
                "SELECT * FROM point_range_versions WHERE id = ?",
                (point_range_id,),
            ).fetchone()
        if point_range_row is None:
            point_range_row = connection.execute(
                """
                SELECT * FROM point_range_versions
                ORDER BY plan_date DESC, id DESC
                LIMIT 1
                """
            ).fetchone()

        incentive_row = connection.execute(
            """
            SELECT s.*, v.version_key, v.nurture_version_id
            FROM incentive_point_small_versions s
            JOIN incentive_point_versions v ON v.id = s.version_id
            WHERE s.version_date BETWEEN ? AND ?
            ORDER BY s.version_date DESC, s.revision DESC, s.id DESC
            LIMIT 1
            """,
            (cycle["period_start"], cycle["period_end"]),
        ).fetchone()

        product_version_row = None
        if parent:
            product_version_row = connection.execute(
                """
                SELECT * FROM versions
                WHERE cycle_id = ?
                ORDER BY uploaded_at DESC, id DESC
                LIMIT 1
                """,
                (parent["id"],),
            ).fetchone()
        if product_version_row is None:
            product_version_row = connection.execute(
                "SELECT * FROM versions ORDER BY uploaded_at DESC, id DESC LIMIT 1"
            ).fetchone()

        boundaries: list[int] = []
        if point_range_row is not None:
            boundaries = [
                int(item["value"])
                for item in connection.execute(
                    """
                    SELECT value FROM point_range_boundaries
                    WHERE version_id = ?
                    ORDER BY ordinal
                    """,
                    (point_range_row["id"],),
                ).fetchall()
            ]

        enabled_entries = self._enabled_entries(
            connection,
            int(incentive_row["id"]) if incentive_row is not None else None,
        )

        readiness = {
            "customer": {
                "ready": customer_row is not None,
                "message": "已关联当前周期客户积分版本"
                if customer_row is not None
                else "当前周期尚未上传客户积分",
            },
            "inventory": {
                "ready": inventory_row is not None,
                "message": "已关联当前周期库存版本"
                if inventory_row is not None
                else "当前周期尚未上传商品库存，库存将按 0 处理",
            },
            "incentive": {
                "ready": incentive_row is not None and bool(enabled_entries),
                "message": (
                    f"已关联激励期，启用 {len(enabled_entries)} 个商品"
                    if incentive_row is not None and enabled_entries
                    else (
                        "当前激励期没有启用商品，请先在「商品积分 · 激励商品积分」启用"
                        if incentive_row is not None
                        else "当前周期尚未生成激励期，请先在商品积分保存本期"
                    )
                ),
            },
            "point_range": {
                "ready": point_range_row is not None and bool(boundaries),
                "message": "已关联积分区间方案"
                if point_range_row is not None and boundaries
                else "尚未配置积分区间方案",
            },
        }
        can_create = bool(
            customer_row is not None
            and point_range_row is not None
            and boundaries
            and incentive_row is not None
            and enabled_entries
        )
        messages = [
            item["message"]
            for item in readiness.values()
            if not item["ready"]
        ]
        return {
            "cycle": cycle,
            "parent": parent,
            "customer_version": dict(customer_row) if customer_row else None,
            "inventory_version": dict(inventory_row) if inventory_row else None,
            "point_range": dict(point_range_row) if point_range_row else None,
            "incentive_period": dict(incentive_row) if incentive_row else None,
            "product_version": dict(product_version_row)
            if product_version_row
            else None,
            "boundaries": boundaries,
            "enabled_entries": enabled_entries,
            "readiness": readiness,
            "can_create": can_create,
            "messages": messages,
        }

    def _enabled_entries(
        self, connection: sqlite3.Connection, period_id: int | None
    ) -> list[dict[str, Any]]:
        if period_id is None:
            return []
        columns = self._table_columns(connection, "incentive_point_entries")
        if not columns:
            return []
        priority_expr = "e.priority" if "priority" in columns else "NULL"
        sort_expr = "e.sort_order" if "sort_order" in columns else "NULL"
        rows = connection.execute(
            f"""
            SELECT
                e.id AS entry_id, e.item_id, e.is_enabled, e.is_manual,
                e.previous_points, e.estimated_points, e.current_points,
                {priority_expr} AS priority,
                {sort_expr} AS sort_order,
                i.seq, i.barcode, i.name, i.manufacturer,
                i.price_class, i.price_subclass, i.wholesale_price
            FROM incentive_point_entries e
            JOIN incentive_point_items i ON i.id = e.item_id
            WHERE e.small_version_id = ? AND e.is_enabled = 1
            ORDER BY COALESCE({priority_expr}, 999999999),
                     COALESCE({sort_expr}, 999999999),
                     i.seq ASC, i.id ASC
            """,
            (period_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def get_context(self, cycle_id: int | None = None) -> dict[str, Any]:
        with self._connection() as connection:
            cycles = [
                dict(row)
                for row in connection.execute(
                    """
                    SELECT * FROM version_cycles
                    WHERE level = 'week'
                    ORDER BY period_start DESC, id DESC
                    """
                ).fetchall()
            ]
            if cycle_id is None:
                if not cycles:
                    return {
                        "cycles": [],
                        "cycle": None,
                        "readiness": {},
                        "can_create": False,
                        "messages": ["尚未创建周度小版本"],
                        "scenarios": [],
                    }
                cycle_id = int(cycles[0]["id"])
            sources = self._resolve_sources(connection, int(cycle_id))
            scenarios = self._list_scenarios_in_connection(
                connection, int(cycle_id)
            )
        return {
            "cycles": cycles,
            "cycle": sources["cycle"],
            "parent": sources["parent"],
            "customer_version": sources["customer_version"],
            "inventory_version": sources["inventory_version"],
            "point_range": sources["point_range"],
            "incentive_period": sources["incentive_period"],
            "product_version": sources["product_version"],
            "boundaries": sources["boundaries"],
            "tiers": build_tiers(sources["boundaries"])
            if sources["boundaries"]
            else [],
            "enabled_product_count": len(sources["enabled_entries"]),
            "readiness": sources["readiness"],
            "can_create": sources["can_create"],
            "messages": sources["messages"],
            "scenarios": scenarios,
        }

    # ---------- matching ----------

    def _inventory_maps(
        self, connection: sqlite3.Connection, version_id: int | None
    ) -> tuple[dict[str, float], dict[str, float]]:
        if version_id is None:
            return {}, {}
        by_code: dict[str, float] = {}
        by_name: dict[str, float] = {}
        rows = connection.execute(
            "SELECT code, name, qty FROM inventory_records WHERE version_id = ?",
            (version_id,),
        ).fetchall()
        for row in rows:
            qty = float(row["qty"] or 0)
            code = str(row["code"] or "").strip()
            if code:
                by_code[code] = by_code.get(code, 0.0) + qty
            key = normalize_name(row["name"])
            if key:
                by_name[key] = by_name.get(key, 0.0) + qty
        return by_code, by_name

    def _product_master_maps(
        self, connection: sqlite3.Connection, version_id: int | None
    ) -> tuple[dict[str, str], dict[str, str]]:
        if version_id is None:
            return {}, {}
        by_name: dict[str, str] = {}
        by_barcode: dict[str, str] = {}
        rows = connection.execute(
            "SELECT code, name, pack_barcode, carton_barcode FROM products WHERE version_id = ? ORDER BY row_no ASC, id ASC",
            (version_id,),
        ).fetchall()
        for row in rows:
            code = str(row["code"] or "").strip()
            if not code:
                continue
            key = normalize_name(row["name"])
            if key and key not in by_name:
                by_name[key] = code
            for column in ("pack_barcode", "carton_barcode"):
                barcode = str(row[column] or "").strip()
                if barcode and barcode not in by_barcode:
                    by_barcode[barcode] = code
        return by_name, by_barcode

    def _match_inventory(
        self,
        name: str,
        barcode: str,
        product_master: tuple[dict[str, str], dict[str, str]],
        inventory_maps: tuple[dict[str, float], dict[str, float]],
        inventory_available: bool,
    ) -> tuple[str, float, str, str]:
        if not inventory_available:
            return "", 0.0, "missing_version", "当前周期没有库存版本"
        by_product_name, by_product_barcode = product_master
        by_code, by_inv_name = inventory_maps
        normalized = normalize_name(name)
        code = by_product_name.get(normalized)
        if not code and barcode:
            code = by_product_barcode.get(str(barcode).strip())
        if code and code in by_code:
            return code, by_code[code], "matched", "按商品名称/条码桥接库存编码"
        if normalized and normalized in by_inv_name:
            return code or "", by_inv_name[normalized], "name_matched", "按规范化名称匹配库存"
        if code:
            return code, 0.0, "not_found", "商品主数据有编码但库存中未找到"
        return "", 0.0, "not_found", "未匹配到商品主数据或库存"

    def _build_products(
        self,
        connection: sqlite3.Connection,
        entries: list[dict[str, Any]],
        product_version_id: int | None,
        inventory_version_id: int | None,
    ) -> list[dict[str, Any]]:
        product_master = self._product_master_maps(
            connection, product_version_id
        )
        inventory_maps = self._inventory_maps(connection, inventory_version_id)
        products: list[dict[str, Any]] = []
        for index, entry in enumerate(entries):
            code, stock_box, status, note = self._match_inventory(
                str(entry.get("name") or ""),
                str(entry.get("barcode") or ""),
                product_master,
                inventory_maps,
                inventory_version_id is not None,
            )
            stock_carton = box_to_carton(stock_box)
            priority = entry.get("priority")
            sort_order = entry.get("sort_order")
            products.append(
                {
                    "item_id": entry.get("item_id"),
                    "seq": int(entry.get("seq") or index + 1),
                    "name": str(entry.get("name") or "").strip(),
                    "barcode": str(entry.get("barcode") or "").strip(),
                    "manufacturer": str(entry.get("manufacturer") or "").strip(),
                    "inventory_code": code,
                    "points": int(entry.get("current_points") or 0),
                    "priority": priority if priority is not None else index + 1,
                    "sort_order": sort_order
                    if sort_order is not None
                    else index + 1,
                    "stock_box": round(stock_box, 6),
                    "stock_carton": round(stock_carton, 6),
                    "target_box": round(stock_box, 6),
                    "target_carton": round(stock_carton, 6),
                    "enabled": 1,
                    "match_status": status,
                    "match_note": note,
                    "target_follows_stock": 1,
                }
            )
        return products

    # ---------- scenario CRUD ----------

    def _insert_scenario(
        self,
        connection: sqlite3.Connection,
        sources: dict[str, Any],
        name: str,
        products: list[dict[str, Any]],
        boundaries: list[int],
        guard: dict[str, Any],
        *,
        notes: str = "",
    ) -> int:
        cycle = sources["cycle"]
        customer = sources.get("customer_version") or {}
        inventory = sources.get("inventory_version") or {}
        incentive = sources.get("incentive_period") or {}
        point_range = sources.get("point_range") or {}
        product_version = sources.get("product_version") or {}
        now = _now()
        cursor = connection.execute(
            """
            INSERT INTO point_estimate_scenarios (
                name, cycle_id, cycle_label, cycle_start, cycle_end,
                customer_version_id, customer_version_key,
                inventory_version_id, inventory_version_key,
                incentive_period_id, incentive_version_key, incentive_period_date,
                point_range_version_id, point_range_plan_date,
                product_version_id, product_version_key,
                boundaries_json, guard_json, status, revision, source_note,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', 1, ?, ?, ?)
            """,
            (
                name,
                cycle["id"],
                cycle.get("label", ""),
                cycle.get("period_start", ""),
                cycle.get("period_end", ""),
                customer.get("id"),
                customer.get("version_key", ""),
                inventory.get("id"),
                inventory.get("version_key", ""),
                incentive.get("id"),
                incentive.get("version_key", ""),
                incentive.get("version_date", ""),
                point_range.get("id"),
                point_range.get("plan_date", ""),
                product_version.get("id"),
                product_version.get("version_key", ""),
                json.dumps(boundaries),
                json.dumps(guard, ensure_ascii=False),
                notes,
                now,
                now,
            ),
        )
        scenario_id = int(cursor.lastrowid)
        for product in products:
            cursor = connection.execute(
                """
                INSERT INTO point_estimate_products (
                    scenario_id, item_id, seq, name, barcode, manufacturer,
                    inventory_code, points, priority, sort_order,
                    stock_box, stock_carton, target_box, target_carton,
                    enabled, match_status, match_note, target_follows_stock
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scenario_id,
                    product.get("item_id"),
                    product.get("seq", 0),
                    product.get("name", ""),
                    product.get("barcode", ""),
                    product.get("manufacturer", ""),
                    product.get("inventory_code", ""),
                    int(product.get("points") or 0),
                    product.get("priority"),
                    product.get("sort_order"),
                    float(product.get("stock_box") or 0),
                    float(product.get("stock_carton") or 0),
                    float(product.get("target_box") or 0),
                    float(product.get("target_carton") or 0),
                    1 if product.get("enabled", True) else 0,
                    product.get("match_status", ""),
                    product.get("match_note", ""),
                    1 if product.get("target_follows_stock", True) else 0,
                ),
            )
            product_id = int(cursor.lastrowid)
            for tier_index, lower in enumerate(boundaries):
                connection.execute(
                    """
                    INSERT INTO point_estimate_caps (
                        scenario_id, product_id, tier_seq, tier_lower, cap
                    ) VALUES (?, ?, ?, ?, 0)
                    """,
                    (scenario_id, product_id, tier_index + 1, lower),
                )
        self._save_revision(connection, scenario_id, 1, "create", notes)
        return scenario_id

    def create_scenario(
        self,
        cycle_id: int | None,
        name: str | None = None,
    ) -> dict[str, Any]:
        with self._connection() as connection:
            sources = self._resolve_sources(connection, cycle_id)
            if sources.get("customer_version") is None:
                raise PointEstimateError("当前周期尚未上传客户积分")
            if sources.get("point_range") is None or not sources["boundaries"]:
                raise PointEstimateError("尚未配置积分区间方案")
            if sources.get("incentive_period") is None:
                raise PointEstimateError("当前周期尚未生成激励期")
            if not sources["enabled_entries"]:
                raise PointEstimateError(
                    "当前激励期没有启用商品，请先在「商品积分 · 激励商品积分」启用"
                )
            products = self._build_products(
                connection,
                sources["enabled_entries"],
                (sources.get("product_version") or {}).get("id"),
                (sources.get("inventory_version") or {}).get("id"),
            )
            cycle = sources["cycle"]
            scenario_name = str(name or "").strip() or (
                f"{cycle.get('label') or cycle.get('period_key')} 积分测算"
            )
            notes = "；".join(
                f"{label}：{value}"
                for label, value in [
                    (
                        "客户积分",
                        (sources.get("customer_version") or {}).get(
                            "version_key", "缺失"
                        ),
                    ),
                    (
                        "商品库存",
                        (sources.get("inventory_version") or {}).get(
                            "version_key", "缺失"
                        ),
                    ),
                    (
                        "激励期",
                        (sources.get("incentive_period") or {}).get(
                            "version_date", "缺失"
                        ),
                    ),
                    (
                        "积分区间",
                        (sources.get("point_range") or {}).get(
                            "plan_date", "缺失"
                        ),
                    ),
                ]
            )
            scenario_id = self._insert_scenario(
                connection,
                sources,
                scenario_name,
                products,
                list(sources["boundaries"]),
                dict(DEFAULT_GUARD),
                notes=notes,
            )
        return self.get_scenario(scenario_id)

    def _list_scenarios_in_connection(
        self, connection: sqlite3.Connection, cycle_id: int | None
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT s.*,
                (SELECT COUNT(*) FROM point_estimate_products p
                 WHERE p.scenario_id = s.id) AS product_count,
                (SELECT COUNT(*) FROM point_estimate_products p
                 WHERE p.scenario_id = s.id AND p.enabled = 1) AS enabled_count
            FROM point_estimate_scenarios s
        """
        params: list[Any] = []
        if cycle_id is not None:
            sql += " WHERE s.cycle_id = ?"
            params.append(int(cycle_id))
        sql += " ORDER BY s.updated_at DESC, s.id DESC"
        rows = connection.execute(sql, params).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["boundaries"] = json.loads(item.get("boundaries_json") or "[]")
            item["guard"] = json.loads(item.get("guard_json") or "{}")
            result.append(item)
        return result

    def list_scenarios(self, cycle_id: int | None = None) -> list[dict[str, Any]]:
        with self._connection() as connection:
            return self._list_scenarios_in_connection(connection, cycle_id)

    def _scenario_row(
        self, connection: sqlite3.Connection, scenario_id: int
    ) -> dict[str, Any]:
        row = connection.execute(
            "SELECT * FROM point_estimate_scenarios WHERE id = ?",
            (scenario_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"积分测算方案 {scenario_id} 不存在")
        return dict(row)

    def _scenario_products(
        self,
        connection: sqlite3.Connection,
        scenario_id: int,
        boundaries: list[int],
    ) -> list[dict[str, Any]]:
        tier_count = len(boundaries)
        rows = connection.execute(
            """
            SELECT * FROM point_estimate_products
            WHERE scenario_id = ?
            ORDER BY
                CASE WHEN priority IS NULL THEN 999999999 ELSE priority END,
                CASE WHEN sort_order IS NULL THEN 999999999 ELSE sort_order END,
                seq ASC, id ASC
            """,
            (scenario_id,),
        ).fetchall()
        caps_rows = connection.execute(
            """
            SELECT product_id, tier_seq, tier_lower, cap
            FROM point_estimate_caps
            WHERE scenario_id = ?
            ORDER BY product_id, tier_seq
            """,
            (scenario_id,),
        ).fetchall()
        caps_map: dict[int, dict[int, int]] = {}
        for row in caps_rows:
            caps_map.setdefault(int(row["product_id"]), {})[
                int(row["tier_seq"])
            ] = int(row["cap"] or 0)
        products = []
        for row in rows:
            data = dict(row)
            caps = [
                caps_map.get(int(row["id"]), {}).get(tier_seq, 0)
                for tier_seq in range(1, tier_count + 1)
            ]
            data["caps"] = caps
            data["enabled"] = bool(data["enabled"])
            data["target_follows_stock"] = bool(
                data.get("target_follows_stock")
            )
            products.append(data)
        return products

    def get_scenario(self, scenario_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = self._scenario_row(connection, scenario_id)
            boundaries = [
                int(item) for item in json.loads(row.get("boundaries_json") or "[]")
            ]
            guard = json.loads(row.get("guard_json") or "{}")
            products = self._scenario_products(
                connection, scenario_id, boundaries
            )
            revisions = [
                dict(item)
                for item in connection.execute(
                    """
                    SELECT id, revision, action, note, created_at
                    FROM point_estimate_revisions
                    WHERE scenario_id = ?
                    ORDER BY revision DESC, id DESC
                    LIMIT 20
                    """,
                    (scenario_id,),
                ).fetchall()
            ]
        data = dict(row)
        data.pop("boundaries_json", None)
        data.pop("guard_json", None)
        data["boundaries"] = boundaries
        data["tiers"] = build_tiers(boundaries) if boundaries else []
        data["guard"] = guard
        data["products"] = products
        data["revisions"] = revisions
        return data

    def _snapshot(
        self, connection: sqlite3.Connection, scenario_id: int
    ) -> dict:
        scenario = self._scenario_row(connection, scenario_id)
        boundaries = [
            int(item)
            for item in json.loads(scenario.get("boundaries_json") or "[]")
        ]
        products = self._scenario_products(
            connection, scenario_id, boundaries
        )
        return {
            "name": scenario.get("name"),
            "status": scenario.get("status"),
            "boundaries": boundaries,
            "guard": json.loads(scenario.get("guard_json") or "{}"),
            "products": [
                {
                    key: product.get(key)
                    for key in (
                        "id",
                        "item_id",
                        "seq",
                        "name",
                        "barcode",
                        "inventory_code",
                        "points",
                        "priority",
                        "sort_order",
                        "stock_box",
                        "stock_carton",
                        "target_box",
                        "target_carton",
                        "enabled",
                        "match_status",
                        "caps",
                    )
                }
                for product in products
            ],
        }

    def _save_revision(
        self,
        connection: sqlite3.Connection,
        scenario_id: int,
        revision: int,
        action: str,
        note: str = "",
    ) -> None:
        snapshot = json.dumps(
            self._snapshot(connection, scenario_id), ensure_ascii=False
        )
        connection.execute(
            """
            INSERT INTO point_estimate_revisions (
                scenario_id, revision, action, note, snapshot_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (scenario_id, revision, action, note, snapshot, _now()),
        )

    def _resolve_manual_inventory(
        self,
        connection: sqlite3.Connection,
        scenario: dict[str, Any],
        code: str,
        name: str,
        barcode: str,
    ) -> tuple[str, float, str, str, float, float]:
        inventory_maps = self._inventory_maps(
            connection, scenario.get("inventory_version_id")
        )
        by_code, _ = inventory_maps
        code = str(code or "").strip()
        if code:
            if code in by_code:
                stock_box = by_code[code]
                return (
                    code,
                    stock_box,
                    "manual",
                    "手工指定库存编码",
                    box_to_carton(stock_box),
                    1,
                )
            return (
                code,
                0.0,
                "manual_missing",
                "手工指定的库存编码在当前库存版本中不存在",
                box_to_carton(0),
                1,
            )
        product_master = self._product_master_maps(
            connection, scenario.get("product_version_id")
        )
        matched_code, stock_box, status, note = self._match_inventory(
            name,
            barcode,
            product_master,
            inventory_maps,
            scenario.get("inventory_version_id") is not None,
        )
        return (
            matched_code,
            stock_box,
            status,
            note,
            box_to_carton(stock_box),
            1,
        )

    def update_scenario(
        self,
        scenario_id: int,
        payload: dict[str, Any],
        *,
        base_revision: int | None = None,
    ) -> dict[str, Any]:
        with self._connection() as connection:
            scenario = self._scenario_row(connection, scenario_id)
            if (
                base_revision is not None
                and int(base_revision) != int(scenario["revision"])
            ):
                raise PointEstimateConflictError(
                    "积分测算方案已被其他页面更新，请刷新后重试"
                )
            if scenario.get("status") == "confirmed":
                raise PointEstimateError("已定稿方案只读，请复制后再修改")

            boundaries = [
                int(item)
                for item in json.loads(scenario.get("boundaries_json") or "[]")
            ]
            products = self._scenario_products(
                connection, scenario_id, boundaries
            )
            product_map = {int(product["id"]): product for product in products}

            name = scenario["name"]
            if payload.get("name") is not None:
                name = str(payload.get("name") or "").strip()
                if not name:
                    raise PointEstimateError("方案名称不能为空")
                if len(name) > 80:
                    raise PointEstimateError("方案名称不能超过 80 个字符")

            guard = json.loads(scenario.get("guard_json") or "{}")
            if payload.get("guard") is not None:
                guard_payload = payload["guard"]
                try:
                    ratio = float(
                        guard_payload.get(
                            "retention_ratio",
                            guard.get(
                                "retention_ratio",
                                DEFAULT_GUARD["retention_ratio"],
                            ),
                        )
                    )
                except (TypeError, ValueError) as exc:
                    raise PointEstimateError("保底保留率必须为数字") from exc
                if not (0 <= ratio <= 1):
                    raise PointEstimateError("保底保留率必须在 0% 到 100% 之间")
                try:
                    min_units = int(
                        guard_payload.get(
                            "min_units",
                            guard.get("min_units", DEFAULT_GUARD["min_units"]),
                        )
                    )
                except (TypeError, ValueError) as exc:
                    raise PointEstimateError("保底最少条数必须为非负整数") from exc
                if min_units < 0:
                    raise PointEstimateError("保底最少条数不能为负数")
                guard = {"retention_ratio": ratio, "min_units": min_units}

            for item in payload.get("products") or []:
                product_id = int(item.get("id"))
                existing = product_map.get(product_id)
                if existing is None:
                    raise PointEstimateError("提交的商品不属于当前测算方案")
                updates: list[str] = []
                values: list[Any] = []
                if "priority" in item:
                    updates.append("priority = ?")
                    values.append(_int_or_none(item.get("priority")))
                if "sort_order" in item:
                    updates.append("sort_order = ?")
                    values.append(_int_or_none(item.get("sort_order")))
                if "points" in item:
                    try:
                        points = int(item.get("points") or 0)
                    except (TypeError, ValueError) as exc:
                        raise PointEstimateError("本期积分必须为非负整数") from exc
                    if points < 0:
                        raise PointEstimateError("本期积分不能为负数")
                    updates.append("points = ?")
                    values.append(points)
                if "enabled" in item:
                    updates.append("enabled = ?")
                    values.append(1 if item.get("enabled") else 0)

                target_changed = False
                new_target_carton: float | None = None
                if item.get("target_carton") is not None:
                    try:
                        new_target_carton = float(item["target_carton"])
                    except (TypeError, ValueError) as exc:
                        raise PointEstimateError("目标条数必须为数字") from exc
                elif item.get("target_box") is not None:
                    try:
                        new_target_carton = box_to_carton(item["target_box"])
                    except (TypeError, ValueError) as exc:
                        raise PointEstimateError("目标箱数必须为数字") from exc
                if new_target_carton is not None:
                    if new_target_carton < 0:
                        raise PointEstimateError("目标值不能为负数")
                    target_changed = (
                        abs(new_target_carton - float(existing["target_carton"]))
                        > 1e-6
                    )
                    updates.extend(["target_carton = ?", "target_box = ?"])
                    values.extend(
                        [
                            round(new_target_carton, 6),
                            carton_to_box(new_target_carton),
                        ]
                    )
                    if target_changed:
                        updates.append("target_follows_stock = ?")
                        values.append(0)

                stock_changed = False
                new_stock_box = float(existing["stock_box"] or 0)
                new_stock_carton = float(existing["stock_carton"] or 0)
                new_match_status = existing["match_status"]
                new_match_note = existing["match_note"]
                new_inventory_code = existing["inventory_code"] or ""
                if "inventory_code" in item:
                    submitted_code = str(item.get("inventory_code") or "").strip()
                    if submitted_code != str(existing["inventory_code"] or "").strip():
                        (
                            new_inventory_code,
                            new_stock_box,
                            new_match_status,
                            new_match_note,
                            new_stock_carton,
                            _,
                        ) = self._resolve_manual_inventory(
                            connection,
                            scenario,
                            submitted_code,
                            existing["name"],
                            existing["barcode"],
                        )
                        stock_changed = True
                        updates.extend(
                            [
                                "inventory_code = ?",
                                "stock_box = ?",
                                "stock_carton = ?",
                                "match_status = ?",
                                "match_note = ?",
                            ]
                        )
                        values.extend(
                            [
                                new_inventory_code,
                                round(new_stock_box, 6),
                                round(new_stock_carton, 6),
                                new_match_status,
                                new_match_note,
                            ]
                        )
                        if existing.get("target_follows_stock") and not target_changed:
                            updates.extend(["target_box = ?", "target_carton = ?"])
                            values.extend(
                                [
                                    round(new_stock_box, 6),
                                    round(new_stock_carton, 6),
                                ]
                            )

                if updates:
                    values.append(product_id)
                    connection.execute(
                        f"UPDATE point_estimate_products SET {', '.join(updates)} WHERE id = ?",
                        values,
                    )
                    product_map[product_id] = {
                        **existing,
                        "target_carton": new_target_carton
                        if new_target_carton is not None
                        else existing["target_carton"],
                        "stock_box": new_stock_box,
                        "stock_carton": new_stock_carton,
                    }

            tier_count = len(boundaries)
            for item in payload.get("caps") or []:
                product_id = int(item.get("product_id"))
                tier_seq = int(item.get("tier_seq"))
                if product_id not in product_map:
                    raise PointEstimateError("提交的上限对应的商品不属于当前方案")
                if not (1 <= tier_seq <= tier_count):
                    raise PointEstimateError("提交的上限积分段无效")
                try:
                    cap = int(item.get("cap") or 0)
                except (TypeError, ValueError) as exc:
                    raise PointEstimateError("兑换上限必须为非负整数") from exc
                if cap < 0:
                    raise PointEstimateError("兑换上限不能为负数")
                connection.execute(
                    """
                    UPDATE point_estimate_caps
                    SET cap = ?, tier_lower = ?
                    WHERE product_id = ? AND tier_seq = ?
                    """,
                    (cap, boundaries[tier_seq - 1], product_id, tier_seq),
                )

            now = _now()
            revision = int(scenario["revision"]) + 1
            connection.execute(
                """
                UPDATE point_estimate_scenarios
                SET name = ?, guard_json = ?, revision = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    name,
                    json.dumps(guard, ensure_ascii=False),
                    revision,
                    now,
                    scenario_id,
                ),
            )
            self._save_revision(
                connection, scenario_id, revision, "save", "保存方案配置"
            )
        return self.get_scenario(scenario_id)

    def duplicate_scenario(
        self, scenario_id: int, name: str | None = None
    ) -> dict[str, Any]:
        with self._connection() as connection:
            scenario = self._scenario_row(connection, scenario_id)
            products = self._scenario_products(
                connection,
                scenario_id,
                json.loads(scenario.get("boundaries_json") or "[]"),
            )
            boundaries = json.loads(scenario.get("boundaries_json") or "[]")
            new_name = str(name or "").strip() or f"{scenario['name']} 副本"
            now = _now()
            cursor = connection.execute(
                """
                INSERT INTO point_estimate_scenarios (
                    name, cycle_id, cycle_label, cycle_start, cycle_end,
                    customer_version_id, customer_version_key,
                    inventory_version_id, inventory_version_key,
                    incentive_period_id, incentive_version_key, incentive_period_date,
                    point_range_version_id, point_range_plan_date,
                    product_version_id, product_version_key,
                    boundaries_json, guard_json, status, revision, source_note,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', 1, ?, ?, ?)
                """,
                (
                    new_name,
                    scenario["cycle_id"],
                    scenario["cycle_label"],
                    scenario["cycle_start"],
                    scenario["cycle_end"],
                    scenario["customer_version_id"],
                    scenario["customer_version_key"],
                    scenario["inventory_version_id"],
                    scenario["inventory_version_key"],
                    scenario["incentive_period_id"],
                    scenario["incentive_version_key"],
                    scenario["incentive_period_date"],
                    scenario["point_range_version_id"],
                    scenario["point_range_plan_date"],
                    scenario["product_version_id"],
                    scenario["product_version_key"],
                    scenario["boundaries_json"],
                    scenario["guard_json"],
                    scenario["source_note"],
                    now,
                    now,
                ),
            )
            new_id = int(cursor.lastrowid)
            for product in products:
                cursor = connection.execute(
                    """
                    INSERT INTO point_estimate_products (
                        scenario_id, item_id, seq, name, barcode, manufacturer,
                        inventory_code, points, priority, sort_order,
                        stock_box, stock_carton, target_box, target_carton,
                        enabled, match_status, match_note, target_follows_stock
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        new_id,
                        product["item_id"],
                        product["seq"],
                        product["name"],
                        product["barcode"],
                        product["manufacturer"],
                        product["inventory_code"],
                        product["points"],
                        product["priority"],
                        product["sort_order"],
                        product["stock_box"],
                        product["stock_carton"],
                        product["target_box"],
                        product["target_carton"],
                        1 if product["enabled"] else 0,
                        product["match_status"],
                        product["match_note"],
                        1 if product.get("target_follows_stock") else 0,
                    ),
                )
                new_product_id = int(cursor.lastrowid)
                for tier_index, cap in enumerate(product["caps"]):
                    lower = int(boundaries[tier_index]) if tier_index < len(boundaries) else 0
                    connection.execute(
                        """
                        INSERT INTO point_estimate_caps (
                            scenario_id, product_id, tier_seq, tier_lower, cap
                        ) VALUES (?, ?, ?, ?, ?)
                        """,
                        (new_id, new_product_id, tier_index + 1, lower, int(cap)),
                    )
            self._save_revision(
                connection, new_id, 1, "duplicate", f"复制自 {scenario_id}"
            )
        return self.get_scenario(new_id)

    def confirm_scenario(self, scenario_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            scenario = self._scenario_row(connection, scenario_id)
            if scenario.get("status") == "confirmed":
                return self.get_scenario(scenario_id)
            revision = int(scenario["revision"]) + 1
            now = _now()
            connection.execute(
                """
                UPDATE point_estimate_scenarios
                SET status = 'confirmed', confirmed_at = ?,
                    revision = ?, updated_at = ?
                WHERE id = ?
                """,
                (now, revision, now, scenario_id),
            )
            self._save_revision(
                connection, scenario_id, revision, "confirm", "方案定稿"
            )
        return self.get_scenario(scenario_id)

    def delete_scenario(self, scenario_id: int) -> None:
        with self._connection() as connection:
            scenario = self._scenario_row(connection, scenario_id)
            if scenario.get("status") == "confirmed":
                raise PointEstimateError("已定稿方案不能删除")
            connection.execute(
                "DELETE FROM point_estimate_scenarios WHERE id = ?",
                (scenario_id,),
            )

    def sync_priority_to_incentive(self, scenario_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            scenario = self._scenario_row(connection, scenario_id)
            if scenario.get("incentive_period_id") is None:
                raise PointEstimateError("方案没有关联激励期")
            products = self._scenario_products(
                connection,
                scenario_id,
                json.loads(scenario.get("boundaries_json") or "[]"),
            )
            enabled = [product for product in products if product.get("enabled")]
            enabled.sort(key=product_order_key)
            rank = 0
            now = _now()
            for product in enabled:
                rank += 1
                connection.execute(
                    """
                    UPDATE point_estimate_products
                    SET priority = ?, sort_order = ?
                    WHERE id = ?
                    """,
                    (rank, rank, product["id"]),
                )
                if product.get("item_id") is not None:
                    connection.execute(
                        """
                        UPDATE incentive_point_entries
                        SET priority = ?, sort_order = ?
                        WHERE small_version_id = ? AND item_id = ?
                        """,
                        (
                            rank,
                            rank,
                            scenario["incentive_period_id"],
                            product["item_id"],
                        ),
                    )
            revision = int(scenario["revision"]) + 1
            connection.execute(
                """
                UPDATE point_estimate_scenarios
                SET revision = ?, updated_at = ?
                WHERE id = ?
                """,
                (revision, now, scenario_id),
            )
            self._save_revision(
                connection,
                scenario_id,
                revision,
                "sync_priority",
                "优先级同步回激励商品积分",
            )
        return self.get_scenario(scenario_id)

    def refresh_source(self, scenario_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            scenario = self._scenario_row(connection, scenario_id)
            if scenario.get("status") == "confirmed":
                raise PointEstimateError("已定稿方案只读，请复制后再刷新")
            old_boundaries = [
                int(item)
                for item in json.loads(scenario.get("boundaries_json") or "[]")
            ]
            old_products = self._scenario_products(
                connection, scenario_id, old_boundaries
            )
            old_by_name = {
                normalize_name(product["name"]): product
                for product in old_products
            }
            old_by_barcode = {
                str(product["barcode"]): product
                for product in old_products
                if product.get("barcode")
            }
            sources = self._resolve_sources(
                connection, int(scenario["cycle_id"])
            )
            if sources.get("customer_version") is None:
                raise PointEstimateError("当前周期尚未上传客户积分")
            if sources.get("point_range") is None or not sources["boundaries"]:
                raise PointEstimateError("尚未配置积分区间方案")
            if sources.get("incentive_period") is None:
                raise PointEstimateError("当前周期尚未生成激励期")
            if not sources["enabled_entries"]:
                raise PointEstimateError("当前激励期没有启用商品")
            boundaries = list(sources["boundaries"])
            new_products = self._build_products(
                connection,
                sources["enabled_entries"],
                (sources.get("product_version") or {}).get("id"),
                (sources.get("inventory_version") or {}).get("id"),
            )
            manual_scenario = {
                **scenario,
                "inventory_version_id": (
                    sources.get("inventory_version") or {}
                ).get("id"),
                "product_version_id": (
                    sources.get("product_version") or {}
                ).get("id"),
            }
            for product in new_products:
                old = old_by_name.get(normalize_name(product["name"])) or (
                    old_by_barcode.get(str(product["barcode"]))
                    if product.get("barcode")
                    else None
                )
                if old is not None:
                    product["priority"] = old.get("priority")
                    product["sort_order"] = old.get("sort_order")
                    product["enabled"] = 1 if old.get("enabled") else 0
                    if not old.get("target_follows_stock"):
                        product["target_box"] = old["target_box"]
                        product["target_carton"] = old["target_carton"]
                        product["target_follows_stock"] = 0
                    if old.get("match_status") in {"manual", "manual_missing"}:
                        code = old.get("inventory_code") or ""
                        if code:
                            (
                                product["inventory_code"],
                                product["stock_box"],
                                product["match_status"],
                                product["match_note"],
                                product["stock_carton"],
                                _,
                            ) = self._resolve_manual_inventory(
                                connection,
                                manual_scenario,
                                code,
                                product["name"],
                                product["barcode"],
                            )
                            if not old.get("target_follows_stock"):
                                product["target_box"] = old["target_box"]
                                product["target_carton"] = old["target_carton"]
                                product["target_follows_stock"] = 0

            connection.execute(
                "DELETE FROM point_estimate_products WHERE scenario_id = ?",
                (scenario_id,),
            )
            cap_lookup: dict[tuple[str, int], int] = {}
            for old in old_products:
                key_name = normalize_name(old["name"])
                for index, cap in enumerate(old["caps"]):
                    if index < len(old_boundaries):
                        cap_lookup[(key_name, int(old_boundaries[index]))] = int(cap)
            customer = sources.get("customer_version") or {}
            inventory = sources.get("inventory_version") or {}
            incentive = sources.get("incentive_period") or {}
            point_range = sources.get("point_range") or {}
            product_version = sources.get("product_version") or {}

            for product in new_products:
                cursor = connection.execute(
                    """
                    INSERT INTO point_estimate_products (
                        scenario_id, item_id, seq, name, barcode, manufacturer,
                        inventory_code, points, priority, sort_order,
                        stock_box, stock_carton, target_box, target_carton,
                        enabled, match_status, match_note, target_follows_stock
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        scenario_id,
                        product.get("item_id"),
                        product.get("seq", 0),
                        product.get("name", ""),
                        product.get("barcode", ""),
                        product.get("manufacturer", ""),
                        product.get("inventory_code", ""),
                        int(product.get("points") or 0),
                        product.get("priority"),
                        product.get("sort_order"),
                        float(product.get("stock_box") or 0),
                        float(product.get("stock_carton") or 0),
                        float(product.get("target_box") or 0),
                        float(product.get("target_carton") or 0),
                        1 if product.get("enabled", True) else 0,
                        product.get("match_status", ""),
                        product.get("match_note", ""),
                        1 if product.get("target_follows_stock", True) else 0,
                    ),
                )
                new_product_id = int(cursor.lastrowid)
                key_name = normalize_name(product["name"])
                for tier_index, lower in enumerate(boundaries):
                    cap = cap_lookup.get((key_name, int(lower)), 0)
                    connection.execute(
                        """
                        INSERT INTO point_estimate_caps (
                            scenario_id, product_id, tier_seq, tier_lower, cap
                        ) VALUES (?, ?, ?, ?, ?)
                        """,
                        (scenario_id, new_product_id, tier_index + 1, lower, cap),
                    )

            revision = int(scenario["revision"]) + 1
            now = _now()
            connection.execute(
                """
                UPDATE point_estimate_scenarios
                SET customer_version_id = ?, customer_version_key = ?,
                    inventory_version_id = ?, inventory_version_key = ?,
                    incentive_period_id = ?, incentive_version_key = ?,
                    incentive_period_date = ?,
                    point_range_version_id = ?, point_range_plan_date = ?,
                    product_version_id = ?, product_version_key = ?,
                    boundaries_json = ?, revision = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    customer.get("id"),
                    customer.get("version_key", ""),
                    inventory.get("id"),
                    inventory.get("version_key", ""),
                    incentive.get("id"),
                    incentive.get("version_key", ""),
                    incentive.get("version_date", ""),
                    point_range.get("id"),
                    point_range.get("plan_date", ""),
                    product_version.get("id"),
                    product_version.get("version_key", ""),
                    json.dumps(boundaries),
                    revision,
                    now,
                    scenario_id,
                ),
            )
            self._save_revision(
                connection,
                scenario_id,
                revision,
                "refresh_source",
                "刷新数据源",
            )
        return self.get_scenario(scenario_id)

    def get_customers(self, scenario_id: int) -> list[dict[str, Any]]:
        with self._connection() as connection:
            scenario = self._scenario_row(connection, scenario_id)
            version_id = scenario.get("customer_version_id")
            if version_id is None:
                raise PointEstimateError("方案未关联客户积分版本")
            rows = connection.execute(
                """
                SELECT customer_code, customer_name, district, market_dept,
                       manager_name, tier_text, business_type,
                       available_points, review_status
                FROM customer_records
                WHERE version_id = ?
                ORDER BY row_no ASC, id ASC
                """,
                (version_id,),
            ).fetchall()
        if not rows:
            raise PointEstimateError("当前客户积分版本没有客户记录")
        return [dict(row) for row in rows]

    def get_previous_scenario(
        self, cycle_id: int, exclude_id: int
    ) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT id FROM point_estimate_scenarios
                WHERE cycle_id = ? AND id <> ?
                ORDER BY updated_at DESC, id DESC
                LIMIT 1
                """,
                (cycle_id, exclude_id),
            ).fetchone()
        if row is None:
            return None
        return self.get_scenario(int(row["id"]))
