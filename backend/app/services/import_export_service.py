"""数据导入导出服务：商品批量导入、期初库存导入、销售订单/库存流水 CSV 导出。

导入采用「有效行全部落库、失败行逐行汇总」：一行失败不影响其他行。
期初库存走 InventoryService.increase（biz_type=purchase_receipt，
biz_no=IMP-日期-随机），保证流水自洽可追溯。
"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BizError
from app.models.enums import BizType
from app.models.master import Sku, Warehouse
from app.models.sales import SalesOrder
from app.services.inventory_service import MAX_QTY, InventoryService

_PRODUCT_HEADERS = [
    "spu_code",
    "spu_name",
    "category",
    "sku_code",
    "sku_name",
    "spec",
    "unit",
    "cost_price",
    "sale_price",
    "safe_stock",
]
_STOCK_HEADERS = ["sku_code", "warehouse_code", "qty"]


def _now_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")


def _parse_sheet(content: bytes, headers: list[str]) -> list[dict]:
    """解析 xlsx 第一个 sheet，返回 [{字段名: 值}]；表头不匹配抛 BizError。"""
    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise BizError(f"无法解析 Excel 文件: {exc}") from None
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        raise BizError("Excel 内容为空")
    header = [str(c).strip() if c is not None else "" for c in rows[0]]
    if header != headers:
        raise BizError(f"表头不符：期望 {headers}，实际 {header}")
    return [
        dict(zip(headers, row, strict=False)) for row in rows[1:] if any(c is not None for c in row)
    ]


async def import_products(session: AsyncSession, user_id: int, content: bytes) -> dict:
    """商品批量导入。返回 {created_spu_count, created_sku_count, errors:[{row, error}]}。"""
    rows = _parse_sheet(content, _PRODUCT_HEADERS)
    errors: list[dict] = []
    created_spu = 0
    created_sku = 0

    for idx, row in enumerate(rows, start=2):  # Excel 第 1 行是表头，数据从 2 起
        try:
            spu_code = str(row["spu_code"] or "").strip()
            sku_code = str(row["sku_code"] or "").strip()
            if not spu_code or not sku_code:
                raise ValueError("spu_code / sku_code 不能为空")
            cost = Decimal(str(row["cost_price"]))
            sale = Decimal(str(row["sale_price"]))
            if cost < 0 or sale < 0:
                raise ValueError("价格不能为负数")
            safe_stock = int(row["safe_stock"] or 0)
            if safe_stock < 0:
                raise ValueError("安全库存不能为负数")

            dup_sku = await session.scalar(select(Sku.id).where(Sku.sku_code == sku_code))
            if dup_sku:
                raise ValueError(f"SKU 编码已存在: {sku_code}")

            # SPU：存在则复用，不存在则创建
            from app.models.master import Spu

            spu_obj = (await session.scalars(select(Spu).where(Spu.spu_code == spu_code))).first()
            if spu_obj is None:
                spu_obj = Spu(
                    spu_code=spu_code,
                    name=str(row["spu_name"] or sku_code),
                    category=str(row["category"]) if row["category"] else None,
                    status="active",
                )
                session.add(spu_obj)
                await session.flush()
                created_spu += 1

            session.add(
                Sku(
                    spu_id=spu_obj.id,
                    sku_code=sku_code,
                    name=str(row["sku_name"] or sku_code),
                    spec=str(row["spec"]) if row["spec"] else None,
                    unit=str(row["unit"] or "件"),
                    cost_price=cost,
                    sale_price=sale,
                    safe_stock=safe_stock,
                    status="active",
                )
            )
            created_sku += 1
        except (ValueError, InvalidOperation) as exc:
            errors.append({"row": idx, "error": str(exc)})

    if created_spu or created_sku:
        await session.commit()
    return {
        "created_spu_count": created_spu,
        "created_sku_count": created_sku,
        "errors": errors,
        "total_rows": len(rows),
    }


async def import_opening_stock(session: AsyncSession, user_id: int, content: bytes) -> dict:
    """期初库存导入：每行走 InventoryService.increase，全部成功才提交。"""
    rows = _parse_sheet(content, _STOCK_HEADERS)
    biz_no = f"IMP-{_now_str()}-{uuid.uuid4().hex[:6].upper()}"
    errors: list[dict] = []
    imported = 0

    prepared: list[tuple[int, int, int]] = []
    for idx, row in enumerate(rows, start=2):
        try:
            sku_code = str(row["sku_code"] or "").strip()
            warehouse_code = str(row["warehouse_code"] or "").strip()
            qty = int(row["qty"] or 0)
            if qty <= 0 or qty > MAX_QTY:
                raise ValueError(f"qty 必须为 1~{MAX_QTY}")
            sku = (await session.scalars(select(Sku).where(Sku.sku_code == sku_code))).first()
            if sku is None:
                raise ValueError(f"SKU 不存在: {sku_code}")
            warehouse = (
                await session.scalars(select(Warehouse).where(Warehouse.code == warehouse_code))
            ).first()
            if warehouse is None:
                raise ValueError(f"仓库不存在: {warehouse_code}")
            prepared.append((sku.id, warehouse.id, qty))
        except ValueError as exc:
            errors.append({"row": idx, "error": str(exc)})

    if errors:
        # 有失败行时仍导入有效行（与商品导入同一语义）
        pass
    for sku_id, warehouse_id, qty in prepared:
        await InventoryService.increase(
            session, sku_id, warehouse_id, qty, BizType.PURCHASE_RECEIPT, biz_no
        )
        imported += 1
    if imported:
        await session.commit()
    return {"biz_no": biz_no, "imported_rows": imported, "errors": errors, "total_rows": len(rows)}


async def export_order_rows(
    session: AsyncSession, status: str | None, shop_id: int | None
) -> tuple[str, io.StringIO]:
    """销售订单 CSV：返回 (文件名, 流)。金额保持字符串。"""
    stmt = select(SalesOrder).order_by(SalesOrder.id.desc())
    if status:
        stmt = stmt.where(SalesOrder.status == status)
    if shop_id is not None:
        stmt = stmt.where(SalesOrder.shop_id == shop_id)
    rows = (await session.scalars(stmt.limit(10000))).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "so_no",
            "status",
            "source",
            "platform_order_no",
            "total_qty",
            "total_amount",
            "created_at",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.so_no,
                r.status,
                r.source,
                r.platform_order_no or "",
                r.total_qty,
                f"{r.total_amount:.4f}",
                r.created_at.isoformat() if r.created_at else "",
            ]
        )
    filename = f"sales-orders-{_now_str()}.csv"
    return filename, buf


async def export_txn_rows(
    session: AsyncSession,
    sku_id: int | None,
    warehouse_id: int | None,
    biz_type: str | None,
    biz_no: str | None,
) -> tuple[str, io.StringIO]:
    """库存流水 CSV。"""
    from app.models.inventory import InventoryTxn
    from app.models.master import Warehouse as Wh

    stmt = (
        select(InventoryTxn, Sku.sku_code, Sku.name, Wh.name.label("warehouse_name"))
        .join(Sku, Sku.id == InventoryTxn.sku_id)
        .join(Wh, Wh.id == InventoryTxn.warehouse_id)
        .order_by(InventoryTxn.id.desc())
        .limit(20000)
    )
    if sku_id is not None:
        stmt = stmt.where(InventoryTxn.sku_id == sku_id)
    if warehouse_id is not None:
        stmt = stmt.where(InventoryTxn.warehouse_id == warehouse_id)
    if biz_type:
        stmt = stmt.where(InventoryTxn.biz_type == biz_type)
    if biz_no:
        stmt = stmt.where(InventoryTxn.biz_no == biz_no)
    rows = (await session.execute(stmt)).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "created_at",
            "sku_code",
            "sku_name",
            "warehouse_name",
            "biz_type",
            "biz_no",
            "qty_available_change",
            "qty_locked_change",
            "qty_available_after",
            "qty_locked_after",
        ]
    )
    for txn, sku_code, sku_name, warehouse_name in rows:
        writer.writerow(
            [
                txn.created_at.isoformat() if txn.created_at else "",
                sku_code,
                sku_name,
                warehouse_name,
                txn.biz_type,
                txn.biz_no,
                txn.qty_available_change,
                txn.qty_locked_change,
                txn.qty_available_after,
                txn.qty_locked_after,
            ]
        )
    filename = f"inventory-txns-{_now_str()}.csv"
    return filename, buf
