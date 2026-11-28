"""异步引擎与会话工厂（Web 请求用）。"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings

engine = create_async_engine(
    settings.async_db_url,
    pool_pre_ping=True,
    pool_recycle=3600,
    # 会话时区统一 UTC，与 UTCDateTime 的存取约定一致
    connect_args={"init_command": "SET time_zone='+00:00'"},
)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

__all__ = ["AsyncSessionLocal", "engine", "AsyncSession"]
