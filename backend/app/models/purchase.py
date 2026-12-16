"""采购表：采购单、单据行（SKU 快照）、入库单、入库单行。

快照列 sku_code/sku_name/price 是下单时的值，商品改名改价不影响历史单据。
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


class PurchaseOrder(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "purchase_order"
    __table_args__ = (
        Index("ix_po_supplier_status", "supplier_id", "status"),
        Index("ix_po_status_created", "status", "created_at"),
    )

    po_no: Mapped[str] = mapped_column(String(32), unique=True)
    supplier_id: Mapped[int] = mapped_column(BigInteger)
    warehouse_id: Mapped[int] = mapped_column(BigInteger, index=True)
    status: Mapped[str] = mapped_column(String(32), default="draft")
    total_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0"))
    remark: Mapped[str | None] = mapped_column(String(255))
    submitted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class PurchaseOrderItem(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "purchase_order_item"
    __table_args__ = (
        UniqueConstraint("purchase_order_id", "sku_id", name="uq_po_item_po_sku"),
        CheckConstraint("qty > 0", name="ck_po_item_qty_positive"),
        CheckConstraint("received_qty >= 0 AND received_qty <= qty", name="ck_po_item_received"),
    )

    purchase_order_id: Mapped[int] = mapped_column(BigInteger)
    sku_id: Mapped[int] = mapped_column(BigInteger, index=True)
    sku_code: Mapped[str] = mapped_column(String(64))
    sku_name: Mapped[str] = mapped_column(String(128))
    qty: Mapped[int] = mapped_column(Integer)
    received_qty: Mapped[int] = mapped_column(Integer, default=0)
    price: Mapped[Decimal] = mapped_column(Numeric(18, 4))


class PurchaseReceipt(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "purchase_receipt"

    pr_no: Mapped[str] = mapped_column(String(32), unique=True)
    purchase_order_id: Mapped[int] = mapped_column(BigInteger, index=True)
    warehouse_id: Mapped[int] = mapped_column(BigInteger, index=True)
    remark: Mapped[str | None] = mapped_column(String(255))


class PurchaseReceiptItem(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "purchase_receipt_item"
    __table_args__ = (CheckConstraint("qty > 0", name="ck_pr_item_qty_positive"),)

    purchase_receipt_id: Mapped[int] = mapped_column(BigInteger, index=True)
    purchase_order_item_id: Mapped[int] = mapped_column(BigInteger)
    sku_id: Mapped[int] = mapped_column(BigInteger, index=True)
    qty: Mapped[int] = mapped_column(Integer)
    price: Mapped[Decimal] = mapped_column(Numeric(18, 4))
