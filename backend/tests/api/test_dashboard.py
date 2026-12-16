"""看板统计接口测试。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.models.sales import SalesOrder
from tests.helpers import create_sales_order


def _beijing_noon_utc() -> datetime:
    """北京今日 12:00 对应的 UTC 时刻：必然落在「今日」窗口内，测试不依赖运行时刻。"""
    now_utc = datetime.now(timezone.utc)
    beijing = now_utc.astimezone(timezone(timedelta(hours=8)))
    return beijing.replace(hour=12, minute=0, second=0, microsecond=0).astimezone(timezone.utc)


async def test_summary_counts(admin_client, db_session, sku, warehouse, shop, seed_stock):
    """口径（设计 §8）：今日未取消订单数、今日已审核及之后金额、待发货数、低库存数。"""
    # 低库存 SKU：safe_stock=10、可用 5
    resp = await admin_client.post(
        "/api/v1/skus",
        json={
            "spu_id": sku.spu_id,
            "sku_code": "SKU-DASH-LOW",
            "name": "低库存品",
            "safe_stock": 10,
        },
    )
    low_sku = resp.json()["data"]
    await seed_stock(low_sku["id"], warehouse.id, 5)

    await seed_stock(sku.id, warehouse.id, 100)
    # 3 张订单 qty=2，售价 25.50 → 已审核那张计 51.00
    so_ids = [
        await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 2)], key=f"d-{i}")
        for i in range(3)
    ]
    created_at = _beijing_noon_utc()
    for so_id in so_ids:
        so = await db_session.get(SalesOrder, so_id)
        so.created_at = created_at
    await db_session.commit()

    await admin_client.post(f"/api/v1/sales-orders/{so_ids[0]}/audit")  # 已审核：计金额
    await admin_client.post(
        f"/api/v1/sales-orders/{so_ids[1]}/cancel", json={"reason": "测试取消"}
    )  # 取消：不计数

    resp = await admin_client.get("/api/v1/dashboard/summary")
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["today_order_count"] == 2  # 未取消的 2 张
    assert data["today_sales_amount"] == "51.0000"  # 仅已审核那张（2 × 25.50）
    assert data["pending_ship_count"] == 1  # audited 状态那张
    assert data["low_stock_count"] == 1  # 那个低库存 SKU
