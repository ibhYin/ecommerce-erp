"""库存表：余额（inventory）与流水（inventory_txn）。

不变量：qty_available >= 0、qty_locked >= 0（CHECK 约束兜底）；
流水只增不改，每次变动记一条，余额以「条件 UPDATE 后回读」为准。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatorMixin, IDMixin, TimestampMixin, UTCDateTime, _utcnow


class Inventory(Base, IDMixin, TimestampMixin, CreatorMixin):
    """库存余额：每个 (sku_id, warehouse_id) 一行，只能经 InventoryService 修改。"""

    __tablename__ = "inventory"
    __table_args__ = (
        UniqueConstraint("sku_id", "warehouse_id", name="uq_inventory_sku_warehouse"),
        CheckConstraint("qty_available >= 0", name="ck_inventory_available_non_negative"),
        CheckConstraint("qty_locked >= 0", name="ck_inventory_locked_non_negative"),
    )

    sku_id: Mapped[int] = mapped_column(BigInteger, index=True)
    warehouse_id: Mapped[int] = mapped_column(BigInteger, index=True)
    qty_available: Mapped[int] = mapped_column(Integer, default=0)
    qty_locked: Mapped[int] = mapped_column(Integer, default=0)


class InventoryTxn(Base, IDMixin, CreatorMixin):
    """库存流水：只增不改。

    qty_*_change 为本次有符号变化量；qty_*_after 为变动后余额（同一事务内回读）。
    """

    __tablename__ = "inventory_txn"
    __table_args__ = (
        Index("ix_inventory_txn_sku_wh_created", "sku_id", "warehouse_id", "created_at"),
        Index("ix_inventory_txn_biz", "biz_type", "biz_no"),
    )

    sku_id: Mapped[int] = mapped_column(BigInteger)
    warehouse_id: Mapped[int] = mapped_column(BigInteger, index=True)
    inventory_id: Mapped[int] = mapped_column(BigInteger)
    biz_type: Mapped[str] = mapped_column(String(32))
    biz_no: Mapped[str] = mapped_column(String(64))
    qty_available_change: Mapped[int] = mapped_column(Integer)
    qty_locked_change: Mapped[int] = mapped_column(Integer)
    qty_available_after: Mapped[int] = mapped_column(Integer)
    qty_locked_after: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_utcnow)
