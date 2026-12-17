"""数据导入接口：商品批量导入、期初库存导入（限有相应写权限的角色）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.services import import_export_service

router = APIRouter(prefix="/imports", tags=["导入"])


@router.post("/products")
async def import_products(
    file: UploadFile,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("sku:create")),
    session: AsyncSession = Depends(get_db),
):
    content = await file.read()
    data = await import_export_service.import_products(session, _user.id, content)
    await audit.write("sku:create", "import", f"products:{data['created_sku_count']}")
    return ok(data)


@router.post("/opening-stock")
async def import_opening_stock(
    file: UploadFile,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("purchase_order:receive")),
    session: AsyncSession = Depends(get_db),
):
    content = await file.read()
    data = await import_export_service.import_opening_stock(session, _user.id, content)
    await audit.write("purchase_order:receive", "import", data["biz_no"])
    return ok(data)
