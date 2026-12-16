"""采购单接口测试。"""

from __future__ import annotations

from tests.helpers import (
    create_purchase_order,
    get_inventory,
    get_purchase_order,
)


async def _flow_to_approved(admin_client, supplier, warehouse, sku, qty: int) -> int:
    """建单 → 提交 → 审批，返回 po_id。"""
    po_id = await create_purchase_order(admin_client, supplier.id, warehouse.id, [(sku.id, qty)])
    resp = await admin_client.post(f"/api/v1/purchase-orders/{po_id}/submit")
    assert resp.status_code == 200, resp.text
    resp = await admin_client.post(f"/api/v1/purchase-orders/{po_id}/approve")
    assert resp.status_code == 200, resp.text
    return po_id


async def _receipt(admin_client, po_id: int, item_id: int, qty: int):
    return await admin_client.post(
        f"/api/v1/purchase-orders/{po_id}/receipts",
        json={"items": [{"purchase_order_item_id": item_id, "qty": qty}]},
    )


async def test_create_submit_approve_flow(admin_client, supplier, warehouse, sku):
    # 显式单价：总额 = 10 × 10.00
    po_id = await create_purchase_order(
        admin_client, supplier.id, warehouse.id, [(sku.id, 10, "10.00")]
    )
    po = await get_purchase_order(admin_client, po_id)
    assert po["status"] == "draft"
    assert po["po_no"].startswith("PO")
    assert po["items"][0]["sku_code"] == sku.sku_code  # 行上有 SKU 快照
    assert po["total_amount"] == "100.0000"

    resp = await admin_client.post(f"/api/v1/purchase-orders/{po_id}/submit")
    assert resp.status_code == 200
    assert (await get_purchase_order(admin_client, po_id))["status"] == "submitted"

    resp = await admin_client.post(f"/api/v1/purchase-orders/{po_id}/approve")
    assert resp.status_code == 200
    assert (await get_purchase_order(admin_client, po_id))["status"] == "approved"


async def test_create_price_defaults_to_cost_price(admin_client, supplier, warehouse, sku):
    """不传价格时缺省取 SKU 成本价（夹具 SKU 成本价为 0）。"""
    po_id = await create_purchase_order(admin_client, supplier.id, warehouse.id, [(sku.id, 10)])
    po = await get_purchase_order(admin_client, po_id)
    assert po["items"][0]["price"] == "0.0000"
    assert po["total_amount"] == "0.0000"


async def test_illegal_transition_returns_409(admin_client, supplier, warehouse, sku):
    """draft 直接审批：409，状态仍是 draft。"""
    po_id = await create_purchase_order(admin_client, supplier.id, warehouse.id, [(sku.id, 1)])
    resp = await admin_client.post(f"/api/v1/purchase-orders/{po_id}/approve")
    assert resp.status_code == 409
    assert resp.json()["code"] == 409
    assert (await get_purchase_order(admin_client, po_id))["status"] == "draft"


async def test_receipt_increases_inventory(admin_client, supplier, warehouse, sku):
    po_id = await _flow_to_approved(admin_client, supplier, warehouse, sku, 10)
    po = await get_purchase_order(admin_client, po_id)
    resp = await _receipt(admin_client, po_id, po["items"][0]["id"], 10)
    assert resp.status_code == 200, resp.text

    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert (inv["qty_available"], inv["qty_locked"]) == (10, 0)
    assert (await get_purchase_order(admin_client, po_id))["status"] == "completed"


async def test_partial_receipt_then_complete(admin_client, supplier, warehouse, sku):
    po_id = await _flow_to_approved(admin_client, supplier, warehouse, sku, 10)
    item_id = (await get_purchase_order(admin_client, po_id))["items"][0]["id"]

    resp = await _receipt(admin_client, po_id, item_id, 4)
    assert resp.status_code == 200, resp.text
    po = await get_purchase_order(admin_client, po_id)
    assert po["status"] == "partially_received"
    assert po["items"][0]["received_qty"] == 4
    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert inv["qty_available"] == 4

    resp = await _receipt(admin_client, po_id, item_id, 6)
    assert resp.status_code == 200, resp.text
    po = await get_purchase_order(admin_client, po_id)
    assert po["status"] == "completed"
    assert po["items"][0]["received_qty"] == 10
    inv = await get_inventory(admin_client, sku.id, warehouse.id)
    assert inv["qty_available"] == 10


async def test_receive_more_than_ordered_rejected(admin_client, supplier, warehouse, sku):
    """超采：409，库存不变（审查重点 3）——从未成功收货，库存行不应存在。"""
    po_id = await _flow_to_approved(admin_client, supplier, warehouse, sku, 5)
    item_id = (await get_purchase_order(admin_client, po_id))["items"][0]["id"]

    resp = await _receipt(admin_client, po_id, item_id, 6)
    assert resp.status_code == 409
    assert resp.json()["code"] == 409

    resp = await admin_client.get(
        "/api/v1/inventory", params={"sku_id": sku.id, "warehouse_id": warehouse.id}
    )
    assert resp.json()["data"]["items"] == []  # 整个事务回滚，无任何库存痕迹
    po = await get_purchase_order(admin_client, po_id)
    assert po["status"] == "approved"  # 单据状态也不变


async def test_cancel_after_receipt_returns_409(admin_client, supplier, warehouse, sku):
    po_id = await _flow_to_approved(admin_client, supplier, warehouse, sku, 5)
    item_id = (await get_purchase_order(admin_client, po_id))["items"][0]["id"]
    resp = await _receipt(admin_client, po_id, item_id, 5)
    assert resp.status_code == 200

    resp = await admin_client.post(f"/api/v1/purchase-orders/{po_id}/cancel")
    assert resp.status_code == 409
    assert (await get_purchase_order(admin_client, po_id))["status"] == "completed"


async def test_cancel_draft_releases_nothing(admin_client, supplier, warehouse, sku):
    """取消还没收货的单：合法流转，库存不动。"""
    po_id = await create_purchase_order(admin_client, supplier.id, warehouse.id, [(sku.id, 5)])
    resp = await admin_client.post(f"/api/v1/purchase-orders/{po_id}/cancel")
    assert resp.status_code == 200
    assert (await get_purchase_order(admin_client, po_id))["status"] == "cancelled"
    resp = await admin_client.get(
        "/api/v1/inventory", params={"sku_id": sku.id, "warehouse_id": warehouse.id}
    )
    assert resp.json()["data"]["items"] == []  # 从未入库，无库存行
