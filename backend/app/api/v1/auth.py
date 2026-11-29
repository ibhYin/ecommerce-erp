"""认证接口：登录、刷新、登出、当前用户。"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_db
from app.core.exceptions import AuthError
from app.core.request_id import get_request_id
from app.core.response import ApiResponse, ok
from app.core.security import decode_token
from app.models.system import User
from app.schemas.auth import LoginRequest, LoginResponse, RefreshRequest
from app.services.audit_service import record_audit
from app.services.auth_service import authenticate, build_login_data, get_user_permissions

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login", response_model=ApiResponse[LoginResponse])
async def login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    user = await authenticate(session, payload.username, payload.password)
    user.last_login_at = datetime.now(timezone.utc)
    await session.commit()
    data = await build_login_data(session, user)
    client = request.client
    await record_audit(
        user_id=user.id,
        username=user.username,
        action="auth:login",
        resource_type="auth",
        request_id=get_request_id(),
        method=request.method,
        path=request.url.path,
        client_ip=client.host if client else None,
        status_code=200,
    )
    return ok(data, message="登录成功")


@router.post("/refresh", response_model=ApiResponse[LoginResponse])
async def refresh(payload: RefreshRequest, session: AsyncSession = Depends(get_db)):
    token_payload = decode_token(payload.refresh_token)
    if token_payload.get("type") != "refresh":
        raise AuthError("令牌类型错误")
    user = await session.get(User, int(token_payload["sub"]))
    if user is None or not user.is_active:
        raise AuthError("账号不存在或已停用")
    return ok(await build_login_data(session, user))


@router.get("/me")
async def me(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    permissions = sorted(await get_user_permissions(session, user.id))
    return ok(
        {
            "user": {
                "id": user.id,
                "username": user.username,
                "real_name": user.real_name,
            },
            "permissions": permissions,
        }
    )


@router.post("/logout")
async def logout(request: Request, user: User = Depends(get_current_user)):
    # 无状态 JWT：登出即客户端丢弃令牌，服务端不维护黑名单
    client = request.client
    await record_audit(
        user_id=user.id,
        username=user.username,
        action="auth:logout",
        resource_type="auth",
        request_id=get_request_id(),
        method=request.method,
        path=request.url.path,
        client_ip=client.host if client else None,
        status_code=200,
    )
    return ok(None, message="登出成功")
