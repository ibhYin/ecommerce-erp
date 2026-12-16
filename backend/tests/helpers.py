"""测试辅助函数：接口调用与造数。命名以实施计划「文件结构」一节为准。"""

from __future__ import annotations

from contextlib import contextmanager
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import func, select

from app.models.platform import MockPlatformOrder, PlatformOrderRaw
from app.models.sales import SalesOrder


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


def sales_order_payload(shop_id: int, warehouse_id: int, items: list[tuple]) -> dict:
    """销售订单请求体。items 是 [(sku_id, qty), ...]。"""
    return {
        "shop_id": shop_id,
        "warehouse_id": warehouse_id,
        "receiver_name": "测试收件人",
        "receiver_phone": "13800000000",
        "receiver_address": "上海市测试区 1 号",
        "items": [{"sku_id": s, "qty": q} for s, q in items],
    }


async def create_sales_order(
    client, shop_id: int, warehouse_id: int, items: list[tuple], key: str | None = None
) -> int:
    """建销售订单并返回 id；key 为空时自动生成幂等键。"""
    headers = {"Idempotency-Key": key or f"helper-{uuid4()}"}
    resp = await client.post(
        "/api/v1/sales-orders",
        json=sales_order_payload(shop_id, warehouse_id, items),
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]["id"]


async def get_sales_order(client, so_id: int) -> dict:
    resp = await client.get(f"/api/v1/sales-orders/{so_id}")
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


# ---- 平台拉单造数与断言（任务 5.3）----


def platform_payload(shop_id: int, sku_id: int, platform_no: str, qty: int = 1) -> dict:
    """平台订单 payload（process_platform_orders 的输入格式）。"""
    return {"platform_order_no": platform_no, "shop_id": shop_id, "sku_id": sku_id, "qty": qty}


async def generate_mock_orders(db_session, shop_id: int, count: int, sku_id: int) -> list[str]:
    """直接往 mock_platform_order 表造 count 张 new 订单，返回平台单号列表。"""
    rows = []
    nos = []
    for _ in range(count):
        no = f"PF-TEST-{uuid4().hex[:10].upper()}"
        nos.append(no)
        rows.append(
            MockPlatformOrder(
                shop_id=shop_id,
                platform_order_no=no,
                payload=platform_payload(shop_id, sku_id, no),
                status="new",
            )
        )
    db_session.add_all(rows)
    await db_session.commit()
    return nos


async def count_rows(db_session, model) -> int:
    return await db_session.scalar(select(func.count()).select_from(model))


async def count_mock_orders_with_status(db_session, status: str) -> int:
    return await db_session.scalar(
        select(func.count())
        .select_from(MockPlatformOrder)
        .where(MockPlatformOrder.status == status)
    )


async def count_raw_with_no(db_session, platform_no: str) -> int:
    return await db_session.scalar(
        select(func.count())
        .select_from(PlatformOrderRaw)
        .where(PlatformOrderRaw.platform_order_no == platform_no)
    )


async def count_sales_orders_with_platform_no(db_session, platform_no: str) -> int:
    return await db_session.scalar(
        select(func.count())
        .select_from(SalesOrder)
        .where(SalesOrder.platform_order_no == platform_no)
    )


@contextmanager
def patch_ack_to_raise():
    """让 ack_orders 抛错（模拟确认失败，Celery 应重试且不丢数据）。"""
    with patch(
        "app.services.platform_sync_service.ack_orders",
        side_effect=RuntimeError("模拟 ack 失败"),
    ):
        yield


@contextmanager
def patch_import_to_fail_on(platform_no: str):
    """让指定平台单在导入阶段抛错（模拟单据级未知异常，零痕迹回滚）。"""
    original = __import__(
        "app.services.platform_sync_service", fromlist=["import_single_order"]
    ).import_single_order

    def wrapper(session, shop, payload):
        if payload["platform_order_no"] == platform_no:
            raise RuntimeError(f"模拟导入失败: {platform_no}")
        return original(session, shop, payload)

    with patch("app.services.platform_sync_service.import_single_order", side_effect=wrapper):
        yield
