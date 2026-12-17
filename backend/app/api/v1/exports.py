"""数据导出接口：销售订单、库存流水 CSV（带 BOM，Excel 直接打开不乱码）。"""

from __future__ import annotations

import io

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, require_permission
from app.services import import_export_service

router = APIRouter(prefix="/exports", tags=["导出"])


def _csv_response(filename: str, buf: io.StringIO) -> StreamingResponse:
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue().encode("utf-8-sig")]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/orders.csv")
async def export_orders(
    status: str | None = None,
    shop_id: int | None = None,
    _user=Depends(require_permission("sales_order:read")),
    session: AsyncSession = Depends(get_db),
):
    filename, buf = await import_export_service.export_order_rows(session, status, shop_id)
    return _csv_response(filename, buf)


@router.get("/inventory-txns.csv")
async def export_inventory_txns(
    sku_id: int | None = None,
    warehouse_id: int | None = None,
    biz_type: str | None = Query(None),
    biz_no: str | None = Query(None),
    _user=Depends(require_permission("inventory:read")),
    session: AsyncSession = Depends(get_db),
):
    filename, buf = await import_export_service.export_txn_rows(
        session, sku_id, warehouse_id, biz_type, biz_no
    )
    return _csv_response(filename, buf)
