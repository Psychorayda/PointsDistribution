from __future__ import annotations

import argparse
import os
import socket
import tempfile
import threading
import time
import webbrowser
from datetime import date, timedelta
from pathlib import Path
from typing import Any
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
from core.filtering import apply_filters, build_filter_options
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
from core.point_formula_storage import (
    PointFormulaConflictError,
    PointFormulaError,
    PointFormulaStorage,
)
from core.point_estimate_engine import (
    EstimateError,
    apply_estimate_overrides,
    calculate_scenario,
    iter_customer_details,
    simulate_customer_steps,
)
from core.point_estimate_exporter import (
    EXPORT_SHEET_LABELS,
    build_point_estimate_export,
    parse_export_sheets,
)
from core.point_estimate_presets import generate_preset
from core.point_estimate_storage import (
    PointEstimateConflictError,
    PointEstimateError,
    PointEstimateStorage,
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
from core.template_exporter import (
    build_consume_activity_template_export,
    build_points_earn_template_export,
    preview_consume_activity_export,
    preview_points_earn_export,
)
from core.version_center_storage import (
    CycleNotEmptyError,
    VersionCenterError,
    VersionCenterStorage,
    VersionDependencyError,
    VersionReferencedError,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024

app = FastAPI(title="商品、客户积分、客户档案、库存与价格数据管理", version="3.0.0")
store = Storage()
customer_store = CustomerStorage(store.db_path)
archive_store = ArchiveStorage(store.db_path)
inventory_store = InventoryStorage(store.db_path)
price_store = PriceStorage(store.db_path)
product_point_store = ProductPointStorage(store.db_path)
incentive_point_store = IncentivePointStorage(store.db_path)
point_formula_store = PointFormulaStorage(store.db_path)
point_range_store = PointRangeStorage(store.db_path)
point_estimate_store = PointEstimateStorage(store.db_path)
version_center_store = VersionCenterStorage(store.db_path)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ReviewPayload(BaseModel):
    action: str


class InnerCodePayload(BaseModel):
    inner_code: str = ""


class BatchReviewPayload(BaseModel):
    ids: list[int]
    action: str


class BatchIdsPayload(BaseModel):
    ids: list[int]


class ProductQuery(BaseModel):
    search: str = ""
    manufacturer: list[str] | str = ""
    price_class: list[str] | str = ""
    tags: list[str] | str = ""
    status: list[str] | str = "all"
    filters: dict[str, Any] | None = None
    sort: str = "row_no"
    order: str = "asc"
    page: int = 1
    page_size: int = 50


class CustomerQuery(BaseModel):
    search: str = ""
    district: list[str] | str = ""
    tier_text: list[str] | str = ""
    business_type: list[str] | str = ""
    point_tiers: list[str] | str = ""
    status: list[str] | str = "all"
    filters: dict[str, Any] | None = None
    sort: str = "row_no"
    order: str = "asc"
    page: int = 1
    page_size: int = 50


class ArchiveQuery(BaseModel):
    search: str = ""
    market_dept: list[str] | str = ""
    business_type: list[str] | str = ""
    terminal_category: list[str] | str = ""
    business_district: list[str] | str = ""
    status: list[str] | str = "all"
    filters: dict[str, Any] | None = None
    sort: str = "row_no"
    order: str = "asc"
    page: int = 1
    page_size: int = 50


class InventoryQuery(BaseModel):
    search: str = ""
    status: list[str] | str = "all"
    filters: dict[str, Any] | None = None
    sort: str = "row_no"
    order: str = "asc"
    page: int = 1
    page_size: int = 50


class PriceQuery(BaseModel):
    search: str = ""
    manufacturer: list[str] | str = ""
    price_class: list[str] | str = ""
    relation: list[str] | str = ""
    status: list[str] | str = "all"
    filters: dict[str, Any] | None = None
    sort: str = "row_no"
    order: str = "asc"
    page: int = 1
    page_size: int = 50


class FilterOptionsPayload(BaseModel):
    field: str
    search: str = ""
    filters: dict[str, Any] | None = None
    limit: int = 200


class PointRangePayload(BaseModel):
    boundaries: list[int]
    base_version_id: int | None = None
    base_revision: int | None = None
    start_cycle_id: int | None = None


class PointFormulaPayload(BaseModel):
    name: str
    margin_rate: float = 0.025
    consumption_rate: float = 1.05
    price_class_points: dict[str, int] | None = None
    nurture_loss_formula: str = "max(-spread, 0)"
    nurture_loss_rounding: str = "ceil"
    nurture_base_formula: str = "wholesale_price * margin_rate * is_inversion"
    nurture_base_rounding: str = "ceil"
    nurture_estimated_manual_formula: str = "loss_points + base_points"
    nurture_estimated_manual_rounding: str = "half_up"
    nurture_estimated_class_formula: str = "price_class_points"
    nurture_estimated_class_rounding: str = "half_up"
    incentive_spread_formula: str = "max(spread, 0)"
    incentive_spread_rounding: str = "half_up"
    incentive_estimated_formula: str = "spread_points * consumption_rate"
    incentive_estimated_rounding: str = "half_up"
    base_revision: int | None = None


class CyclePayload(BaseModel):
    level: str
    period_start: str | None = None
    period_end: str | None = None
    label: str | None = None
    parent_id: int | None = None
    description: str | None = None
    remark: str | None = None


class CycleUpdatePayload(BaseModel):
    label: str | None = None
    description: str | None = None
    remark: str | None = None
    period_start: str | None = None
    period_end: str | None = None
    point_range_version_id: int | None = None
    update_point_range: bool = False


class UploadCheckPayload(BaseModel):
    dataset: str
    cycle_id: int


class CyclePointRangePayload(BaseModel):
    point_range_version_id: int | None = None


class ProductPointEntryPayload(BaseModel):
    item_id: int
    is_enabled: bool = False
    is_manual: bool = False
    current_points: int = 0
    priority: int | None = None
    sort_order: int | None = None


class ProductPointSavePayload(BaseModel):
    entries: list[ProductPointEntryPayload]
    base_date: str | None = None
    base_revision: int | None = None
    cycle_id: int | None = None


class IncentivePointEntryPayload(BaseModel):
    item_id: int
    is_enabled: bool = False
    is_manual: bool = False
    current_points: int = 0
    priority: int | None = None
    sort_order: int | None = None


class IncentivePointSavePayload(BaseModel):
    entries: list[IncentivePointEntryPayload]
    base_revision: int | None = None
    cycle_id: int | None = None


class ClassOverridePayload(BaseModel):
    barcode: str
    target: str
    origin: str = "manual"
    cycle_id: int | None = None
    version_date: str | None = None
    base_revision: int | None = None


class EstimateProductPayload(BaseModel):
    id: int
    priority: int | None = None
    sort_order: int | None = None
    points: int | None = None
    target_box: float | None = None
    target_carton: float | None = None
    inventory_code: str | None = None
    enabled: bool | None = None


class EstimateCapPayload(BaseModel):
    product_id: int
    tier_seq: int
    cap: int


class EstimateGuardPayload(BaseModel):
    retention_ratio: float = 0.25
    min_units: int = 1


class EstimateSavePayload(BaseModel):
    name: str | None = None
    products: list[EstimateProductPayload] | None = None
    caps: list[EstimateCapPayload] | None = None
    guard: EstimateGuardPayload | None = None
    base_revision: int | None = None


class EstimateCreatePayload(BaseModel):
    cycle_id: int | None = None
    name: str | None = None


class EstimateRunPayload(BaseModel):
    products: list[EstimateProductPayload] | None = None
    caps: list[EstimateCapPayload] | None = None
    guard: EstimateGuardPayload | None = None


class EstimateCustomerQuery(BaseModel):
    search: str = ""
    tier_seq: int | None = None
    district: str = ""
    status: str = "all"
    min_remaining: int | None = None
    max_remaining: int | None = None
    sort: str = "available_points"
    order: str = "desc"
    page: int = 1
    page_size: int = 50
    config: EstimateRunPayload | None = None


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


_FILTER_DATASETS: dict[str, tuple[Any, str]] = {
    "product": (store, "get_all_products"),
    "customer": (customer_store, "get_all_records"),
    "archive": (archive_store, "get_all_records"),
    "inventory": (inventory_store, "get_all_records"),
    "price": (price_store, "get_all_records"),
}


@app.post("/api/filter-options/{dataset}/{version_id}")
def filter_options(
    dataset: str, version_id: int, payload: FilterOptionsPayload
) -> dict:
    source = _FILTER_DATASETS.get(dataset)
    if source is None:
        raise HTTPException(status_code=404, detail=f"未知的数据模块：{dataset}")
    storage, method_name = source
    try:
        items = getattr(storage, method_name)(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    filters = dict(payload.filters or {})
    filters.pop(payload.field, None)
    filtered = apply_filters(items, filters, kind=dataset)
    return build_filter_options(
        filtered, payload.field, payload.search, payload.limit
    )


_DATASET_LABELS = {
    "product": "商品信息",
    "archive": "客户档案",
    "price": "采集价格",
    "product_point": "商品积分",
    "inventory": "商品库存",
    "customer": "客户积分",
    "product_point_small": "商品积分小版本",
}


def _dependency_http_error(exc: VersionDependencyError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail={
            "code": "dependency",
            "message": str(exc),
            "missing": exc.missing,
        },
    )


def _prepare_upload(dataset: str, cycle_id: int | None) -> int | None:
    if cycle_id is None:
        return None
    try:
        version_center_store.assert_upload_allowed(dataset, cycle_id)
    except VersionDependencyError as exc:
        raise _dependency_http_error(exc) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return cycle_id


def _parse_ids(value: str) -> set[int] | None:
    text = str(value or "").strip()
    if not text:
        return None
    ids = {int(part) for part in text.split(",") if part.strip().isdigit()}
    return ids or None


def _price_month_overlaps_cycle(version_key: str, cycle: dict) -> bool:
    try:
        year, month = (int(part) for part in version_key.split("-"))
        month_start = date(year, month, 1)
    except (TypeError, ValueError):
        return False
    month_end = (month_start.replace(day=28) + timedelta(days=4)).replace(
        day=1
    ) - timedelta(days=1)
    try:
        cycle_start = date.fromisoformat(str(cycle["period_start"]))
        cycle_end = date.fromisoformat(str(cycle["period_end"]))
    except (TypeError, ValueError):
        return False
    return month_start <= cycle_end and month_end >= cycle_start


def _bind_version(
    dataset: str, version_id: int, cycle_id: int | None
) -> dict:
    try:
        if cycle_id is None:
            version_center_store.resolve_cycle_for_version(dataset, version_id)
        else:
            version_center_store.attach_version(dataset, version_id, cycle_id)
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return version_center_store.get_version(dataset, version_id)


def _sync_all_points() -> None:
    try:
        product_point_store.sync_with_sources()
        for version in product_point_store.list_versions():
            incentive_point_store.sync_with_nurture(int(version["id"]))
    except Exception:  # noqa: BLE001 - 同步失败不阻断主数据保存
        pass


def _ensure_all_price_missing() -> None:
    try:
        for version in price_store.list_versions():
            price_store.ensure_missing_products(int(version["id"]))
    except Exception:  # noqa: BLE001
        pass


def _delete_handler(dataset: str):
    handlers = {
        "product": store.delete_version,
        "archive": archive_store.delete_version,
        "price": price_store.delete_version,
        "product_point": product_point_store.delete_version,
        "inventory": inventory_store.delete_version,
        "customer": customer_store.delete_version,
        "product_point_small": product_point_store.delete_small_version,
    }
    handler = handlers.get(dataset)
    if handler is None:
        raise HTTPException(status_code=400, detail=f"未知的数据类型：{dataset}")
    return handler


def _guard_delete(dataset: str, version_id: int, force: bool) -> None:
    references = version_center_store.version_references(dataset, version_id)
    if references and not force:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "referenced",
                "message": "该版本仍被下游版本引用，删除后下游将标记来源失效",
                "references": references,
            },
        )


def _delete_version(dataset: str, version_id: int, force: bool) -> None:
    _guard_delete(dataset, version_id, force)
    _delete_handler(dataset)(version_id)
    version_center_store.on_version_deleted(dataset, version_id)


@app.get("/api/version-center/cycles")
def list_version_cycles(level: str = "") -> list[dict]:
    return version_center_store.list_cycles(level or None)


@app.post("/api/version-center/cycles")
def create_version_cycle(payload: CyclePayload) -> dict:
    try:
        return version_center_store.create_cycle(
            payload.level,
            period_start=payload.period_start,
            period_end=payload.period_end,
            label=payload.label,
            parent_id=payload.parent_id,
            description=payload.description,
            remark=payload.remark,
        )
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.patch("/api/version-center/cycles/{cycle_id}")
def update_version_cycle(cycle_id: int, payload: CycleUpdatePayload) -> dict:
    try:
        return version_center_store.update_cycle(
            cycle_id,
            label=payload.label,
            description=payload.description,
            remark=payload.remark,
            period_start=payload.period_start,
            period_end=payload.period_end,
            point_range_version_id=payload.point_range_version_id,
            update_point_range=payload.update_point_range,
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/version-center/calendar")
def version_center_calendar(start: str = "", end: str = "") -> dict:
    try:
        return version_center_store.calendar(start, end)
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/version-center/cycles/{cycle_id}")
def delete_version_cycle(cycle_id: int) -> dict[str, str]:
    try:
        version_center_store.delete_cycle(cycle_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except CycleNotEmptyError as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "cycle_not_empty",
                "message": str(exc),
                "details": exc.details,
            },
        ) from exc
    return {"status": "deleted"}


@app.post("/api/version-center/cycles/{cycle_id}/point-range")
def bind_cycle_point_range(
    cycle_id: int, payload: CyclePointRangePayload
) -> dict:
    try:
        return version_center_store.update_cycle_point_range(
            cycle_id, payload.point_range_version_id
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/version-center/overview")
def version_center_overview(
    month_cycle_id: int | None = None,
    week_cycle_id: int | None = None,
) -> dict:
    try:
        return version_center_store.overview(month_cycle_id, week_cycle_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/version-center/tree/{month_cycle_id}")
def version_center_tree(month_cycle_id: int) -> dict:
    try:
        return version_center_store.tree(month_cycle_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/version-center/upload-check")
def version_center_upload_check(payload: UploadCheckPayload) -> dict:
    try:
        return version_center_store.check_upload(
            payload.dataset, payload.cycle_id
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/version-center/nodes/{dataset}/{version_id}")
def version_center_node(dataset: str, version_id: int) -> dict:
    try:
        return version_center_store.version_center_node(dataset, version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/version-center/versions/{dataset}/{version_id}")
def delete_version_center_node(
    dataset: str, version_id: int, force: bool = False
) -> dict[str, str]:
    try:
        _delete_version(dataset, version_id, force)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "deleted"}


@app.post("/api/upload")
async def upload(
    file: UploadFile = File(...), cycle_id: int | None = Form(None)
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
        version_key = parse_version_key(filename)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if store.version_exists(version_key):
        raise HTTPException(
            status_code=409,
            detail=f"版本 {version_key} 已存在，请勿重复上传",
        )

    cycle_id = _prepare_upload("product", cycle_id)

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
        version = _bind_version("product", int(version["id"]), cycle_id)
        _ensure_all_price_missing()
        _sync_all_points()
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
def delete_version(version_id: int, force: bool = False) -> dict[str, str]:
    try:
        _delete_version("product", version_id, force)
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
    tags: str = "",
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
        tags=tags,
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
        tags=payload.tags,
        status=payload.status,
        filters=payload.filters or {},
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


def _product_rows_for_template(
    version_id: int | None = None,
) -> list[dict[str, Any]]:
    if version_id is not None:
        try:
            return store.get_all_products(int(version_id))
        except NotFoundError:
            pass
    versions = store.list_versions()
    if not versions:
        return []
    return store.get_all_products(int(versions[0]["id"]))


@app.patch("/api/products/{product_id}/review")
def review_product(product_id: int, payload: ReviewPayload) -> dict:
    try:
        return store.review_product(product_id, payload.action)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.patch("/api/products/{product_id}/inner-code")
def update_product_inner_code(
    product_id: int, payload: InnerCodePayload
) -> dict:
    try:
        return store.update_product_inner_code(product_id, payload.inner_code)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/products/import-inner-codes")
async def import_product_inner_codes(
    file: UploadFile = File(...), version_id: int | None = Form(None)
) -> dict:
    filename = Path(file.filename or "").name
    if not filename or Path(filename).suffix.lower() != ".xlsx":
        raise HTTPException(
            status_code=400,
            detail="仅支持 .xlsx 文件，请上传包含「商品编码/卷烟编码」与「商品内码」列的 Excel 文件",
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
        return store.import_inner_codes_from_xlsx(temp_path, version_id=version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=400, detail=f"解析内码文件失败：{exc}"
        ) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)


@app.post("/api/versions/{version_id}/products/add")
def add_product_record(version_id: int, payload: dict[str, Any]) -> dict:
    try:
        result = store.add_product(version_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _ensure_all_price_missing()
    _sync_all_points()
    return result


@app.post("/api/versions/{version_id}/products/batch-review")
def batch_review_products(
    version_id: int, payload: BatchReviewPayload
) -> dict:
    try:
        store.get_version(version_id)
        return store.batch_review(payload.ids, payload.action)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/versions/{version_id}/products/delete-records")
def delete_product_records(version_id: int, payload: BatchIdsPayload) -> dict:
    try:
        store.get_version(version_id)
        return store.delete_records(payload.ids)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/versions/{version_id}/products/export-selected")
def export_selected_products(
    version_id: int, payload: BatchIdsPayload
) -> Response:
    return export_version(
        version_id, ",".join(str(value) for value in payload.ids)
    )


@app.get("/api/versions/{version_id}/export")
def export_version(version_id: int, ids: str = "") -> Response:
    try:
        version = store.get_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    all_rows = store.get_all_products(version_id)
    selected = _parse_ids(ids)
    if selected is not None:
        all_rows = [row for row in all_rows if int(row["id"]) in selected]
        normal_rows = all_rows
        anomaly_rows: list[dict] = []
    else:
        normal_rows = [
            row for row in all_rows if row["review_status"] == "正常"
        ]
        anomaly_rows = [row for row in all_rows if row["anomaly_reasons"]]

    data = build_export(version, normal_rows, anomaly_rows)
    suffix = "_所选" if selected is not None else ""
    filename = f"商品管理_清洗结果_{version['version_key']}{suffix}.xlsx"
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
async def upload_customer(
    file: UploadFile = File(...), cycle_id: int | None = Form(None)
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
        version_key = parse_version_key(filename)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if customer_store.version_exists(version_key):
        raise HTTPException(
            status_code=409,
            detail=f"客户积分版本 {version_key} 已存在，请勿重复上传",
        )

    cycle_id = _prepare_upload("customer", cycle_id)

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
        version = _bind_version("customer", int(version["id"]), cycle_id)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except VersionExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)

    return version


@app.delete("/api/customer/versions/{version_id}")
def delete_customer_version(
    version_id: int, force: bool = False
) -> dict[str, str]:
    try:
        _delete_version("customer", version_id, force)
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
        point_tiers=payload.point_tiers,
        status=payload.status,
        filters=payload.filters or {},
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


@app.post("/api/customer/versions/{version_id}/records/add")
def add_customer_record(version_id: int, payload: dict[str, Any]) -> dict:
    try:
        return customer_store.add_record(version_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/customer/versions/{version_id}/records/batch-review")
def batch_review_customer_records(
    version_id: int, payload: BatchReviewPayload
) -> dict:
    try:
        customer_store.get_version(version_id)
        return customer_store.batch_review(payload.ids, payload.action)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/customer/versions/{version_id}/records/delete")
def delete_customer_records(
    version_id: int, payload: BatchIdsPayload
) -> dict:
    try:
        customer_store.get_version(version_id)
        return customer_store.delete_records(payload.ids)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/customer/versions/{version_id}/records/export-selected")
def export_selected_customer_records(
    version_id: int, payload: BatchIdsPayload
) -> Response:
    return export_customer_version(
        version_id, ",".join(str(value) for value in payload.ids)
    )


@app.get("/api/customer/versions/{version_id}/export")
def export_customer_version(version_id: int, ids: str = "") -> Response:
    try:
        version = customer_store.get_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    all_rows = customer_store.get_all_records(version_id)
    selected = _parse_ids(ids)
    if selected is not None:
        all_rows = [row for row in all_rows if int(row["id"]) in selected]
        normal_rows = all_rows
        anomaly_rows: list[dict] = []
    else:
        normal_rows = [
            row for row in all_rows if row["review_status"] == "正常"
        ]
        anomaly_rows = [row for row in all_rows if row["anomaly_reasons"]]

    data = build_customer_export(version, normal_rows, anomaly_rows)
    suffix = "_所选" if selected is not None else ""
    filename = f"客户积分_清洗结果_{version['version_key']}{suffix}.xlsx"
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
async def upload_archive(
    file: UploadFile = File(...), cycle_id: int | None = Form(None)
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
        version_key = parse_version_key(filename)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if archive_store.version_exists(version_key):
        raise HTTPException(
            status_code=409,
            detail=f"客户档案版本 {version_key} 已存在，请勿重复上传",
        )

    cycle_id = _prepare_upload("archive", cycle_id)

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
        version = _bind_version("archive", int(version["id"]), cycle_id)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except VersionExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)

    return version


@app.delete("/api/archive/versions/{version_id}")
def delete_archive_version(
    version_id: int, force: bool = False
) -> dict[str, str]:
    try:
        _delete_version("archive", version_id, force)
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
            filters=payload.filters or {},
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


@app.post("/api/archive/versions/{version_id}/records/add")
def add_archive_record(version_id: int, payload: dict[str, Any]) -> dict:
    try:
        return archive_store.add_record(version_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/archive/versions/{version_id}/records/batch-review")
def batch_review_archive_records(
    version_id: int, payload: BatchReviewPayload
) -> dict:
    try:
        archive_store.get_version(version_id)
        return archive_store.batch_review(payload.ids, payload.action)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/archive/versions/{version_id}/records/delete")
def delete_archive_records(version_id: int, payload: BatchIdsPayload) -> dict:
    try:
        archive_store.get_version(version_id)
        return archive_store.delete_records(payload.ids)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/archive/versions/{version_id}/records/export-selected")
def export_selected_archive_records(
    version_id: int, payload: BatchIdsPayload
) -> Response:
    return export_archive_version(
        version_id, ",".join(str(value) for value in payload.ids)
    )


@app.get("/api/archive/versions/{version_id}/export")
def export_archive_version(version_id: int, ids: str = "") -> Response:
    try:
        version = archive_store.get_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    all_rows = archive_store.get_all_records(version_id)
    selected = _parse_ids(ids)
    if selected is not None:
        all_rows = [row for row in all_rows if int(row["id"]) in selected]
        normal_rows = all_rows
        anomaly_rows: list[dict] = []
    else:
        normal_rows = [
            row for row in all_rows if row["review_status"] == "正常"
        ]
        anomaly_rows = [row for row in all_rows if row["anomaly_reasons"]]

    data = build_archive_export(version, normal_rows, anomaly_rows)
    suffix = "_所选" if selected is not None else ""
    filename = f"客户档案_清洗结果_{version['version_key']}{suffix}.xlsx"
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
    cycle_id: int | None = Form(None),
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

    cycle_id = _prepare_upload("inventory", cycle_id)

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
        version = _bind_version("inventory", int(version["id"]), cycle_id)
    except CleanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except VersionExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)

    return version


@app.delete("/api/inventory/versions/{version_id}")
def delete_inventory_version(
    version_id: int, force: bool = False
) -> dict[str, str]:
    try:
        _delete_version("inventory", version_id, force)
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
            filters=payload.filters or {},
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


@app.post("/api/inventory/versions/{version_id}/records/add")
def add_inventory_record(version_id: int, payload: dict[str, Any]) -> dict:
    try:
        return inventory_store.add_record(version_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/inventory/versions/{version_id}/records/batch-review")
def batch_review_inventory_records(
    version_id: int, payload: BatchReviewPayload
) -> dict:
    try:
        inventory_store.get_version(version_id)
        return inventory_store.batch_review(payload.ids, payload.action)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/inventory/versions/{version_id}/records/delete")
def delete_inventory_records(
    version_id: int, payload: BatchIdsPayload
) -> dict:
    try:
        inventory_store.get_version(version_id)
        return inventory_store.delete_records(payload.ids)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/inventory/versions/{version_id}/records/export-selected")
def export_selected_inventory_records(
    version_id: int, payload: BatchIdsPayload, unit: str = "box"
) -> Response:
    return export_inventory_version(
        version_id,
        ",".join(str(value) for value in payload.ids),
        unit=unit,
    )


@app.get("/api/inventory/history")
def inventory_history(code: str = "") -> list[dict]:
    return inventory_store.get_history(code)


@app.get("/api/inventory/versions/{version_id}/export")
def export_inventory_version(
    version_id: int, ids: str = "", unit: str = "box"
) -> Response:
    try:
        version = inventory_store.get_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    all_rows = inventory_store.get_all_records(version_id)
    selected = _parse_ids(ids)
    if selected is not None:
        all_rows = [row for row in all_rows if int(row["id"]) in selected]
        normal_rows = all_rows
        anomaly_rows: list[dict] = []
    else:
        anomaly_rows = [row for row in all_rows if row["anomaly_reasons"]]
        anomaly_ids = {int(row["id"]) for row in anomaly_rows}
        normal_rows = [
            row for row in all_rows if int(row["id"]) not in anomaly_ids
        ]

    data = build_inventory_export(
        version, normal_rows, anomaly_rows, unit=unit
    )
    suffix = "_所选" if selected is not None else ""
    filename = f"商品库存_清洗结果_{version['version_key']}{suffix}.xlsx"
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
    cycle_id: int | None = Form(None),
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

    cycle_id = _prepare_upload("price", cycle_id)
    if cycle_id is not None:
        cycle = version_center_store.get_cycle(cycle_id)
        if not _price_month_overlaps_cycle(version_key, cycle):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"价格归属月份 {version_key} 与所选大版本"
                    f"「{cycle['label']}」的时间范围不重合"
                ),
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
        version = _bind_version("price", int(version["id"]), cycle_id)
        price_cycle_id = version.get("cycle_id")
        try:
            price_store.ensure_missing_products(int(version["id"]))
            version = price_store.get_version(int(version["id"]))
            product_point_version = product_point_store.create_from_price_version(
                version, price_store.get_all_records(version["id"])
            )
            if price_cycle_id is not None:
                version_center_store.attach_version(
                    "product_point",
                    int(product_point_version["id"]),
                    int(price_cycle_id),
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
def delete_price_version(
    version_id: int, force: bool = False
) -> dict[str, str]:
    try:
        _delete_version("price", version_id, force)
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
            filters=payload.filters or {},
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


@app.patch("/api/price/records/{record_id}")
def update_price_record(record_id: int, payload: dict[str, Any]) -> dict:
    try:
        result = price_store.update_record(record_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    _sync_all_points()
    return result


@app.post("/api/price/versions/{version_id}/records/add")
def add_price_record(version_id: int, payload: dict[str, Any]) -> dict:
    try:
        result = price_store.add_record(version_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    _sync_all_points()
    return result


@app.post("/api/price/versions/{version_id}/records/batch-review")
def batch_review_price_records(
    version_id: int, payload: BatchReviewPayload
) -> dict:
    try:
        price_store.get_version(version_id)
        return price_store.batch_review(payload.ids, payload.action)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/price/versions/{version_id}/records/delete")
def delete_price_records(version_id: int, payload: BatchIdsPayload) -> dict:
    try:
        price_store.get_version(version_id)
        return price_store.delete_records(payload.ids)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/price/versions/{version_id}/records/export-selected")
def export_selected_price_records(
    version_id: int, payload: BatchIdsPayload
) -> Response:
    return export_price_version(
        version_id, ",".join(str(value) for value in payload.ids)
    )


@app.get("/api/price/history")
def price_history(barcode: str = "") -> list[dict]:
    return price_store.get_history(barcode)


@app.get("/api/price/versions/{version_id}/export")
def export_price_version(version_id: int, ids: str = "") -> Response:
    try:
        version = price_store.get_version(version_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    all_rows = price_store.get_all_records(version_id)
    selected = _parse_ids(ids)
    if selected is not None:
        all_rows = [row for row in all_rows if int(row["id"]) in selected]
        normal_rows = all_rows
        anomaly_rows: list[dict] = []
    else:
        normal_rows = [
            row for row in all_rows if row["review_status"] == "正常"
        ]
        anomaly_rows = [row for row in all_rows if row["anomaly_reasons"]]

    data = build_price_export(version, normal_rows, anomaly_rows)
    suffix = "_所选" if selected is not None else ""
    filename = f"价格采集_清洗结果_{version['version_key']}{suffix}.xlsx"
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
def get_product_point_version(
    version_id: int, base_date: str | None = None
) -> dict:
    try:
        return product_point_store.get_version_detail(version_id, base_date)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/product-points/versions/{version_id}/previous-plan")
def get_product_point_previous_plan(
    version_id: int, before_date: str | None = None
) -> dict:
    try:
        return product_point_store.get_previous_plan(version_id, before_date)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProductPointError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/product-points/versions/{version_id}/incentive/previous-plan")
def get_incentive_point_previous_plan(
    version_id: int, before_date: str | None = None
) -> dict:
    try:
        return incentive_point_store.get_previous_plan(version_id, before_date)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IncentivePointError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _persist_points_after_class_change(
    version_id: int,
    *,
    cycle_id: int | None = None,
    version_date: str | None = None,
    base_revision: int | None = None,
) -> dict:
    resolved_date = version_date
    if cycle_id is not None:
        small_cycle = version_center_store.get_cycle(cycle_id)
        if small_cycle["level"] != "week":
            raise VersionCenterError("商品积分小版本必须选择周度周期")
        parent_id = small_cycle.get("parent_id")
        if parent_id is None:
            raise VersionCenterError("周度周期缺少所属月度大版本")
        big_version = product_point_store.get_version(version_id)
        if big_version.get("cycle_id") is None:
            version_center_store.attach_version(
                "product_point", version_id, int(parent_id)
            )
        elif big_version.get("cycle_id") != parent_id:
            raise VersionCenterError(
                "所选周度小版本不属于该商品积分大版本所在的月份"
            )
        version_center_store.assert_upload_allowed(
            "product_point_small", cycle_id
        )
        resolved_date = small_cycle["period_end"]
    if resolved_date is None:
        detail = product_point_store.get_version_detail(version_id)
        current_small = detail.get("current_small_version")
        resolved_date = (
            str(current_small["version_date"])
            if current_small is not None
            else date.today().isoformat()
        )
    result = product_point_store.save_version(
        version_id,
        [],
        base_revision=base_revision,
        version_date=resolved_date,
    )
    small = result.get("current_small_version")
    if small:
        if cycle_id is not None:
            version_center_store.attach_version(
                "product_point_small", int(small["id"]), cycle_id
            )
        else:
            try:
                version_center_store.resolve_cycle_for_version(
                    "product_point_small", int(small["id"])
                )
            except Exception:  # noqa: BLE001 - 自动归档失败不影响保存结果
                pass
        try:
            incentive_point_store.ensure_for_nurture_small_version(
                int(small["id"])
            )
        except Exception as exc:  # noqa: BLE001 - 激励生成失败需提示
            result["incentive_error"] = str(exc)
    result["resolved_version_date"] = resolved_date
    return result


@app.post("/api/product-points/versions/{version_id}/overrides")
def set_product_point_override(
    version_id: int, payload: ClassOverridePayload
) -> dict:
    try:
        result = product_point_store.set_class_override(
            version_id, payload.barcode, payload.target, payload.origin
        )
        incentive_point_store.sync_with_nurture(version_id)
        saved = _persist_points_after_class_change(
            version_id,
            cycle_id=payload.cycle_id,
            version_date=payload.version_date,
            base_revision=payload.base_revision,
        )
        result["saved"] = saved
        return result
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProductPointConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except VersionDependencyError as exc:
        raise _dependency_http_error(exc) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ProductPointError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/product-points/versions/{version_id}/overrides/{barcode}")
def clear_product_point_override(
    version_id: int,
    barcode: str,
    cycle_id: int | None = None,
    version_date: str | None = None,
    base_revision: int | None = None,
) -> dict:
    try:
        result = product_point_store.clear_class_override(version_id, barcode)
        incentive_point_store.sync_with_nurture(version_id)
        saved = _persist_points_after_class_change(
            version_id,
            cycle_id=cycle_id,
            version_date=version_date,
            base_revision=base_revision,
        )
        result["saved"] = saved
        return result
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProductPointConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except VersionDependencyError as exc:
        raise _dependency_http_error(exc) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ProductPointError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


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
        version_date = None
        small_cycle = None
        if payload.cycle_id is not None:
            small_cycle = version_center_store.get_cycle(payload.cycle_id)
            if small_cycle["level"] != "week":
                raise VersionCenterError("商品积分小版本必须选择周度周期")
            parent_id = small_cycle.get("parent_id")
            if parent_id is None:
                raise VersionCenterError("周度周期缺少所属月度大版本")
            big_version = product_point_store.get_version(version_id)
            if big_version.get("cycle_id") is None:
                version_center_store.attach_version(
                    "product_point", version_id, int(parent_id)
                )
            elif big_version.get("cycle_id") != parent_id:
                raise VersionCenterError(
                    "所选周度小版本不属于该商品积分大版本所在的月份"
                )
            version_center_store.assert_upload_allowed(
                "product_point_small", payload.cycle_id
            )
            version_date = small_cycle["period_end"]

        result = product_point_store.save_version(
            version_id,
            [entry.model_dump() for entry in payload.entries],
            base_date=payload.base_date,
            base_revision=payload.base_revision,
            version_date=version_date,
        )
        small = result.get("current_small_version")
        if small:
            if payload.cycle_id is not None:
                version_center_store.attach_version(
                    "product_point_small",
                    int(small["id"]),
                    payload.cycle_id,
                )
            else:
                version_center_store.resolve_cycle_for_version(
                    "product_point_small", int(small["id"])
                )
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
    except VersionDependencyError as exc:
        raise _dependency_http_error(exc) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ProductPointError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/product-points/versions/{version_id}")
def delete_product_point_version(
    version_id: int, force: bool = False
) -> dict[str, str]:
    try:
        _delete_version("product_point", version_id, force)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted"}


@app.delete("/api/product-points/small-versions/{small_version_id}")
def delete_product_point_small_version(
    small_version_id: int, force: bool = False
) -> dict[str, str]:
    try:
        _delete_version("product_point_small", small_version_id, force)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted"}


@app.get("/api/product-points/versions/{version_id}/export-preview")
def export_product_point_preview(
    version_id: int, small_version_id: int | None = None
) -> dict:
    try:
        data = product_point_store.get_export_data(
            version_id, small_version_id
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProductPointError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    products = _product_rows_for_template()
    inner_code_map = store.get_inner_code_map()
    return preview_points_earn_export(
        data["entries"], products, inner_code_map
    )


@app.get("/api/product-points/versions/{version_id}/export")
def export_product_point_version(
    version_id: int,
    small_version_id: int | None = None,
    mode: str = "browse",
    card_code: str | None = None,
    card_name: str | None = None,
) -> Response:
    if mode not in ("browse", "template"):
        raise HTTPException(status_code=400, detail=f"不支持的导出模式：{mode}")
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
    suffix = small_version["version_date"] if small_version else "草稿"
    if mode == "template":
        products = _product_rows_for_template()
        inner_code_map = store.get_inner_code_map()
        content = build_points_earn_template_export(
            data["entries"],
            products,
            inner_code_map,
            card_code=card_code,
            card_name=card_name,
        )
        filename = f"积分产生活动-导入模板_{version['version_key']}_{suffix}"
    else:
        content = build_product_point_export(
            version, small_version, data["entries"]
        )
        filename = f"培育商品积分_{version['version_key']}_{suffix}"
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
        version_date = None
        base_revision = payload.base_revision
        if payload.cycle_id is not None:
            cycle = version_center_store.get_cycle(payload.cycle_id)
            if cycle["level"] != "week":
                raise VersionCenterError("激励小版本必须选择周度周期")
            period_info = incentive_point_store.get_period(period_id)
            nurture_version_id = int(
                period_info["period"]["nurture_version_id"]
            )
            big_version = product_point_store.get_version(nurture_version_id)
            if (
                big_version.get("cycle_id") is not None
                and cycle.get("parent_id") != big_version.get("cycle_id")
            ):
                raise VersionCenterError(
                    "所选周度小版本不属于该商品积分大版本所在的月份"
                )
            version_date = cycle["period_end"]
            if version_date != period_info["period"]["version_date"]:
                base_revision = None
                small = product_point_store.create_small_version(
                    nurture_version_id,
                    version_date=version_date,
                    cycle_id=payload.cycle_id,
                )
                if small and small.get("id"):
                    try:
                        version_center_store.attach_version(
                            "product_point_small",
                            int(small["id"]),
                            payload.cycle_id,
                        )
                    except Exception:  # noqa: BLE001
                        pass
        return incentive_point_store.save_period(
            period_id,
            [entry.model_dump() for entry in payload.entries],
            base_revision=base_revision,
            version_date=version_date,
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IncentivePointConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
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
    version_dates = {
        int(version["id"]): version["plan_date"] for version in versions
    }
    months = sorted(
        version_center_store.list_cycles("month"),
        key=lambda item: (item["period_start"], int(item["id"])),
    )
    for version in versions:
        version["applied_cycles"] = [
            {
                "id": int(month["id"]),
                "label": month["label"],
                "period_start": month["period_start"],
                "period_end": month["period_end"],
            }
            for month in months
            if month.get("point_range_version_id") == version["id"]
        ]
    month_cycles = [
        {
            "id": int(month["id"]),
            "label": month["label"],
            "period_start": month["period_start"],
            "period_end": month["period_end"],
            "point_range_version_id": month.get("point_range_version_id"),
            "point_range_plan_date": version_dates.get(
                int(month["point_range_version_id"])
            )
            if month.get("point_range_version_id")
            else None,
        }
        for month in months
    ]
    return {
        "today": today,
        "default_plan_date": DEFAULT_PLAN_DATE,
        "metric": POINT_RANGE_METRIC,
        "current": _point_range_payload(current, today) if current else None,
        "versions": [
            _point_range_payload(version, today) for version in versions
        ],
        "month_cycles": month_cycles,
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
        if payload.start_cycle_id is not None:
            cycle = version_center_store.get_cycle(payload.start_cycle_id)
            if cycle["level"] != "month":
                raise VersionCenterError("积分区间生效起点必须是月度大版本")
        try:
            version = point_range_store.save_version(
                payload.boundaries,
                base_version_id=payload.base_version_id,
                base_revision=payload.base_revision,
            )
        except PointRangeUnchangedError:
            if payload.start_cycle_id is None:
                raise
            version = point_range_store.get_current(date.today().isoformat())
            if version is None:
                raise
        if payload.start_cycle_id is not None:
            version_center_store.bind_point_range_from_cycle(
                payload.start_cycle_id, int(version["id"])
            )
    except PointRangeUnchangedError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PointRangeConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PointRangeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except VersionCenterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _point_range_payload(version, date.today().isoformat())


@app.get("/api/settings/point-formulas")
def list_point_formulas() -> dict:
    schemes = point_formula_store.list_schemes()
    active = point_formula_store.get_active_scheme()
    return {
        "schemes": schemes,
        "active_id": active["id"] if active else None,
        "metadata": PointFormulaStorage.metadata(),
    }


@app.get("/api/settings/point-formulas/{scheme_id}")
def get_point_formula(scheme_id: int) -> dict:
    try:
        scheme = point_formula_store.get_scheme(scheme_id)
        history = point_formula_store.get_history(scheme_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "scheme": scheme,
        "history": history,
        "metadata": PointFormulaStorage.metadata(),
    }


@app.post("/api/settings/point-formulas")
def create_point_formula(payload: PointFormulaPayload) -> dict:
    try:
        scheme = point_formula_store.create_scheme(
            payload.model_dump(exclude={"base_revision"})
        )
    except PointFormulaError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"scheme": scheme, "schemes": point_formula_store.list_schemes()}


@app.put("/api/settings/point-formulas/{scheme_id}")
def update_point_formula(
    scheme_id: int, payload: PointFormulaPayload
) -> dict:
    recalculated_latest = None
    recalculate_error = ""
    old_scheme = None
    try:
        old_scheme = point_formula_store.get_scheme(scheme_id)
        scheme = point_formula_store.update_scheme(
            scheme_id,
            payload.model_dump(exclude={"base_revision"}),
            base_revision=payload.base_revision,
        )
        history = point_formula_store.get_history(scheme_id)
        if (
            old_scheme is not None
            and scheme.get("is_active")
            and scheme["revision"] == old_scheme["revision"]
            and scheme["price_class_points"]
            != old_scheme["price_class_points"]
        ):
            try:
                recalculated_latest = (
                    product_point_store.recalculate_latest_with_scheme(scheme)
                )
            except ProductPointError as exc:
                recalculate_error = str(exc)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PointFormulaConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PointFormulaError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "scheme": scheme,
        "schemes": point_formula_store.list_schemes(),
        "history": history,
        "version_upgraded": bool(
            old_scheme and scheme["revision"] > old_scheme["revision"]
        ),
        "price_class_points_changed": bool(
            old_scheme
            and scheme["price_class_points"]
            != old_scheme["price_class_points"]
        ),
        "recalculated_latest": recalculated_latest,
        "recalculate_error": recalculate_error,
    }


@app.post("/api/settings/point-formulas/{scheme_id}/activate")
def activate_point_formula(scheme_id: int) -> dict:
    try:
        scheme = point_formula_store.activate_scheme(scheme_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"scheme": scheme, "schemes": point_formula_store.list_schemes()}


@app.delete("/api/settings/point-formulas/{scheme_id}")
def delete_point_formula(scheme_id: int) -> dict:
    try:
        point_formula_store.delete_scheme(scheme_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PointFormulaError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "deleted"}


# ---------- 积分测算 ----------


def _estimate_error(exc: Exception) -> HTTPException:
    if isinstance(exc, NotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, PointEstimateConflictError):
        return HTTPException(status_code=409, detail=str(exc))
    return HTTPException(status_code=400, detail=str(exc))


def _estimate_inputs(scenario_id: int, config: dict[str, Any] | None = None):
    detail = point_estimate_store.get_scenario(scenario_id)
    if config:
        detail = apply_estimate_overrides(detail, config)
    customers = point_estimate_store.get_customers(scenario_id)
    return detail, customers


@app.get("/api/point-estimate/context")
def get_point_estimate_context(cycle_id: int | None = Query(None)) -> dict:
    try:
        return point_estimate_store.get_context(cycle_id)
    except (NotFoundError, PointEstimateError) as exc:
        raise _estimate_error(exc) from exc


@app.get("/api/point-estimate/scenarios")
def list_point_estimate_scenarios(cycle_id: int | None = Query(None)) -> dict:
    return {"scenarios": point_estimate_store.list_scenarios(cycle_id)}


@app.post("/api/point-estimate/scenarios")
def create_point_estimate_scenario(payload: EstimateCreatePayload) -> dict:
    try:
        return point_estimate_store.create_scenario(payload.cycle_id, payload.name)
    except (NotFoundError, PointEstimateError) as exc:
        raise _estimate_error(exc) from exc


@app.get("/api/point-estimate/scenarios/{scenario_id}")
def get_point_estimate_scenario(scenario_id: int) -> dict:
    try:
        return point_estimate_store.get_scenario(scenario_id)
    except (NotFoundError, PointEstimateError) as exc:
        raise _estimate_error(exc) from exc


@app.put("/api/point-estimate/scenarios/{scenario_id}")
def update_point_estimate_scenario(scenario_id: int, payload: EstimateSavePayload) -> dict:
    try:
        data = payload.model_dump(exclude_unset=True)
        products = data.get("products")
        if products is not None:
            normalized = []
            for item in products:
                cleaned = {k: v for k, v in item.items() if v is not None or k == "inventory_code"}
                if "inventory_code" in cleaned and cleaned["inventory_code"] is None:
                    cleaned["inventory_code"] = ""
                normalized.append(cleaned)
            data["products"] = normalized
        return point_estimate_store.update_scenario(scenario_id, data, base_revision=payload.base_revision)
    except (NotFoundError, PointEstimateConflictError, PointEstimateError) as exc:
        raise _estimate_error(exc) from exc


@app.post("/api/point-estimate/scenarios/{scenario_id}/calculate")
def calculate_point_estimate(scenario_id: int, payload: EstimateRunPayload | None = None) -> dict:
    try:
        config = payload.model_dump(exclude_unset=True) if payload else None
        detail, customers = _estimate_inputs(scenario_id, config)
        result = calculate_scenario(detail, customers)
    except (NotFoundError, PointEstimateError, EstimateError) as exc:
        raise _estimate_error(exc) from exc
    return {"scenario_id": scenario_id, "revision": detail.get("revision"), **result}


@app.post("/api/point-estimate/scenarios/{scenario_id}/presets/{preset_key}")
def run_point_estimate_preset(scenario_id: int, preset_key: str, payload: EstimateRunPayload | None = None) -> dict:
    try:
        config = payload.model_dump(exclude_unset=True) if payload else None
        detail, customers = _estimate_inputs(scenario_id, config)
        return generate_preset(detail, customers, preset_key)
    except (NotFoundError, PointEstimateError, EstimateError) as exc:
        raise _estimate_error(exc) from exc


def _query_estimate_customers(scenario_id: int, payload: EstimateCustomerQuery) -> dict:
    config = payload.config.model_dump(exclude_unset=True) if payload.config is not None else None
    detail, customers = _estimate_inputs(scenario_id, config)
    keyword = payload.search.strip().lower()
    items = []
    for row in iter_customer_details(customers, detail):
        if payload.tier_seq is not None and row["tier_seq"] != payload.tier_seq:
            continue
        if payload.district and row["district"] != payload.district:
            continue
        if keyword:
            text = " ".join([str(row.get("customer_code") or ""), str(row.get("customer_name") or ""), str(row.get("district") or ""), str(row.get("tier_text") or "")]).lower()
            if keyword not in text:
                continue
        status = str(payload.status or "all")
        if status == "redeemed" and not row["redeemed"]:
            continue
        if status == "unredeemed" and row["redeemed"]:
            continue
        if status == "remaining" and row["final_remaining"] <= 0:
            continue
        if status == "zero" and row["final_remaining"] > 0:
            continue
        if payload.min_remaining is not None and row["final_remaining"] < payload.min_remaining:
            continue
        if payload.max_remaining is not None and row["final_remaining"] > payload.max_remaining:
            continue
        items.append(row)
    sort_fields = {
        "customer_code": lambda x: str(x.get("customer_code") or ""),
        "customer_name": lambda x: str(x.get("customer_name") or ""),
        "district": lambda x: str(x.get("district") or ""),
        "tier_seq": lambda x: int(x.get("tier_seq") or 0),
        "available_points": lambda x: int(x.get("available_points") or 0),
        "total_used": lambda x: int(x.get("total_used") or 0),
        "final_remaining": lambda x: int(x.get("final_remaining") or 0),
        "usage_rate": lambda x: float(x.get("usage_rate") or 0),
    }
    items.sort(key=sort_fields.get(payload.sort, sort_fields["available_points"]), reverse=str(payload.order or "desc").lower() == "desc")
    districts = sorted({str(c.get("district") or "") for c in customers if c.get("district")})
    total = len(items)
    page_size = max(10, min(200, int(payload.page_size or 50)))
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = max(1, min(int(payload.page or 1), total_pages))
    start = (page - 1) * page_size
    return {"items": items[start:start + page_size], "total": total, "page": page, "page_size": page_size, "total_pages": total_pages, "districts": districts, "tiers": detail.get("tiers", [])}


@app.post("/api/point-estimate/scenarios/{scenario_id}/customers/query")
def query_point_estimate_customers(scenario_id: int, payload: EstimateCustomerQuery) -> dict:
    try:
        return _query_estimate_customers(scenario_id, payload)
    except (NotFoundError, PointEstimateError, EstimateError) as exc:
        raise _estimate_error(exc) from exc


@app.get("/api/point-estimate/scenarios/{scenario_id}/customers/{customer_code}")
def get_point_estimate_customer(scenario_id: int, customer_code: str) -> dict:
    try:
        detail, customers = _estimate_inputs(scenario_id)
        customer = next((c for c in customers if str(c.get("customer_code") or "") == customer_code), None)
        if customer is None:
            raise NotFoundError(f"客户 {customer_code} 不存在")
        boundaries = [int(x) for x in detail.get("boundaries") or []]
        from core.point_estimate_engine import ensure_caps, ordered_enabled_products
        products = ordered_enabled_products(detail)
        return simulate_customer_steps(customer, boundaries, products, [ensure_caps(p, len(boundaries)) for p in products])
    except (NotFoundError, PointEstimateError, EstimateError) as exc:
        raise _estimate_error(exc) from exc


@app.post("/api/point-estimate/scenarios/{scenario_id}/confirm")
def confirm_point_estimate_scenario(scenario_id: int) -> dict:
    try:
        return point_estimate_store.confirm_scenario(scenario_id)
    except (NotFoundError, PointEstimateError) as exc:
        raise _estimate_error(exc) from exc


@app.post("/api/point-estimate/scenarios/{scenario_id}/duplicate")
def duplicate_point_estimate_scenario(scenario_id: int, payload: EstimateCreatePayload | None = None) -> dict:
    try:
        return point_estimate_store.duplicate_scenario(scenario_id, payload.name if payload else None)
    except (NotFoundError, PointEstimateError) as exc:
        raise _estimate_error(exc) from exc


@app.delete("/api/point-estimate/scenarios/{scenario_id}")
def delete_point_estimate_scenario(scenario_id: int) -> dict:
    try:
        point_estimate_store.delete_scenario(scenario_id)
    except (NotFoundError, PointEstimateError) as exc:
        raise _estimate_error(exc) from exc
    return {"status": "deleted"}


@app.post("/api/point-estimate/scenarios/{scenario_id}/sync-priority")
def sync_point_estimate_priority(scenario_id: int) -> dict:
    try:
        return point_estimate_store.sync_priority_to_incentive(scenario_id)
    except (NotFoundError, PointEstimateError) as exc:
        raise _estimate_error(exc) from exc


@app.post("/api/point-estimate/scenarios/{scenario_id}/refresh-source")
def refresh_point_estimate_source(scenario_id: int) -> dict:
    try:
        return point_estimate_store.refresh_source(scenario_id)
    except (NotFoundError, PointEstimateError) as exc:
        raise _estimate_error(exc) from exc


@app.get("/api/point-estimate/scenarios/{scenario_id}/export-template-preview")
def export_point_estimate_template_preview(scenario_id: int) -> dict:
    try:
        detail = point_estimate_store.get_scenario(scenario_id)
    except (NotFoundError, PointEstimateError) as exc:
        raise _estimate_error(exc) from exc
    products = _product_rows_for_template(detail.get("product_version_id"))
    inner_code_map = store.get_inner_code_map()
    return preview_consume_activity_export(detail, products, inner_code_map)


@app.get("/api/point-estimate/scenarios/{scenario_id}/export")
def export_point_estimate_scenario(
    scenario_id: int,
    sheets: str | None = Query(None),
    mode: str = Query("standard"),
) -> Response:
    if mode not in ("standard", "consume_template"):
        raise HTTPException(status_code=400, detail=f"不支持的导出模式：{mode}")
    if mode == "consume_template":
        try:
            detail = point_estimate_store.get_scenario(scenario_id)
            products = _product_rows_for_template(
                detail.get("product_version_id")
            )
            inner_code_map = store.get_inner_code_map()
            content = build_consume_activity_template_export(
                detail, products, inner_code_map
            )
        except (NotFoundError, PointEstimateError, EstimateError, ValueError) as exc:
            raise _estimate_error(exc) from exc
        filename = (
            f"消费活动-导入模板_{detail.get('cycle_label') or detail.get('cycle_id')}"
            f"_{detail.get('name') or scenario_id}.xlsx"
        )
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename)},
        )
    try:
        selected_sheets = parse_export_sheets(sheets)
        detail, customers = _estimate_inputs(scenario_id)
        result = calculate_scenario(detail, customers)
        customer_iter = (
            iter_customer_details(customers, detail)
            if "customers" in selected_sheets
            else None
        )
        content = build_point_estimate_export(
            detail,
            result,
            customer_iter,
            selected_sheets=selected_sheets,
        )
    except (NotFoundError, PointEstimateError, EstimateError, ValueError) as exc:
        raise _estimate_error(exc) from exc
    suffix = (
        f"_{EXPORT_SHEET_LABELS[selected_sheets[0]]}"
        if len(selected_sheets) == 1
        else ""
    )
    filename = (
        f"积分测算_{detail.get('cycle_label') or detail.get('cycle_id')}"
        f"_{detail.get('name') or scenario_id}{suffix}.xlsx"
    )
    return Response(content=content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename)})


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
