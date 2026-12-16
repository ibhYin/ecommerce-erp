"""模拟平台与平台拉单测试。

任务 5.2 的四个接口测试在本文件；任务 5.3 的拉单测试追加在本文件后半。
"""

from __future__ import annotations

from sqlalchemy import select

from app.models.platform import MockPlatformOrder


async def test_mock_platform_requires_token(client, shop):
    """审查重点 4：无令牌/错令牌都不能碰模拟平台接口。"""
    resp = await client.get("/api/v1/mock/platform/orders")
    assert resp.status_code == 401

    resp = await client.post("/api/v1/mock/platform/orders/ack", json={"platform_order_nos": ["x"]})
    assert resp.status_code == 401

    resp = await client.get("/api/v1/mock/platform/orders", headers={"X-Shop-Token": "wrong-token"})
    assert resp.status_code == 401
    assert resp.json()["code"] == 401


async def test_generate_mock_orders(admin_client, shop, sku):
    resp = await admin_client.post(
        "/api/v1/mock/platform/orders/generate",
        json={"shop_id": shop.id, "count": 3},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert len(data["orders"]) == 3
    assert all(o["platform_order_no"] for o in data["orders"])


async def test_mock_orders_returns_only_new_and_does_not_change_status(
    admin_client, db_session, shop, sku
):
    gen = await admin_client.post(
        "/api/v1/mock/platform/orders/generate",
        json={"shop_id": shop.id, "count": 2},
    )
    nos = [o["platform_order_no"] for o in gen.json()["data"]["orders"]]

    token = shop.platform_shop_token
    headers = {"X-Shop-Token": token}

    resp1 = await admin_client.get("/api/v1/mock/platform/orders", headers=headers)
    assert resp1.status_code == 200
    assert len(resp1.json()["data"]["orders"]) == 2

    # GET 不改状态：库里仍是 new
    statuses = (
        await db_session.scalars(
            select(MockPlatformOrder.status).where(MockPlatformOrder.platform_order_no.in_(nos))
        )
    ).all()
    assert set(statuses) == {"new"}

    # ack 一张后，GET 只返回剩余 new
    resp = await admin_client.post(
        "/api/v1/mock/platform/orders/ack",
        json={"platform_order_nos": nos[:1]},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text

    resp2 = await admin_client.get("/api/v1/mock/platform/orders", headers=headers)
    remaining = [o["platform_order_no"] for o in resp2.json()["data"]["orders"]]
    assert remaining == nos[1:]


async def test_ack_marks_delivered(admin_client, db_session, shop, sku):
    gen = await admin_client.post(
        "/api/v1/mock/platform/orders/generate",
        json={"shop_id": shop.id, "count": 2},
    )
    nos = [o["platform_order_no"] for o in gen.json()["data"]["orders"]]
    headers = {"X-Shop-Token": shop.platform_shop_token}

    resp = await admin_client.post(
        "/api/v1/mock/platform/orders/ack",
        json={"platform_order_nos": nos},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text

    statuses = (
        await db_session.scalars(
            select(MockPlatformOrder.status).where(MockPlatformOrder.platform_order_no.in_(nos))
        )
    ).all()
    assert set(statuses) == {"delivered"}
