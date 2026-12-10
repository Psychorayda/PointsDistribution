from __future__ import annotations

import argparse
import os
import socket
import tempfile
import threading
import time
import webbrowser
from datetime import date
from pathlib import Path
from urllib.parse import quote

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from core.archive_cleaner import clean_archive_file
from core.archive_exporter import build_archive_export
from core.archive_storage import ArchiveStorage
from core.cleaner import CleanError, clean_file, parse_version_key
from core.customer_cleaner import clean_customer_file
from core.customer_exporter import build_customer_export
from core.customer_storage import CustomerStorage
from core.exporter import build_export
from core.incentive_point_exporter import build_incentive_point_export
from core.incentive_point_storage import (
    IncentivePointConflictError,
    IncentivePointError,
    IncentivePointStorage,
)
from core.inventory_cleaner import clean_inventory_file, normalize_snapshot_date
from core.inventory_exporter import build_inventory_export
from core.inventory_storage import InventoryStorage
from core.price_cleaner import (
    clean_price_file,
    inspect_price_file,
    normalize_price_month,
)
from core.price_exporter import build_price_export
from core.price_storage import PriceStorage
from core.product_point_exporter import build_product_point_export
from core.product_point_storage import (
    ProductPointConflictError,
    ProductPointError,
    ProductPointStorage,
)
from core.point_range_storage import (
    DEFAULT_PLAN_DATE,
    POINT_RANGE_METRIC,
    PointRangeConflictError,
    PointRangeError,
    PointRangeStorage,
    PointRangeUnchangedError,
)
from core.storage import (
    NotFoundError,
    ReviewError,
    Storage,
    VersionExistsError,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024

app = FastAPI(title="商品、客户积分、客户档案、库存与价格数据管理", version="2.3.0")
store = Storage()
customer_store = CustomerStorage(store.db_path)
archive_store = ArchiveStorage(store.db_path)
inventory_store = InventoryStorage(store.db_path)
price_store = PriceStorage(store.db_path)
product_point_store = ProductPointStorage(store.db_path)
incentive_point_store = IncentivePointStorage(store.db_path)
point_range_store = PointRangeStorage(store.db_path)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ReviewPayload(BaseModel):
    action: str


class ProductQuery(BaseModel):
    search: str = ""
    manufacturer: str = ""
    price_class: str = ""
    status: str = "all"
    sort: str = "row_no"
    order: str = "asc"
    page: int = 1
    page_size: int = 50


class CustomerQuery(BaseModel):
    search: str = ""
    district: str = ""
    tier_text: str = ""
    business_type: str = ""
    status: str = "all"
    sort: str = "row_no"
    order: str = "asc"
    page: int = 1
    page_size: int = 50


class ArchiveQuery(BaseModel):
    search: str = ""
    market_dept: str = ""
    business_type: str = ""
    terminal_category: str = ""
    business_district: str = ""
    status: str = "all"
    sort: str = "row_no"
    order: str = "asc"
    page: int = 1
    page_size: int = 50


class InventoryQuery(BaseModel):
    search: str = ""
    status: str = "all"
    sort: str = "row_no"
    order: str = "asc"
    page: int = 1
    page_size: int = 50


class PriceQuery(BaseModel):
    search: str = ""
    manufacturer: str = ""
    price_class: str = ""
    relation: str = ""
    status: str = "all"
    sort: str = "row_no"
    order: str = "asc"
    page: int = 1
    page_size: int = 50


class PointRangePayload(BaseModel):
    boundaries: list[int]
    base_version_id: int | None = None
    base_revision: int | None = None


class ProductPointEntryPayload(BaseModel):
    item_id: int
    is_enabled: bool = False
    is_manual: bool = False
    current_points: int = 0


class ProductPointSavePayload(BaseModel):
    entries: list[ProductPointEntryPayload]
    base_date: str | None = None
    base_revision: int | None = None


class IncentivePointEntryPayload(BaseModel):
    item_id: int
    is_enabled: bool = False
    is_manual: bool = False
    current_points: int = 0


class IncentivePointSavePayload(BaseModel):
    entries: list[IncentivePointEntryPayload]
    base_revision: int | None = None


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)) -> dict:
    filename = Path(file.filename or "").name
    if not filename:
        raise HTTPException(status_code=400, detail="未获取到上传文件名")
    if Path(filename).suffix.lower() != ".xlsx":
        raise HTTPException(
            status_code=400,
            detail="仅支持 .xlsx 文件，请先将文件另存为 Excel 2007+ 格式",
        )

    try:
        version_key = parse_version_key(filename)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if store.version_exists(version_key):
        raise HTTPException(
            status_code=409,
            detail=f"版本 {version_key} 已存在，请勿重复上传",
        )

    payload = await file.read()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件超过 20MB，无法导入")
    if not payload:
        raise HTTPException(status_code=400, detail="上传的文件为空")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".xlsx"
        ) as temp_file:
            temp_file.write(payload)
            temp_path = Path(temp_file.name)

        result = clean_file(temp_path, filename)
        version = store.create_version(result)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except VersionExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)

    return version


