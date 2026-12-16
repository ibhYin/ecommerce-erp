"""SKU 接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.schemas.master import SkuCreate, SkuUpdate
from app.services.master_data_service import sku_service

router = APIRouter(prefix="/skus", tags=["商品"])


@router.get("")
async def list_skus(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str | None = None,
    status: str | None = None,
    _user=Depends(require_permission("sku:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await sku_service.list_rows(session, page, page_size, keyword, {"status": status}))


@router.post("", status_code=201)
async def create_sku(
    payload: SkuCreate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("sku:create")),
    session: AsyncSession = Depends(get_db),
):
    data = await sku_service.create(session, payload.model_dump())
    await audit.write("sku:create", "sku", data["id"])
    return ok(data, message="创建成功")


@router.get("/{sku_id}")
async def get_sku(
    sku_id: int,
    _user=Depends(require_permission("sku:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await sku_service.get_detail(session, sku_id))


@router.put("/{sku_id}")
async def update_sku(
    sku_id: int,
    payload: SkuUpdate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("sku:update")),
    session: AsyncSession = Depends(get_db),
):
    data = await sku_service.update(session, sku_id, payload.model_dump(exclude_unset=True))
    await audit.write("sku:update", "sku", sku_id)
    return ok(data)
