"""SPU 接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.schemas.master import SpuCreate, SpuUpdate
from app.services.master_data_service import spu_service

router = APIRouter(prefix="/spus", tags=["商品"])


@router.get("")
async def list_spus(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str | None = None,
    status: str | None = None,
    _user=Depends(require_permission("spu:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await spu_service.list_rows(session, page, page_size, keyword, {"status": status}))


@router.post("", status_code=201)
async def create_spu(
    payload: SpuCreate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("spu:create")),
    session: AsyncSession = Depends(get_db),
):
    data = await spu_service.create(session, payload.model_dump())
    await audit.write("spu:create", "spu", data["id"])
    return ok(data, message="创建成功")


@router.get("/{spu_id}")
async def get_spu(
    spu_id: int,
    _user=Depends(require_permission("spu:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await spu_service.get_detail(session, spu_id))


@router.put("/{spu_id}")
async def update_spu(
    spu_id: int,
    payload: SpuUpdate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("spu:update")),
    session: AsyncSession = Depends(get_db),
):
    data = await spu_service.update(session, spu_id, payload.model_dump(exclude_unset=True))
    await audit.write("spu:update", "spu", spu_id)
    return ok(data)
