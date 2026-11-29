"""密码哈希与 JWT 测试。"""

from __future__ import annotations

from datetime import timedelta

import pytest

from app.core.exceptions import AuthError
from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_hash_and_verify_password():
    hashed = hash_password("admin123456")
    assert hashed != "admin123456"
    assert verify_password("admin123456", hashed) is True


def test_verify_wrong_password():
    hashed = hash_password("admin123456")
    assert verify_password("wrong", hashed) is False


def test_expired_token_rejected():
    token = create_access_token(1, expires_delta=timedelta(seconds=-10))
    with pytest.raises(AuthError):
        decode_token(token)


def test_token_sub_is_string():
    payload = decode_token(create_access_token(1))
    assert payload["sub"] == "1"
