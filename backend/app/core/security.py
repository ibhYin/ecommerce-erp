"""密码哈希（bcrypt）与 JWT 签发校验（PyJWT）。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import settings
from app.core.exceptions import AuthError

_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=settings.bcrypt_rounds_effective)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        # 哈希格式非法时视为不匹配
        return False


def _encode(payload: dict[str, Any]) -> str:
    return jwt.encode(payload, settings.jwt_secret_effective, algorithm=_ALGORITHM)


def _create_token(user_id: int, token_type: str, expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        # PyJWT 要求 sub 必须是字符串
        "sub": str(user_id),
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
    }
    return _encode(payload)


def create_access_token(user_id: int, expires_delta: timedelta | None = None) -> str:
    delta = expires_delta or timedelta(minutes=settings.jwt_access_expire_minutes)
    return _create_token(user_id, "access", delta)


def create_refresh_token(user_id: int) -> str:
    return _create_token(user_id, "refresh", timedelta(days=settings.jwt_refresh_expire_days))


def decode_token(token: str) -> dict[str, Any]:
    """校验并解码令牌；无效或过期抛 AuthError（401）。"""
    try:
        return jwt.decode(token, settings.jwt_secret_effective, algorithms=[_ALGORITHM])
    except jwt.ExpiredSignatureError as e:
        raise AuthError("令牌已过期") from e
    except jwt.InvalidTokenError as e:
        raise AuthError("令牌无效") from e
