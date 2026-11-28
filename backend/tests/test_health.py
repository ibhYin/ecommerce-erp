"""健康检查与 request_id 中间件测试。"""

from __future__ import annotations


async def test_health_returns_ok(client):
    resp = await client.get("/api/v1/health")
    body = resp.json()
    assert resp.status_code == 200
    assert body["code"] == 0
    assert body["data"] == {"db": "ok", "redis": "ok"}


async def test_request_id_echoed(client):
    resp = await client.get("/api/v1/health", headers={"X-Request-ID": "req-123"})
    assert resp.headers["X-Request-ID"] == "req-123"
