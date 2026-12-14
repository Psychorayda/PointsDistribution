from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .point_estimate_engine import (
    DEFAULT_GUARD, box_to_carton, build_tiers, carton_to_box,
    normalize_name, product_order_key,
)
from .storage import DEFAULT_DB_PATH, NotFoundError, _now


class PointEstimateError(Exception):
    pass


class PointEstimateConflictError(Exception):
    pass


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
    FOREIGN KEY (scenario_id) REFERENCES point_estimate_scenarios(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS point_estimate_caps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    tier_seq INTEGER NOT NULL,
    tier_lower INTEGER NOT NULL DEFAULT 0,
    cap INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (scenario_id) REFERENCES point_estimate_scenarios(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES point_estimate_products(id) ON DELETE CASCADE,
    UNIQUE (product_id, tier_seq)
);
CREATE TABLE IF NOT EXISTS point_estimate_revisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id INTEGER NOT NULL,
    revision INTEGER NOT NULL,
    action TEXT NOT NULL DEFAULT 'save',
    note TEXT NOT NULL DEFAULT '',
    snapshot_json TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (scenario_id) REFERENCES point_estimate_scenarios(id) ON DELETE CASCADE
);
"""


def _int_or_none(value):
    if value in (None, ""):
        return None
    try:
        n = int(value)
    except (TypeError, ValueError) as exc:
        raise PointEstimateError("优先级必须为非负整数") from exc
    if n < 0:
        raise PointEstimateError("优先级不能为负数")
    return n


class PointEstimateStorage:
    def __init__(self, db_path: str | Path | None = None) -> None:
        configured = db_path or os.environ.get("PDM_DB") or DEFAULT_DB_PATH
        self.db_path = Path(configured)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            conn.executescript(_SCHEMA)
            cols = self._cols(conn, "incentive_point_entries")
            if cols:
                if "priority" not in cols:
                    conn.execute("ALTER TABLE incentive_point_entries ADD COLUMN priority INTEGER")
                if "sort_order" not in cols:
                    conn.execute("ALTER TABLE incentive_point_entries ADD COLUMN sort_order INTEGER")

    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _cols(self, conn, table) -> set[str]:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
            return set()
        return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}

    def _sources(self, conn, cycle_id):
        if cycle_id is None:
            row = conn.execute("SELECT * FROM version_cycles WHERE level='week' ORDER BY period_start DESC, id DESC LIMIT 1").fetchone()
            if row is None:
                raise PointEstimateError("尚未创建周度小版本，无法进行积分测算")
            cycle = dict(row)
        else:
            row = conn.execute("SELECT * FROM version_cycles WHERE id=?", (int(cycle_id),)).fetchone()
            if row is None:
                raise NotFoundError(f"周期 {cycle_id} 不存在")
            cycle = dict(row)
            if cycle.get("level") != "week":
                raise PointEstimateError("积分测算只能选择周度小版本")
        parent = None
        if cycle.get("parent_id"):
            r = conn.execute("SELECT * FROM version_cycles WHERE id=?", (cycle["parent_id"],)).fetchone()
            parent = dict(r) if r else None
        customer = conn.execute("SELECT * FROM customer_versions WHERE cycle_id=? ORDER BY uploaded_at DESC, id DESC LIMIT 1", (cycle["id"],)).fetchone()
        inventory = conn.execute("SELECT * FROM inventory_versions WHERE cycle_id=? ORDER BY uploaded_at DESC, id DESC LIMIT 1", (cycle["id"],)).fetchone()
        pr_id = cycle.get("point_range_version_id") or (parent.get("point_range_version_id") if parent else None)
        point_range = conn.execute("SELECT * FROM point_range_versions WHERE id=?", (pr_id,)).fetchone() if pr_id else None
        if point_range is None:
            point_range = conn.execute("SELECT * FROM point_range_versions ORDER BY plan_date DESC, id DESC LIMIT 1").fetchone()
        incentive = conn.execute("""
            SELECT s.*, v.version_key, v.nurture_version_id
            FROM incentive_point_small_versions s JOIN incentive_point_versions v ON v.id=s.version_id
            WHERE s.version_date BETWEEN ? AND ?
            ORDER BY s.version_date DESC, s.revision DESC, s.id DESC LIMIT 1
        """, (cycle["period_start"], cycle["period_end"])).fetchone()
        product_version = None
        if parent:
            product_version = conn.execute("SELECT * FROM versions WHERE cycle_id=? ORDER BY uploaded_at DESC, id DESC LIMIT 1", (parent["id"],)).fetchone()
        if product_version is None:
            product_version = conn.execute("SELECT * FROM versions ORDER BY uploaded_at DESC, id DESC LIMIT 1").fetchone()
        boundaries = []
        if point_range is not None:
            boundaries = [int(r["value"]) for r in conn.execute("SELECT value FROM point_range_boundaries WHERE version_id=? ORDER BY ordinal", (point_range["id"],))]
        entries = self._entries(conn, int(incentive["id"]) if incentive else None)
        readiness = {
            "customer": {"ready": customer is not None, "message": "已关联当前周期客户积分版本" if customer else "当前周期尚未上传客户积分"},
            "inventory": {"ready": inventory is not None, "message": "已关联当前周期库存版本" if inventory else "当前周期尚未上传商品库存"},
            "incentive": {"ready": incentive is not None and bool(entries), "message": (f"已关联激励期，启用 {len(entries)} 个商品" if incentive is not None and entries else ("当前激励期没有启用商品，请先在「商品积分 · 激励商品积分」启用" if incentive is not None else "当前周期尚未生成激励期，请先在商品积分保存本期"))},
            "point_range": {"ready": point_range is not None and bool(boundaries), "message": "已关联积分区间方案" if point_range is not None and boundaries else "尚未配置积分区间方案"},
        }
        return {
            "cycle": cycle, "parent": parent,
            "customer_version": dict(customer) if customer else None,
            "inventory_version": dict(inventory) if inventory else None,
            "point_range": dict(point_range) if point_range else None,
            "incentive_period": dict(incentive) if incentive else None,
            "product_version": dict(product_version) if product_version else None,
            "boundaries": boundaries, "entries": entries, "readiness": readiness,
            "can_create": bool(customer is not None and point_range is not None and boundaries and incentive is not None and entries),
            "messages": [v["message"] for v in readiness.values() if not v["ready"]],
        }

    def _entries(self, conn, period_id):
        if period_id is None:
            return []
        cols = self._cols(conn, "incentive_point_entries")
        if not cols:
            return []
        pri = "e.priority" if "priority" in cols else "NULL"
        so = "e.sort_order" if "sort_order" in cols else "NULL"
        rows = conn.execute(f"""
            SELECT e.id AS entry_id, e.item_id, e.current_points, {pri} AS priority, {so} AS sort_order,
                   i.seq, i.barcode, i.name, i.manufacturer
            FROM incentive_point_entries e JOIN incentive_point_items i ON i.id=e.item_id
            WHERE e.small_version_id=? AND e.is_enabled=1
            ORDER BY COALESCE({pri},999999999), COALESCE({so},999999999), i.seq, i.id
        """, (period_id,)).fetchall()
        return [dict(r) for r in rows]

    def get_context(self, cycle_id=None):
        with self._connection() as conn:
            cycles = [dict(r) for r in conn.execute("SELECT * FROM version_cycles WHERE level='week' ORDER BY period_start DESC, id DESC")]
            if cycle_id is None:
                if not cycles:
                    return {"cycles": [], "cycle": None, "readiness": {}, "can_create": False, "messages": ["尚未创建周度小版本"], "scenarios": []}
                cycle_id = int(cycles[0]["id"])
            src = self._sources(conn, int(cycle_id))
            scenarios = self._list_scenarios(conn, int(cycle_id))
        return {
            "cycles": cycles, "cycle": src["cycle"], "parent": src["parent"],
            "customer_version": src["customer_version"], "inventory_version": src["inventory_version"],
            "point_range": src["point_range"], "incentive_period": src["incentive_period"],
            "product_version": src["product_version"], "boundaries": src["boundaries"],
            "tiers": build_tiers(src["boundaries"]) if src["boundaries"] else [],
            "enabled_product_count": len(src["entries"]), "readiness": src["readiness"],
            "can_create": src["can_create"], "messages": src["messages"], "scenarios": scenarios,
        }

    def _inventory_maps(self, conn, version_id):
        if not version_id:
            return {}, {}
        by_code, by_name = {}, {}
        for r in conn.execute("SELECT code, name, qty FROM inventory_records WHERE version_id=?", (version_id,)):
            qty = float(r["qty"] or 0)
            code = str(r["code"] or "").strip()
            if code:
                by_code[code] = by_code.get(code, 0.0) + qty
            key = normalize_name(r["name"])
            if key:
                by_name[key] = by_name.get(key, 0.0) + qty
        return by_code, by_name

    def _product_maps(self, conn, version_id):
        if not version_id:
            return {}, {}
        by_name, by_barcode = {}, {}
        for r in conn.execute("SELECT code, name, pack_barcode, carton_barcode FROM products WHERE version_id=? ORDER BY row_no, id", (version_id,)):
            code = str(r["code"] or "").strip()
            if not code:
                continue
            key = normalize_name(r["name"])
            if key and key not in by_name:
                by_name[key] = code
            for col in ("pack_barcode", "carton_barcode"):
                bc = str(r[col] or "").strip()
                if bc and bc not in by_barcode:
                    by_barcode[bc] = code
        return by_name, by_barcode

    def _match(self, name, barcode, product_maps, inv_maps, inv_available):
        if not inv_available:
            return "", 0.0, "missing_version", "当前周期没有库存版本"
        pn, pb = product_maps
        by_code, by_inv_name = inv_maps
        norm = normalize_name(name)
        code = pn.get(norm) or (pb.get(str(barcode).strip()) if barcode else None)
        if code and code in by_code:
            return code, by_code[code], "matched", "按商品名称/条码桥接库存编码"
        if norm and norm in by_inv_name:
            return code or "", by_inv_name[norm], "name_matched", "按规范化名称匹配库存"
        if code:
            return code, 0.0, "not_found", "商品主数据有编码但库存中未找到"
        return "", 0.0, "not_found", "未匹配到商品主数据或库存"

    def _build_products(self, conn, entries, product_version_id, inventory_version_id):
        pm = self._product_maps(conn, product_version_id)
        im = self._inventory_maps(conn, inventory_version_id)
        out = []
        for i, e in enumerate(entries):
            code, stock_box, status, note = self._match(str(e.get("name") or ""), str(e.get("barcode") or ""), pm, im, bool(inventory_version_id))
            carton = box_to_carton(stock_box)
            out.append({
                "item_id": e.get("item_id"), "seq": int(e.get("seq") or i + 1),
                "name": str(e.get("name") or "").strip(), "barcode": str(e.get("barcode") or "").strip(),
                "manufacturer": str(e.get("manufacturer") or "").strip(), "inventory_code": code,
                "points": int(e.get("current_points") or 0),
                "priority": e.get("priority") if e.get("priority") is not None else i + 1,
                "sort_order": e.get("sort_order") if e.get("sort_order") is not None else i + 1,
                "stock_box": round(stock_box, 6), "stock_carton": round(carton, 6),
                "target_box": round(stock_box, 6), "target_carton": round(carton, 6),
                "enabled": 1, "match_status": status, "match_note": note, "target_follows_stock": 1,
            })
        return out

    def _list_scenarios(self, conn, cycle_id=None):
        sql = "SELECT s.*, (SELECT COUNT(*) FROM point_estimate_products p WHERE p.scenario_id=s.id) AS product_count, (SELECT COUNT(*) FROM point_estimate_products p WHERE p.scenario_id=s.id AND p.enabled=1) AS enabled_count FROM point_estimate_scenarios s"
        params = []
        if cycle_id is not None:
            sql += " WHERE s.cycle_id=?"
            params.append(int(cycle_id))
        sql += " ORDER BY s.updated_at DESC, s.id DESC"
        out = []
        for r in conn.execute(sql, params):
            d = dict(r)
            d["boundaries"] = json.loads(d.get("boundaries_json") or "[]")
            d["guard"] = json.loads(d.get("guard_json") or "{}")
            out.append(d)
        return out

    def list_scenarios(self, cycle_id=None):
        with self._connection() as conn:
            return self._list_scenarios(conn, cycle_id)

    def _row(self, conn, sid):
        r = conn.execute("SELECT * FROM point_estimate_scenarios WHERE id=?", (sid,)).fetchone()
        if r is None:
            raise NotFoundError(f"积分测算方案 {sid} 不存在")
        return dict(r)

    def _products(self, conn, sid, boundaries):
        n = len(boundaries)
        caps_map = {}
        for r in conn.execute("SELECT product_id, tier_seq, cap FROM point_estimate_caps WHERE scenario_id=?", (sid,)):
            caps_map.setdefault(int(r["product_id"]), {})[int(r["tier_seq"])] = int(r["cap"] or 0)
        out = []
        rows = conn.execute("""
            SELECT * FROM point_estimate_products WHERE scenario_id=?
            ORDER BY CASE WHEN priority IS NULL THEN 999999999 ELSE priority END,
                     CASE WHEN sort_order IS NULL THEN 999999999 ELSE sort_order END, seq, id
        """, (sid,)).fetchall()
        for r in rows:
            d = dict(r)
            d["caps"] = [caps_map.get(int(r["id"]), {}).get(seq, 0) for seq in range(1, n + 1)]
            d["enabled"] = bool(d["enabled"])
            d["target_follows_stock"] = bool(d.get("target_follows_stock"))
            out.append(d)
        return out

    def get_scenario(self, sid):
        with self._connection() as conn:
            row = self._row(conn, sid)
            boundaries = [int(x) for x in json.loads(row.get("boundaries_json") or "[]")]
            products = self._products(conn, sid, boundaries)
            revisions = [dict(x) for x in conn.execute("SELECT id, revision, action, note, created_at FROM point_estimate_revisions WHERE scenario_id=? ORDER BY revision DESC, id DESC LIMIT 20", (sid,))]
        data = dict(row)
        data.pop("boundaries_json", None)
        data.pop("guard_json", None)
        data["boundaries"] = boundaries
        data["tiers"] = build_tiers(boundaries) if boundaries else []
        data["guard"] = json.loads(row.get("guard_json") or "{}")
        data["products"] = products
        data["revisions"] = revisions
        return data

    def _save_rev(self, conn, sid, revision, action, note=""):
        row = self._row(conn, sid)
        boundaries = [int(x) for x in json.loads(row.get("boundaries_json") or "[]")]
        products = self._products(conn, sid, boundaries)
        snap = {
            "name": row["name"], "status": row["status"], "boundaries": boundaries,
            "guard": json.loads(row.get("guard_json") or "{}"),
            "products": [{k: p.get(k) for k in ("id", "item_id", "seq", "name", "barcode", "inventory_code", "points", "priority", "sort_order", "stock_box", "stock_carton", "target_box", "target_carton", "enabled", "match_status", "caps")} for p in products],
        }
        conn.execute("INSERT INTO point_estimate_revisions (scenario_id, revision, action, note, snapshot_json, created_at) VALUES (?,?,?,?,?,?)",
                     (sid, revision, action, note, json.dumps(snap, ensure_ascii=False), _now()))

    def _insert_product(self, conn, sid, p):
        cur = conn.execute("""
            INSERT INTO point_estimate_products (
                scenario_id, item_id, seq, name, barcode, manufacturer, inventory_code,
                points, priority, sort_order, stock_box, stock_carton, target_box,
                target_carton, enabled, match_status, match_note, target_follows_stock
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            sid, p.get("item_id"), p.get("seq", 0), p.get("name", ""), p.get("barcode", ""),
            p.get("manufacturer", ""), p.get("inventory_code", ""), int(p.get("points") or 0),
            p.get("priority"), p.get("sort_order"), float(p.get("stock_box") or 0),
            float(p.get("stock_carton") or 0), float(p.get("target_box") or 0),
            float(p.get("target_carton") or 0), 1 if p.get("enabled", True) else 0,
            p.get("match_status", ""), p.get("match_note", ""), 1 if p.get("target_follows_stock", True) else 0,
        ))
        return int(cur.lastrowid)

    def create_scenario(self, cycle_id=None, name=None):
        with self._connection() as conn:
            src = self._sources(conn, cycle_id)
            if src.get("customer_version") is None:
                raise PointEstimateError("当前周期尚未上传客户积分")
            if not src.get("boundaries"):
                raise PointEstimateError("尚未配置积分区间方案")
            if src.get("incentive_period") is None:
                raise PointEstimateError("当前周期尚未生成激励期")
            if not src["entries"]:
                raise PointEstimateError("当前激励期没有启用商品，请先在「商品积分 · 激励商品积分」启用")
            products = self._build_products(conn, src["entries"], (src.get("product_version") or {}).get("id"), (src.get("inventory_version") or {}).get("id"))
            cycle = src["cycle"]
            sname = str(name or "").strip() or f"{cycle.get('label') or cycle.get('period_key')} 积分测算"
            c = src.get("customer_version") or {}
            inv = src.get("inventory_version") or {}
            inc = src.get("incentive_period") or {}
            pr = src.get("point_range") or {}
            pv = src.get("product_version") or {}
            now = _now()
            cur = conn.execute("""
                INSERT INTO point_estimate_scenarios (
                    name, cycle_id, cycle_label, cycle_start, cycle_end,
                    customer_version_id, customer_version_key, inventory_version_id, inventory_version_key,
                    incentive_period_id, incentive_version_key, incentive_period_date,
                    point_range_version_id, point_range_plan_date, product_version_id, product_version_key,
                    boundaries_json, guard_json, status, revision, source_note, created_at, updated_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'draft', 1, ?, ?, ?)
            """, (
                sname, cycle["id"], cycle.get("label", ""), cycle.get("period_start", ""), cycle.get("period_end", ""),
                c.get("id"), c.get("version_key", ""), inv.get("id"), inv.get("version_key", ""),
                inc.get("id"), inc.get("version_key", ""), inc.get("version_date", ""),
                pr.get("id"), pr.get("plan_date", ""), pv.get("id"), pv.get("version_key", ""),
                json.dumps(src["boundaries"]), json.dumps(DEFAULT_GUARD),
                f"客户积分：{c.get('version_key','缺失')}；商品库存：{inv.get('version_key','缺失')}；激励期：{inc.get('version_date','缺失')}；积分区间：{pr.get('plan_date','缺失')}",
                now, now,
            ))
            sid = int(cur.lastrowid)
            for p in products:
                pid = self._insert_product(conn, sid, p)
                for idx, lower in enumerate(src["boundaries"]):
                    conn.execute("INSERT INTO point_estimate_caps (scenario_id, product_id, tier_seq, tier_lower, cap) VALUES (?,?,?,?,0)", (sid, pid, idx + 1, lower))
            self._save_rev(conn, sid, 1, "create", "新建方案")
        return self.get_scenario(sid)

    def _resolve_manual_inventory(self, conn, scenario, code, name, barcode):
        by_code, _ = self._inventory_maps(conn, scenario.get("inventory_version_id"))
        code = str(code or "").strip()
        if code:
            if code in by_code:
                box = by_code[code]
                return code, box, "manual", "手工指定库存编码", box_to_carton(box)
            return code, 0.0, "manual_missing", "手工指定的库存编码在当前库存版本中不存在", 0.0
        pm = self._product_maps(conn, scenario.get("product_version_id"))
        im = self._inventory_maps(conn, scenario.get("inventory_version_id"))
        mc, box, status, note = self._match(name, barcode, pm, im, scenario.get("inventory_version_id") is not None)
        return mc, box, status, note, box_to_carton(box)

    def update_scenario(self, sid, payload, base_revision=None):
        with self._connection() as conn:
            sc = self._row(conn, sid)
            if base_revision is not None and int(base_revision) != int(sc["revision"]):
                raise PointEstimateConflictError("积分测算方案已被其他页面更新，请刷新后重试")
            if sc.get("status") == "confirmed":
                raise PointEstimateError("已定稿方案只读，请复制后再修改")
            boundaries = [int(x) for x in json.loads(sc.get("boundaries_json") or "[]")]
            products = self._products(conn, sid, boundaries)
            pmap = {int(p["id"]): p for p in products}
            name = sc["name"]
            if payload.get("name") is not None:
                name = str(payload.get("name") or "").strip()
                if not name or len(name) > 80:
                    raise PointEstimateError("方案名称不能为空且不能超过 80 个字符")
            guard = json.loads(sc.get("guard_json") or "{}")
            if payload.get("guard") is not None:
                gp = payload["guard"]
                try:
                    ratio = float(gp.get("retention_ratio", guard.get("retention_ratio", DEFAULT_GUARD["retention_ratio"])))
                    min_units = int(gp.get("min_units", guard.get("min_units", DEFAULT_GUARD["min_units"])))
                except (TypeError, ValueError) as exc:
                    raise PointEstimateError("保底口径参数必须为数字") from exc
                if not (0 <= ratio <= 1) or min_units < 0:
                    raise PointEstimateError("保底口径参数无效")
                guard = {"retention_ratio": ratio, "min_units": min_units}
            for item in payload.get("products") or []:
                pid = int(item.get("id"))
                old = pmap.get(pid)
                if old is None:
                    raise PointEstimateError("提交的商品不属于当前测算方案")
                updates, values = [], []
                if "priority" in item:
                    updates.append("priority=?")
                    values.append(_int_or_none(item.get("priority")))
                if "sort_order" in item:
                    updates.append("sort_order=?")
                    values.append(_int_or_none(item.get("sort_order")))
                if "points" in item:
                    try:
                        pts = int(item.get("points") or 0)
                    except (TypeError, ValueError) as exc:
                        raise PointEstimateError("本期积分必须为非负整数") from exc
                    if pts < 0:
                        raise PointEstimateError("本期积分不能为负数")
                    updates.append("points=?")
                    values.append(pts)
                if "enabled" in item:
                    updates.append("enabled=?")
                    values.append(1 if item.get("enabled") else 0)
                target_changed = False
                new_tc = None
                if item.get("target_carton") is not None:
                    try:
                        new_tc = float(item["target_carton"])
                    except (TypeError, ValueError) as exc:
                        raise PointEstimateError("目标条数必须为数字") from exc
                elif item.get("target_box") is not None:
                    try:
                        new_tc = box_to_carton(item["target_box"])
                    except (TypeError, ValueError) as exc:
                        raise PointEstimateError("目标箱数必须为数字") from exc
                if new_tc is not None:
                    if new_tc < 0:
                        raise PointEstimateError("目标值不能为负数")
                    target_changed = abs(new_tc - float(old["target_carton"])) > 1e-6
                    updates.extend(["target_carton=?", "target_box=?"])
                    values.extend([round(new_tc, 6), carton_to_box(new_tc)])
                    if target_changed:
                        updates.append("target_follows_stock=?")
                        values.append(0)
                if "inventory_code" in item:
                    submitted = str(item.get("inventory_code") or "").strip()
                    if submitted != str(old["inventory_code"] or "").strip():
                        code, box, status, note, carton = self._resolve_manual_inventory(conn, sc, submitted, old["name"], old["barcode"])
                        updates.extend(["inventory_code=?", "stock_box=?", "stock_carton=?", "match_status=?", "match_note=?"])
                        values.extend([code, round(box, 6), round(carton, 6), status, note])
                        if old.get("target_follows_stock") and not target_changed:
                            updates.extend(["target_box=?", "target_carton=?"])
                            values.extend([round(box, 6), round(carton, 6)])
                if updates:
                    values.append(pid)
                    conn.execute(f"UPDATE point_estimate_products SET {', '.join(updates)} WHERE id=?", values)
            n_tiers = len(boundaries)
            for item in payload.get("caps") or []:
                pid, seq = int(item.get("product_id")), int(item.get("tier_seq"))
                if pid not in pmap:
                    raise PointEstimateError("提交的上限对应的商品不属于当前方案")
                if not (1 <= seq <= n_tiers):
                    raise PointEstimateError("提交的上限积分段无效")
                try:
                    cap = int(item.get("cap") or 0)
                except (TypeError, ValueError) as exc:
                    raise PointEstimateError("兑换上限必须为非负整数") from exc
                if cap < 0:
                    raise PointEstimateError("兑换上限不能为负数")
                conn.execute("UPDATE point_estimate_caps SET cap=?, tier_lower=? WHERE product_id=? AND tier_seq=?", (cap, boundaries[seq - 1], pid, seq))
            revision = int(sc["revision"]) + 1
            conn.execute("UPDATE point_estimate_scenarios SET name=?, guard_json=?, revision=?, updated_at=? WHERE id=?",
                         (name, json.dumps(guard, ensure_ascii=False), revision, _now(), sid))
            self._save_rev(conn, sid, revision, "save", "保存方案配置")
        return self.get_scenario(sid)

    def duplicate_scenario(self, sid, name=None):
        with self._connection() as conn:
            sc = self._row(conn, sid)
            boundaries = [int(x) for x in json.loads(sc.get("boundaries_json") or "[]")]
            products = self._products(conn, sid, boundaries)
            new_name = str(name or "").strip() or f"{sc['name']} 副本"
            now = _now()
            cur = conn.execute("""
                INSERT INTO point_estimate_scenarios (
                    name, cycle_id, cycle_label, cycle_start, cycle_end, customer_version_id, customer_version_key,
                    inventory_version_id, inventory_version_key, incentive_period_id, incentive_version_key,
                    incentive_period_date, point_range_version_id, point_range_plan_date, product_version_id,
                    product_version_key, boundaries_json, guard_json, status, revision, source_note, created_at, updated_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'draft',1,?,?,?)
            """, (
                new_name, sc["cycle_id"], sc["cycle_label"], sc["cycle_start"], sc["cycle_end"],
                sc["customer_version_id"], sc["customer_version_key"], sc["inventory_version_id"],
                sc["inventory_version_key"], sc["incentive_period_id"], sc["incentive_version_key"],
                sc["incentive_period_date"], sc["point_range_version_id"], sc["point_range_plan_date"],
                sc["product_version_id"], sc["product_version_key"], sc["boundaries_json"],
                sc["guard_json"], sc["source_note"], now, now,
            ))
            new_id = int(cur.lastrowid)
            for p in products:
                new_pid = self._insert_product(conn, new_id, p)
                for idx, cap in enumerate(p["caps"]):
                    lower = boundaries[idx] if idx < len(boundaries) else 0
                    conn.execute("INSERT INTO point_estimate_caps (scenario_id, product_id, tier_seq, tier_lower, cap) VALUES (?,?,?,?,?)", (new_id, new_pid, idx + 1, lower, int(cap)))
            self._save_rev(conn, new_id, 1, "duplicate", f"复制自 {sid}")
        return self.get_scenario(new_id)

    def confirm_scenario(self, sid):
        with self._connection() as conn:
            sc = self._row(conn, sid)
            if sc.get("status") == "confirmed":
                return self.get_scenario(sid)
            rev = int(sc["revision"]) + 1
            now = _now()
            conn.execute("UPDATE point_estimate_scenarios SET status='confirmed', confirmed_at=?, revision=?, updated_at=? WHERE id=?", (now, rev, now, sid))
            self._save_rev(conn, sid, rev, "confirm", "方案定稿")
        return self.get_scenario(sid)

    def delete_scenario(self, sid):
        with self._connection() as conn:
            sc = self._row(conn, sid)
            if sc.get("status") == "confirmed":
                raise PointEstimateError("已定稿方案不能删除")
            conn.execute("DELETE FROM point_estimate_scenarios WHERE id=?", (sid,))

    def sync_priority_to_incentive(self, sid):
        with self._connection() as conn:
            sc = self._row(conn, sid)
            if sc.get("incentive_period_id") is None:
                raise PointEstimateError("方案没有关联激励期")
            products = self._products(conn, sid, [int(x) for x in json.loads(sc.get("boundaries_json") or "[]")])
            enabled = sorted([p for p in products if p.get("enabled")], key=product_order_key)
            for rank, p in enumerate(enabled, start=1):
                conn.execute("UPDATE point_estimate_products SET priority=?, sort_order=? WHERE id=?", (rank, rank, p["id"]))
                if p.get("item_id") is not None:
                    conn.execute("UPDATE incentive_point_entries SET priority=?, sort_order=? WHERE small_version_id=? AND item_id=?", (rank, rank, sc["incentive_period_id"], p["item_id"]))
            rev = int(sc["revision"]) + 1
            conn.execute("UPDATE point_estimate_scenarios SET revision=?, updated_at=? WHERE id=?", (rev, _now(), sid))
            self._save_rev(conn, sid, rev, "sync_priority", "优先级同步回激励商品积分")
        return self.get_scenario(sid)

    def refresh_source(self, sid):
        with self._connection() as conn:
            sc = self._row(conn, sid)
            if sc.get("status") == "confirmed":
                raise PointEstimateError("已定稿方案只读，请复制后再刷新")
            old_b = [int(x) for x in json.loads(sc.get("boundaries_json") or "[]")]
            old_products = self._products(conn, sid, old_b)
            old_by_name = {normalize_name(p["name"]): p for p in old_products}
            cap_lookup = {}
            for p in old_products:
                for idx, cap in enumerate(p["caps"]):
                    if idx < len(old_b):
                        cap_lookup[(normalize_name(p["name"]), int(old_b[idx]))] = int(cap)
            src = self._sources(conn, int(sc["cycle_id"]))
            if src.get("customer_version") is None or not src.get("boundaries"):
                raise PointEstimateError("当前周期数据源尚未就绪")
            if src.get("incentive_period") is None:
                raise PointEstimateError("当前周期尚未生成激励期")
            if not src["entries"]:
                raise PointEstimateError("当前激励期没有启用商品")
            boundaries = list(src["boundaries"])
            new_products = self._build_products(conn, src["entries"], (src.get("product_version") or {}).get("id"), (src.get("inventory_version") or {}).get("id"))
            for p in new_products:
                old = old_by_name.get(normalize_name(p["name"]))
                if old:
                    p["priority"], p["sort_order"] = old.get("priority"), old.get("sort_order")
                    p["enabled"] = 1 if old.get("enabled") else 0
                    if not old.get("target_follows_stock"):
                        p["target_box"], p["target_carton"], p["target_follows_stock"] = old["target_box"], old["target_carton"], 0
            conn.execute("DELETE FROM point_estimate_products WHERE scenario_id=?", (sid,))
            for p in new_products:
                pid = self._insert_product(conn, sid, p)
                for idx, lower in enumerate(boundaries):
                    cap = cap_lookup.get((normalize_name(p["name"]), int(lower)), 0)
                    conn.execute("INSERT INTO point_estimate_caps (scenario_id, product_id, tier_seq, tier_lower, cap) VALUES (?,?,?,?,?)", (sid, pid, idx + 1, lower, cap))
            c, inv, inc, pr, pv = (src.get(k) or {} for k in ("customer_version", "inventory_version", "incentive_period", "point_range", "product_version"))
            rev = int(sc["revision"]) + 1
            conn.execute("""
                UPDATE point_estimate_scenarios SET customer_version_id=?, customer_version_key=?,
                    inventory_version_id=?, inventory_version_key=?, incentive_period_id=?, incentive_version_key=?,
                    incentive_period_date=?, point_range_version_id=?, point_range_plan_date=?,
                    product_version_id=?, product_version_key=?, boundaries_json=?, revision=?, updated_at=? WHERE id=?
            """, (
                c.get("id"), c.get("version_key", ""), inv.get("id"), inv.get("version_key", ""),
                inc.get("id"), inc.get("version_key", ""), inc.get("version_date", ""),
                pr.get("id"), pr.get("plan_date", ""), pv.get("id"), pv.get("version_key", ""),
                json.dumps(boundaries), rev, _now(), sid,
            ))
            self._save_rev(conn, sid, rev, "refresh_source", "刷新数据源")
        return self.get_scenario(sid)

    def get_customers(self, sid):
        with self._connection() as conn:
            sc = self._row(conn, sid)
            vid = sc.get("customer_version_id")
            if vid is None:
                raise PointEstimateError("方案未关联客户积分版本")
            rows = conn.execute("""
                SELECT customer_code, customer_name, district, market_dept, manager_name,
                       tier_text, business_type, available_points, review_status
                FROM customer_records WHERE version_id=? ORDER BY row_no, id
            """, (vid,)).fetchall()
        if not rows:
            raise PointEstimateError("当前客户积分版本没有客户记录")
        return [dict(r) for r in rows]
