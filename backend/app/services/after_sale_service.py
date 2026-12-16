"""退货单服务：创建（可退数量校验）、审核、收货回补、退款、驳回。

可退数量 = 订单行数量 − 该行未驳回的退货数量之和；
收货（received）时 InventoryService.increase 回补并累计 sales_order_item.returned_qty。
状态流转用带当前状态条件的 UPDATE。
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ConflictError,
    InvalidTransitionError,
    NotFoundError,
    QuantityLimitError,
)
from app.models.after_sale import ReturnOrder, ReturnOrderItem
from app.models.enums import BizType, ReturnOrderStatus, SalesOrderStatus
from app.models.sales import SalesOrder, SalesOrderItem
from app.services.inventory_service import InventoryService
from app.utils.order_no import next_order_no
from app.utils.state_machine import TRANSITIONS


def _now() -> datetime:
    return datetime.now(timezone.utc)


_ALLOWED_FROM: dict[str, set[str]] = {}
for _current, _targets in TRANSITIONS["return_order"].items():
    for _t in _targets:
        _ALLOWED_FROM.setdefault(_t, set()).add(_current)


def _money(value: Decimal | None) -> str:
    return f"{value:.4f}" if value is not None else "0.0000"


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _item_out(item: ReturnOrderItem) -> dict:
    return {
        "id": item.id,
        "sales_order_item_id": item.sales_order_item_id,
        "sku_id": item.sku_id,
        "qty": item.qty,
    }


def _rt_out(rt: ReturnOrder, items: list[ReturnOrderItem]) -> dict:
    return {
        "id": rt.id,
        "rt_no": rt.rt_no,
        "sales_order_id": rt.sales_order_id,
        "shop_id": rt.shop_id,
        "warehouse_id": rt.warehouse_id,
        "status": rt.status,
        "reason": rt.reason,
        "reject_reason": rt.reject_reason,
        "refund_amount": _money(rt.refund_amount),
        "total_qty": rt.total_qty,
        "approved_at": _dt(rt.approved_at),
        "received_at": _dt(rt.received_at),
        "refunded_at": _dt(rt.refunded_at),
        "closed_at": _dt(rt.closed_at),
        "rejected_at": _dt(rt.rejected_at),
        "created_at": _dt(rt.created_at),
        "items": [_item_out(i) for i in items],
    }


async def _get_rt_or_404(session: AsyncSession, rt_id: int) -> ReturnOrder:
    rt = await session.get(ReturnOrder, rt_id)
    if rt is None:
        raise NotFoundError(f"退货单不存在: {rt_id}")
    return rt


async def _get_items(session: AsyncSession, rt_id: int) -> list[ReturnOrderItem]:
    return list(
        await session.scalars(
            select(ReturnOrderItem)
            .where(ReturnOrderItem.return_order_id == rt_id)
            .order_by(ReturnOrderItem.id)
        )
    )


async def get_return_order_detail(session: AsyncSession, rt_id: int) -> dict:
    rt = await _get_rt_or_404(session, rt_id)
    return _rt_out(rt, await _get_items(session, rt_id))


async def list_return_orders(
    session: AsyncSession,
    page: int,
    page_size: int,
    rt_no: str | None = None,
    status: str | None = None,
    sales_order_id: int | None = None,
) -> dict:
    stmt = select(ReturnOrder)
    if rt_no:
        stmt = stmt.where(ReturnOrder.rt_no.ilike(f"%{rt_no}%"))
    if status:
        stmt = stmt.where(ReturnOrder.status == status)
    if sales_order_id is not None:
        stmt = stmt.where(ReturnOrder.sales_order_id == sales_order_id)

    total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (
        await session.scalars(
            stmt.order_by(ReturnOrder.id.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    items = [
        {
            "id": rt.id,
            "rt_no": rt.rt_no,
            "sales_order_id": rt.sales_order_id,
            "status": rt.status,
            "reason": rt.reason,
            "refund_amount": _money(rt.refund_amount),
            "total_qty": rt.total_qty,
            "created_at": _dt(rt.created_at),
        }
        for rt in rows
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


async def _non_rejected_qty(session: AsyncSession, sales_order_item_id: int) -> int:
    """该订单行未驳回的退货数量之和。"""
    return await session.scalar(
        select(func.coalesce(func.sum(ReturnOrderItem.qty), 0))
        .select_from(ReturnOrderItem)
        .join(ReturnOrder, ReturnOrder.id == ReturnOrderItem.return_order_id)
        .where(ReturnOrderItem.sales_order_item_id == sales_order_item_id)
        .where(ReturnOrder.status != ReturnOrderStatus.REJECTED.value)
    )


async def create_return_order(session: AsyncSession, user_id: int, payload) -> dict:
    so = await session.get(SalesOrder, payload.sales_order_id)
    if so is None:
        raise NotFoundError(f"销售订单不存在: {payload.sales_order_id}")
    if so.status in (SalesOrderStatus.CANCELLED.value, SalesOrderStatus.PENDING.value):
        raise ConflictError(f"订单状态为 {so.status}，不允许发起退货")

    so_items = {
        i.id: i
        for i in (
            await session.scalars(
                select(SalesOrderItem).where(SalesOrderItem.sales_order_id == so.id)
            )
        ).all()
    }

    total_qty = 0
    refund_amount = Decimal("0")
    rows: list[tuple[SalesOrderItem, int]] = []
    for row in payload.items:
        so_item = so_items.get(row.sales_order_item_id)
        if so_item is None:
            raise NotFoundError(f"订单明细不存在: {row.sales_order_item_id}")
        # 设计公式：可退 = 行数量 − 未驳回退货之和（已收货的退货也在内，不重复扣 returned_qty）
        already = await _non_rejected_qty(session, row.sales_order_item_id)
        orderable = so_item.qty - already
        if row.qty > orderable:
            raise QuantityLimitError(
                f"退货数量超过可退数量: 明细 {row.sales_order_item_id} "
                f"购买 {so_item.qty}，已退（未驳回）{already}，本次 {row.qty}"
            )
        total_qty += row.qty
        refund_amount += so_item.price * row.qty
        rows.append((so_item, row.qty))

    rt = ReturnOrder(
        rt_no=await next_order_no("RT"),
        sales_order_id=so.id,
        shop_id=so.shop_id,
        warehouse_id=so.warehouse_id,
        status=ReturnOrderStatus.APPLIED.value,
        reason=payload.reason,
        remark=payload.remark,
        refund_amount=refund_amount,
        total_qty=total_qty,
        created_by=user_id,
    )
    session.add(rt)
    await session.flush()
    for so_item, qty in rows:
        session.add(
            ReturnOrderItem(
                return_order_id=rt.id,
                sales_order_item_id=so_item.id,
                sku_id=so_item.sku_id,
                qty=qty,
                created_by=user_id,
            )
        )
    await session.commit()
    return await get_return_order_detail(session, rt.id)


async def _transition_rt(
    session: AsyncSession, rt_id: int, target: ReturnOrderStatus, extra: dict | None = None
) -> None:
    result = await session.execute(
        update(ReturnOrder)
        .where(
            ReturnOrder.id == rt_id,
            ReturnOrder.status.in_(_ALLOWED_FROM[target.value]),
        )
        .values(status=target.value, updated_at=_now(), **(extra or {}))
    )
    if result.rowcount == 0:
        raise InvalidTransitionError(f"退货单不允许流转到 {target.value}: {rt_id}")


async def approve_return_order(session: AsyncSession, user_id: int, rt_id: int) -> dict:
    await _get_rt_or_404(session, rt_id)
    await _transition_rt(session, rt_id, ReturnOrderStatus.APPROVED, {"approved_at": _now()})
    await session.commit()
    return await get_return_order_detail(session, rt_id)


async def receive_return_order(session: AsyncSession, user_id: int, rt_id: int) -> dict:
    """收货：回补库存 + 累计 returned_qty + 流转到 received，同一事务。"""
    rt = await _get_rt_or_404(session, rt_id)
    items = await _get_items(session, rt_id)
    await _transition_rt(session, rt_id, ReturnOrderStatus.RECEIVED, {"received_at": _now()})

    for item in items:
        await InventoryService.increase(
            session, item.sku_id, rt.warehouse_id, item.qty, BizType.RETURN_IN, rt.rt_no
        )
        # returned_qty 条件累加：不得超过订单行数量（审查重点 3 的数据库兜底）
        result = await session.execute(
            update(SalesOrderItem)
            .where(
                SalesOrderItem.id == item.sales_order_item_id,
                SalesOrderItem.returned_qty + item.qty <= SalesOrderItem.qty,
            )
            .values(returned_qty=SalesOrderItem.returned_qty + item.qty)
        )
        if result.rowcount == 0:
            raise QuantityLimitError(f"退货累计超过购买数量: 明细 {item.sales_order_item_id}")

    await session.commit()
    return await get_return_order_detail(session, rt_id)


async def refund_return_order(session: AsyncSession, user_id: int, rt_id: int) -> dict:
    await _get_rt_or_404(session, rt_id)
    await _transition_rt(session, rt_id, ReturnOrderStatus.REFUNDED, {"refunded_at": _now()})
    await session.commit()
    return await get_return_order_detail(session, rt_id)


async def reject_return_order(session: AsyncSession, user_id: int, rt_id: int, reason: str) -> dict:
    await _get_rt_or_404(session, rt_id)
    await _transition_rt(
        session,
        rt_id,
        ReturnOrderStatus.REJECTED,
        {"rejected_at": _now(), "reject_reason": reason},
    )
    await session.commit()
    return await get_return_order_detail(session, rt_id)
