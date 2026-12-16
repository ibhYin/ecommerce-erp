"""售后表：退货单与退货单行。

退货数量上限 = 订单行数量 − 该行未驳回的退货数量之和（创建时校验）；
received 时回补库存并累计 sales_order_item.returned_qty。
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatorMixin, IDMixin, TimestampMixin, UTCDateTime


class ReturnOrder(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "return_order"
    __table_args__ = (
        Index("ix_rt_status_created", "status", "created_at"),
        CheckConstraint("total_qty > 0", name="ck_rt_total_qty_positive"),
    )

    rt_no: Mapped[str] = mapped_column(String(32), unique=True)
    sales_order_id: Mapped[int] = mapped_column(BigInteger, index=True)
    shop_id: Mapped[int] = mapped_column(BigInteger)
    warehouse_id: Mapped[int] = mapped_column(BigInteger, index=True)
    status: Mapped[str] = mapped_column(String(32), default="applied")
    reason: Mapped[str] = mapped_column(String(255))
    refund_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0"))
    total_qty: Mapped[int] = mapped_column(Integer, default=0)
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    received_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    refunded_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    rejected_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    reject_reason: Mapped[str | None] = mapped_column(String(255))
    remark: Mapped[str | None] = mapped_column(String(255))


class ReturnOrderItem(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "return_order_item"
    __table_args__ = (
        UniqueConstraint("return_order_id", "sales_order_item_id", name="uq_rt_item_rt_so_item"),
        CheckConstraint("qty > 0", name="ck_rt_item_qty_positive"),
    )

    return_order_id: Mapped[int] = mapped_column(BigInteger, index=True)
    sales_order_item_id: Mapped[int] = mapped_column(BigInteger)
    sku_id: Mapped[int] = mapped_column(BigInteger, index=True)
    qty: Mapped[int] = mapped_column(Integer)
