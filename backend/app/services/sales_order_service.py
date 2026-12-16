"""销售订单服务：幂等下单、审核锁库、发货扣减、取消释放、完成。

幂等（设计 §6.3）：请求先 INSERT 幂等记录再建单，同一事务提交；
撞 key 唯一索引 → 回滚 savepoint → 读已有记录：请求内容相同则原样重放，
不同则 409。并发同 key 会阻塞在唯一索引上，最终只有一张订单。
状态流转一律「带当前状态条件的 UPDATE」；审核锁库走 InventoryService.lock_many。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    IdempotencyConflictError,
    InvalidTransitionError,
    MissingIdempotencyKeyError,
    NotFoundError,
)
from app.core.logging import get_logger
from app.models.enums import BizType, SalesOrderStatus
from app.models.master import Shop, Sku, Warehouse
from app.models.sales import SalesOrder, SalesOrderItem
from app.models.system import IdempotencyRecord
from app.schemas.sales import SalesOrderCreate
from app.services.inventory_service import InventoryService
from app.utils.order_no import next_order_no
from app.utils.state_machine import TRANSITIONS

logger = get_logger(__name__)

_CREATE_PATH = "/api/v1/sales-orders"


@dataclass
class SalesOrderCreateResult:
    order: SalesOrder | None = None
    replayed: bool = False
    # 重放时原样返回首次请求的响应（状态码 + 响应体）
    status_code: int = 201
    response_body: dict = field(default_factory=dict)


def _now() -> datetime:
    return datetime.now(timezone.utc)


_ALLOWED_FROM: dict[str, set[str]] = {}
for _current, _targets in TRANSITIONS["sales_order"].items():
    for _t in _targets:
        _ALLOWED_FROM.setdefault(_t, set()).add(_current)


def _money(value: Decimal | None) -> str:
    return f"{value:.4f}" if value is not None else "0.0000"


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _item_out(item: SalesOrderItem) -> dict:
    return {
        "id": item.id,
        "sku_id": item.sku_id,
        "sku_code": item.sku_code,
        "sku_name": item.sku_name,
        "qty": item.qty,
        "price": _money(item.price),
        "returned_qty": item.returned_qty,
    }


def _so_out(so: SalesOrder, items: list[SalesOrderItem]) -> dict:
    return {
        "id": so.id,
        "so_no": so.so_no,
        "shop_id": so.shop_id,
        "warehouse_id": so.warehouse_id,
        "status": so.status,
        "source": so.source,
        "platform_order_no": so.platform_order_no,
        "receiver_name": so.receiver_name,
        "receiver_phone": so.receiver_phone,
        "receiver_address": so.receiver_address,
        "remark": so.remark,
        "total_amount": _money(so.total_amount),
        "total_qty": so.total_qty,
        "logistics_company": so.logistics_company,
        "tracking_no": so.tracking_no,
        "audited_at": _dt(so.audited_at),
        "shipped_at": _dt(so.shipped_at),
        "completed_at": _dt(so.completed_at),
        "cancelled_at": _dt(so.cancelled_at),
        "created_at": _dt(so.created_at),
        "items": [_item_out(i) for i in items],
    }


async def _get_so_or_404(session: AsyncSession, so_id: int) -> SalesOrder:
    so = await session.get(SalesOrder, so_id)
    if so is None:
        raise NotFoundError(f"销售订单不存在: {so_id}")
    return so


async def _get_items(session: AsyncSession, so_id: int) -> list[SalesOrderItem]:
    return list(
        await session.scalars(
            select(SalesOrderItem)
            .where(SalesOrderItem.sales_order_id == so_id)
            .order_by(SalesOrderItem.id)
        )
    )


async def get_sales_order_detail(session: AsyncSession, so_id: int) -> dict:
    so = await _get_so_or_404(session, so_id)
    return _so_out(so, await _get_items(session, so_id))


async def list_sales_orders(
    session: AsyncSession,
    page: int,
    page_size: int,
    so_no: str | None = None,
    status: str | None = None,
    shop_id: int | None = None,
    warehouse_id: int | None = None,
    source: str | None = None,
) -> dict:
    stmt = select(SalesOrder)
    if so_no:
        stmt = stmt.where(SalesOrder.so_no.ilike(f"%{so_no}%"))
    if status:
        stmt = stmt.where(SalesOrder.status == status)
    if shop_id is not None:
        stmt = stmt.where(SalesOrder.shop_id == shop_id)
    if warehouse_id is not None:
        stmt = stmt.where(SalesOrder.warehouse_id == warehouse_id)
    if source:
        stmt = stmt.where(SalesOrder.source == source)

    total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (
        await session.scalars(
            stmt.order_by(SalesOrder.id.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    items = [
        {
            "id": so.id,
            "so_no": so.so_no,
            "shop_id": so.shop_id,
            "warehouse_id": so.warehouse_id,
            "status": so.status,
            "source": so.source,
            "platform_order_no": so.platform_order_no,
            "total_amount": _money(so.total_amount),
            "total_qty": so.total_qty,
            "created_at": _dt(so.created_at),
        }
        for so in rows
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def _request_hash(payload: SalesOrderCreate) -> str:
    """幂等请求指纹：method + path + 规范化后的请求体。"""
    body_json = json.dumps(payload.model_dump(mode="json"), sort_keys=True, ensure_ascii=False)
    return sha256(f"POST {_CREATE_PATH} {body_json}".encode("utf-8")).hexdigest()


async def _load_existing_record(
    session: AsyncSession, key: str, request_hash: str
) -> SalesOrderCreateResult | None:
    """读取已有幂等记录并校验请求内容。返回 None 表示没有记录（可建单）。"""
    record = await session.scalar(select(IdempotencyRecord).where(IdempotencyRecord.key == key))
    if record is None:
        return None
    if record.request_hash != request_hash:
        raise IdempotencyConflictError(f"幂等键已用于其他请求内容: {key}")
    return SalesOrderCreateResult(
        order=None,
        replayed=True,
        status_code=record.status_code,
        response_body=json.loads(record.response_body),
    )


async def create_sales_order(
    session: AsyncSession, user_id: int, payload: SalesOrderCreate, idempotency_key: str | None
) -> SalesOrderCreateResult:
    if not idempotency_key:
        raise MissingIdempotencyKeyError("缺少 Idempotency-Key 请求头")

    request_hash = _request_hash(payload)
    existing = await _load_existing_record(session, idempotency_key, request_hash)
    if existing is not None:
        return existing

    # 建单前的引用校验（404 直接抛，不进入幂等事务）
    if await session.get(Shop, payload.shop_id) is None:
        raise NotFoundError(f"店铺不存在: {payload.shop_id}")
    if await session.get(Warehouse, payload.warehouse_id) is None:
        raise NotFoundError(f"仓库不存在: {payload.warehouse_id}")
    sku_ids = [i.sku_id for i in payload.items]
    skus = {s.id: s for s in (await session.scalars(select(Sku).where(Sku.id.in_(sku_ids)))).all()}
    missing = [sid for sid in sku_ids if sid not in skus]
    if missing:
        raise NotFoundError(f"SKU 不存在: {missing}")

    # 先按快照价算好总额与总数量（表上有 total_qty > 0 的 CHECK 约束，
    # 订单必须带着最终值落库），再建单与明细
    total = Decimal("0")
    total_qty = 0
    item_prices: list[Decimal] = []
    for item in payload.items:
        sku = skus[item.sku_id]
        price = item.price if item.price is not None else sku.sale_price
        total += price * item.qty
        total_qty += item.qty
        item_prices.append(price)

    order = SalesOrder(
        so_no=await next_order_no("SO"),
        shop_id=payload.shop_id,
        warehouse_id=payload.warehouse_id,
        status=SalesOrderStatus.PENDING.value,
        source="manual",
        receiver_name=payload.receiver_name,
        receiver_phone=payload.receiver_phone,
        receiver_address=payload.receiver_address,
        remark=payload.remark,
        total_amount=total,
        total_qty=total_qty,
        created_by=user_id,
    )
    session.add(order)
    await session.flush()

    created_items: list[SalesOrderItem] = []
    for item, price in zip(payload.items, item_prices, strict=True):
        sku = skus[item.sku_id]
        so_item = SalesOrderItem(
            sales_order_id=order.id,
            sku_id=sku.id,
            sku_code=sku.sku_code,  # 快照
            sku_name=sku.name,
            qty=item.qty,
            price=price,
            created_by=user_id,
        )
        session.add(so_item)
        created_items.append(so_item)
    await session.flush()  # 明细先拿主键，响应体里才带 id

    response_body = {
        "code": 0,
        "message": "创建成功",
        "data": _so_out(order, created_items),
    }
    record = IdempotencyRecord(
        key=idempotency_key,
        user_id=user_id,
        request_hash=request_hash,
        status_code=201,
        response_body=json.dumps(response_body, ensure_ascii=False),
    )
    session.add(record)

    try:
        # 幂等记录与订单同一事务提交；撞 key 唯一索引在这里爆出
        await session.flush()
    except IntegrityError:
        # 并发同 key：对方已提交（或我们撞了唯一索引）→ 回滚本事务，读记录重放
        await session.rollback()
        logger.info("幂等键 %s 撞唯一索引，转入重放", idempotency_key)
        replay = await _load_existing_record(session, idempotency_key, request_hash)
        if replay is None:
            # 理论上不会发生（撞索引必有已提交记录）；保险起见抛业务错误
            raise IdempotencyConflictError(f"幂等键冲突: {idempotency_key}") from None
        return replay

    await session.commit()
    return SalesOrderCreateResult(
        order=order, replayed=False, status_code=201, response_body=response_body
    )


async def _transition_so(
    session: AsyncSession,
    so_id: int,
    target: SalesOrderStatus,
    extra: dict | None = None,
) -> None:
    """条件 UPDATE 流转：以状态机允许的来源状态为条件，行数 0 → 409。"""
    result = await session.execute(
        update(SalesOrder)
        .where(
            SalesOrder.id == so_id,
            SalesOrder.status.in_(_ALLOWED_FROM[target.value]),
        )
        .values(status=target.value, updated_at=_now(), **(extra or {}))
    )
    if result.rowcount == 0:
        raise InvalidTransitionError(f"销售订单不允许流转到 {target.value}: {so_id}")


async def audit_sales_order(session: AsyncSession, user_id: int, so_id: int) -> dict:
    """审核：先条件更新状态（并发同单只有一个成功），再按 (sku_id, warehouse_id) 升序锁库。"""
    so = await _get_so_or_404(session, so_id)
    items = await _get_items(session, so_id)
    await _transition_so(session, so_id, SalesOrderStatus.AUDITED, {"audited_at": _now()})
    await InventoryService.lock_many(
        session,
        [(i.sku_id, so.warehouse_id, i.qty) for i in items],
        BizType.SALES_LOCK,
        so.so_no,
    )
    await session.commit()
    return await get_sales_order_detail(session, so_id)


async def ship_sales_order(
    session: AsyncSession, user_id: int, so_id: int, logistics_company: str, tracking_no: str
) -> dict:
    """发货：先扣锁定库存（unlock_and_deduct），再流转 shipped。"""
    so = await _get_so_or_404(session, so_id)
    items = await _get_items(session, so_id)
    await InventoryService.unlock_and_deduct_many(
        session,
        [(i.sku_id, so.warehouse_id, i.qty) for i in items],
        BizType.SALES_DEDUCT,
        so.so_no,
    )
    await _transition_so(
        session,
        so_id,
        SalesOrderStatus.SHIPPED,
        {
            "shipped_at": _now(),
            "logistics_company": logistics_company,
            "tracking_no": tracking_no,
        },
    )
    await session.commit()
    return await get_sales_order_detail(session, so_id)


async def complete_sales_order(session: AsyncSession, user_id: int, so_id: int) -> dict:
    await _get_so_or_404(session, so_id)  # 不存在时 404
    await _transition_so(session, so_id, SalesOrderStatus.COMPLETED, {"completed_at": _now()})
    await session.commit()
    return await get_sales_order_detail(session, so_id)


async def cancel_sales_order(session: AsyncSession, user_id: int, so_id: int, reason: str) -> dict:
    """取消：pending 无库存操作；audited 需释放锁定的库存。"""
    so = await _get_so_or_404(session, so_id)
    items = await _get_items(session, so_id)
    was_audited = so.status == SalesOrderStatus.AUDITED.value
    await _transition_so(session, so_id, SalesOrderStatus.CANCELLED, {"cancelled_at": _now()})
    if was_audited:
        await InventoryService.release_many(
            session,
            [(i.sku_id, so.warehouse_id, i.qty) for i in items],
            BizType.SALES_RELEASE,
            so.so_no,
        )
    await session.commit()
    return await get_sales_order_detail(session, so_id)
