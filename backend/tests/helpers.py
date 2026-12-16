"""测试辅助函数：接口调用与造数。命名以实施计划「文件结构」一节为准。"""

from __future__ import annotations


async def login(client, username: str, password: str) -> dict:
    """登录并返回 data 字段；内部断言成功。"""
    resp = await client.post(
        "/api/v1/auth/login", json={"username": username, "password": password}
    )
    assert resp.status_code == 200, f"登录失败: {resp.status_code} {resp.text}"
    return resp.json()["data"]


async def create_purchase_order(
    client, supplier_id: int, warehouse_id: int, items: list[tuple]
) -> int:
    """建采购单并返回 id。items 是 [(sku_id, qty)] 或 [(sku_id, qty, price_str)]。"""
    payload_items = [
        {"sku_id": row[0], "qty": row[1], **({"price": row[2]} if len(row) > 2 else {})}
        for row in items
    ]
    resp = await client.post(
        "/api/v1/purchase-orders",
        json={
            "supplier_id": supplier_id,
            "warehouse_id": warehouse_id,
            "items": payload_items,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]["id"]


async def get_purchase_order(client, po_id: int) -> dict:
    resp = await client.get(f"/api/v1/purchase-orders/{po_id}")
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


async def get_inventory(client, sku_id: int, warehouse_id: int) -> dict:
    """查某个 (sku, warehouse) 的库存行；没入库过时断言失败。"""
    resp = await client.get(
        "/api/v1/inventory", params={"sku_id": sku_id, "warehouse_id": warehouse_id}
    )
    assert resp.status_code == 200, resp.text
    items = resp.json()["data"]["items"]
    assert len(items) == 1, f"应恰好有一行库存: {items}"
    return items[0]
