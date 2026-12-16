"""销售订单并发测试：同单并发审核、并发锁库防超卖、并发幂等下单。"""

from __future__ import annotations

import asyncio

from sqlalchemy import func, select

from app.models.sales import SalesOrder
from tests.helpers import (
    create_sales_order,
    get_inventory,
    sales_order_payload,
)


async def test_concurrent_audit_same_order_locks_once(
    admin_client, sku, warehouse, shop, seed_stock
):
    await seed_stock(sku.id, warehouse.id, 5)
    so_id = await create_sales_order(
        admin_client, shop.id, warehouse.id, [(sku.id, 1)], key="k-same"
    )

    resps = await asyncio.gather(
        *(admin_client.post(f"/api/v1/sales-orders/{so_id}/audit") for _ in range(10))
    )

    assert sum(r.status_code == 200 for r in resps) == 1
    assert sum(r.json()["code"] == 409 for r in resps) == 9
    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (4, 1)  # 只锁了一份


async def test_concurrent_audit_no_oversell(admin_client, sku, warehouse, shop, seed_stock):
    await seed_stock(sku.id, warehouse.id, 10)
    so_ids = [
        await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 1)], key=f"k-{i}")
        for i in range(50)
    ]

    resps = await asyncio.gather(
        *(admin_client.post(f"/api/v1/sales-orders/{i}/audit") for i in so_ids)
    )

    assert sum(r.status_code == 200 for r in resps) == 10
    assert sum(r.json()["code"] == 409 for r in resps) == 40
    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (0, 10)


async def test_concurrent_same_idempotency_key_creates_one_order(
    admin_client, db_session, sku, warehouse, shop
):
    headers = {"Idempotency-Key": "same-key-001"}
    payload = sales_order_payload(shop.id, warehouse.id, [(sku.id, 1)])

    resps = await asyncio.gather(
        *(
            admin_client.post("/api/v1/sales-orders", json=payload, headers=headers)
            for _ in range(20)
        )
    )

    assert all(r.status_code == 201 for r in resps)
    assert len({r.json()["data"]["so_no"] for r in resps}) == 1
    assert (await db_session.scalar(select(func.count()).select_from(SalesOrder))) == 1
