"""模拟平台接口。

generate 走 JWT（platform_order:generate）；GET /orders 与 /ack 走
X-Shop-Token 店铺令牌（代表外部平台侧回调，审查重点 4）。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.exceptions import AuthError
from app.core.response import ok
from app.models.master import Shop
from app.schemas.platform import AckOrdersRequest, GenerateMockOrdersRequest
from app.services import mock_platform_service

router = APIRouter(prefix="/mock/platform", tags=["模拟平台"])


async def get_shop_by_token(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> Shop:
    """店铺令牌校验：模拟平台侧接口的唯一凭据（不走 JWT）。"""
    token = request.headers.get("X-Shop-Token")
    if not token:
        raise AuthError("缺少店铺令牌 X-Shop-Token")
    shop = (
        await session.scalars(
            select(Shop).where(Shop.platform_shop_token == token, Shop.is_active == True)  # noqa: E712
        )
    ).first()
    if shop is None:
        raise AuthError("店铺令牌无效")
    return shop


@router.post("/orders/generate")
async def generate_orders(
    payload: GenerateMockOrdersRequest,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("platform_order:generate")),
    session: AsyncSession = Depends(get_db),
):
    created = await mock_platform_service.generate_orders(
        session, payload.shop_id, payload.count, payload.sku_codes
    )
    await audit.write("platform_order:generate", "mock_platform_order", payload.shop_id)
    return ok({"orders": created})


@router.get("/orders")
async def list_new_orders(
    shop: Shop = Depends(get_shop_by_token),
    session: AsyncSession = Depends(get_db),
):
    return ok({"orders": await mock_platform_service.list_new_orders(session, shop.id)})


@router.post("/orders/ack")
async def ack_orders(
    payload: AckOrdersRequest,
    shop: Shop = Depends(get_shop_by_token),
    session: AsyncSession = Depends(get_db),
):
    count = await mock_platform_service.ack_orders(session, shop.id, payload.platform_order_nos)
    return ok({"acked": count})
