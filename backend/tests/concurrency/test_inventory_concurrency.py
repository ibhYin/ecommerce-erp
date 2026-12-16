"""库存并发测试：条件更新防超卖（审查重点 1）。"""

from __future__ import annotations

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InsufficientStockError
from app.models.enums import BizType
from app.models.inventory import Inventory, InventoryTxn
from app.services.inventory_service import InventoryService


async def test_concurrent_lock_no_oversell(db_engine, sku, warehouse):
    """50 个并发锁库请求、库存只有 10：恰好 10 个成功，40 个库存不足。"""
    async with AsyncSession(db_engine) as s:
        await InventoryService.increase(
            s, sku.id, warehouse.id, 10, BizType.PURCHASE_RECEIPT, "T-SETUP"
        )
        await s.commit()

    async def lock_one(i: int) -> bool:
        async with AsyncSession(db_engine) as s:
            try:
                await InventoryService.lock(
                    s, sku.id, warehouse.id, 1, BizType.SALES_LOCK, f"T-{i}"
                )
                await s.commit()
                return True
            except InsufficientStockError:
                await s.rollback()
                return False

    results = await asyncio.gather(*(lock_one(i) for i in range(50)))
    assert sum(results) == 10

    async with AsyncSession(db_engine) as s:
        inv = (
            await s.scalars(
                select(Inventory).where(
                    Inventory.sku_id == sku.id, Inventory.warehouse_id == warehouse.id
                )
            )
        ).one()
        assert (inv.qty_available, inv.qty_locked) == (0, 10)
        lock_txns = (
            await s.scalars(select(InventoryTxn).where(InventoryTxn.biz_type == BizType.SALES_LOCK))
        ).all()
        assert len(lock_txns) == 10
