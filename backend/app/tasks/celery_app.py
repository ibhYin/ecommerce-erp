"""Celery 应用：broker 与结果后端都用 Redis，beat 每 60 秒调度拉单。"""

from __future__ import annotations

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "erp",
    broker=settings.redis_url_effective,
    backend=settings.redis_url_effective,
)

celery_app.conf.update(
    timezone="Asia/Shanghai",
    enable_utc=False,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    beat_schedule={
        "pull-platform-orders": {
            "task": "app.tasks.platform_tasks.pull_platform_orders",
            "schedule": 60.0,
        },
    },
)
