"""看板统计服务。口径按设计 §8，「今日」按北京自然日（time_utils）。

summary 与 trend 走 Redis 缓存（60 秒过期）——读多写少的聚合查询，
缓存命中就不再碰库；写操作后最迟 60 秒刷新。
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.core.redis import get_async_redis
from app.models.enums import SalesOrderStatus
from app.models.inventory import Inventory
from app.models.master import Sku
from app.models.sales import SalesOrder
from app.utils.time_utils import shanghai_today_range

logger = get_logger(__name__)

# 计入销售额的状态：已审核及之后（不含取消）
_SALES_STATUSES = (
    SalesOrderStatus.AUDITED.value,
    SalesOrderStatus.SHIPPED.value,
    SalesOrderStatus.COMPLETED.value,
)

_SUMMARY_CACHE_KEY = "erp:dashboard:summary"
_TREND_CACHE_PREFIX = "erp:dashboard:trend"
_CACHE_TTL_SECONDS = 60
_SHANGHAI = timezone(timedelta(hours=8))


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


async def _cache_get(key: str) -> dict | None:
    try:
        raw = await get_async_redis().get(key)
    except Exception:  # noqa: BLE001 —— 缓存挂了不该拖垮看板
        logger.warning("看板缓存读取失败", exc_info=True)
        return None
    return json.loads(raw) if raw else None


async def _cache_set(key: str, data: dict) -> None:
    try:
        await get_async_redis().set(
            key, json.dumps(data, ensure_ascii=False), ex=_CACHE_TTL_SECONDS
        )
    except Exception:  # noqa: BLE001
        logger.warning("看板缓存写入失败", exc_info=True)


async def compute_summary(session: AsyncSession) -> dict:
    """读库计算统计（独立出来便于测试替换/后续复用）。"""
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


async def summary(session: AsyncSession) -> dict:
    cached = await _cache_get(_SUMMARY_CACHE_KEY)
    if cached is not None:
        return cached
    data = await compute_summary(session)
    await _cache_set(_SUMMARY_CACHE_KEY, data)
    return data


async def compute_trend(session: AsyncSession, days: int) -> dict:
    """近 days 天（北京自然日）每日订单数与销售额；口径：未取消订单。"""
    start_today, _ = shanghai_today_range(_now_utc())
    window_start = start_today - timedelta(days=days - 1)

    rows = (
        await session.execute(
            select(SalesOrder.created_at, SalesOrder.total_amount).where(
                SalesOrder.created_at >= window_start,
                SalesOrder.status != SalesOrderStatus.CANCELLED.value,
            )
        )
    ).all()

    buckets: dict[str, dict] = {}
    for i in range(days):
        day_start_utc = window_start + timedelta(days=i)
        date_str = day_start_utc.astimezone(_SHANGHAI).date().isoformat()
        buckets[date_str] = {"date": date_str, "order_count": 0, "sales_amount": 0.0}

    for created_at, total_amount in rows:
        date_str = created_at.astimezone(_SHANGHAI).date().isoformat()
        bucket = buckets.get(date_str)
        if bucket is None:
            continue  # 窗口外的订单（理论上有：更早的未取消订单被排除）
        bucket["order_count"] += 1
        bucket["sales_amount"] += float(total_amount)

    points = [
        {
            "date": b["date"],
            "order_count": b["order_count"],
            "sales_amount": f"{b['sales_amount']:.4f}",
        }
        for b in buckets.values()
    ]
    return {"days": days, "points": points}


async def trend(session: AsyncSession, days: int) -> dict:
    days = max(1, min(days, 30))
    key = f"{_TREND_CACHE_PREFIX}:{days}"
    cached = await _cache_get(key)
    if cached is not None:
        return cached
    data = await compute_trend(session, days)
    await _cache_set(key, data)
    return data
