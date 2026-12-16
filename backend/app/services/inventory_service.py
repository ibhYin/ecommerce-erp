"""库存服务：所有库存变动的唯一入口（其他模块禁止直接 UPDATE inventory）。

防超卖靠「数据库条件更新」：把余额判断放进 UPDATE 的 WHERE 子句，
影响行数为 0 即失败（库存不足 / 锁定不足），没有「先查后改」的竞态窗口。
每个方法：条件 UPDATE → 同一事务内回读余额 → 写流水；方法内不 commit，
事务边界由调用方决定。
"""

from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InsufficientStockError, InvalidStockOperationError
from app.core.logging import get_logger
from app.models.enums import BizType
from app.models.inventory import Inventory, InventoryTxn
from app.models.master import Sku, Warehouse

logger = get_logger(__name__)

# 单次操作数量上限：拦截 10**9 这类明显异常值（接口层 Pydantic 已先行拦一次）
MAX_QTY = 10**6


def _validate_qty(qty: int) -> None:
    if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0 or qty > MAX_QTY:
        raise ValueError(f"数量必须为正整数且不超过 {MAX_QTY}: {qty!r}")


def _biz_type_value(biz_type: BizType | str) -> str:
    return biz_type.value if isinstance(biz_type, BizType) else str(biz_type)


