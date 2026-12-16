"""仓库接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.schemas.master import WarehouseCreate, WarehouseUpdate
from app.services.master_data_service import warehouse_service

router = APIRouter(prefix="/warehouses", tags=["主数据"])


@router.get("")
async def list_warehouses(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str | None = None,
    is_active: bool | None = None,
    _user=Depends(require_permission("warehouse:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(
        await warehouse_service.list_rows(
            session, page, page_size, keyword, {"is_active": is_active}
        )
    )


@router.post("", status_code=201)
async def create_warehouse(
    payload: WarehouseCreate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("warehouse:create")),
    session: AsyncSession = Depends(get_db),
):
    data = await warehouse_service.create(session, payload.model_dump())
    await audit.write("warehouse:create", "warehouse", data["id"])
    return ok(data, message="创建成功")


@router.get("/{warehouse_id}")
async def get_warehouse(
    warehouse_id: int,
    _user=Depends(require_permission("warehouse:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await warehouse_service.get_detail(session, warehouse_id))


@router.put("/{warehouse_id}")
async def update_warehouse(
    warehouse_id: int,
    payload: WarehouseUpdate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("warehouse:update")),
    session: AsyncSession = Depends(get_db),
):
    data = await warehouse_service.update(
        session, warehouse_id, payload.model_dump(exclude_unset=True)
    )
    await audit.write("warehouse:update", "warehouse", warehouse_id)
    return ok(data)
