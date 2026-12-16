"""平台拉单服务（全同步，供 Celery 任务与人工重试调用）。

三层结构（设计 §6.4）：
- HTTP 层 fetch_new_orders / ack_orders：与模拟平台交互（X-Shop-Token）；
  测试环境（APP_ENV=test）用 starlette TestClient 进程内回环，不开真实端口。
- 数据库层 process_platform_orders / import_single_order：每张平台订单
  「写 raw + 幂等建单」一个独立事务；自动审核走 async 的 audit_sales_order
  （独立事务，复用 InventoryService，保证库存入口唯一）。
- 编排层 run_pull_platform_orders：遍历启用店铺 → 拉单 → 逐单处理 →
  整批 ack（有未知异常的单不 ack，下次重拉靠 platform_order_no 唯一去重）。

幂等不靠 IdempotencyRecord（那是手动建单用的），靠 sales_order.platform_order_no
唯一索引 + platform_order_raw (shop_id, platform_order_no) 唯一索引兜底。
"""

from __future__ import annotations

import asyncio
import concurrent.futures
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.db.sync_engine import SyncSessionLocal
from app.models.enums import SalesOrderStatus
from app.models.master import Shop, Sku, Warehouse
from app.models.platform import PlatformOrderRaw
from app.models.sales import SalesOrder, SalesOrderItem

logger = get_logger(__name__)


@dataclass
class PullResult:
    pulled: int = 0
    imported: int = 0  # 新建销售订单数
    deduped: int = 0  # 已存在被跳过数
    pending: int = 0  # 库存不足停留 pending 数
    failed: int = 0  # 业务失败（raw=failed）数
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _now():
    return datetime.now(timezone.utc)


