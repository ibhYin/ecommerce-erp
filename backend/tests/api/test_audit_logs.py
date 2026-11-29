"""操作日志测试：写接口成功落审计、失败不落、读取要权限。"""

from __future__ import annotations

from sqlalchemy import func, select

from app.models.system import AuditLog


async def test_audit_log_written(admin_client, admin_user, db_session):
    resp = await admin_client.post(
        "/api/v1/roles",
        json={"code": "aud-role", "name": "审计角色", "description": "测试审计"},
    )
    assert resp.status_code == 201
    role_id = resp.json()["data"]["id"]

    resp = await admin_client.put(
        f"/api/v1/roles/{role_id}/permissions",
        json={"permission_codes": ["shop:read"]},
    )
    assert resp.status_code == 200
    request_id = resp.headers["X-Request-ID"]

    rows = (
        await db_session.scalars(
            select(AuditLog).where(
                AuditLog.action == "role:update",
                AuditLog.resource_type == "role",
                AuditLog.resource_id == str(role_id),
            )
        )
    ).all()
    assert len(rows) == 1
    row = rows[0]
    assert row.user_id == admin_user["user"]["id"]
    assert row.username == "admin"
    assert row.request_id == request_id
    assert row.method == "PUT"
    assert row.path == f"/api/v1/roles/{role_id}/permissions"


async def test_failed_action_not_logged_as_success(cs_client, db_session):
    before = await db_session.scalar(
        select(func.count()).select_from(AuditLog).where(AuditLog.action == "user:create")
    )
    resp = await cs_client.post(
        "/api/v1/users",
        json={"username": "ghost02", "password": "pass123456"},
    )
    assert resp.status_code == 403

    after = await db_session.scalar(
        select(func.count()).select_from(AuditLog).where(AuditLog.action == "user:create")
    )
    assert after == before, "被 403 拒绝的请求不应产生成功审计"


async def test_audit_log_read_requires_permission(warehouse_client, client):
    resp = await warehouse_client.get("/api/v1/audit-logs")
    assert resp.status_code == 403

    resp = await client.get("/api/v1/audit-logs")
    assert resp.status_code == 401