class InventoryService:
    @classmethod
    async def _read_balance(
        cls, session: AsyncSession, sku_id: int, warehouse_id: int
    ) -> tuple[int, int, int]:
        """同一事务内回读余额，返回 (inventory_id, qty_available, qty_locked)。

        用列选择而非 ORM 实体：避免身份映射里缓存旧值。
        """
        row = (
            await session.execute(
                select(Inventory.id, Inventory.qty_available, Inventory.qty_locked).where(
                    Inventory.sku_id == sku_id, Inventory.warehouse_id == warehouse_id
                )
            )
        ).one()
        return row.id, row.qty_available, row.qty_locked

    @classmethod
    async def _write_txn(
        cls,
        session: AsyncSession,
        sku_id: int,
        warehouse_id: int,
        inventory_id: int,
        biz_type: BizType | str,
        biz_no: str,
        available_change: int,
        locked_change: int,
        available_after: int,
        locked_after: int,
    ) -> InventoryTxn:
        txn = InventoryTxn(
            sku_id=sku_id,
            warehouse_id=warehouse_id,
            inventory_id=inventory_id,
            biz_type=_biz_type_value(biz_type),
            biz_no=biz_no,
            qty_available_change=available_change,
            qty_locked_change=locked_change,
            qty_available_after=available_after,
            qty_locked_after=locked_after,
        )
        session.add(txn)
        await session.flush()
        return txn

    @classmethod
    async def increase(
        cls,
        session: AsyncSession,
        sku_id: int,
        warehouse_id: int,
        qty: int,
        biz_type: BizType | str,
        biz_no: str,
    ) -> InventoryTxn:
        """入库：qty_available + qty。库存行不存在时自动建行。"""
        _validate_qty(qty)
        result = await session.execute(
            update(Inventory)
            .where(Inventory.sku_id == sku_id, Inventory.warehouse_id == warehouse_id)
            .values(qty_available=Inventory.qty_available + qty)
        )
        if result.rowcount == 0:
            # 行不存在 → 建行。用 savepoint 隔离唯一键冲突：撞了说明并发建行，
            # 回滚 savepoint 后重走 UPDATE（对方已提交，条件更新必然命中）。
            try:
                async with session.begin_nested():
                    session.add(
                        Inventory(sku_id=sku_id, warehouse_id=warehouse_id, qty_available=qty)
                    )
                    await session.flush()
            except IntegrityError:
                result = await session.execute(
                    update(Inventory)
                    .where(Inventory.sku_id == sku_id, Inventory.warehouse_id == warehouse_id)
                    .values(qty_available=Inventory.qty_available + qty)
                )
                if result.rowcount == 0:
                    raise InvalidStockOperationError(
                        f"库存行建立失败: sku={sku_id} warehouse={warehouse_id}"
                    ) from None

        inventory_id, avail_after, locked_after = await cls._read_balance(
            session, sku_id, warehouse_id
        )
        return await cls._write_txn(
            session,
            sku_id,
            warehouse_id,
            inventory_id,
            biz_type,
            biz_no,
            qty,
            0,
            avail_after,
            locked_after,
        )

    @classmethod
    async def lock(
        cls,
        session: AsyncSession,
        sku_id: int,
        warehouse_id: int,
        qty: int,
        biz_type: BizType | str,
        biz_no: str,
    ) -> InventoryTxn:
        """锁库：qty_available - qty，qty_locked + qty。可用不足抛 409。"""
        _validate_qty(qty)
        result = await session.execute(
            update(Inventory)
            .where(
                Inventory.sku_id == sku_id,
                Inventory.warehouse_id == warehouse_id,
                Inventory.qty_available >= qty,
            )
            .values(
                qty_available=Inventory.qty_available - qty,
                qty_locked=Inventory.qty_locked + qty,
            )
        )
        if result.rowcount == 0:
            raise InsufficientStockError(
                f"库存不足: sku={sku_id} warehouse={warehouse_id} 需要 {qty}"
            )
        inventory_id, avail_after, locked_after = await cls._read_balance(
            session, sku_id, warehouse_id
        )
        return await cls._write_txn(
            session,
            sku_id,
            warehouse_id,
            inventory_id,
            biz_type,
            biz_no,
            -qty,
            qty,
            avail_after,
            locked_after,
        )

    @classmethod
    async def release(
        cls,
        session: AsyncSession,
        sku_id: int,
        warehouse_id: int,
        qty: int,
        biz_type: BizType | str,
        biz_no: str,
    ) -> InventoryTxn:
        """释放：qty_available + qty，qty_locked - qty（取消订单）。"""
        _validate_qty(qty)
        result = await session.execute(
            update(Inventory)
            .where(
                Inventory.sku_id == sku_id,
                Inventory.warehouse_id == warehouse_id,
                Inventory.qty_locked >= qty,
            )
            .values(
                qty_available=Inventory.qty_available + qty,
                qty_locked=Inventory.qty_locked - qty,
            )
        )
        if result.rowcount == 0:
            logger.error(
                "释放锁定失败（锁定不足，疑似数据不一致）: sku=%s warehouse=%s qty=%s",
                sku_id,
                warehouse_id,
                qty,
            )
            raise InvalidStockOperationError(
                f"锁定库存不足，无法释放: sku={sku_id} warehouse={warehouse_id} 需要 {qty}"
            )
        inventory_id, avail_after, locked_after = await cls._read_balance(
            session, sku_id, warehouse_id
        )
        return await cls._write_txn(
            session,
            sku_id,
            warehouse_id,
            inventory_id,
            biz_type,
            biz_no,
            qty,
            -qty,
            avail_after,
            locked_after,
        )

    @classmethod
    async def unlock_and_deduct(
        cls,
        session: AsyncSession,
        sku_id: int,
        warehouse_id: int,
        qty: int,
        biz_type: BizType | str,
        biz_no: str,
    ) -> InventoryTxn:
        """发货扣减：qty_locked - qty，可用不变。"""
        _validate_qty(qty)
        result = await session.execute(
            update(Inventory)
            .where(
                Inventory.sku_id == sku_id,
                Inventory.warehouse_id == warehouse_id,
                Inventory.qty_locked >= qty,
            )
            .values(qty_locked=Inventory.qty_locked - qty)
        )
        if result.rowcount == 0:
            logger.error(
                "扣减锁定失败（锁定不足，疑似数据不一致）: sku=%s warehouse=%s qty=%s",
                sku_id,
                warehouse_id,
                qty,
            )
            raise InvalidStockOperationError(
                f"锁定库存不足，无法扣减: sku={sku_id} warehouse={warehouse_id} 需要 {qty}"
            )
        inventory_id, avail_after, locked_after = await cls._read_balance(
            session, sku_id, warehouse_id
        )
        return await cls._write_txn(
            session,
            sku_id,
            warehouse_id,
            inventory_id,
            biz_type,
            biz_no,
            0,
            -qty,
            avail_after,
            locked_after,
        )

    @classmethod
    async def lock_many(
        cls,
        session: AsyncSession,
        items: list[tuple[int, int, int]],
        biz_type: BizType | str,
        biz_no: str,
    ) -> list[InventoryTxn]:
        """多 SKU 锁库：按 (sku_id, warehouse_id) 升序执行，避免交叉加锁死锁。

        items 形如 [(sku_id, warehouse_id, qty), ...]；任一 SKU 失败即抛异常，
        由调用方回滚整个事务。release_many / unlock_and_deduct_many 同理。
        """
        return [
            await cls.lock(session, sku_id, warehouse_id, qty, biz_type, biz_no)
            for sku_id, warehouse_id, qty in sorted(items, key=lambda t: (t[0], t[1]))
        ]

    @classmethod
    async def release_many(
        cls,
        session: AsyncSession,
        items: list[tuple[int, int, int]],
        biz_type: BizType | str,
        biz_no: str,
    ) -> list[InventoryTxn]:
        """多 SKU 释放锁定（取消已审核订单）。"""
        return [
            await cls.release(session, sku_id, warehouse_id, qty, biz_type, biz_no)
            for sku_id, warehouse_id, qty in sorted(items, key=lambda t: (t[0], t[1]))
        ]

    @classmethod
    async def unlock_and_deduct_many(
        cls,
        session: AsyncSession,
        items: list[tuple[int, int, int]],
        biz_type: BizType | str,
        biz_no: str,
    ) -> list[InventoryTxn]:
        """多 SKU 发货扣减锁定。"""
        return [
            await cls.unlock_and_deduct(session, sku_id, warehouse_id, qty, biz_type, biz_no)
            for sku_id, warehouse_id, qty in sorted(items, key=lambda t: (t[0], t[1]))
        ]


