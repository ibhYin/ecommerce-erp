"""主数据表：SPU/SKU、仓库、供应商、店铺。"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatorMixin, IDMixin, TimestampMixin


class Spu(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "spu"

    spu_code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    category: Mapped[str | None] = mapped_column(String(64))
    brand: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="active")


class Sku(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "sku"
    __table_args__ = (
        CheckConstraint(
            "cost_price >= 0 AND sale_price >= 0 AND safe_stock >= 0",
            name="ck_sku_non_negative",
        ),
    )

    spu_id: Mapped[int] = mapped_column(BigInteger, index=True)
    sku_code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    spec: Mapped[str | None] = mapped_column(String(64))
    unit: Mapped[str] = mapped_column(String(16), default="件")
    cost_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0"))
    sale_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0"))
    safe_stock: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(16), default="active")


class Warehouse(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "warehouse"

    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    address: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Supplier(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "supplier"

    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    contact: Mapped[str | None] = mapped_column(String(64))
    phone: Mapped[str | None] = mapped_column(String(32))


class Shop(Base, IDMixin, TimestampMixin, CreatorMixin):
    __tablename__ = "shop"

    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    platform: Mapped[str] = mapped_column(String(32))
    platform_shop_token: Mapped[str] = mapped_column(String(64), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
