"""用户管理接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.schemas.system import PasswordUpdate, UserCreate, UserRolesUpdate, UserUpdate
from app.services import user_service

router = APIRouter(prefix="/users", tags=["用户"])


@router.get("")
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str | None = None,
    _user=Depends(require_permission("user:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await user_service.list_users(session, page, page_size, keyword))


@router.post("", status_code=201)
async def create_user(
    payload: UserCreate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("user:create")),
    session: AsyncSession = Depends(get_db),
):
    data = await user_service.create_user(session, payload)
    await audit.write("user:create", "user", data["id"])
    return ok(data, message="创建成功")


@router.get("/{user_id}")
async def get_user(
    user_id: int,
    _user=Depends(require_permission("user:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await user_service.get_user_detail(session, user_id))


@router.put("/{user_id}")
async def update_user(
    user_id: int,
    payload: UserUpdate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("user:update")),
    session: AsyncSession = Depends(get_db),
):
    data = await user_service.update_user(session, user_id, payload)
    await audit.write("user:update", "user", user_id)
    return ok(data)


@router.put("/{user_id}/roles")
async def update_user_roles(
    user_id: int,
    payload: UserRolesUpdate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("user:update")),
    session: AsyncSession = Depends(get_db),
):
    data = await user_service.update_user_roles(session, user_id, payload)
    await audit.write("user:update", "user", user_id)
    return ok(data)


@router.put("/{user_id}/password")
async def update_password(
    user_id: int,
    payload: PasswordUpdate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("user:update")),
    session: AsyncSession = Depends(get_db),
):
    await user_service.update_password(session, user_id, payload.new_password)
    await audit.write("user:update", "user", user_id)
    return ok(None, message="密码已更新")