@app.get("/api/versions")
def list_versions() -> list[dict]:
    return store.list_versions()


@app.delete("/api/versions/{version_id}")
def delete_version(version_id: int) -> dict[str, str]:
    try:
        store.delete_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted"}


@app.get("/api/versions/{version_id}/summary")
def version_summary(version_id: int) -> dict:
    try:
        return store.get_summary(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/versions/{version_id}/products")
def version_products(
    version_id: int,
    search: str = "",
    manufacturer: str = "",
    price_class: str = "",
    status: str = "all",
    sort: str = "row_no",
    order: str = "asc",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
) -> dict:
    return _query_products(
        version_id,
        search=search,
        manufacturer=manufacturer,
        price_class=price_class,
        status=status,
        sort=sort,
        order=order,
        page=page,
        page_size=page_size,
    )


@app.post("/api/versions/{version_id}/products/query")
def query_version_products(version_id: int, payload: ProductQuery) -> dict:
    return _query_products(
        version_id,
        search=payload.search,
        manufacturer=payload.manufacturer,
        price_class=payload.price_class,
        status=payload.status,
        sort=payload.sort,
        order=payload.order,
        page=payload.page,
        page_size=payload.page_size,
    )


def _query_products(version_id: int, **filters) -> dict:
    try:
        return store.query_products(version_id, **filters)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.patch("/api/products/{product_id}/review")
def review_product(product_id: int, payload: ReviewPayload) -> dict:
    try:
        return store.review_product(product_id, payload.action)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/versions/{version_id}/export")
def export_version(version_id: int) -> Response:
    try:
        version = store.get_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    all_rows = store.get_all_products(version_id)
    normal_rows = [
        row for row in all_rows if row["review_status"] == "正常"
    ]
    anomaly_rows = [row for row in all_rows if row["anomaly_reasons"]]

    data = build_export(version, normal_rows, anomaly_rows)
    filename = f"商品管理_清洗结果_{version['version_key']}.xlsx"
    headers = {
        "Content-Disposition": (
            "attachment; filename*=UTF-8''" + quote(filename)
        )
    }
    return Response(
        content=data,
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers=headers,
    )


@app.get("/api/customer/versions")
def list_customer_versions() -> list[dict]:
    return customer_store.list_versions()


@app.post("/api/customer/upload")
async def upload_customer(file: UploadFile = File(...)) -> dict:
    filename = Path(file.filename or "").name
    if not filename:
        raise HTTPException(status_code=400, detail="未获取到上传文件名")
    if Path(filename).suffix.lower() != ".xlsx":
        raise HTTPException(
            status_code=400,
            detail="仅支持 .xlsx 文件，请先将文件另存为 Excel 2007+ 格式",
        )

    try:
        version_key = parse_version_key(filename)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if customer_store.version_exists(version_key):
        raise HTTPException(
            status_code=409,
            detail=f"客户积分版本 {version_key} 已存在，请勿重复上传",
        )

    payload = await file.read()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件超过 20MB，无法导入")
    if not payload:
        raise HTTPException(status_code=400, detail="上传的文件为空")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".xlsx"
        ) as temp_file:
            temp_file.write(payload)
            temp_path = Path(temp_file.name)

        result = clean_customer_file(temp_path, filename)
        version = customer_store.create_version(result)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except VersionExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)

    return version


