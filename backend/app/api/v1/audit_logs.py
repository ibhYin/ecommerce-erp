"""操作日志查询接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, require_permission
from app.core.response import ok
from app.models.system import AuditLog

router = APIRouter(prefix="/audit-logs", tags=["操作日志"])


@router.get("")
async def list_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user_id: int | None = None,
    action: str | None = None,
    _user=Depends(require_permission("audit_log:read")),
    session: AsyncSession = Depends(get_db),
):
    count_stmt = select(func.count()).select_from(AuditLog)
    rows_stmt = select(AuditLog).order_by(AuditLog.id.desc())
    if user_id is not None:
        count_stmt = count_stmt.where(AuditLog.user_id == user_id)
        rows_stmt = rows_stmt.where(AuditLog.user_id == user_id)
    if action:
        count_stmt = count_stmt.where(AuditLog.action == action)
        rows_stmt = rows_stmt.where(AuditLog.action == action)

    total = await session.scalar(count_stmt)
    rows = (await session.scalars(rows_stmt.offset((page - 1) * page_size).limit(page_size))).all()
    return ok(
        {
            "items": [
                {
                    "id": r.id,
                    "user_id": r.user_id,
                    "username": r.username,
                    "action": r.action,
                    "resource_type": r.resource_type,
                    "resource_id": r.resource_id,
                    "request_id": r.request_id,
                    "method": r.method,
                    "path": r.path,
                    "status_code": r.status_code,
                    "client_ip": r.client_ip,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    )
