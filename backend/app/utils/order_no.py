"""单号生成：前缀 + 北京日期（yyyyMMdd）+ 6 位日内序号。

序号用 Redis INCR（key 按天、48 小时过期）保证同日不重；
Redis 不可用时退化为 6 位随机数，靠单据号唯一索引兜底（撞号重试由调用方处理）。
单号日期按北京自然日计算（设计 §6.3），不按 UTC。
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from app.core.logging import get_logger
from app.core.redis import get_async_redis, get_sync_redis

logger = get_logger(__name__)

_SEQ_TTL_SECONDS = 48 * 3600
_SHANGHAI = timezone(timedelta(hours=8))


def _shanghai_today() -> str:
    return datetime.now(_SHANGHAI).strftime("%Y%m%d")


async def next_order_no(prefix: str) -> str:
    """async 版：Web / service 层使用。"""
    today = _shanghai_today()
    key = f"erp:seq:{prefix}:{today}"
    try:
        client = get_async_redis()
        seq = await client.incr(key)
        await client.expire(key, _SEQ_TTL_SECONDS)
        return f"{prefix}{today}{seq:06d}"
    except Exception:
        logger.warning("Redis 不可用，单号退化为随机序号", exc_info=True)
        return f"{prefix}{today}{random.randint(0, 999999):06d}"


def next_order_no_sync(prefix: str) -> str:
    """sync 版：Celery worker 等同步上下文使用。"""
    today = _shanghai_today()
    key = f"erp:seq:{prefix}:{today}"
    try:
        client = get_sync_redis()
        seq = client.incr(key)
        client.expire(key, _SEQ_TTL_SECONDS)
        return f"{prefix}{today}{seq:06d}"
    except Exception:
        logger.warning("Redis 不可用，单号退化为随机序号", exc_info=True)
        return f"{prefix}{today}{random.randint(0, 999999):06d}"
