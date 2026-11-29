"""角色管理接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuditWriter, get_audit_writer, get_db, require_permission
from app.core.response import ok
from app.schemas.system import RoleCreate, RolePermissionsUpdate, RoleUpdate
from app.services import role_service

router = APIRouter(prefix="/roles", tags=["角色"])


@router.get("")
async def list_roles(
    _user=Depends(require_permission("role:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await role_service.list_roles(session))


@router.post("", status_code=201)
async def create_role(
    payload: RoleCreate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("role:create")),
    session: AsyncSession = Depends(get_db),
):
    data = await role_service.create_role(session, payload)
    await audit.write("role:create", "role", data["id"])
    return ok(data, message="创建成功")


@router.get("/{role_id}")
async def get_role(
    role_id: int,
    _user=Depends(require_permission("role:read")),
    session: AsyncSession = Depends(get_db),
):
    return ok(await role_service.get_role_detail(session, role_id))


@router.put("/{role_id}")
async def update_role(
    role_id: int,
    payload: RoleUpdate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("role:update")),
    session: AsyncSession = Depends(get_db),
):
    data = await role_service.update_role(session, role_id, payload)
    await audit.write("role:update", "role", role_id)
    return ok(data)


@router.put("/{role_id}/permissions")
async def update_role_permissions(
    role_id: int,
    payload: RolePermissionsUpdate,
    audit: AuditWriter = Depends(get_audit_writer),
    _user=Depends(require_permission("role:update")),
    session: AsyncSession = Depends(get_db),
):
    codes = await role_service.update_role_permissions(session, role_id, payload.permission_codes)
    await audit.write("role:update", "role", role_id)
    return ok({"id": role_id, "permission_codes": codes})
