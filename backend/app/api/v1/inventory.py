"""库存查询接口（只读；库存变动只能经 InventoryService 由业务触发）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, require_permission
from app.core.response import ok
from app.services import inventory_service

router = APIRouter(prefix="/inventory", tags=["库存"])


@router.get("")
async def list_inventory(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sku_code: str | None = None,
    sku_name: str | None = None,
    sku_id: int | None = None,
    warehouse_id: int | None = None,
    low_stock: int | None = None,
    _user=Depends(require_permission("inventory:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(
        await inventory_service.list_inventory(
            session,
            page,
            page_size,
            sku_code=sku_code,
            sku_name=sku_name,
            sku_id=sku_id,
            warehouse_id=warehouse_id,
            low_stock=bool(low_stock),
        )
    )


@router.get("/txns")
async def list_inventory_txns(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sku_id: int | None = None,
    warehouse_id: int | None = None,
    biz_type: str | None = None,
    biz_no: str | None = None,
    _user=Depends(require_permission("inventory:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(
        await inventory_service.list_txns(
            session,
            page,
            page_size,
            sku_id=sku_id,
            warehouse_id=warehouse_id,
            biz_type=biz_type,
            biz_no=biz_no,
        )
    )
