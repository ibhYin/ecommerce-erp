"""认证服务：登录校验、权限查询、登录响应组装。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthError
from app.core.security import create_access_token, create_refresh_token, verify_password
from app.models.system import Permission, RolePermission, User, UserRole
from app.schemas.auth import LoginResponse, UserInfo


async def authenticate(session: AsyncSession, username: str, password: str) -> User:
    """校验用户名密码；失败抛 AuthError（401）。"""
    user = (await session.scalars(select(User).where(User.username == username))).first()
    if user is None or not verify_password(password, user.password_hash):
        raise AuthError("用户名或密码错误")
    if not user.is_active:
        raise AuthError("账号已停用")
    return user


async def get_user_permissions(session: AsyncSession, user_id: int) -> set[str]:
    """用户权限码集合：user -> user_role -> role_permission -> permission。"""
    return set(
        await session.scalars(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .join(UserRole, UserRole.role_id == RolePermission.role_id)
            .where(UserRole.user_id == user_id)
        )
    )


async def build_login_data(session: AsyncSession, user: User) -> LoginResponse:
    """签发双令牌并组装登录响应。"""
    permissions = sorted(await get_user_permissions(session, user.id))
    return LoginResponse(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
        user=UserInfo(id=user.id, username=user.username, real_name=user.real_name),
        permissions=permissions,
    )
