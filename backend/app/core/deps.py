"""FastAPI 依赖：数据库会话、登录用户、权限校验、审计写入器。"""

from __future__ import annotations

from collections.abc import AsyncGenerator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthError, PermissionDeniedError
from app.core.request_id import get_request_id
from app.core.security import decode_token
from app.db.async_engine import AsyncSessionLocal
from app.models.system import User
from app.services.audit_service import record_audit
from app.services.auth_service import get_user_permissions

# auto_error=False：缺少凭据时返回 None，由 get_current_user 统一抛 401
_bearer_scheme = HTTPBearer(auto_error=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """每个请求一个会话，请求结束关闭。事务边界由 service 层决定。"""
    async with AsyncSessionLocal() as session:
        yield session


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    session: AsyncSession = Depends(get_db),
) -> User:
    """从 Authorization: Bearer <token> 解析当前用户；失败一律 401。"""
    if credentials is None:
        raise AuthError("未登录")
    payload = decode_token(credentials.credentials)
    if payload.get("type") != "access":
        raise AuthError("令牌类型错误")
    user = await session.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise AuthError("账号不存在或已停用")
    return user


def require_permission(code: str):
    """权限码校验依赖：无权限抛 PermissionDeniedError（403）。"""

    async def _checker(
        user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_db),
    ) -> User:
        permissions = await get_user_permissions(session, user.id)
        if code not in permissions:
            raise PermissionDeniedError(f"缺少权限: {code}")
        return user

    return _checker


class AuditWriter:
    """写接口的成功审计器：捕获请求上下文，用独立 session 落库。

    用法：`audit: AuditWriter = Depends(get_audit_writer)`，业务成功后
    `await audit.write("role:update", "role", role_id)`。action 用对应权限码。
    403/401 等失败路径到不了 endpoint，天然不会产生「成功」审计。
    """

    def __init__(self, request: Request, user: User):
        self._request = request
        self._user = user

    async def write(
        self, action: str, resource_type: str, resource_id: int | str | None = None
    ) -> None:
        client = self._request.client
        await record_audit(
            user_id=self._user.id,
            username=self._user.username,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id is not None else None,
            request_id=get_request_id(),
            method=self._request.method,
            path=self._request.url.path,
            client_ip=client.host if client else None,
            status_code=200,
        )


async def get_audit_writer(request: Request, user: User = Depends(get_current_user)) -> AuditWriter:
    return AuditWriter(request, user)
