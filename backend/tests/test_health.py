"""健康检查、request_id 中间件与测试库连通性测试。"""

from __future__ import annotations

from sqlalchemy import text


async def test_health_returns_ok(client):
    resp = await client.get("/api/v1/health")
    body = resp.json()
    assert resp.status_code == 200
    assert body["code"] == 0
    assert body["data"] == {"db": "ok", "redis": "ok"}


async def test_request_id_echoed(client):
    resp = await client.get("/api/v1/health", headers={"X-Request-ID": "req-123"})
    assert resp.headers["X-Request-ID"] == "req-123"


async def test_db_round_trip(db_session):
    """确认测试连的是独立的 erp_test 库，而非开发库。"""
    result = await db_session.execute(text("SELECT DATABASE()"))
    assert result.scalar() == "erp_test"
