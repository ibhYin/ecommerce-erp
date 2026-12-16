"""平台原始单接口：列表与人工重试。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.services import platform_sync_service

router = APIRouter(prefix="/platform-orders", tags=["平台订单"])


@router.get("")
async def list_platform_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = None,
    shop_id: int | None = None,
    _user=Depends(require_permission("platform_order:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(
        await platform_sync_service.list_platform_order_raws(
            session, page, page_size, status=status, shop_id=shop_id
        )
    )


@router.post("/{raw_id}/retry")
async def retry_platform_order(
    raw_id: int,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("platform_order:retry")),
    session: AsyncSession = Depends(get_db),
):
    data = platform_sync_service.retry_platform_order(raw_id)
    await audit.write("platform_order:retry", "platform_order_raw", raw_id)
    return ok(data)
