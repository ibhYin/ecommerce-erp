"""认证接口测试：登录、刷新、登出、当前用户。"""

from __future__ import annotations

from datetime import timedelta

from app.core.config import settings
from app.core.security import create_access_token


async def test_login_success(client):
    resp = await client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": settings.seed_admin_password},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["access_token"]
    assert data["refresh_token"]
    assert isinstance(data["permissions"], list)
    assert "sales_order:audit" in data["permissions"], "admin 应拥有全部权限码"
    assert data["user"]["username"] == "admin"


async def test_login_wrong_password(client):
    resp = await client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "nope-wrong"}
    )
    assert resp.status_code == 401
    assert resp.json()["code"] == 401


async def test_expired_token_rejected(client):
    token = create_access_token(1, expires_delta=timedelta(seconds=-10))
    resp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


async def test_refresh_returns_new_tokens(client):
    login = await client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": settings.seed_admin_password},
    )
    refresh_token = login.json()["data"]["refresh_token"]

    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert resp.status_code == 200
    new_access = resp.json()["data"]["access_token"]
    assert new_access

    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_access}"})
    assert me.status_code == 200
    assert me.json()["data"]["user"]["username"] == "admin"


async def test_logout_ok(client):
    login = await client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": settings.seed_admin_password},
    )
    headers = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}
    resp = await client.post("/api/v1/auth/logout", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["code"] == 0
