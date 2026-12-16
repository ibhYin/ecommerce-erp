"""采购单服务：创建、提交、审批、取消、收货入库。

状态流转一律「带当前状态条件的 UPDATE」（影响行数 0 → 409），
收货与 InventoryService.increase 同一事务；超采用「received_qty + qty <= qty」
的条件更新拦截，并发下也不会收超。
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
from app.models.enums import BizType, PurchaseOrderStatus
from app.models.master import Sku, Supplier, Warehouse
from app.models.purchase import (
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseReceipt,
    PurchaseReceiptItem,
)
from app.schemas.purchase import PurchaseOrderCreate, ReceiptCreate
from app.services.inventory_service import InventoryService
from app.utils.order_no import next_order_no
from app.utils.state_machine import TRANSITIONS, assert_transition


def _now() -> datetime:
    return datetime.now(timezone.utc)


# purchase_order 状态机里，允许流转到目标状态 X 的来源状态集合
_ALLOWED_FROM: dict[str, set[str]] = {}
for _current, _targets in TRANSITIONS["purchase_order"].items():
    for _t in _targets:
        _ALLOWED_FROM.setdefault(_t, set()).add(_current)


def _money(value: Decimal | None) -> str:
    return f"{value:.4f}" if value is not None else "0.0000"


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _item_out(item: PurchaseOrderItem) -> dict:
    return {
        "id": item.id,
        "sku_id": item.sku_id,
        "sku_code": item.sku_code,
        "sku_name": item.sku_name,
        "qty": item.qty,
        "received_qty": item.received_qty,
        "price": _money(item.price),
    }


def _po_out(po: PurchaseOrder, items: list[PurchaseOrderItem]) -> dict:
    return {
        "id": po.id,
        "po_no": po.po_no,
        "supplier_id": po.supplier_id,
        "warehouse_id": po.warehouse_id,
        "status": po.status,
        "total_amount": _money(po.total_amount),
        "remark": po.remark,
        "submitted_at": _dt(po.submitted_at),
        "approved_at": _dt(po.approved_at),
        "completed_at": _dt(po.completed_at),
        "created_at": _dt(po.created_at),
        "items": [_item_out(i) for i in items],
    }


async def _get_po_or_404(session: AsyncSession, po_id: int) -> PurchaseOrder:
    po = await session.get(PurchaseOrder, po_id)
    if po is None:
        raise NotFoundError(f"采购单不存在: {po_id}")
    return po


async def _get_items(session: AsyncSession, po_id: int) -> list[PurchaseOrderItem]:
    return list(
        await session.scalars(
            select(PurchaseOrderItem)
            .where(PurchaseOrderItem.purchase_order_id == po_id)
            .order_by(PurchaseOrderItem.id)
        )
    )


async def get_purchase_order_detail(session: AsyncSession, po_id: int) -> dict:
    po = await _get_po_or_404(session, po_id)
    return _po_out(po, await _get_items(session, po_id))


async def list_purchase_orders(
    session: AsyncSession,
    page: int,
    page_size: int,
    po_no: str | None = None,
    status: str | None = None,
    supplier_id: int | None = None,
    warehouse_id: int | None = None,
) -> dict:
    stmt = select(PurchaseOrder)
    if po_no:
        stmt = stmt.where(PurchaseOrder.po_no.ilike(f"%{po_no}%"))
    if status:
        stmt = stmt.where(PurchaseOrder.status == status)
    if supplier_id is not None:
        stmt = stmt.where(PurchaseOrder.supplier_id == supplier_id)
    if warehouse_id is not None:
        stmt = stmt.where(PurchaseOrder.warehouse_id == warehouse_id)

    total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (
        await session.scalars(
            stmt.order_by(PurchaseOrder.id.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    # 列表不带行明细；需要明细走详情接口
    items = [
        {
            "id": po.id,
            "po_no": po.po_no,
            "supplier_id": po.supplier_id,
            "warehouse_id": po.warehouse_id,
            "status": po.status,
            "total_amount": _money(po.total_amount),
            "created_at": _dt(po.created_at),
        }
        for po in rows
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


async def create_purchase_order(
    session: AsyncSession, user_id: int, payload: PurchaseOrderCreate
) -> dict:
    if await session.get(Supplier, payload.supplier_id) is None:
        raise NotFoundError(f"供应商不存在: {payload.supplier_id}")
    if await session.get(Warehouse, payload.warehouse_id) is None:
        raise NotFoundError(f"仓库不存在: {payload.warehouse_id}")

    sku_ids = [i.sku_id for i in payload.items]
    if len(sku_ids) != len(set(sku_ids)):
        raise ConflictError("采购单明细存在重复 SKU")
    skus = {s.id: s for s in (await session.scalars(select(Sku).where(Sku.id.in_(sku_ids)))).all()}
    missing = [sid for sid in sku_ids if sid not in skus]
    if missing:
        raise NotFoundError(f"SKU 不存在: {missing}")

    total = Decimal("0")
    po = PurchaseOrder(
        po_no=await next_order_no("PO"),
        supplier_id=payload.supplier_id,
        warehouse_id=payload.warehouse_id,
        status=PurchaseOrderStatus.DRAFT.value,
        total_amount=Decimal("0"),
        remark=payload.remark,
        created_by=user_id,
    )
    session.add(po)
    await session.flush()  # 取 po.id

    created_items: list[PurchaseOrderItem] = []
    for item in payload.items:
        sku = skus[item.sku_id]
        price = item.price if item.price is not None else sku.cost_price
        total += price * item.qty
        po_item = PurchaseOrderItem(
            purchase_order_id=po.id,
            sku_id=sku.id,
            sku_code=sku.sku_code,  # 快照
            sku_name=sku.name,
            qty=item.qty,
            price=price,
            created_by=user_id,
        )
        session.add(po_item)
        created_items.append(po_item)
    po.total_amount = total
    await session.commit()
    return _po_out(po, created_items)


async def _transition_po(
    session: AsyncSession,
    po_id: int,
    current: str,
    target: PurchaseOrderStatus,
    extra: dict | None = None,
) -> None:
    """条件 UPDATE 流转：并发下只有一个请求能成功，其余 409。"""
    assert_transition("purchase_order", current, target.value)
    result = await session.execute(
        update(PurchaseOrder)
        .where(
            PurchaseOrder.id == po_id,
            PurchaseOrder.status.in_(_ALLOWED_FROM[target.value]),
        )
        .values(status=target.value, updated_at=_now(), **(extra or {}))
    )
    if result.rowcount == 0:
        raise InvalidTransitionError(f"采购单状态已变化，不允许流转到 {target.value}: {po_id}")


async def submit_purchase_order(session: AsyncSession, user_id: int, po_id: int) -> dict:
    po = await _get_po_or_404(session, po_id)
    await _transition_po(
        session, po_id, po.status, PurchaseOrderStatus.SUBMITTED, {"submitted_at": _now()}
    )
    await session.commit()
    return await get_purchase_order_detail(session, po_id)


async def approve_purchase_order(session: AsyncSession, user_id: int, po_id: int) -> dict:
    po = await _get_po_or_404(session, po_id)
    await _transition_po(
        session, po_id, po.status, PurchaseOrderStatus.APPROVED, {"approved_at": _now()}
    )
    await session.commit()
    return await get_purchase_order_detail(session, po_id)


async def cancel_purchase_order(session: AsyncSession, user_id: int, po_id: int) -> dict:
    po = await _get_po_or_404(session, po_id)
    await _transition_po(session, po_id, po.status, PurchaseOrderStatus.CANCELLED)
    await session.commit()
    return await get_purchase_order_detail(session, po_id)


async def receive_purchase_order(
    session: AsyncSession, user_id: int, po_id: int, payload: ReceiptCreate
) -> dict:
    """收货入库：写入库单 + increase + 累计 received_qty + 推进单据状态，同一事务。"""
    po = await _get_po_or_404(session, po_id)
    # 收货只允许发生在 approved / partially_received（状态机校验兜底）
    assert_transition("purchase_order", po.status, PurchaseOrderStatus.COMPLETED.value)

    po_items = {i.id: i for i in await _get_items(session, po_id)}

    # 先做全部业务校验，再动数据：避免半截数据
    qty_by_item: dict[int, int] = {}
    for row in payload.items:
        item = po_items.get(row.purchase_order_item_id)
        if item is None:
            raise NotFoundError(f"采购单明细不存在: {row.purchase_order_item_id}")
        if item.received_qty + row.qty > item.qty:
            raise QuantityLimitError(
                f"收货数量超过采购数量: 明细 {row.purchase_order_item_id} "
                f"已收 {item.received_qty}/{item.qty}，本次 {row.qty}"
            )
        qty_by_item[row.purchase_order_item_id] = (
            qty_by_item.get(row.purchase_order_item_id, 0) + row.qty
        )

    pr_no = await next_order_no("PR")
    receipt = PurchaseReceipt(
        pr_no=pr_no,
        purchase_order_id=po_id,
        warehouse_id=po.warehouse_id,
        remark=payload.remark,
        created_by=user_id,
    )
    session.add(receipt)
    await session.flush()  # 取 receipt.id

    for row in payload.items:
        item = po_items[row.purchase_order_item_id]
        session.add(
            PurchaseReceiptItem(
                purchase_receipt_id=receipt.id,
                purchase_order_item_id=item.id,
                sku_id=item.sku_id,
                qty=row.qty,
                price=item.price,  # 按采购行价格入库
                created_by=user_id,
            )
        )
    await session.flush()

    # 库存：每个 SKU 一次 increase（biz_no 用入库单号，流水可追溯到入库单）
    for row in payload.items:
        item = po_items[row.purchase_order_item_id]
        await InventoryService.increase(
            session,
            item.sku_id,
            po.warehouse_id,
            row.qty,
            BizType.PURCHASE_RECEIPT,
            pr_no,
        )

    # received_qty 条件累加：并发收货也不会收超（审查重点 3 的数据库兜底）
    for item_id, qty in qty_by_item.items():
        result = await session.execute(
            update(PurchaseOrderItem)
            .where(
                PurchaseOrderItem.id == item_id,
                PurchaseOrderItem.received_qty + qty <= PurchaseOrderItem.qty,
            )
            .values(received_qty=PurchaseOrderItem.received_qty + qty)
        )
        if result.rowcount == 0:
            raise QuantityLimitError(f"收货数量超过采购数量: 明细 {item_id}")

    items = await _get_items(session, po_id)
    all_received = all(i.received_qty >= i.qty for i in items)
    target = (
        PurchaseOrderStatus.COMPLETED if all_received else PurchaseOrderStatus.PARTIALLY_RECEIVED
    )
    await _transition_po(
        session,
        po_id,
        po.status,
        target,
        {"completed_at": _now()} if target == PurchaseOrderStatus.COMPLETED else None,
    )

    await session.commit()
    return {"pr_no": pr_no, "purchase_order": await get_purchase_order_detail(session, po_id)}
