"""售后退货单接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.schemas.after_sale import ReturnOrderCreate, ReturnOrderReject
from app.services import after_sale_service

router = APIRouter(prefix="/return-orders", tags=["售后"])


@router.post("", status_code=201)
async def create_return_order(
    payload: ReturnOrderCreate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("return_order:create")),
    session: AsyncSession = Depends(get_db),
):
    data = await after_sale_service.create_return_order(session, _user.id, payload)
    await audit.write("return_order:create", "return_order", data["id"])
    return ok(data, message="创建成功")


@router.get("")
async def list_return_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    rt_no: str | None = None,
    status: str | None = None,
    sales_order_id: int | None = None,
    _user=Depends(require_permission("return_order:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(
        await after_sale_service.list_return_orders(
            session,
            page,
            page_size,
            rt_no=rt_no,
            status=status,
            sales_order_id=sales_order_id,
        )
    )


@router.get("/{rt_id}")
async def get_return_order(
    rt_id: int,
    _user=Depends(require_permission("return_order:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await after_sale_service.get_return_order_detail(session, rt_id))


@router.post("/{rt_id}/approve")
async def approve_return_order(
    rt_id: int,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("return_order:approve")),
    session: AsyncSession = Depends(get_db),
):
    data = await after_sale_service.approve_return_order(session, _user.id, rt_id)
    await audit.write("return_order:approve", "return_order", rt_id)
    return ok(data)


@router.post("/{rt_id}/receive")
async def receive_return_order(
    rt_id: int,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("return_order:receive")),
    session: AsyncSession = Depends(get_db),
):
    data = await after_sale_service.receive_return_order(session, _user.id, rt_id)
    await audit.write("return_order:receive", "return_order", rt_id)
    return ok(data)


@router.post("/{rt_id}/refund")
async def refund_return_order(
    rt_id: int,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("return_order:refund")),
    session: AsyncSession = Depends(get_db),
):
    data = await after_sale_service.refund_return_order(session, _user.id, rt_id)
    await audit.write("return_order:refund", "return_order", rt_id)
    return ok(data)


@router.post("/{rt_id}/reject")
async def reject_return_order(
    rt_id: int,
    payload: ReturnOrderReject,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("return_order:reject")),
    session: AsyncSession = Depends(get_db),
):
    data = await after_sale_service.reject_return_order(session, _user.id, rt_id, payload.reason)
    await audit.write("return_order:reject", "return_order", rt_id)
    return ok(data)
