"""供应商接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.schemas.master import SupplierCreate, SupplierUpdate
from app.services.master_data_service import supplier_service

router = APIRouter(prefix="/suppliers", tags=["主数据"])


@router.get("")
async def list_suppliers(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str | None = None,
    _user=Depends(require_permission("supplier:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await supplier_service.list_rows(session, page, page_size, keyword))


@router.post("", status_code=201)
async def create_supplier(
    payload: SupplierCreate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("supplier:create")),
    session: AsyncSession = Depends(get_db),
):
    data = await supplier_service.create(session, payload.model_dump())
    await audit.write("supplier:create", "supplier", data["id"])
    return ok(data, message="创建成功")


@router.get("/{supplier_id}")
async def get_supplier(
    supplier_id: int,
    _user=Depends(require_permission("supplier:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await supplier_service.get_detail(session, supplier_id))


@router.put("/{supplier_id}")
async def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("supplier:update")),
    session: AsyncSession = Depends(get_db),
):
    data = await supplier_service.update(
        session, supplier_id, payload.model_dump(exclude_unset=True)
    )
    await audit.write("supplier:update", "supplier", supplier_id)
    return ok(data)
