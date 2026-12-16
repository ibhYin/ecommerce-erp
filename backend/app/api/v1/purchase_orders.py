"""采购单接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.schemas.purchase import PurchaseOrderCreate, ReceiptCreate
from app.services import purchase_service

router = APIRouter(prefix="/purchase-orders", tags=["采购"])


@router.post("", status_code=201)
async def create_purchase_order(
    payload: PurchaseOrderCreate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("purchase_order:create")),
    session: AsyncSession = Depends(get_db),
):
    user = _user
    data = await purchase_service.create_purchase_order(session, user.id, payload)
    await audit.write("purchase_order:create", "purchase_order", data["id"])
    return ok(data, message="创建成功")


@router.get("")
async def list_purchase_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    po_no: str | None = None,
    status: str | None = None,
    supplier_id: int | None = None,
    warehouse_id: int | None = None,
    _user=Depends(require_permission("purchase_order:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(
        await purchase_service.list_purchase_orders(
            session,
            page,
            page_size,
            po_no=po_no,
            status=status,
            supplier_id=supplier_id,
            warehouse_id=warehouse_id,
        )
    )


@router.get("/{po_id}")
async def get_purchase_order(
    po_id: int,
    _user=Depends(require_permission("purchase_order:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await purchase_service.get_purchase_order_detail(session, po_id))


@router.post("/{po_id}/submit")
async def submit_purchase_order(
    po_id: int,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("purchase_order:submit")),
    session: AsyncSession = Depends(get_db),
):
    data = await purchase_service.submit_purchase_order(session, _user.id, po_id)
    await audit.write("purchase_order:submit", "purchase_order", po_id)
    return ok(data)


@router.post("/{po_id}/approve")
async def approve_purchase_order(
    po_id: int,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("purchase_order:approve")),
    session: AsyncSession = Depends(get_db),
):
    data = await purchase_service.approve_purchase_order(session, _user.id, po_id)
    await audit.write("purchase_order:approve", "purchase_order", po_id)
    return ok(data)


@router.post("/{po_id}/cancel")
async def cancel_purchase_order(
    po_id: int,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("purchase_order:cancel")),
    session: AsyncSession = Depends(get_db),
):
    data = await purchase_service.cancel_purchase_order(session, _user.id, po_id)
    await audit.write("purchase_order:cancel", "purchase_order", po_id)
    return ok(data)


@router.post("/{po_id}/receipts")
async def receive_purchase_order(
    po_id: int,
    payload: ReceiptCreate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("purchase_order:receive")),
    session: AsyncSession = Depends(get_db),
):
    data = await purchase_service.receive_purchase_order(session, _user.id, po_id, payload)
    await audit.write("purchase_order:receive", "purchase_order", po_id)
    return ok(data)
