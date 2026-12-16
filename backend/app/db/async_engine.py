"""异步引擎与会话工厂（Web 请求用）。

用 NullPool：aiomysql 连接绑定创建它的事件循环，而本项目存在多个循环上下文
（Web 主循环、Celery 同步任务里 asyncio.run 的临时循环、TestClient 回环），
池化连接跨循环复用会报「attached to a different loop」。本项目规模下
本地建连开销（毫秒级）可忽略，换取跨循环安全。
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import settings

engine = create_async_engine(
    settings.async_db_url,
    poolclass=NullPool,
    # 会话时区统一 UTC，与 UTCDateTime 的存取约定一致
    connect_args={"init_command": "SET time_zone='+00:00'"},
)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

__all__ = ["AsyncSessionLocal", "engine", "AsyncSession"]
