"""销售订单接口。创建必须带 Idempotency-Key；重放请求原样返回首次响应。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.schemas.sales import SalesOrderCancel, SalesOrderCreate, SalesOrderShip
from app.services import sales_order_service

router = APIRouter(prefix="/sales-orders", tags=["销售"])


@router.post("", status_code=201)
async def create_sales_order(
    payload: SalesOrderCreate,
    request: Request,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("sales_order:create")),
    session: AsyncSession = Depends(get_db),
):
    idempotency_key = request.headers.get("Idempotency-Key")
    result = await sales_order_service.create_sales_order(
        session, _user.id, payload, idempotency_key
    )
    if result.replayed:
        # 重放：不写审计（没有产生新的业务变更），原样返回首次响应
        return JSONResponse(status_code=result.status_code, content=result.response_body)
    await audit.write("sales_order:create", "sales_order", result.order.id)
    return JSONResponse(status_code=result.status_code, content=result.response_body)


@router.get("")
async def list_sales_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    so_no: str | None = None,
    status: str | None = None,
    shop_id: int | None = None,
    warehouse_id: int | None = None,
    source: str | None = None,
    _user=Depends(require_permission("sales_order:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(
        await sales_order_service.list_sales_orders(
            session,
            page,
            page_size,
            so_no=so_no,
            status=status,
            shop_id=shop_id,
            warehouse_id=warehouse_id,
            source=source,
        )
    )


@router.get("/{so_id}")
async def get_sales_order(
    so_id: int,
    _user=Depends(require_permission("sales_order:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await sales_order_service.get_sales_order_detail(session, so_id))


@router.post("/{so_id}/audit")
async def audit_sales_order(
    so_id: int,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("sales_order:audit")),
    session: AsyncSession = Depends(get_db),
):
    data = await sales_order_service.audit_sales_order(session, _user.id, so_id)
    await audit.write("sales_order:audit", "sales_order", so_id)
    return ok(data)


@router.post("/{so_id}/ship")
async def ship_sales_order(
    so_id: int,
    payload: SalesOrderShip,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("sales_order:ship")),
    session: AsyncSession = Depends(get_db),
):
    data = await sales_order_service.ship_sales_order(
        session, _user.id, so_id, payload.logistics_company, payload.tracking_no
    )
    await audit.write("sales_order:ship", "sales_order", so_id)
    return ok(data)


@router.post("/{so_id}/complete")
async def complete_sales_order(
    so_id: int,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("sales_order:complete")),
    session: AsyncSession = Depends(get_db),
):
    data = await sales_order_service.complete_sales_order(session, _user.id, so_id)
    await audit.write("sales_order:complete", "sales_order", so_id)
    return ok(data)


@router.post("/{so_id}/cancel")
async def cancel_sales_order(
    so_id: int,
    payload: SalesOrderCancel,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("sales_order:cancel")),
    session: AsyncSession = Depends(get_db),
):
    data = await sales_order_service.cancel_sales_order(session, _user.id, so_id, payload.reason)
    await audit.write("sales_order:cancel", "sales_order", so_id)
    return ok(data)
