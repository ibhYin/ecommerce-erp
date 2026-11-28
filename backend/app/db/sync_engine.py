"""同步引擎与会话工厂（Celery 任务、种子与冒烟脚本用）。"""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

sync_engine = create_engine(
    settings.sync_db_url,
    pool_pre_ping=True,
    pool_recycle=3600,
    connect_args={"init_command": "SET time_zone='+00:00'"},
)

SyncSessionLocal = sessionmaker(bind=sync_engine, expire_on_commit=False)

__all__ = ["SyncSessionLocal", "sync_engine"]
