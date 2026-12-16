"""看板接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, require_permission
from app.core.response import ok
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["看板"])


@router.get("/summary")
async def summary(
    _user=Depends(require_permission("dashboard:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await dashboard_service.summary(session))


@router.get("/trend")
async def trend(
    days: int = Query(7, ge=1, le=30),
    _user=Depends(require_permission("dashboard:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await dashboard_service.trend(session, days))
