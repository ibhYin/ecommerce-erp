"""售后退货单接口测试。"""

from __future__ import annotations

from tests.helpers import (
    create_sales_order,
    get_inventory,
    get_sales_order,
)


async def _shipped_order(admin_client, shop, warehouse, sku, seed_stock, qty: int = 5) -> int:
    """铺库存 → 下单 → 审核 → 发货，返回 so_id。"""
    await seed_stock(sku.id, warehouse.id, qty)
    so_id = await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, qty)])
    await admin_client.post(f"/api/v1/sales-orders/{so_id}/audit")
    await admin_client.post(
        f"/api/v1/sales-orders/{so_id}/ship",
        json={"logistics_company": "顺丰", "tracking_no": "SF-RT-TEST"},
    )
    return so_id


async def _first_item(admin_client, so_id: int) -> dict:
    so = await get_sales_order(admin_client, so_id)
    return so["items"][0]


async def _create_return(
    admin_client, so_id: int, item_id: int, qty: int, reason: str = "质量问题"
):
    return await admin_client.post(
        "/api/v1/return-orders",
        json={
            "sales_order_id": so_id,
            "reason": reason,
            "items": [{"sales_order_item_id": item_id, "qty": qty}],
        },
    )


async def test_return_receive_restores_stock(
    admin_client, db_session, shop, warehouse, sku, seed_stock
):
    so_id = await _shipped_order(admin_client, shop, warehouse, sku, seed_stock)
    item = await _first_item(admin_client, so_id)

    resp = await _create_return(admin_client, so_id, item["id"], 2)
    assert resp.status_code == 201, resp.text
    rt = resp.json()["data"]
    assert rt["rt_no"].startswith("RT")

    await admin_client.post(f"/api/v1/return-orders/{rt['id']}/approve")
    resp = await admin_client.post(f"/api/v1/return-orders/{rt['id']}/receive")
    assert resp.status_code == 200, resp.text

    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (2, 0)  # 发货扣到 (0,0)，退货回补 2

    resp = await admin_client.post(f"/api/v1/return-orders/{rt['id']}/refund")
    assert resp.status_code == 200
    detail = await admin_client.get(f"/api/v1/return-orders/{rt['id']}")
    assert detail.json()["data"]["status"] == "refunded"


async def test_return_qty_exceeds_orderable_rejected(
    admin_client, db_session, shop, warehouse, sku, seed_stock
):
    """退货数量超过可退数量：409，库存不变（审查重点 3）。"""
    so_id = await _shipped_order(admin_client, shop, warehouse, sku, seed_stock, qty=2)
    item = await _first_item(admin_client, so_id)

    resp = await _create_return(admin_client, so_id, item["id"], 3)
    assert resp.status_code == 409
    assert resp.json()["code"] == 409

    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (0, 0)  # 发货后本来就没货，回补未发生


async def test_return_reject_leaves_stock_untouched(
    admin_client, db_session, shop, warehouse, sku, seed_stock
):
    so_id = await _shipped_order(admin_client, shop, warehouse, sku, seed_stock)
    item = await _first_item(admin_client, so_id)

    resp = await _create_return(admin_client, so_id, item["id"], 1)
    rt_id = resp.json()["data"]["id"]
    await admin_client.post(f"/api/v1/return-orders/{rt_id}/approve")

    resp = await admin_client.post(
        f"/api/v1/return-orders/{rt_id}/reject", json={"reason": "证据不足"}
    )
    assert resp.status_code == 200, resp.text

    detail = await admin_client.get(f"/api/v1/return-orders/{rt_id}")
    assert detail.json()["data"]["status"] == "rejected"
    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (0, 0)  # 发货后是 (0,0)，驳回不回补


async def test_return_illegal_transition_returns_409(
    admin_client, db_session, shop, warehouse, sku, seed_stock
):
    """applied 状态直接收货：409。"""
    so_id = await _shipped_order(admin_client, shop, warehouse, sku, seed_stock)
    item = await _first_item(admin_client, so_id)
    resp = await _create_return(admin_client, so_id, item["id"], 1)
    rt_id = resp.json()["data"]["id"]

    resp = await admin_client.post(f"/api/v1/return-orders/{rt_id}/receive")
    assert resp.status_code == 409
    assert resp.json()["code"] == 409


async def test_return_of_cancelled_order_returns_409(
    admin_client, db_session, shop, warehouse, sku, seed_stock
):
    """已取消的订单不能发起退货：409。"""
    await seed_stock(sku.id, warehouse.id, 5)
    so_id = await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 1)])
    await admin_client.post(f"/api/v1/sales-orders/{so_id}/cancel", json={"reason": "测试取消"})
    item = await _first_item(admin_client, so_id)

    resp = await _create_return(admin_client, so_id, item["id"], 1)
    assert resp.status_code == 409
    assert resp.json()["code"] == 409


async def test_return_qty_accumulates_across_orders(
    admin_client, db_session, shop, warehouse, sku, seed_stock
):
    """分两次退货：第二次不能超过剩余可退数量。"""
    so_id = await _shipped_order(admin_client, shop, warehouse, sku, seed_stock, qty=4)
    item = await _first_item(admin_client, so_id)

    resp = await _create_return(admin_client, so_id, item["id"], 2)
    rt1 = resp.json()["data"]["id"]
    await admin_client.post(f"/api/v1/return-orders/{rt1}/approve")
    await admin_client.post(f"/api/v1/return-orders/{rt1}/receive")

    resp = await _create_return(admin_client, so_id, item["id"], 3)
    assert resp.status_code == 409  # 只剩 2 可退

    resp = await _create_return(admin_client, so_id, item["id"], 2)
    assert resp.status_code == 201, resp.text
