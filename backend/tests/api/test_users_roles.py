"""用户与角色管理接口测试。"""

from __future__ import annotations

from tests.helpers import login


async def _role_map(admin_client) -> dict[str, int]:
    resp = await admin_client.get("/api/v1/roles")
    assert resp.status_code == 200
    return {r["code"]: r["id"] for r in resp.json()["data"]}


async def test_no_permission_returns_403(cs_client):
    resp = await cs_client.post(
        "/api/v1/users",
        json={"username": "ghost01", "password": "pass123456", "real_name": "无权限人"},
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == 403


async def test_admin_creates_user_with_roles(admin_client):
    roles = await _role_map(admin_client)
    resp = await admin_client.post(
        "/api/v1/users",
        json={
            "username": "op01",
            "password": "pass123456",
            "real_name": "操作员",
            "role_ids": [roles["warehouse"]],
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()["data"]
    assert data["username"] == "op01"
    assert data["role_ids"] == [roles["warehouse"]]

    detail = await admin_client.get(f"/api/v1/users/{data['id']}")
    assert detail.status_code == 200
    assert detail.json()["data"]["username"] == "op01"


async def test_assign_permissions_to_role_takes_effect(admin_client, client):
    # 新建角色并只授予 user:read，其用户应能访问 GET /users
    resp = await admin_client.post(
        "/api/v1/roles",
        json={"code": "role-readonly", "name": "只读角色", "description": "测试用"},
    )
    assert resp.status_code == 201, resp.text
    role_id = resp.json()["data"]["id"]

    resp = await admin_client.put(
        f"/api/v1/roles/{role_id}/permissions",
        json={"permission_codes": ["user:read"]},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["permission_codes"] == ["user:read"]

    resp = await admin_client.post(
        "/api/v1/users",
        json={"username": "ro01", "password": "pass123456", "role_ids": [role_id]},
    )
    assert resp.status_code == 201

    data = await login(client, "ro01", "pass123456")
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    resp = await client.get("/api/v1/users", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["data"]["total"] >= 4

    # 未登录仍 401
    resp = await client.get("/api/v1/users")
    assert resp.status_code == 401


async def test_duplicate_username_returns_409(admin_client):
    body = {"username": "dup01", "password": "pass123456"}
    resp = await admin_client.post("/api/v1/users", json=body)
    assert resp.status_code == 201
    resp = await admin_client.post("/api/v1/users", json=body)
    assert resp.status_code == 409
    assert resp.json()["code"] == 409


async def test_update_password_then_login_with_new_one(admin_client):
    resp = await admin_client.post(
        "/api/v1/users", json={"username": "pw01", "password": "old123456"}
    )
    user_id = resp.json()["data"]["id"]

    resp = await admin_client.put(
        f"/api/v1/users/{user_id}/password", json={"new_password": "new123456"}
    )
    assert resp.status_code == 200

    old_login = await admin_client.post(
        "/api/v1/auth/login", json={"username": "pw01", "password": "old123456"}
    )
    assert old_login.status_code == 401

    new_login = await admin_client.post(
        "/api/v1/auth/login", json={"username": "pw01", "password": "new123456"}
    )
    assert new_login.status_code == 200
