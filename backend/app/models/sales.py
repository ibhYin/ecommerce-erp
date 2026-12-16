"""销售表：销售订单与订单行（SKU 快照）。

source 区分手动建单与平台拉单；platform_order_no 唯一是平台单去重的兜底。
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


class SalesOrder(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "sales_order"
    __table_args__ = (
        Index("ix_so_shop_status", "shop_id", "status"),
        Index("ix_so_status_created", "status", "created_at"),
        CheckConstraint("total_qty > 0", name="ck_so_total_qty_positive"),
    )

    so_no: Mapped[str] = mapped_column(String(32), unique=True)
    shop_id: Mapped[int] = mapped_column(BigInteger)
    warehouse_id: Mapped[int] = mapped_column(BigInteger, index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    source: Mapped[str] = mapped_column(String(16), default="manual")  # manual / platform
    platform_order_no: Mapped[str | None] = mapped_column(String(64), unique=True)
    receiver_name: Mapped[str | None] = mapped_column(String(64))
    receiver_phone: Mapped[str | None] = mapped_column(String(32))
    receiver_address: Mapped[str | None] = mapped_column(String(255))
    remark: Mapped[str | None] = mapped_column(String(255))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0"))
    total_qty: Mapped[int] = mapped_column(Integer, default=0)
    audited_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    shipped_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    logistics_company: Mapped[str | None] = mapped_column(String(64))
    tracking_no: Mapped[str | None] = mapped_column(String(64))


class SalesOrderItem(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "sales_order_item"
    __table_args__ = (
        UniqueConstraint("sales_order_id", "sku_id", name="uq_so_item_so_sku"),
        CheckConstraint("qty > 0", name="ck_so_item_qty_positive"),
        CheckConstraint("returned_qty >= 0 AND returned_qty <= qty", name="ck_so_item_returned"),
    )

    sales_order_id: Mapped[int] = mapped_column(BigInteger)
    sku_id: Mapped[int] = mapped_column(BigInteger, index=True)
    sku_code: Mapped[str] = mapped_column(String(64))
    sku_name: Mapped[str] = mapped_column(String(128))
    qty: Mapped[int] = mapped_column(Integer)
    price: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    returned_qty: Mapped[int] = mapped_column(Integer, default=0)
