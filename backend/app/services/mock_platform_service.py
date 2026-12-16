"""模拟平台服务：生成测试订单、拉新单列表、确认（ack）。

模拟平台代表外部电商平台：GET/ack 用店铺令牌（不走 JWT），generate 是
ERP 侧的测试工具（走 JWT + platform_order:generate）。
"""

from __future__ import annotations

import random
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.master import Shop, Sku
from app.models.platform import MockPlatformOrder


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _make_payload(shop_id: int, sku: Sku) -> dict:
    no = f"PF{_now().strftime('%Y%m%d')}{uuid.uuid4().hex[:12].upper()}"
    return {
        "platform_order_no": no,
        "shop_id": shop_id,
        "sku_code": sku.sku_code,
        "qty": random.randint(1, 3),
        "receiver_name": f"平台用户{uuid.uuid4().hex[:4]}",
        "receiver_phone": "13800000000",
        "receiver_address": "模拟平台地址 1 号",
    }


async def generate_orders(
    session: AsyncSession, shop_id: int, count: int, sku_codes: list[str] | None
) -> list[dict]:
    """造 count 张 new 状态的模拟订单；sku_codes 不传则从在售 SKU 随机。"""
    shop = await session.get(Shop, shop_id)
    if shop is None:
        raise NotFoundError(f"店铺不存在: {shop_id}")

    stmt = select(Sku).where(Sku.status == "active")
    if sku_codes:
        stmt = stmt.where(Sku.sku_code.in_(sku_codes))
    skus = (await session.scalars(stmt)).all()
    if not skus:
        raise NotFoundError("没有可用的在售 SKU")

    created = []
    for _ in range(count):
        sku = random.choice(skus)
        payload = _make_payload(shop_id, sku)
        row = MockPlatformOrder(
            shop_id=shop_id,
            platform_order_no=payload["platform_order_no"],
            payload=payload,
            status="new",
        )
        session.add(row)
        created.append(payload)
    await session.commit()
    return created


async def list_new_orders(session: AsyncSession, shop_id: int) -> list[dict]:
    """该店铺全部 new 订单的 payload；只读，不改状态。"""
    rows = (
        await session.scalars(
            select(MockPlatformOrder)
            .where(MockPlatformOrder.shop_id == shop_id, MockPlatformOrder.status == "new")
            .order_by(MockPlatformOrder.id)
        )
    ).all()
    return [row.payload for row in rows]


async def ack_orders(session: AsyncSession, shop_id: int, platform_order_nos: list[str]) -> int:
    """把指定订单标记为 delivered；只影响本店铺的订单。"""
    rows = (
        await session.scalars(
            select(MockPlatformOrder).where(
                MockPlatformOrder.shop_id == shop_id,
                MockPlatformOrder.platform_order_no.in_(platform_order_nos),
            )
        )
    ).all()
    for row in rows:
        row.status = "delivered"
    await session.commit()
    return len(rows)
