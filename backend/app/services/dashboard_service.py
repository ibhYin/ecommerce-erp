"""看板统计服务。口径按设计 §8，「今日」按北京自然日（time_utils）。"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import SalesOrderStatus
from app.models.inventory import Inventory
from app.models.master import Sku
from app.models.sales import SalesOrder
from app.utils.time_utils import shanghai_today_range

# 计入销售额的状态：已审核及之后（不含取消）
_SALES_STATUSES = (
    SalesOrderStatus.AUDITED.value,
    SalesOrderStatus.SHIPPED.value,
    SalesOrderStatus.COMPLETED.value,
)


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


async def summary(session: AsyncSession) -> dict:
    start, end = shanghai_today_range(_now_utc())

    today_order_count = await session.scalar(
        select(func.count())
        .select_from(SalesOrder)
        .where(
            SalesOrder.created_at >= start,
            SalesOrder.created_at < end,
            SalesOrder.status != SalesOrderStatus.CANCELLED.value,
        )
    )
    today_sales_amount = await session.scalar(
        select(func.coalesce(func.sum(SalesOrder.total_amount), 0)).where(
            SalesOrder.created_at >= start,
            SalesOrder.created_at < end,
            SalesOrder.status.in_(_SALES_STATUSES),
        )
    )
    pending_ship_count = await session.scalar(
        select(func.count())
        .select_from(SalesOrder)
        .where(SalesOrder.status == SalesOrderStatus.AUDITED.value)
    )
    low_stock_count = await session.scalar(
        select(func.count(func.distinct(Inventory.sku_id)))
        .select_from(Inventory)
        .join(Sku, Sku.id == Inventory.sku_id)
        .where(Inventory.qty_available < Sku.safe_stock)
    )
    return {
        "today_order_count": today_order_count,
        "today_sales_amount": f"{today_sales_amount:.4f}",
        "pending_ship_count": pending_ship_count,
        "low_stock_count": low_stock_count,
    }
