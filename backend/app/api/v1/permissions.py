"""权限查询接口（供角色分配界面使用）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, require_permission
from app.core.response import ok
from app.models.system import Permission

router = APIRouter(tags=["权限"])


@router.get("/permissions")
async def list_permissions(
    _user=Depends(require_permission("role:read")),
    session: AsyncSession = Depends(get_db),
):
    rows = (await session.scalars(select(Permission).order_by(Permission.code))).all()
    return ok([{"id": p.id, "code": p.code, "name": p.name, "module": p.module} for p in rows])