async def list_inventory(
    session: AsyncSession,
    page: int,
    page_size: int,
    sku_code: str | None = None,
    sku_name: str | None = None,
    sku_id: int | None = None,
    warehouse_id: int | None = None,
    low_stock: bool = False,
) -> dict:
    """库存列表：join SKU 与仓库取名称（单条查询，无 N+1）。

    low_stock=True 时只返回 qty_available < safe_stock 的行。
    """
    stmt = (
        select(
            Inventory.id,
            Inventory.sku_id,
            Inventory.warehouse_id,
            Inventory.qty_available,
            Inventory.qty_locked,
            Sku.sku_code,
            Sku.name.label("sku_name"),
            Sku.unit,
            Sku.safe_stock,
            Warehouse.name.label("warehouse_name"),
        )
        .join(Sku, Sku.id == Inventory.sku_id)
        .join(Warehouse, Warehouse.id == Inventory.warehouse_id)
    )
    if sku_code:
        stmt = stmt.where(Sku.sku_code.ilike(f"%{sku_code}%"))
    if sku_name:
        stmt = stmt.where(Sku.name.ilike(f"%{sku_name}%"))
    if sku_id is not None:
        stmt = stmt.where(Inventory.sku_id == sku_id)
    if warehouse_id is not None:
        stmt = stmt.where(Inventory.warehouse_id == warehouse_id)
    if low_stock:
        stmt = stmt.where(Inventory.qty_available < Sku.safe_stock)

    total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (
        await session.execute(
            stmt.order_by(Inventory.id).offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    items = [
        {
            "id": r.id,
            "sku_id": r.sku_id,
            "warehouse_id": r.warehouse_id,
            "sku_code": r.sku_code,
            "sku_name": r.sku_name,
            "unit": r.unit,
            "safe_stock": r.safe_stock,
            "warehouse_name": r.warehouse_name,
            "qty_available": r.qty_available,
            "qty_locked": r.qty_locked,
        }
        for r in rows
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


async def list_txns(
    session: AsyncSession,
    page: int,
    page_size: int,
    sku_id: int | None = None,
    warehouse_id: int | None = None,
    biz_type: str | None = None,
    biz_no: str | None = None,
) -> dict:
    """库存流水列表：只增不改的台账，按创建时间倒序。"""
    stmt = (
        select(
            InventoryTxn.id,
            InventoryTxn.sku_id,
            InventoryTxn.warehouse_id,
            InventoryTxn.biz_type,
            InventoryTxn.biz_no,
            InventoryTxn.qty_available_change,
            InventoryTxn.qty_locked_change,
            InventoryTxn.qty_available_after,
            InventoryTxn.qty_locked_after,
            InventoryTxn.created_at,
            Sku.sku_code,
            Sku.name.label("sku_name"),
            Warehouse.name.label("warehouse_name"),
        )
        .join(Sku, Sku.id == InventoryTxn.sku_id)
        .join(Warehouse, Warehouse.id == InventoryTxn.warehouse_id)
    )
    if sku_id is not None:
        stmt = stmt.where(InventoryTxn.sku_id == sku_id)
    if warehouse_id is not None:
        stmt = stmt.where(InventoryTxn.warehouse_id == warehouse_id)
    if biz_type:
        stmt = stmt.where(InventoryTxn.biz_type == biz_type)
    if biz_no:
        stmt = stmt.where(InventoryTxn.biz_no == biz_no)

    total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (
        await session.execute(
            stmt.order_by(InventoryTxn.id.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    items = [
        {
            "id": r.id,
            "sku_id": r.sku_id,
            "warehouse_id": r.warehouse_id,
            "sku_code": r.sku_code,
            "sku_name": r.sku_name,
            "warehouse_name": r.warehouse_name,
            "biz_type": r.biz_type,
            "biz_no": r.biz_no,
            "qty_available_change": r.qty_available_change,
            "qty_locked_change": r.qty_locked_change,
            "qty_available_after": r.qty_available_after,
            "qty_locked_after": r.qty_locked_after,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}
