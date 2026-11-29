"""角色服务：增改查、分配权限。"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.permissions import PermissionCode
from app.models.system import Permission, Role, RolePermission
from app.schemas.system import RoleCreate, RoleUpdate


def _role_out(role: Role, permission_codes: list[str]) -> dict:
    return {
        "id": role.id,
        "code": role.code,
        "name": role.name,
        "description": role.description,
        "permission_codes": sorted(permission_codes),
    }


async def _permission_codes_of(session: AsyncSession, role_id: int) -> list[str]:
    return list(
        await session.scalars(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role_id)
        )
    )


async def get_role_or_404(session: AsyncSession, role_id: int) -> Role:
    role = await session.get(Role, role_id)
    if role is None:
        raise NotFoundError(f"角色不存在: {role_id}")
    return role


async def get_role_detail(session: AsyncSession, role_id: int) -> dict:
    role = await get_role_or_404(session, role_id)
    return _role_out(role, await _permission_codes_of(session, role_id))


async def list_roles(session: AsyncSession) -> list[dict]:
    roles = (await session.scalars(select(Role).order_by(Role.id))).all()
    # 一次查出全部角色-权限关联，避免 N+1
    assignments = (await session.scalars(select(RolePermission))).all()
    perm_ids = {p.id: p.code for p in (await session.scalars(select(Permission))).all()}
    code_map: dict[int, list[str]] = {}
    for a in assignments:
        code = perm_ids.get(a.permission_id)
        if code:
            code_map.setdefault(a.role_id, []).append(code)
    return [_role_out(r, code_map.get(r.id, [])) for r in roles]


async def create_role(session: AsyncSession, payload: RoleCreate) -> dict:
    exists = await session.scalar(select(Role.id).where(Role.code == payload.code))
    if exists:
        raise ConflictError(f"角色编码已存在: {payload.code}")
    role = Role(code=payload.code, name=payload.name, description=payload.description)
    session.add(role)
    await session.commit()
    return _role_out(role, [])


async def update_role(session: AsyncSession, role_id: int, payload: RoleUpdate) -> dict:
    role = await get_role_or_404(session, role_id)
    if payload.name is not None:
        role.name = payload.name
    if payload.description is not None:
        role.description = payload.description
    await session.commit()
    return _role_out(role, await _permission_codes_of(session, role_id))


async def update_role_permissions(
    session: AsyncSession, role_id: int, codes: list[PermissionCode]
) -> list[str]:
    """全量替换角色的权限集合，返回最终权限码列表。"""
    role = await get_role_or_404(session, role_id)
    values = [c.value for c in codes]
    permissions = (
        await session.scalars(select(Permission).where(Permission.code.in_(values)))
    ).all()

    await session.execute(delete(RolePermission).where(RolePermission.role_id == role.id))
    for p in permissions:
        session.add(RolePermission(role_id=role.id, permission_id=p.id))
    await session.commit()
    return sorted(p.code for p in permissions)
