from __future__ import annotations

import os
import sqlite3
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from .cleaner import CleanResult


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
}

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
        manufacturer: str = "",
        price_class: str = "",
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
                    code LIKE ? ESCAPE '\\' OR name LIKE ? ESCAPE '\\'
                    OR manufacturer LIKE ? ESCAPE '\\' OR brand LIKE ? ESCAPE '\\'
                    OR pack_barcode LIKE ? ESCAPE '\\' OR carton_barcode LIKE ? ESCAPE '\\'
                )"""
            )
            params.extend([keyword] * 6)

        if manufacturer.strip():
            where.append("manufacturer = ?")
            params.append(manufacturer.strip())

        if price_class.strip():
            where.append("price_class = ?")
            params.append(price_class.strip())

        status_clause = _STATUS_CLAUSES.get(status)
        if status_clause:
            where.append(status_clause)

        sort_column = _SORT_COLUMNS.get(sort, "row_no")
        direction = "DESC" if order.lower() == "desc" else "ASC"
        if sort_column.endswith("_price"):
            order_by = f"({sort_column} IS NULL) ASC, {sort_column} {direction}"
        else:
            order_by = f"{sort_column} {direction}"

        where_sql = " AND ".join(where)
        page = max(1, page)
        page_size = min(max(1, page_size), 500)
        offset = (page - 1) * page_size

        with self._connection() as connection:
            total = connection.execute(
                f"SELECT COUNT(*) AS total FROM products WHERE {where_sql}",
                params,
            ).fetchone()["total"]
            rows = connection.execute(
                f"""
                SELECT {_PRODUCT_COLUMNS}
                FROM products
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
        return [dict(row) for row in rows]

    def get_product(self, product_id: int) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute(
                f"SELECT {_PRODUCT_COLUMNS} FROM products WHERE id = ?",
                (product_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"记录 {product_id} 不存在")
        return dict(row)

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
            "reason_counts": [
                {"reason": reason, "count": count}
                for reason, count in reason_counter.most_common()
            ],
        }
