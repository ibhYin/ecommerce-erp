"""健康检查：探测 MySQL 与 Redis 连通性。

用短连接独立探测（而不是复用应用连接池），能发现「连接池里是好的、新建连接失败」这类问题。
"""

from __future__ import annotations

import aiomysql
import redis.asyncio as aioredis
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError

from app.core.config import settings
from app.core.logging import get_logger
from app.core.response import ok

router = APIRouter(tags=["健康检查"])
logger = get_logger(__name__)


async def _check_db() -> bool:
    try:
        conn = await aiomysql.connect(
            host=settings.db_host,
            port=settings.db_port,
            user=settings.db_user,
            password=settings.db_password,
            db=settings.db_name_effective,
        )
        try:
            async with conn.cursor() as cur:
                await cur.execute("SELECT 1")
                await cur.fetchone()
        finally:
            conn.close()
        return True
    except Exception:
        logger.warning("数据库健康检查失败", exc_info=True)
        return False


async def _check_redis() -> bool:
    client = aioredis.from_url(
        settings.redis_url_effective,
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    try:
        await client.ping()
        return True
    except (RedisError, OSError):
        logger.warning("Redis 健康检查失败", exc_info=True)
        return False
    finally:
        await client.aclose()


@router.get("/health")
async def health():
    db_ok = await _check_db()
    redis_ok = await _check_redis()
    data = {"db": "ok" if db_ok else "fail", "redis": "ok" if redis_ok else "fail"}
    if db_ok and redis_ok:
        return ok(data)
    return JSONResponse(
        status_code=503,
        content={"code": 503, "message": "依赖服务不可用", "data": data},
    )