@app.delete("/api/customer/versions/{version_id}")
def delete_customer_version(version_id: int) -> dict[str, str]:
    try:
        customer_store.delete_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted"}


@app.get("/api/customer/versions/{version_id}/summary")
def customer_version_summary(version_id: int) -> dict:
    try:
        return customer_store.get_summary(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/customer/versions/{version_id}/records/query")
def query_customer_records(version_id: int, payload: CustomerQuery) -> dict:
    return _query_customer_records(
        version_id,
        search=payload.search,
        district=payload.district,
        tier_text=payload.tier_text,
        business_type=payload.business_type,
        status=payload.status,
        sort=payload.sort,
        order=payload.order,
        page=payload.page,
        page_size=payload.page_size,
    )


def _query_customer_records(version_id: int, **filters) -> dict:
    try:
        return customer_store.query_records(version_id, **filters)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.patch("/api/customer/records/{record_id}/review")
def review_customer_record(record_id: int, payload: ReviewPayload) -> dict:
    try:
        return customer_store.review_record(record_id, payload.action)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/customer/versions/{version_id}/export")
def export_customer_version(version_id: int) -> Response:
    try:
        version = customer_store.get_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    all_rows = customer_store.get_all_records(version_id)
    normal_rows = [
        row for row in all_rows if row["review_status"] == "正常"
    ]
    anomaly_rows = [row for row in all_rows if row["anomaly_reasons"]]

    data = build_customer_export(version, normal_rows, anomaly_rows)
    filename = f"客户积分_清洗结果_{version['version_key']}.xlsx"
    headers = {
        "Content-Disposition": (
            "attachment; filename*=UTF-8''" + quote(filename)
        )
    }
    return Response(
        content=data,
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers=headers,
    )


@app.get("/api/archive/versions")
def list_archive_versions() -> list[dict]:
    return archive_store.list_versions()


@app.post("/api/archive/upload")
async def upload_archive(file: UploadFile = File(...)) -> dict:
    filename = Path(file.filename or "").name
    if not filename:
        raise HTTPException(status_code=400, detail="未获取到上传文件名")
    if Path(filename).suffix.lower() != ".xlsx":
        raise HTTPException(
            status_code=400,
            detail="仅支持 .xlsx 文件，请先将文件另存为 Excel 2007+ 格式",
        )

    try:
        version_key = parse_version_key(filename)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if archive_store.version_exists(version_key):
        raise HTTPException(
            status_code=409,
            detail=f"客户档案版本 {version_key} 已存在，请勿重复上传",
        )

    payload = await file.read()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件超过 20MB，无法导入")
    if not payload:
        raise HTTPException(status_code=400, detail="上传的文件为空")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".xlsx"
        ) as temp_file:
            temp_file.write(payload)
            temp_path = Path(temp_file.name)

        result = clean_archive_file(temp_path, filename)
        version = archive_store.create_version(result)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except VersionExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)

    return version


@app.delete("/api/archive/versions/{version_id}")
def delete_archive_version(version_id: int) -> dict[str, str]:
    try:
        archive_store.delete_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted"}


