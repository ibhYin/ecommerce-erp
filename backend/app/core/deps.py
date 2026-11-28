"""FastAPI 依赖：数据库会话、登录用户、权限（后两者在 Phase 1 实现）。"""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.async_engine import AsyncSessionLocal


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """每个请求一个会话，请求结束关闭。事务边界由 service 层决定。"""
    async with AsyncSessionLocal() as session:
        yield session
