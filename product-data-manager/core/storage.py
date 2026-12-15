from __future__ import annotations

import os
import sqlite3
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from .cleaner import CleanResult
from .filtering import apply_filters


BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "app.db"


class VersionExistsError(Exception):
    pass


class NotFoundError(Exception):
    pass


class ReviewError(Exception):
    pass


_PRODUCT_COLUMNS = """
    id, version_id, row_no, code, name, manufacturer, brand,
    pack_barcode, carton_barcode, transfer_price, wholesale_price,
    retail_price, price_class, anomaly_reasons, review_status,
    anomaly_cleared, reviewed_at
"""

_SORT_COLUMNS = {
    "row_no": "row_no",
    "code": "code",
    "name": "name",
    "manufacturer": "manufacturer",
    "brand": "brand",
    "pack_barcode": "pack_barcode",
    "carton_barcode": "carton_barcode",
    "transfer_price": "transfer_price",
    "wholesale_price": "wholesale_price",
    "retail_price": "retail_price",
    "price_class": "price_class",
    "review_status": "review_status",
    "tag": "tag",
}

_TAG_RANK = {"培育": 1, "激励": 2, "异常": 3, "无": 4}

_STATUS_CLAUSES = {
    "normal": "review_status = '正常'",
    "pending": "review_status = '待审核'",
    "cleared": "anomaly_cleared = 1",
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_key TEXT NOT NULL UNIQUE,
    source_filename TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    total_rows INTEGER NOT NULL,
    normal_rows INTEGER NOT NULL,
    pending_rows INTEGER NOT NULL,
    cleared_rows INTEGER NOT NULL,
    manufacturer_count INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    row_no INTEGER NOT NULL,
    code TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL DEFAULT '',
    manufacturer TEXT NOT NULL DEFAULT '',
    brand TEXT NOT NULL DEFAULT '',
    pack_barcode TEXT NOT NULL DEFAULT '',
    carton_barcode TEXT NOT NULL DEFAULT '',
    transfer_price REAL,
    wholesale_price REAL,
    retail_price REAL,
    price_class TEXT NOT NULL DEFAULT '',
    anomaly_reasons TEXT NOT NULL DEFAULT '',
    review_status TEXT NOT NULL DEFAULT '正常',
    anomaly_cleared INTEGER NOT NULL DEFAULT 0,
    reviewed_at TEXT,
    FOREIGN KEY (version_id) REFERENCES versions(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_products_version ON products(version_id);
CREATE INDEX IF NOT EXISTS idx_products_version_code ON products(version_id, code);
CREATE INDEX IF NOT EXISTS idx_products_version_status ON products(version_id, review_status);
"""


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _values(value: Any) -> list[str]:
    """把单值/数组筛选参数统一成去空字符串列表。"""
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    return [text] if text else []


class Storage:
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
                for row in connection.execute("SELECT id FROM versions").fetchall()
            ]
            for version_id in version_ids:
                self._refresh_stats(connection, version_id)

    # ---------- versions ----------

    def version_exists(self, version_key: str) -> bool:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM versions WHERE version_key = ?", (version_key,)
            ).fetchone()
            return row is not None

    def create_version(self, result: CleanResult) -> dict[str, Any]:
        total = result.total_rows
        pending = result.pending_rows
        normal = total - pending
        try:
            with self._connection() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO versions (
                        version_key, source_filename, uploaded_at,
                        total_rows, normal_rows, pending_rows,
                        cleared_rows, manufacturer_count
                    ) VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                    """,
                    (
                        result.version_key,
                        result.source_filename,
                        _now(),
                        total,
                        normal,
                        pending,
                        result.manufacturer_count,
                    ),
                )
                version_id = int(cursor.lastrowid)
                connection.executemany(
                    """
                    INSERT INTO products (
                        version_id, row_no, code, name, manufacturer, brand,
                        pack_barcode, carton_barcode, transfer_price,
                        wholesale_price, retail_price, price_class,
                        anomaly_reasons, review_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            version_id,
                            row.row_no,
                            row.code,
                            row.name,
                            row.manufacturer,
                            row.brand,
                            row.pack_barcode,
                            row.carton_barcode,
                            row.transfer_price,
                            row.wholesale_price,
                            row.retail_price,
                            row.price_class,
                            row.anomaly_reasons,
                            row.review_status,
                        )
                        for row in result.rows
                    ],
                )
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc).upper():
                raise VersionExistsError(
                    f"版本 {result.version_key} 已存在，请勿重复上传"
                ) from exc
            raise
        return self.get_version(version_id)

    def list_versions(self) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM versions ORDER BY version_key DESC"
            ).fetchall()
            return [dict(row) for row in rows]

    def get_version(self, version_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM versions WHERE id = ?", (version_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"版本 {version_id} 不存在")
        return dict(row)

    def delete_version(self, version_id: int) -> None:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM versions WHERE id = ?", (version_id,)
            )
            if cursor.rowcount == 0:
                raise NotFoundError(f"版本 {version_id} 不存在")

    # ---------- products ----------

    def query_products(
        self,
        version_id: int,
        *,
        search: str = "",
        manufacturer: Any = "",
        price_class: Any = "",
        tags: Any = "",
        status: Any = "all",
        filters: dict[str, Any] | None = None,
        sort: str = "row_no",
        order: str = "asc",
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        self.get_version(version_id)

        extra = dict(filters or {})
        manufacturers = _values(extra.get("manufacturer", manufacturer))
        price_classes = _values(extra.get("price_class", price_class))
        tag_values = _values(extra.get("tags", tags))
        statuses = _values(extra.get("status", status))
        remaining = {
            key: value
            for key, value in extra.items()
            if key not in {"manufacturer", "price_class", "tags", "status"}
        }
        keyword = search.strip().lower()

        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT {_PRODUCT_COLUMNS}
                FROM products
                WHERE version_id = ?
                ORDER BY row_no ASC, id ASC
                """,
                (version_id,),
            ).fetchall()
            tag_map = self._tag_map(connection, version_id)

        items: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            tag = tag_map.get(str(item.get("carton_barcode") or ""), "无")
            item["tag"] = tag
            item["tag_anomaly"] = tag == "异常"
            if keyword and not any(
                keyword in str(item.get(field) or "").lower()
                for field in (
                    "code",
                    "name",
                    "manufacturer",
                    "brand",
                    "pack_barcode",
                    "carton_barcode",
                )
            ):
                continue
            if manufacturers and item["manufacturer"] not in manufacturers:
                continue
            if price_classes and item["price_class"] not in price_classes:
                continue
            if tag_values and tag not in tag_values:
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

        items = apply_filters(items, remaining, kind="product")

        field = sort if sort in _SORT_COLUMNS else "row_no"
        descending = order.lower() == "desc"

        def sort_key(item: dict[str, Any]) -> Any:
            value = item.get(field)
            if field == "tag":
                value = _TAG_RANK.get(str(value), 9)
            return value.lower() if isinstance(value, str) else value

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

    def _tag_map(
        self, connection: sqlite3.Connection, version_id: int
    ) -> dict[str, str]:
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(versions)"
            ).fetchall()
        }
        if "cycle_id" not in columns:
            return {}
        exists = connection.execute(
            """
            SELECT 1 FROM sqlite_master
            WHERE type = 'table' AND name = 'product_point_versions'
            """
        ).fetchone()
        if exists is None:
            return {}
        row = connection.execute(
            "SELECT cycle_id FROM versions WHERE id = ?", (version_id,)
        ).fetchone()
        cycle_id = row["cycle_id"] if row is not None else None
        if cycle_id is None:
            return {}
        point_version = connection.execute(
            """
            SELECT id FROM product_point_versions
            WHERE cycle_id = ?
            ORDER BY version_key DESC, id DESC LIMIT 1
            """,
            (int(cycle_id),),
        ).fetchone()
        if point_version is None:
            return {}
        small = connection.execute(
            """
            SELECT id FROM product_point_small_versions
            WHERE version_id = ?
            ORDER BY version_date DESC, revision DESC, id DESC LIMIT 1
            """,
            (int(point_version["id"]),),
        ).fetchone()
        if small is None:
            return {}

        nurture_barcodes = {
            str(row["barcode"] or "")
            for row in connection.execute(
                """
                SELECT i.barcode
                FROM product_point_entries e
                JOIN product_point_items i ON i.id = e.item_id
                WHERE e.small_version_id = ? AND e.is_enabled = 1
                """,
                (int(small["id"]),),
            ).fetchall()
        }
        incentive_period = connection.execute(
            """
            SELECT version_id FROM incentive_point_small_versions
            WHERE nurture_small_version_id = ?
            ORDER BY version_date DESC, revision DESC, id DESC LIMIT 1
            """,
            (int(small["id"]),),
        ).fetchone()
        incentive_barcodes: set[str] = set()
        if incentive_period is not None:
            incentive_barcodes = {
                str(row["barcode"] or "")
                for row in connection.execute(
                    """
                    SELECT i.barcode
                    FROM incentive_point_entries e
                    JOIN incentive_point_items i ON i.id = e.item_id
                    WHERE e.small_version_id = ? AND e.is_enabled = 1
                    """,
                    (int(incentive_period["version_id"]),),
                ).fetchall()
            }

        result: dict[str, str] = {}
        for barcode in nurture_barcodes | incentive_barcodes:
            if not barcode:
                continue
            in_nurture = barcode in nurture_barcodes
            in_incentive = barcode in incentive_barcodes
            if in_nurture and in_incentive:
                result[barcode] = "异常"
            elif in_nurture:
                result[barcode] = "培育"
            else:
                result[barcode] = "激励"
        return result

    def get_all_products(self, version_id: int) -> list[dict[str, Any]]:
        self.get_version(version_id)
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT {_PRODUCT_COLUMNS}
                FROM products
                WHERE version_id = ?
                ORDER BY row_no ASC, id ASC
                """,
                (version_id,),
            ).fetchall()
            tag_map = self._tag_map(connection, version_id)
        products = []
        for row in rows:
            item = dict(row)
            item["tag"] = tag_map.get(
                str(item.get("carton_barcode") or ""), "无"
            )
            item["tag_anomaly"] = item["tag"] == "异常"
            products.append(item)
        return products

    def get_product(self, product_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                f"SELECT {_PRODUCT_COLUMNS} FROM products WHERE id = ?",
                (product_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"记录 {product_id} 不存在")
        return dict(row)

    def add_product(
        self, version_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        self.get_version(version_id)
        code = str(payload.get("code") or "").strip()
        name = str(payload.get("name") or "").strip()
        if not code or not name:
            raise ValueError("卷烟编码和卷烟名称为必填项")

        def text(key: str) -> str:
            value = payload.get(key)
            return "" if value is None else str(value).strip()

        def number(key: str) -> float | None:
            value = payload.get(key)
            if value is None or value == "":
                return None
            try:
                return float(value)
            except (TypeError, ValueError):
                return None

        with self._connection() as connection:
            max_row = connection.execute(
                "SELECT COALESCE(MAX(row_no), 0) AS row_no FROM products "
                "WHERE version_id = ?",
                (version_id,),
            ).fetchone()
            cursor = connection.execute(
                """
                INSERT INTO products (
                    version_id, row_no, code, name, manufacturer, brand,
                    pack_barcode, carton_barcode, transfer_price,
                    wholesale_price, retail_price, price_class,
                    anomaly_reasons, review_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '正常')
                """,
                (
                    version_id,
                    int(max_row["row_no"] or 0) + 1,
                    code,
                    name,
                    text("manufacturer"),
                    text("brand"),
                    text("pack_barcode"),
                    text("carton_barcode"),
                    number("transfer_price"),
                    number("wholesale_price"),
                    number("retail_price"),
                    text("price_class"),
                ),
            )
            product_id = int(cursor.lastrowid)
            self._refresh_stats(connection, version_id)
        return {
            "product": self.get_product(product_id),
            "version": self.get_version(version_id),
        }

    # ---------- review ----------

    def review_product(self, product_id: int, action: str) -> dict[str, Any]:
        if action not in ("clear", "restore"):
            raise ReviewError("不支持的操作类型")

        with self._connection() as connection:
            row = connection.execute(
                "SELECT id, version_id, anomaly_reasons FROM products WHERE id = ?",
                (product_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"记录 {product_id} 不存在")
            if not row["anomaly_reasons"]:
                raise ReviewError("该记录没有异常标记，无需审核")

            if action == "clear":
                connection.execute(
                    """
                    UPDATE products
                    SET review_status = '正常', anomaly_cleared = 1, reviewed_at = ?
                    WHERE id = ?
                    """,
                    (_now(), product_id),
                )
            else:
                connection.execute(
                    """
                    UPDATE products
                    SET review_status = '待审核', anomaly_cleared = 0, reviewed_at = NULL
                    WHERE id = ?
                    """,
                    (product_id,),
                )
            self._refresh_stats(connection, row["version_id"])
            version_id = int(row["version_id"])

        return {
            "product": self.get_product(product_id),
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
                FROM products WHERE id IN ({placeholders})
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
                        UPDATE products
                        SET review_status = '正常', anomaly_cleared = 1,
                            reviewed_at = ?
                        WHERE id = ?
                        """,
                        [(now, record_id) for record_id in eligible],
                    )
                else:
                    connection.executemany(
                        """
                        UPDATE products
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
                SELECT DISTINCT version_id FROM products
                WHERE id IN ({placeholders})
                """,
                ids,
            ).fetchall()
            cursor = connection.execute(
                f"DELETE FROM products WHERE id IN ({placeholders})",
                ids,
            )
            for row in rows:
                self._refresh_stats(connection, int(row["version_id"]))
        return {"deleted": cursor.rowcount}

    def _refresh_stats(self, connection: sqlite3.Connection, version_id: int) -> None:
        connection.execute(
            """
            UPDATE versions SET
                total_rows = (
                    SELECT COUNT(*) FROM products WHERE version_id = :version_id
                ),
                normal_rows = (
                    SELECT COUNT(*) FROM products
                    WHERE version_id = :version_id
                      AND review_status = '正常'
                ),
                pending_rows = (
                    SELECT COUNT(*) FROM products
                    WHERE version_id = :version_id
                      AND review_status = '待审核'
                ),
                cleared_rows = (
                    SELECT COUNT(*) FROM products
                    WHERE version_id = :version_id
                      AND anomaly_cleared = 1
                ),
                manufacturer_count = (
                    SELECT COUNT(DISTINCT manufacturer) FROM products
                    WHERE version_id = :version_id AND manufacturer <> ''
                )
            WHERE id = :version_id
            """,
            {"version_id": version_id},
        )

    # ---------- summary ----------

    def get_summary(self, version_id: int) -> dict[str, Any]:
        version = self.get_version(version_id)
        with self._connection() as connection:
            manufacturers = connection.execute(
                """
                SELECT manufacturer AS name, COUNT(*) AS count
                FROM products
                WHERE version_id = ? AND manufacturer <> ''
                GROUP BY manufacturer
                ORDER BY count DESC, manufacturer ASC
                """,
                (version_id,),
            ).fetchall()
            price_classes = connection.execute(
                """
                SELECT price_class AS name, COUNT(*) AS count
                FROM products
                WHERE version_id = ? AND price_class <> ''
                GROUP BY price_class
                ORDER BY count DESC, price_class ASC
                """,
                (version_id,),
            ).fetchall()
            combos = connection.execute(
                """
                SELECT manufacturer, price_class, COUNT(*) AS count
                FROM products
                WHERE version_id = ?
                GROUP BY manufacturer, price_class
                ORDER BY count DESC, manufacturer ASC, price_class ASC
                """,
                (version_id,),
            ).fetchall()
            tag_map = self._tag_map(connection, version_id)
            tag_counter: Counter[str] = Counter()
            for item in connection.execute(
                "SELECT carton_barcode FROM products WHERE version_id = ?",
                (version_id,),
            ).fetchall():
                tag_counter[tag_map.get(str(item["carton_barcode"] or ""), "无")] += 1
            pending_reasons = connection.execute(
                """
                SELECT anomaly_reasons FROM products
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
            "manufacturers": [dict(row) for row in manufacturers],
            "price_classes": [dict(row) for row in price_classes],
            "filter_options": [dict(row) for row in combos],
            "tags": [
                {"name": name, "count": tag_counter.get(name, 0)}
                for name in ("培育", "激励", "异常", "无")
            ],
            "reason_counts": [
                {"reason": reason, "count": count}
                for reason, count in reason_counter.most_common()
            ],
        }
