"""库存查询接口测试。"""

from __future__ import annotations

from app.models.enums import BizType
from app.services.inventory_service import InventoryService


async def test_list_inventory_joins_sku_and_warehouse(admin_client, sku, warehouse, seed_stock):
    await seed_stock(sku.id, warehouse.id, 5)
    resp = await admin_client.get("/api/v1/inventory")
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert len(items) == 1
    item = items[0]
    assert item["sku_code"] == sku.sku_code
    assert item["sku_name"] == sku.name
    assert item["warehouse_name"] == warehouse.name
    assert item["qty_available"] == 5
    assert item["qty_locked"] == 0


async def test_low_stock_filter(admin_client, spu, warehouse, seed_stock):
    resp = await admin_client.post(
        "/api/v1/skus",
        json={
            "spu_id": spu["id"],
            "sku_code": "SKU-LOW-0001",
            "name": "低库存品",
            "safe_stock": 10,
        },
    )
    low = resp.json()["data"]
    resp = await admin_client.post(
        "/api/v1/skus",
        json={"spu_id": spu["id"], "sku_code": "SKU-OK-0001", "name": "正常品"},
    )
    ok_sku = resp.json()["data"]
    await seed_stock(low["id"], warehouse.id, 5)
    await seed_stock(ok_sku["id"], warehouse.id, 5)

    resp = await admin_client.get("/api/v1/inventory", params={"low_stock": 1})
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert [i["sku_id"] for i in items] == [low["id"]]


async def test_list_txns_filters_by_biz_no(admin_client, db_session, sku, warehouse, seed_stock):
    await seed_stock(sku.id, warehouse.id, 5)  # biz_no 固定为 SEED-STOCK
    await InventoryService.lock(db_session, sku.id, warehouse.id, 3, BizType.SALES_LOCK, "T-FILTER")
    await db_session.commit()

    resp = await admin_client.get("/api/v1/inventory/txns", params={"biz_no": "T-FILTER"})
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["biz_no"] == "T-FILTER"
    assert items[0]["qty_available_change"] == -3
    assert items[0]["qty_available_after"] == 2
    assert items[0]["qty_locked_after"] == 3


async def test_inventory_requires_permission(client):
    resp = await client.get("/api/v1/inventory")
    assert resp.status_code == 401
    assert resp.json()["code"] == 401
