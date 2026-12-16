"""模拟平台与平台拉单测试。

任务 5.2 的四个接口测试在本文件；任务 5.3 的拉单测试追加在本文件后半。
"""

from __future__ import annotations

import pytest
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


# ---- 任务 5.3：拉单服务测试（直接调函数，不启动 Celery worker）----

from app.models.platform import PlatformOrderRaw  # noqa: E402
from app.models.sales import SalesOrder  # noqa: E402
from app.services.platform_sync_service import (  # noqa: E402
    process_platform_orders,
    run_pull_platform_orders,
)
from tests.helpers import (  # noqa: E402
    count_mock_orders_with_status,
    count_raw_with_no,
    count_rows,
    count_sales_orders_with_platform_no,
    generate_mock_orders,
    patch_ack_to_raise,
    patch_import_to_fail_on,
    platform_payload,
)


async def test_pull_same_platform_order_twice_creates_one(db_session, shop, sku):
    nos = await generate_mock_orders(db_session, shop.id, 2, sku.id)
    orders = [platform_payload(shop.id, sku.id, no) for no in nos]

    # 没铺库存：订单会创建但停留在 pending（去重逻辑与库存无关）
    result1 = process_platform_orders(shop.id, orders)
    assert result1.pending == 2

    result2 = process_platform_orders(shop.id, orders)
    assert result2.imported == 0
    assert result2.deduped == 2
    assert await count_rows(db_session, SalesOrder) == 2


async def test_platform_order_insufficient_stock_stays_pending(db_session, shop, sku):
    """库存不足：订单留 pending，原始记录 error_msg 含「库存不足」。"""
    nos = await generate_mock_orders(db_session, shop.id, 1, sku.id)
    orders = [platform_payload(shop.id, sku.id, no) for no in nos]

    result = process_platform_orders(shop.id, orders)
    assert result.pending == 1

    raw = (
        await db_session.scalars(
            select(PlatformOrderRaw).where(PlatformOrderRaw.platform_order_no == nos[0])
        )
    ).one()
    assert raw.status == "imported"
    assert raw.error_msg is not None and "库存不足" in raw.error_msg
    so = (
        await db_session.scalars(select(SalesOrder).where(SalesOrder.platform_order_no == nos[0]))
    ).one()
    assert so.status == "pending"


async def test_pull_unknown_sku_marks_failed(db_session, shop):
    """SKU 不存在：原始记录标 failed，不建订单。"""
    nos = await generate_mock_orders(db_session, shop.id, 1, sku_id=999999)
    orders = [platform_payload(shop.id, 999999, no) for no in nos]

    result = process_platform_orders(shop.id, orders)
    assert result.failed == 1
    assert await count_raw_with_no(db_session, nos[0]) == 1
    assert await count_sales_orders_with_platform_no(db_session, nos[0]) == 0


async def test_retry_after_restock_audits_order(admin_client, db_session, shop, sku):
    """库存不足 → 补货 → 人工重试 → 订单变已审核。"""
    nos = await generate_mock_orders(db_session, shop.id, 1, sku.id)
    orders = [platform_payload(shop.id, sku.id, no) for no in nos]
    process_platform_orders(shop.id, orders)

    raw = (
        await db_session.scalars(
            select(PlatformOrderRaw).where(PlatformOrderRaw.platform_order_no == nos[0])
        )
    ).one()

    resp = await admin_client.post(f"/api/v1/platform-orders/{raw.id}/retry")
    assert resp.status_code == 409  # 没补货时重试：库存不足 409

    # 补货（走采购入库）
    resp = await admin_client.get("/api/v1/suppliers")
    supplier_id = resp.json()["data"]["items"][0]["id"]
    resp = await admin_client.get("/api/v1/warehouses")
    warehouse_id = resp.json()["data"]["items"][0]["id"]
    resp = await admin_client.post(
        "/api/v1/purchase-orders",
        json={
            "supplier_id": supplier_id,
            "warehouse_id": warehouse_id,
            "items": [{"sku_id": sku.id, "qty": 50}],
        },
    )
    po_id = resp.json()["data"]["id"]
    item_id = resp.json()["data"]["items"][0]["id"]
    await admin_client.post(f"/api/v1/purchase-orders/{po_id}/submit")
    await admin_client.post(f"/api/v1/purchase-orders/{po_id}/approve")
    await admin_client.post(
        f"/api/v1/purchase-orders/{po_id}/receipts",
        json={"items": [{"purchase_order_item_id": item_id, "qty": 50}]},
    )

    resp = await admin_client.post(f"/api/v1/platform-orders/{raw.id}/retry")
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["status"] == "audited"

    await db_session.rollback()  # 重试接口在独立会话提交，需重开快照才能看到
    so = (
        await db_session.scalars(select(SalesOrder).where(SalesOrder.platform_order_no == nos[0]))
    ).one()
    assert so.status == "audited"


async def test_pull_failure_mid_batch_rolls_back_single_order(
    db_session, shop, sku, warehouse, seed_stock
):
    """审查重点 5：单张导入失败零痕迹，重跑补齐无重复。"""
    await seed_stock(sku.id, warehouse.id, 100)
    platform_nos = await generate_mock_orders(db_session, shop.id, 3, sku.id)
    orders = [platform_payload(shop.id, sku.id, no) for no in platform_nos]

    with patch_import_to_fail_on(platform_nos[1]):
        result = process_platform_orders(shop.id, orders)

    await db_session.rollback()  # 拉单服务在独立会话提交，重开快照再计数
    assert result.imported == 2 and len(result.errors) == 1
    assert await count_raw_with_no(db_session, platform_nos[1]) == 0  # 第 2 单零痕迹
    assert await count_sales_orders_with_platform_no(db_session, platform_nos[1]) == 0
    assert await count_rows(db_session, PlatformOrderRaw) == 2
    assert await count_rows(db_session, SalesOrder) == 2

    result = process_platform_orders(shop.id, orders)  # 重跑：3 单齐全，无重复

    await db_session.rollback()
    assert result.imported == 1 and result.deduped == 2
    assert await count_rows(db_session, PlatformOrderRaw) == 3
    assert await count_rows(db_session, SalesOrder) == 3


async def test_pull_task_retry_leaves_no_partial_data(db_session, shop, sku, warehouse, seed_stock):
    """审查重点 5：ack 失败整批抛出，重跑时已入库的单幂等去重后补 ack。"""
    await seed_stock(sku.id, warehouse.id, 100)
    await generate_mock_orders(db_session, shop.id, 3, sku.id)

    with patch_ack_to_raise():
        with pytest.raises(RuntimeError):
            run_pull_platform_orders()

    result = run_pull_platform_orders()  # 未确认的 3 单被重新拉到，幂等去重后补 ack

    await db_session.rollback()  # 拉单服务在独立会话提交，重开快照再计数
    assert result[shop.code].pulled == 3
    assert result[shop.code].deduped == 3
    assert await count_rows(db_session, PlatformOrderRaw) == 3
    assert await count_rows(db_session, SalesOrder) == 3
    assert await count_mock_orders_with_status(db_session, "delivered") == 3
