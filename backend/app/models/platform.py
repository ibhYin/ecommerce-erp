"""平台表：模拟平台订单（外部平台视角）与拉单原始记录（ERP 视角）。

mock_platform_order 代表外部电商平台的订单池；platform_order_raw 是 ERP
拉单落库的原始单（一个平台单至多一条，靠 (shop_id, platform_order_no) 唯一）。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IDMixin, TimestampMixin, UTCDateTime


class MockPlatformOrder(Base, IDMixin, TimestampMixin):
    __tablename__ = "mock_platform_order"
    __table_args__ = (Index("ix_mpo_shop_status", "shop_id", "status"),)

    shop_id: Mapped[int] = mapped_column(BigInteger)
    platform_order_no: Mapped[str] = mapped_column(String(64), unique=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="new")  # new / delivered


class PlatformOrderRaw(Base, IDMixin, TimestampMixin):
    __tablename__ = "platform_order_raw"
    __table_args__ = (
        UniqueConstraint("shop_id", "platform_order_no", name="uq_raw_shop_no"),
        Index("ix_raw_status", "status"),
    )

    shop_id: Mapped[int] = mapped_column(BigInteger)
    platform_order_no: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16))  # imported / failed
    sales_order_id: Mapped[int | None] = mapped_column(BigInteger)
    error_msg: Mapped[str | None] = mapped_column(Text)
    pulled_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    imported_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