@app.get("/api/archive/versions/{version_id}/summary")
def archive_version_summary(version_id: int) -> dict:
    try:
        return archive_store.get_summary(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/archive/versions/{version_id}/records/query")
def query_archive_records(version_id: int, payload: ArchiveQuery) -> dict:
    try:
        return archive_store.query_records(
            version_id,
            search=payload.search,
            market_dept=payload.market_dept,
            business_type=payload.business_type,
            terminal_category=payload.terminal_category,
            business_district=payload.business_district,
            status=payload.status,
            sort=payload.sort,
            order=payload.order,
            page=payload.page,
            page_size=payload.page_size,
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.patch("/api/archive/records/{record_id}/review")
def review_archive_record(record_id: int, payload: ReviewPayload) -> dict:
    try:
        return archive_store.review_record(record_id, payload.action)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/archive/versions/{version_id}/export")
def export_archive_version(version_id: int) -> Response:
    try:
        version = archive_store.get_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    all_rows = archive_store.get_all_records(version_id)
    normal_rows = [
        row for row in all_rows if row["review_status"] == "正常"
    ]
    anomaly_rows = [row for row in all_rows if row["anomaly_reasons"]]

    data = build_archive_export(version, normal_rows, anomaly_rows)
    filename = f"客户档案_清洗结果_{version['version_key']}.xlsx"
    headers = {
        "Content-Disposition": (
            "attachment; filename*=UTF-8''" + quote(filename)
        )
    }
    return Response(
        content=data,
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers=headers,
    )


@app.get("/api/inventory/versions")
def list_inventory_versions() -> list[dict]:
    return inventory_store.list_versions()


@app.post("/api/inventory/upload")
async def upload_inventory(
    file: UploadFile = File(...),
    snapshot_date: str = Form(...),
) -> dict:
    filename = Path(file.filename or "").name
    if not filename:
        raise HTTPException(status_code=400, detail="未获取到上传文件名")
    if Path(filename).suffix.lower() != ".xlsx":
        raise HTTPException(
            status_code=400,
            detail="仅支持 .xlsx 文件，请先将文件另存为 Excel 2007+ 格式",
        )

    try:
        version_key = normalize_snapshot_date(snapshot_date)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if inventory_store.version_exists(version_key):
        raise HTTPException(
            status_code=409,
            detail=f"库存版本 {version_key} 已存在，请先删除旧版本或选择其他日期",
        )

    payload = await file.read()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件超过 20MB，无法导入")
    if not payload:
        raise HTTPException(status_code=400, detail="上传的文件为空")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".xlsx"
        ) as temp_file:
            temp_file.write(payload)
            temp_path = Path(temp_file.name)

        result = clean_inventory_file(temp_path, filename, version_key)
        version = inventory_store.create_version(result)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except VersionExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)

    return version


@app.delete("/api/inventory/versions/{version_id}")
def delete_inventory_version(version_id: int) -> dict[str, str]:
    try:
        inventory_store.delete_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted"}


@app.get("/api/inventory/versions/{version_id}/summary")
def inventory_version_summary(version_id: int) -> dict:
    try:
        return inventory_store.get_summary(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/inventory/versions/{version_id}/records/query")
def query_inventory_records(version_id: int, payload: InventoryQuery) -> dict:
    try:
        return inventory_store.query_records(
            version_id,
            search=payload.search,
            status=payload.status,
            sort=payload.sort,
            order=payload.order,
            page=payload.page,
            page_size=payload.page_size,
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.patch("/api/inventory/records/{record_id}/review")
def review_inventory_record(record_id: int, payload: ReviewPayload) -> dict:
    try:
        return inventory_store.review_record(record_id, payload.action)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/inventory/history")
def inventory_history(code: str = "") -> list[dict]:
    return inventory_store.get_history(code)


@app.get("/api/inventory/versions/{version_id}/export")
def export_inventory_version(version_id: int) -> Response:
    try:
        version = inventory_store.get_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    all_rows = inventory_store.get_all_records(version_id)
    normal_rows = [
        row for row in all_rows if row["review_status"] == "正常"
    ]
    anomaly_rows = [row for row in all_rows if row["anomaly_reasons"]]

    data = build_inventory_export(version, normal_rows, anomaly_rows)
    filename = f"商品库存_清洗结果_{version['version_key']}.xlsx"
    headers = {
        "Content-Disposition": (
            "attachment; filename*=UTF-8''" + quote(filename)
        )
    }
    return Response(
        content=data,
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers=headers,
    )


@app.get("/api/price/versions")
def list_price_versions() -> list[dict]:
    return price_store.list_versions()


@app.post("/api/price/inspect")
async def inspect_price(
    file: UploadFile = File(...),
    file_modified: str = Form(""),
) -> dict:
    filename = Path(file.filename or "").name
    if not filename:
        raise HTTPException(status_code=400, detail="未获取到上传文件名")
    suffix = Path(filename).suffix.lower()
    if suffix not in (".xls", ".xlsx"):
        raise HTTPException(
            status_code=400,
            detail="仅支持 .xls 或 .xlsx 文件",
        )

    payload = await file.read()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件超过 20MB，无法导入")
    if not payload:
        raise HTTPException(status_code=400, detail="上传的文件为空")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=suffix
        ) as temp_file:
            temp_file.write(payload)
            temp_path = Path(temp_file.name)

        return inspect_price_file(temp_path, filename, file_modified)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)


