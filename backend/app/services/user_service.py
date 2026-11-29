"""用户服务：增改查、分配角色、改密码。"""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import hash_password
from app.models.system import Role, User, UserRole
from app.schemas.system import UserCreate, UserRolesUpdate, UserUpdate


async def _role_ids_of(session: AsyncSession, user_id: int) -> list[int]:
    return list(
        await session.scalars(
            select(UserRole.role_id).where(UserRole.user_id == user_id).order_by(UserRole.role_id)
        )
    )


async def _validate_role_ids(session: AsyncSession, role_ids: list[int]) -> None:
    found = set(await session.scalars(select(Role.id).where(Role.id.in_(role_ids))))
    missing = set(role_ids) - found
    if missing:
        raise NotFoundError(f"角色不存在: {sorted(missing)}")


def _user_out(user: User, role_ids: list[int]) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "real_name": user.real_name,
        "phone": user.phone,
        "is_active": user.is_active,
        "role_ids": role_ids,
    }


async def list_users(
    session: AsyncSession, page: int, page_size: int, keyword: str | None = None
) -> dict:
    count_stmt = select(func.count()).select_from(User)
    rows_stmt = select(User).order_by(User.id)
    if keyword:
        like = f"%{keyword}%"
        count_stmt = count_stmt.where(User.username.like(like))
        rows_stmt = rows_stmt.where(User.username.like(like))

    total = await session.scalar(count_stmt)
    users = (await session.scalars(rows_stmt.offset((page - 1) * page_size).limit(page_size))).all()
    # 一次查出本页所有用户的角色关联，避免 N+1
    assignments = (
        await session.scalars(select(UserRole).where(UserRole.user_id.in_([u.id for u in users])))
    ).all()
    role_map: dict[int, list[int]] = {}
    for a in assignments:
        role_map.setdefault(a.user_id, []).append(a.role_id)
    return {
        "items": [_user_out(u, sorted(role_map.get(u.id, []))) for u in users],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


async def get_user_detail(session: AsyncSession, user_id: int) -> dict:
    user = await get_user_or_404(session, user_id)
    return _user_out(user, await _role_ids_of(session, user_id))


async def get_user_or_404(session: AsyncSession, user_id: int) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise NotFoundError(f"用户不存在: {user_id}")
    return user


async def create_user(session: AsyncSession, payload: UserCreate) -> dict:
    exists = await session.scalar(select(User.id).where(User.username == payload.username))
    if exists:
        raise ConflictError(f"用户名已存在: {payload.username}")
    await _validate_role_ids(session, payload.role_ids)

    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        real_name=payload.real_name,
        phone=payload.phone,
    )
    session.add(user)
    await session.flush()
    for role_id in payload.role_ids:
        session.add(UserRole(user_id=user.id, role_id=role_id))
    await session.commit()
    return _user_out(user, await _role_ids_of(session, user.id))


async def update_user(session: AsyncSession, user_id: int, payload: UserUpdate) -> dict:
    user = await get_user_or_404(session, user_id)
    if payload.real_name is not None:
        user.real_name = payload.real_name
    if payload.phone is not None:
        user.phone = payload.phone
    if payload.is_active is not None:
        user.is_active = payload.is_active
    await session.commit()
    return _user_out(user, await _role_ids_of(session, user_id))


async def update_user_roles(session: AsyncSession, user_id: int, payload: UserRolesUpdate) -> dict:
    user = await get_user_or_404(session, user_id)
    await _validate_role_ids(session, payload.role_ids)
    await session.execute(delete(UserRole).where(UserRole.user_id == user_id))
    for role_id in payload.role_ids:
        session.add(UserRole(user_id=user_id, role_id=role_id))
    await session.commit()
    return _user_out(user, sorted(payload.role_ids))


async def update_password(session: AsyncSession, user_id: int, new_password: str) -> None:
    user = await get_user_or_404(session, user_id)
    user.password_hash = hash_password(new_password)
    await session.commit()
