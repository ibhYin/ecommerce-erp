"""Redis 客户端：应用内统一的 async 与 sync 两个入口。

测试环境自动连 15 号库（Settings.redis_url_effective）。
Web/服务层用 async 版；Celery 任务等同步上下文用 sync 版。
"""

from __future__ import annotations

import redis
import redis.asyncio as aioredis

from app.core.config import settings

_async_client: aioredis.Redis | None = None
_sync_client: redis.Redis | None = None


def get_async_redis() -> aioredis.Redis:
    global _async_client
    if _async_client is None:
        _async_client = aioredis.from_url(settings.redis_url_effective)
    return _async_client


def get_sync_redis() -> redis.Redis:
    global _sync_client
    if _sync_client is None:
        _sync_client = redis.from_url(settings.redis_url_effective)
    return _sync_client