@app.post("/api/price/upload")
async def upload_price(
    file: UploadFile = File(...),
    price_month: str = Form(...),
) -> dict:
    filename = Path(file.filename or "").name
    if not filename:
        raise HTTPException(status_code=400, detail="未获取到上传文件名")
    suffix = Path(filename).suffix.lower()
    if suffix not in (".xls", ".xlsx"):
        raise HTTPException(
            status_code=400,
            detail="仅支持 .xls 或 .xlsx 文件",
        )

    try:
        version_key = normalize_price_month(price_month)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if price_store.version_exists(version_key):
        raise HTTPException(
            status_code=409,
            detail=f"价格版本 {version_key} 已存在，请先删除旧版本或选择其他月份",
        )

    payload = await file.read()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件超过 20MB，无法导入")
    if not payload:
        raise HTTPException(status_code=400, detail="上传的文件为空")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=suffix
        ) as temp_file:
            temp_file.write(payload)
            temp_path = Path(temp_file.name)

        result = clean_price_file(temp_path, filename, version_key)
        version = price_store.create_version(result)
        try:
            product_point_store.create_from_price_version(
                version, price_store.get_all_records(version["id"])
            )
        except Exception as exc:  # noqa: BLE001 - 价格已入库，积分生成失败需提示
            version["product_point_error"] = str(exc)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except VersionExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)

    return version


@app.delete("/api/price/versions/{version_id}")
def delete_price_version(version_id: int) -> dict[str, str]:
    try:
        price_store.delete_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted"}


