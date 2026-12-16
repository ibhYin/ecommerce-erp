"""店铺接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.schemas.master import ShopCreate, ShopUpdate
from app.services.master_data_service import shop_service

router = APIRouter(prefix="/shops", tags=["主数据"])


@router.get("")
async def list_shops(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str | None = None,
    is_active: bool | None = None,
    _user=Depends(require_permission("shop:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(
        await shop_service.list_rows(session, page, page_size, keyword, {"is_active": is_active})
    )


@router.post("", status_code=201)
async def create_shop(
    payload: ShopCreate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("shop:create")),
    session: AsyncSession = Depends(get_db),
):
    data = await shop_service.create(session, payload.model_dump())
    await audit.write("shop:create", "shop", data["id"])
    return ok(data, message="创建成功")


@router.get("/{shop_id}")
async def get_shop(
    shop_id: int,
    _user=Depends(require_permission("shop:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await shop_service.get_detail(session, shop_id))


@router.put("/{shop_id}")
async def update_shop(
    shop_id: int,
    payload: ShopUpdate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("shop:update")),
    session: AsyncSession = Depends(get_db),
):
    data = await shop_service.update(session, shop_id, payload.model_dump(exclude_unset=True))
    await audit.write("shop:update", "shop", shop_id)
    return ok(data)
