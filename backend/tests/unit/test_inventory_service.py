"""InventoryService 单元测试。"""

from __future__ import annotations

import random

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InsufficientStockError
from app.models.enums import BizType
from app.models.inventory import Inventory, InventoryTxn
from app.models.master import Sku
from app.services.inventory_service import InventoryService


async def _balance(session: AsyncSession, sku_id: int, warehouse_id: int) -> tuple[int, int]:
    """回读 (qty_available, qty_locked)；行不存在时返回 (None, None)。"""
    row = (
        await session.execute(
            select(Inventory.qty_available, Inventory.qty_locked).where(
                Inventory.sku_id == sku_id, Inventory.warehouse_id == warehouse_id
            )
        )
    ).first()
    return (row[0], row[1]) if row else (None, None)


async def _txn_count(session: AsyncSession, sku_id: int, warehouse_id: int) -> int:
    return await session.scalar(
        select(func.count())
        .select_from(InventoryTxn)
        .where(InventoryTxn.sku_id == sku_id, InventoryTxn.warehouse_id == warehouse_id)
    )


async def test_lock_insufficient_stock_raises(db_session, sku, warehouse):
    sku_id, wh_id = sku.id, warehouse.id  # rollback 会过期 ORM 对象，先取出 id
    await InventoryService.increase(
        db_session, sku_id, wh_id, 5, BizType.PURCHASE_RECEIPT, "T-SETUP"
    )
    await db_session.commit()

    with pytest.raises(InsufficientStockError):
        await InventoryService.lock(db_session, sku_id, wh_id, 6, BizType.SALES_LOCK, "T-1")
    await db_session.rollback()

    assert await _balance(db_session, sku_id, wh_id) == (5, 0)
    assert await _txn_count(db_session, sku_id, wh_id) == 1  # 只有 setup 那条 increase


async def test_release_restores_available(db_session, sku, warehouse):
    await InventoryService.increase(
        db_session, sku.id, warehouse.id, 5, BizType.PURCHASE_RECEIPT, "T-SETUP"
    )
    await InventoryService.lock(db_session, sku.id, warehouse.id, 3, BizType.SALES_LOCK, "T-1")
    await db_session.commit()
    assert await _balance(db_session, sku.id, warehouse.id) == (2, 3)

    await InventoryService.release(
        db_session, sku.id, warehouse.id, 3, BizType.SALES_RELEASE, "T-2"
    )
    await db_session.commit()
    assert await _balance(db_session, sku.id, warehouse.id) == (5, 0)


async def test_increase_creates_row_if_missing(db_session, sku, warehouse):
    await InventoryService.increase(
        db_session, sku.id, warehouse.id, 7, BizType.PURCHASE_RECEIPT, "T-1"
    )
    await db_session.commit()
    assert await _balance(db_session, sku.id, warehouse.id) == (7, 0)

    # 同一行再入库，累加而不是覆盖
    await InventoryService.increase(
        db_session, sku.id, warehouse.id, 3, BizType.PURCHASE_RECEIPT, "T-2"
    )
    await db_session.commit()
    assert await _balance(db_session, sku.id, warehouse.id) == (10, 0)


async def test_unlock_and_deduct_only_touches_locked(db_session, sku, warehouse):
    await InventoryService.increase(
        db_session, sku.id, warehouse.id, 5, BizType.PURCHASE_RECEIPT, "T-SETUP"
    )
    await InventoryService.lock(db_session, sku.id, warehouse.id, 3, BizType.SALES_LOCK, "T-1")
    await db_session.commit()

    await InventoryService.unlock_and_deduct(
        db_session, sku.id, warehouse.id, 3, BizType.SALES_DEDUCT, "T-2"
    )
    await db_session.commit()
    assert await _balance(db_session, sku.id, warehouse.id) == (2, 0)


async def test_invalid_quantity_rejected_no_side_effects(db_session, sku, warehouse):
    sku_id, wh_id = sku.id, warehouse.id  # rollback 会过期 ORM 对象，先取出 id
    await InventoryService.increase(
        db_session, sku_id, wh_id, 5, BizType.PURCHASE_RECEIPT, "T-SETUP"
    )
    await db_session.commit()
    baseline = await _balance(db_session, sku_id, wh_id)
    baseline_rows = await db_session.scalar(select(func.count()).select_from(Inventory))
    baseline_txns = await _txn_count(db_session, sku_id, wh_id)

    ops = [
        InventoryService.increase,
        InventoryService.lock,
        InventoryService.release,
        InventoryService.unlock_and_deduct,
    ]
    for op in ops:
        for bad_qty in (0, -1, 10**9):
            with pytest.raises(ValueError):
                await op(db_session, sku_id, wh_id, bad_qty, BizType.SALES_LOCK, "T-BAD")
    await db_session.rollback()

    assert await _balance(db_session, sku_id, wh_id) == baseline
    assert await db_session.scalar(select(func.count()).select_from(Inventory)) == baseline_rows
    assert await _txn_count(db_session, sku_id, wh_id) == baseline_txns


