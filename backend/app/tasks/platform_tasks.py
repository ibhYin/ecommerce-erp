"""Celery 任务：定时拉取平台订单。

任务函数只做一层薄封装，业务逻辑都在 platform_sync_service（可独立测试）。
拉单失败按指数退避重试，最多 3 次；已入库数据靠 platform_order_no 唯一去重，
重试不会重复建单（at-least-once 投递 + 幂等消费）。
"""

from __future__ import annotations

from app.tasks.celery_app import celery_app


@celery_app.task(bind=True, max_retries=3, retry_backoff=True)
def pull_platform_orders(self):
    from app.services.platform_sync_service import run_pull_platform_orders

    try:
        results = run_pull_platform_orders()
    except Exception as exc:  # noqa: BLE001
        raise self.retry(exc=exc) from None
    return {code: result.to_dict() for code, result in results.items()}