def _run_async(coro):
    """在同步上下文里执行 async 函数。

    Celery worker 线程没有事件循环，直接 asyncio.run；
    测试在事件循环内调用时，另起线程跑（每单一次，量小可接受）。
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def _http_client() -> httpx.Client:
    """模拟平台的 HTTP 客户端。

    测试环境没有运行中的服务，用 TestClient 进程内回环访问本应用。
    """
    if settings.is_test:
        from starlette.testclient import TestClient

        from app.main import app as fastapi_app

        return TestClient(fastapi_app)
    return httpx.Client(base_url=settings.mock_platform_base_url, timeout=15)


def fetch_new_orders(shop: Shop) -> list[dict]:
    """拉该店铺全部 new 状态的平台订单（只读，不改状态）。"""
    client = _http_client()
    try:
        resp = client.get(
            "/api/v1/mock/platform/orders", headers={"X-Shop-Token": shop.platform_shop_token}
        )
    finally:
        client.close()
    if resp.status_code != 200:
        raise RuntimeError(f"拉单失败: HTTP {resp.status_code} {resp.text[:200]}")
    body = resp.json()
    if body.get("code") != 0:
        raise RuntimeError(f"拉单失败: {body}")
    return body["data"]["orders"]


def ack_orders(shop: Shop, platform_order_nos: list[str]) -> None:
    """确认已处理（成功或业务失败）的订单；失败抛错交给 Celery 重试。"""
    if not platform_order_nos:
        return
    client = _http_client()
    try:
        resp = client.post(
            "/api/v1/mock/platform/orders/ack",
            json={"platform_order_nos": platform_order_nos},
            headers={"X-Shop-Token": shop.platform_shop_token},
        )
    finally:
        client.close()
    if resp.status_code != 200:
        raise RuntimeError(f"ack 失败: HTTP {resp.status_code} {resp.text[:200]}")


async def _auto_audit(sales_order_id: int) -> None:
    """自动审核：复用 Web 路径的 audit_sales_order（独立事务，含锁库）。"""
    from app.db.async_engine import AsyncSessionLocal
    from app.services.sales_order_service import audit_sales_order

    async with AsyncSessionLocal() as session:
        await audit_sales_order(session, 0, sales_order_id)  # 0 = 系统自动


def import_single_order(session, shop: Shop, payload: dict) -> SalesOrder:
    """导入单张平台订单（在调用方的事务内）：建 pending 销售订单。

    事务由调用方提交/回滚：这里抛异常则该单零痕迹（审查重点 5）。
    SKU 支持 sku_id（测试造数）或 sku_code（真实平台）。
    """
    if payload.get("sku_id") is not None:
        sku = session.get(Sku, int(payload["sku_id"]))
        if sku is None:
            raise LookupError(f"SKU 不存在: {payload['sku_id']}")
    else:
        sku = session.scalar(select(Sku).where(Sku.sku_code == payload.get("sku_code")))
        if sku is None:
            raise LookupError(f"SKU 不存在: {payload.get('sku_code')}")

    warehouse_code = payload.get("warehouse_code")
    warehouse = None
    if warehouse_code:
        warehouse = session.scalar(select(Warehouse).where(Warehouse.code == warehouse_code))
    if warehouse is None:
        warehouse = session.scalar(
            select(Warehouse).where(Warehouse.is_active == True).order_by(Warehouse.id)  # noqa: E712
        )
    if warehouse is None:
        raise LookupError("没有可用仓库")

    qty = int(payload.get("qty", 1))
    total = (sku.sale_price * Decimal(qty)).quantize(Decimal("0.0001"))

    so = SalesOrder(
        so_no=_next_so_no(),
        shop_id=shop.id,
        warehouse_id=warehouse.id,
        status=SalesOrderStatus.PENDING.value,
        source="platform",
        platform_order_no=payload["platform_order_no"],
        receiver_name=payload.get("receiver_name"),
        receiver_phone=payload.get("receiver_phone"),
        receiver_address=payload.get("receiver_address"),
        total_amount=total,
        total_qty=qty,
    )
    session.add(so)
    session.flush()
    session.add(
        SalesOrderItem(
            sales_order_id=so.id,
            sku_id=sku.id,
            sku_code=sku.sku_code,
            sku_name=sku.name,
            qty=qty,
            price=sku.sale_price,
        )
    )
    return so


def _next_so_no() -> str:
    from app.utils.order_no import next_order_no_sync

    return next_order_no_sync("SO")


def _import_and_audit(session, shop: Shop, payload: dict) -> tuple[str, str | None]:
    """单张订单的完整处理。返回 (动作, 错误信息)，动作 ∈ imported/deduped/pending/failed。

    - raw 已存在 → deduped（不重复建单）
    - SKU 不存在 → 单独提交 failed 的 raw
    - 建单成功 → 自动审核；库存不足 → 订单留 pending，raw 记原因
    """
    no = payload["platform_order_no"]
    existing_raw = session.scalar(
        select(PlatformOrderRaw).where(
            PlatformOrderRaw.shop_id == shop.id,
            PlatformOrderRaw.platform_order_no == no,
        )
    )
    if existing_raw is not None:
        return "deduped", None

    existing_order = session.scalar(select(SalesOrder.id).where(SalesOrder.platform_order_no == no))
    if existing_order is not None:
        # 有订单但没 raw（极端情况）：补 raw 即可
        session.add(
            PlatformOrderRaw(
                shop_id=shop.id,
                platform_order_no=no,
                payload=payload,
                status="imported",
                sales_order_id=existing_order,
                pulled_at=_now(),
                imported_at=_now(),
            )
        )
        session.commit()
        return "deduped", None

    try:
        so = import_single_order(session, shop, payload)
    except LookupError as exc:
        # 业务失败：单独提交为 failed 的 raw（不建订单）
        session.rollback()
        session.add(
            PlatformOrderRaw(
                shop_id=shop.id,
                platform_order_no=no,
                payload=payload,
                status="failed",
                error_msg=str(exc),
                pulled_at=_now(),
            )
        )
        session.commit()
        return "failed", None

    session.add(
        PlatformOrderRaw(
            shop_id=shop.id,
            platform_order_no=no,
            payload=payload,
            status="imported",
            sales_order_id=so.id,
            pulled_at=_now(),
            imported_at=_now(),
        )
    )
    session.commit()  # 事务 1：raw + 订单一起落库

    try:
        _run_async(_auto_audit(so.id))
    except Exception as exc:  # noqa: BLE001 —— 库存不足是常态，其他异常也不中断整批
        message = "库存不足" if "库存不足" in str(exc) else f"自动审核失败: {exc}"
        session.execute(update_raw_error(no, shop.id, message))
        session.commit()
        return "pending", None
    return "imported", None


def update_raw_error(platform_no: str, shop_id: int, message: str):
    from sqlalchemy import update

    return (
        update(PlatformOrderRaw)
        .where(
            PlatformOrderRaw.shop_id == shop_id,
            PlatformOrderRaw.platform_order_no == platform_no,
        )
        .values(error_msg=message)
    )


def process_platform_orders(shop_id: int, orders: list[dict]) -> PullResult:
    """逐张处理平台订单，每张一个独立事务；单张失败不影响后续。"""
    result = PullResult(pulled=len(orders))
    with SyncSessionLocal() as session:
        shop = session.get(Shop, shop_id)
        if shop is None:
            raise LookupError(f"店铺不存在: {shop_id}")
        for payload in orders:
            no = payload["platform_order_no"]
            try:
                action, _ = _import_and_audit(session, shop, payload)
            except Exception as exc:  # noqa: BLE001 —— 单据级未知异常：回滚该单，继续下一张
                session.rollback()
                logger.exception("平台订单处理失败: %s", no)
                result.errors.append(f"{no}: {exc}")
                continue
            setattr(result, action, getattr(result, action) + 1)
    return result


def run_pull_platform_orders() -> dict[str, PullResult]:
    """遍历启用店铺：拉单 → 逐单处理 → 整批 ack（有未知异常的单不 ack）。"""
    results: dict[str, PullResult] = {}
    with SyncSessionLocal() as session:
        shops = (
            session.scalars(select(Shop).where(Shop.is_active == True).order_by(Shop.id))  # noqa: E712
        ).all()
        shop_snapshot = [(s.id, s.code, s.platform_shop_token) for s in shops]

    for shop_id, code, token in shop_snapshot:
        shop = Shop(id=shop_id, code=code, platform_shop_token=token)
        orders = fetch_new_orders(shop)
        result = process_platform_orders(shop_id, orders)

        errored = {e.split(":", 1)[0] for e in result.errors}
        ack_nos = [o["platform_order_no"] for o in orders if o["platform_order_no"] not in errored]
        ack_orders(shop, ack_nos)
        results[code] = result
    return results


def retry_platform_order(raw_id: int) -> dict:
    """人工重试：failed → 重新导入；imported 且订单 pending → 重新审核。"""
    from app.core.exceptions import ConflictError, InsufficientStockError, NotFoundError

    with SyncSessionLocal() as session:
        raw = session.get(PlatformOrderRaw, raw_id)
        if raw is None:
            raise NotFoundError(f"平台原始单不存在: {raw_id}")
        payload = raw.payload
        status = raw.status
        sales_order_id = raw.sales_order_id

    if status == "failed":
        # 重新导入：删掉 failed 的 raw，完整走一遍导入
        with SyncSessionLocal() as session:
            raw = session.get(PlatformOrderRaw, raw_id)
            if raw is not None:
                session.delete(raw)
                session.commit()
        result = process_platform_orders(int(payload["shop_id"]), [payload])
        if result.errors:
            raise ConflictError(f"重试失败: {result.errors[0]}")
        if result.failed == 1:
            with SyncSessionLocal() as session:
                raw = session.scalar(
                    select(PlatformOrderRaw).where(
                        PlatformOrderRaw.platform_order_no == payload["platform_order_no"]
                    )
                )
                raise ConflictError(f"重试仍失败: {raw.error_msg if raw else '未知原因'}")
        return {"status": "imported"}

    if sales_order_id is None:
        raise ConflictError("该原始单没有关联的销售订单，无法重新审核")
    try:
        _run_async(_auto_audit(sales_order_id))
    except Exception as exc:  # noqa: BLE001 —— 转成业务异常返回给前端
        if "库存不足" in str(exc):
            raise InsufficientStockError(str(exc)) from None
        raise ConflictError(f"重新审核失败: {exc}") from None
    return {"status": "audited"}


async def list_platform_order_raws(
    session: AsyncSession,
    page: int,
    page_size: int,
    status: str | None = None,
    shop_id: int | None = None,
) -> dict:
    """原始单列表（Web 只读路径，给平台订单页用）。"""
    from sqlalchemy import func

    stmt = select(PlatformOrderRaw)
    if status:
        stmt = stmt.where(PlatformOrderRaw.status == status)
    if shop_id is not None:
        stmt = stmt.where(PlatformOrderRaw.shop_id == shop_id)
    total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (
        await session.scalars(
            stmt.order_by(PlatformOrderRaw.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    items = [
        {
            "id": r.id,
            "shop_id": r.shop_id,
            "platform_order_no": r.platform_order_no,
            "status": r.status,
            "sales_order_id": r.sales_order_id,
            "error_msg": r.error_msg,
            "pulled_at": r.pulled_at.isoformat() if r.pulled_at else None,
            "imported_at": r.imported_at.isoformat() if r.imported_at else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}