async def test_ledger_sum_equals_balance(db_session, sku, warehouse):
    """随机 50 次变动后：流水累计 == 当前余额，且最后一条流水的 after == 余额。"""
    rng = random.Random(20261217)
    sku_id, wh_id = sku.id, warehouse.id
    avail = locked = 0

    for i in range(50):
        op = rng.choice(["increase", "lock", "release", "deduct"])
        if op == "increase":
            q = rng.randint(1, 10)
            await InventoryService.increase(
                db_session, sku_id, wh_id, q, BizType.PURCHASE_RECEIPT, f"T-{i}"
            )
            avail += q
        elif op == "lock":
            if avail == 0:
                q = rng.randint(1, 5)
                await InventoryService.increase(
                    db_session, sku_id, wh_id, q, BizType.PURCHASE_RECEIPT, f"T-{i}"
                )
                avail += q
            q = rng.randint(1, avail)
            await InventoryService.lock(db_session, sku_id, wh_id, q, BizType.SALES_LOCK, f"T-{i}")
            avail -= q
            locked += q
        elif op == "release":
            if locked == 0:
                continue
            q = rng.randint(1, locked)
            await InventoryService.release(
                db_session, sku_id, wh_id, q, BizType.SALES_RELEASE, f"T-{i}"
            )
            avail += q
            locked -= q
        else:
            if locked == 0:
                continue
            q = rng.randint(1, locked)
            await InventoryService.unlock_and_deduct(
                db_session, sku_id, wh_id, q, BizType.SALES_DEDUCT, f"T-{i}"
            )
            locked -= q
    await db_session.commit()

    balance = await _balance(db_session, sku_id, wh_id)
    changes = (
        await db_session.execute(
            select(
                func.coalesce(func.sum(InventoryTxn.qty_available_change), 0),
                func.coalesce(func.sum(InventoryTxn.qty_locked_change), 0),
            ).where(InventoryTxn.sku_id == sku_id, InventoryTxn.warehouse_id == wh_id)
        )
    ).one()
    assert (changes[0], changes[1]) == balance
    assert balance[0] >= 0 and balance[1] >= 0

    last_txn = (
        await db_session.scalars(
            select(InventoryTxn)
            .where(InventoryTxn.sku_id == sku_id, InventoryTxn.warehouse_id == wh_id)
            .order_by(InventoryTxn.id.desc())
            .limit(1)
        )
    ).first()
    assert (last_txn.qty_available_after, last_txn.qty_locked_after) == balance


async def test_multi_sku_locked_in_ascending_order(db_session, sku, warehouse):
    """lock_many 必须按 (sku_id, warehouse_id) 升序执行，避免交叉加锁死锁。"""
    sku_b = Sku(spu_id=sku.spu_id, sku_code="SKU-ORD-000B", name="排序用 B")
    sku_c = Sku(spu_id=sku.spu_id, sku_code="SKU-ORD-000C", name="排序用 C")
    db_session.add_all([sku_b, sku_c])
    await db_session.flush()
    for s in (sku, sku_b, sku_c):
        await InventoryService.increase(
            db_session, s.id, warehouse.id, 10, BizType.PURCHASE_RECEIPT, "T-SETUP"
        )
    await db_session.commit()

    # 故意乱序传入；id 越大越靠前
    await InventoryService.lock_many(
        db_session,
        [(sku_c.id, warehouse.id, 1), (sku.id, warehouse.id, 1), (sku_b.id, warehouse.id, 1)],
        BizType.SALES_LOCK,
        "T-MULTI",
    )
    await db_session.commit()

    lock_txns = (
        await db_session.scalars(
            select(InventoryTxn)
            .where(InventoryTxn.biz_type == BizType.SALES_LOCK)
            .order_by(InventoryTxn.id)
        )
    ).all()
    assert [t.sku_id for t in lock_txns] == sorted([sku.id, sku_b.id, sku_c.id])