@app.get("/api/price/versions/{version_id}/summary")
def price_version_summary(version_id: int) -> dict:
    try:
        return price_store.get_summary(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/price/versions/{version_id}/records/query")
def query_price_records(version_id: int, payload: PriceQuery) -> dict:
    try:
        return price_store.query_records(
            version_id,
            search=payload.search,
            manufacturer=payload.manufacturer,
            price_class=payload.price_class,
            relation=payload.relation,
            status=payload.status,
            sort=payload.sort,
            order=payload.order,
            page=payload.page,
            page_size=payload.page_size,
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.patch("/api/price/records/{record_id}/review")
def review_price_record(record_id: int, payload: ReviewPayload) -> dict:
    try:
        return price_store.review_record(record_id, payload.action)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/price/history")
def price_history(barcode: str = "") -> list[dict]:
    return price_store.get_history(barcode)


@app.get("/api/price/versions/{version_id}/export")
def export_price_version(version_id: int) -> Response:
    try:
        version = price_store.get_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    all_rows = price_store.get_all_records(version_id)
    normal_rows = [
        row for row in all_rows if row["review_status"] == "正常"
    ]
    anomaly_rows = [row for row in all_rows if row["anomaly_reasons"]]

    data = build_price_export(version, normal_rows, anomaly_rows)
    filename = f"价格采集_清洗结果_{version['version_key']}.xlsx"
    headers = {
        "Content-Disposition": (
            "attachment; filename*=UTF-8''" + quote(filename)
        )
    }
    return Response(
        content=data,
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers=headers,
    )


@app.get("/api/product-points/versions")
def list_product_point_versions() -> list[dict]:
    return product_point_store.list_versions()


@app.get("/api/product-points/versions/{version_id}")
def get_product_point_version(version_id: int) -> dict:
    try:
        return product_point_store.get_version_detail(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/product-points/small-versions/{small_version_id}")
def get_product_point_small_version(small_version_id: int) -> dict:
    try:
        return product_point_store.get_small_version(small_version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/product-points/versions/{version_id}/save")
def save_product_point_version(
    version_id: int, payload: ProductPointSavePayload
) -> dict:
    try:
        result = product_point_store.save_version(
            version_id,
            [entry.model_dump() for entry in payload.entries],
            base_date=payload.base_date,
            base_revision=payload.base_revision,
        )
        small = result.get("current_small_version")
        if small:
            try:
                incentive_point_store.ensure_for_nurture_small_version(
                    int(small["id"])
                )
            except Exception as exc:  # noqa: BLE001 - 培育已保存，激励生成失败需提示
                result["incentive_error"] = str(exc)
        return result
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProductPointConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ProductPointError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/product-points/versions/{version_id}")
def delete_product_point_version(version_id: int) -> dict[str, str]:
    try:
        product_point_store.delete_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted"}


@app.get("/api/product-points/versions/{version_id}/export")
def export_product_point_version(
    version_id: int, small_version_id: int | None = None
) -> Response:
    try:
        data = product_point_store.get_export_data(
            version_id, small_version_id
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProductPointError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    version = data["version"]
    small_version = data["small_version"]
    content = build_product_point_export(
        version, small_version, data["entries"]
    )
    filename = f"培育商品积分_{version['version_key']}"
    if small_version:
        filename += f"_{small_version['version_date']}"
    else:
        filename += "_草稿"
    headers = {
        "Content-Disposition": (
            "attachment; filename*=UTF-8''" + quote(filename + ".xlsx")
        )
    }
    return Response(
        content=content,
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers=headers,
    )


@app.get("/api/product-points/versions/{version_id}/incentive")
def get_incentive_point_detail(version_id: int) -> dict:
    try:
        return incentive_point_store.get_detail(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/product-points/versions/{version_id}/incentive/ensure")
def ensure_incentive_point_period(version_id: int) -> dict:
    try:
        return incentive_point_store.ensure_latest(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IncentivePointError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/incentive-points/periods/{period_id}")
def get_incentive_point_period(period_id: int) -> dict:
    try:
        return incentive_point_store.get_period(period_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/incentive-points/periods/{period_id}/save")
def save_incentive_point_period(
    period_id: int, payload: IncentivePointSavePayload
) -> dict:
    try:
        return incentive_point_store.save_period(
            period_id,
            [entry.model_dump() for entry in payload.entries],
            base_revision=payload.base_revision,
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IncentivePointConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except IncentivePointError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/incentive-points/periods/{period_id}/export")
def export_incentive_point_period(period_id: int) -> Response:
    try:
        data = incentive_point_store.get_export_data(period_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    version = data["version"]
    period = data["period"]
    content = build_incentive_point_export(
        version, period, data["entries"]
    )
    filename = (
        f"激励商品积分_{version['version_key']}"
        f"_{period['version_date']}.xlsx"
    )
    headers = {
        "Content-Disposition": (
            "attachment; filename*=UTF-8''" + quote(filename)
        )
    }
    return Response(
        content=content,
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers=headers,
    )


def _point_range_payload(version: dict, today: str) -> dict:
    data = dict(version)
    data["is_today"] = data["plan_date"] == today
    return data


@app.get("/api/settings/point-ranges")
def get_point_ranges() -> dict:
    today = date.today().isoformat()
    current = point_range_store.get_current(today)
    versions = point_range_store.list_versions()
    return {
        "today": today,
        "default_plan_date": DEFAULT_PLAN_DATE,
        "metric": POINT_RANGE_METRIC,
        "current": _point_range_payload(current, today) if current else None,
        "versions": [
            _point_range_payload(version, today) for version in versions
        ],
    }


@app.get("/api/settings/point-ranges/versions/{version_id}")
def get_point_range_version(version_id: int) -> dict:
    try:
        version = point_range_store.get_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _point_range_payload(version, date.today().isoformat())


@app.post("/api/settings/point-ranges/versions")
def save_point_range_version(payload: PointRangePayload) -> dict:
    try:
        version = point_range_store.save_version(
            payload.boundaries,
            base_version_id=payload.base_version_id,
            base_revision=payload.base_revision,
        )
    except PointRangeUnchangedError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PointRangeConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PointRangeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _point_range_payload(version, date.today().isoformat())


def _available_port(start: int, attempts: int = 20) -> int:
    for port in range(start, start + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start


def main() -> None:
    parser = argparse.ArgumentParser(
        description="商品、客户积分、客户档案、库存与价格数据管理本地服务"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PDM_PORT", "8765")),
        help="服务端口，默认 8765",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="启动后不自动打开浏览器",
    )
    args = parser.parse_args()

    port = _available_port(args.port)
    url = f"http://127.0.0.1:{port}"

    if not args.no_browser:
        def open_browser() -> None:
            time.sleep(1.2)
            webbrowser.open(url)

        threading.Thread(target=open_browser, daemon=True).start()

    print(f"数据管理已启动：{url}")
    print("关闭此窗口即可停止服务。")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    main()
