"""操作日志服务：独立 session 落库，不随业务事务回滚。"""

from __future__ import annotations

from app.core.logging import get_logger
from app.db.async_engine import AsyncSessionLocal
from app.models.system import AuditLog

logger = get_logger(__name__)


async def record_audit(
    *,
    user_id: int | None,
    username: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    request_id: str | None = None,
    method: str | None = None,
    path: str | None = None,
    client_ip: str | None = None,
    status_code: int | None = None,
    duration_ms: int | None = None,
) -> None:
    """写一条审计记录。用独立 session 提交：业务已成功，审计失败只记日志不影响响应。"""
    try:
        async with AsyncSessionLocal() as session:
            session.add(
                AuditLog(
                    user_id=user_id,
                    username=username,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    request_id=request_id,
                    method=method,
                    path=path,
                    status_code=status_code,
                    client_ip=client_ip,
                    duration_ms=duration_ms,
                )
            )
            await session.commit()
    except Exception:
        logger.exception("写入操作日志失败")
