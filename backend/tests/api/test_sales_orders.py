"""销售订单接口测试：幂等下单、锁库、发货、取消。"""

from __future__ import annotations

from sqlalchemy import func, select

from app.models.sales import SalesOrder
from tests.helpers import (
    create_sales_order,
    get_inventory,
    get_sales_order,
    sales_order_payload,
)


async def _count_orders(db_session) -> int:
    return await db_session.scalar(select(func.count()).select_from(SalesOrder))


async def test_create_requires_idempotency_key(admin_client, shop, warehouse, sku):
    resp = await admin_client.post(
        "/api/v1/sales-orders", json=sales_order_payload(shop.id, warehouse.id, [(sku.id, 1)])
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == 400


async def test_idempotency_key_creates_one_order(admin_client, db_session, shop, warehouse, sku):
    headers = {"Idempotency-Key": "key-ok-001"}
    payload = sales_order_payload(shop.id, warehouse.id, [(sku.id, 2)])

    r1 = await admin_client.post("/api/v1/sales-orders", json=payload, headers=headers)
    r2 = await admin_client.post("/api/v1/sales-orders", json=payload, headers=headers)

    assert r1.status_code == 201, r1.text
    assert r2.status_code == 201, r2.text
    assert r1.json()["data"]["so_no"] == r2.json()["data"]["so_no"]
    assert await _count_orders(db_session) == 1


async def test_idempotency_key_different_body_returns_409(admin_client, shop, warehouse, sku):
    headers = {"Idempotency-Key": "key-conflict-001"}
    r1 = await admin_client.post(
        "/api/v1/sales-orders",
        json=sales_order_payload(shop.id, warehouse.id, [(sku.id, 1)]),
        headers=headers,
    )
    assert r1.status_code == 201

    r2 = await admin_client.post(
        "/api/v1/sales-orders",
        json=sales_order_payload(shop.id, warehouse.id, [(sku.id, 2)]),
        headers=headers,
    )
    assert r2.status_code == 409
    assert r2.json()["code"] == 409


async def test_audit_locks_stock(admin_client, shop, warehouse, sku, seed_stock):
    await seed_stock(sku.id, warehouse.id, 5)
    so_id = await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 2)])

    resp = await admin_client.post(f"/api/v1/sales-orders/{so_id}/audit")
    assert resp.status_code == 200, resp.text

    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (3, 2)
    assert (await get_sales_order(admin_client, so_id))["status"] == "audited"


async def test_audit_insufficient_stock_returns_409(admin_client, shop, warehouse, sku):
    so_id = await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 3)])

    resp = await admin_client.post(f"/api/v1/sales-orders/{so_id}/audit")
    assert resp.status_code == 409
    assert resp.json()["code"] == 409
    assert (await get_sales_order(admin_client, so_id))["status"] == "pending"


async def test_ship_deducts_locked(admin_client, shop, warehouse, sku, seed_stock):
    await seed_stock(sku.id, warehouse.id, 5)
    so_id = await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 3)])
    await admin_client.post(f"/api/v1/sales-orders/{so_id}/audit")

    resp = await admin_client.post(
        f"/api/v1/sales-orders/{so_id}/ship",
        json={"logistics_company": "顺丰", "tracking_no": "SF123456"},
    )
    assert resp.status_code == 200, resp.text

    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (2, 0)  # 可用不变，锁定清零
    so = await get_sales_order(admin_client, so_id)
    assert so["status"] == "shipped"
    assert so["logistics_company"] == "顺丰"
    assert so["tracking_no"] == "SF123456"


async def test_ship_twice_returns_409(admin_client, shop, warehouse, sku, seed_stock):
    """重复发货：409，库存不变（审查重点 3）。"""
    await seed_stock(sku.id, warehouse.id, 5)
    so_id = await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 1)])
    await admin_client.post(f"/api/v1/sales-orders/{so_id}/audit")
    resp = await admin_client.post(
        f"/api/v1/sales-orders/{so_id}/ship",
        json={"logistics_company": "顺丰", "tracking_no": "SF001"},
    )
    assert resp.status_code == 200

    resp = await admin_client.post(
        f"/api/v1/sales-orders/{so_id}/ship",
        json={"logistics_company": "顺丰", "tracking_no": "SF002"},
    )
    assert resp.status_code == 409
    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (4, 0)  # 只扣过一次


async def test_cancel_releases_stock(admin_client, shop, warehouse, sku, seed_stock):
    await seed_stock(sku.id, warehouse.id, 5)
    so_id = await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 2)])
    await admin_client.post(f"/api/v1/sales-orders/{so_id}/audit")
    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (3, 2)

    resp = await admin_client.post(
        f"/api/v1/sales-orders/{so_id}/cancel", json={"reason": "客户取消"}
    )
    assert resp.status_code == 200, resp.text

    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (5, 0)
    assert (await get_sales_order(admin_client, so_id))["status"] == "cancelled"


async def test_cancel_shipped_order_returns_409(admin_client, shop, warehouse, sku, seed_stock):
    """取消已发货的订单：409（审查重点 3）。"""
    await seed_stock(sku.id, warehouse.id, 5)
    so_id = await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 1)])
    await admin_client.post(f"/api/v1/sales-orders/{so_id}/audit")
    await admin_client.post(
        f"/api/v1/sales-orders/{so_id}/ship",
        json={"logistics_company": "顺丰", "tracking_no": "SF001"},
    )

    resp = await admin_client.post(
        f"/api/v1/sales-orders/{so_id}/cancel", json={"reason": "太晚了"}
    )
    assert resp.status_code == 409
    assert (await get_sales_order(admin_client, so_id))["status"] == "shipped"


async def test_invalid_quantity_rejected_no_side_effects(
    admin_client, db_session, shop, warehouse, sku, seed_stock
):
    """qty 为 0、负数、超大值：422，无任何单据与库存变动（审查重点 2）。"""
    await seed_stock(sku.id, warehouse.id, 5)
    for bad_qty in (0, -1, 10**9):
        resp = await admin_client.post(
            "/api/v1/sales-orders",
            json=sales_order_payload(shop.id, warehouse.id, [(sku.id, bad_qty)]),
            headers={"Idempotency-Key": f"bad-{bad_qty}"},
        )
        assert resp.status_code == 422, f"qty={bad_qty}"
        assert resp.json()["code"] == 422

    assert await _count_orders(db_session) == 0
    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (5, 0)


async def test_list_sales_orders_filters(admin_client, shop, warehouse, sku, seed_stock):
    await seed_stock(sku.id, warehouse.id, 5)
    so1 = await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 1)])
    so2 = await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 2)])
    await admin_client.post(f"/api/v1/sales-orders/{so1}/audit")

    resp = await admin_client.get("/api/v1/sales-orders", params={"status": "pending"})
    assert resp.json()["data"]["total"] == 1
    assert resp.json()["data"]["items"][0]["id"] == so2

    so_no = (await get_sales_order(admin_client, so1))["so_no"]
    resp = await admin_client.get("/api/v1/sales-orders", params={"so_no": so_no})
    assert resp.json()["data"]["total"] == 1

    resp = await admin_client.get("/api/v1/sales-orders", params={"shop_id": shop.id})
    assert resp.json()["data"]["total"] == 2
