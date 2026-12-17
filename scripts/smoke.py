"""主链路冒烟脚本：对运行中的服务走一遍 采购入库 → 下单锁库 → 发货扣减。

用法：先 `make dev` 起服务（另开终端），再 `make smoke`。
每步打印库存数字并断言：收货后 100/0，审核后 70/30，发货后 70/0。
任何一步不符即非零退出。Phase 5 会在末尾追加售后退货一步。
"""

from __future__ import annotations

import sys
import uuid

import httpx

BASE = "http://127.0.0.1:8000"
API = f"{BASE}/api/v1"


def fail(step: str, detail: str) -> None:
    print(f"[FAIL] {step}: {detail}")
    sys.exit(1)


def expect_status(resp: httpx.Response, status: int, step: str) -> dict:
    if resp.status_code != status:
        fail(step, f"期望 HTTP {status}，实际 {resp.status_code}: {resp.text[:300]}")
    body = resp.json()
    if body.get("code") != 0:
        fail(step, f"业务码非 0: {body}")
    return body["data"]


def get_inventory(
    client: httpx.Client, sku_id: int, warehouse_id: int
) -> tuple[int, int]:
    resp = client.get(
        f"{API}/inventory", params={"sku_id": sku_id, "warehouse_id": warehouse_id}
    )
    items = expect_status(resp, 200, "查询库存")["items"]
    if len(items) != 1:
        fail("查询库存", f"应恰好一行库存，实际 {items}")
    return items[0]["qty_available"], items[0]["qty_locked"]


def assert_inventory(
    client: httpx.Client,
    sku_id: int,
    warehouse_id: int,
    avail: int,
    locked: int,
    step: str,
) -> None:
    got_avail, got_locked = get_inventory(client, sku_id, warehouse_id)
    if (got_avail, got_locked) != (avail, locked):
        fail(step, f"库存期望 ({avail}, {locked})，实际 ({got_avail}, {got_locked})")
    print(f"[OK] {step}: 可用 {got_avail} / 锁定 {got_locked}")


def main() -> int:
    suffix = uuid.uuid4().hex[:8]
    client = httpx.Client(base_url=BASE, timeout=15)

    # 1) 登录
    resp = client.post(
        f"{API}/auth/login", json={"username": "admin", "password": "admin123456"}
    )
    token = expect_status(resp, 200, "登录")["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    print("[OK] 登录成功")

    # 2) 新建 SPU / SKU（编码带随机后缀，可重复执行）
    spu = expect_status(
        client.post(
            f"{API}/spus",
            json={"spu_code": f"SMOKE-SPU-{suffix}", "name": "冒烟 SPU"},
        ),
        201,
        "新建 SPU",
    )
    sku = expect_status(
        client.post(
            f"{API}/skus",
            json={
                "spu_id": spu["id"],
                "sku_code": f"SMOKE-SKU-{suffix}",
                "name": "冒烟 SKU",
                "cost_price": "10.00",
                "sale_price": "25.00",
            },
        ),
        201,
        "新建 SKU",
    )

    # 3) 取种子的仓库/供应商/店铺（各 1 条）
    warehouse_id = expect_status(client.get(f"{API}/warehouses"), 200, "查仓库")[
        "items"
    ][0]["id"]
    supplier_id = expect_status(client.get(f"{API}/suppliers"), 200, "查供应商")[
        "items"
    ][0]["id"]
    shop_id = expect_status(client.get(f"{API}/shops"), 200, "查店铺")["items"][0]["id"]

    # 4) 采购 100：建单 → 提交 → 审批 → 收货
    po = expect_status(
        client.post(
            f"{API}/purchase-orders",
            json={
                "supplier_id": supplier_id,
                "warehouse_id": warehouse_id,
                "items": [{"sku_id": sku["id"], "qty": 100}],
            },
        ),
        201,
        "新建采购单",
    )
    expect_status(
        client.post(f"{API}/purchase-orders/{po['id']}/submit"), 200, "提交采购单"
    )
    expect_status(
        client.post(f"{API}/purchase-orders/{po['id']}/approve"), 200, "审批采购单"
    )
    expect_status(
        client.post(
            f"{API}/purchase-orders/{po['id']}/receipts",
            json={
                "items": [{"purchase_order_item_id": po["items"][0]["id"], "qty": 100}],
            },
        ),
        200,
        "收货入库",
    )
    assert_inventory(client, sku["id"], warehouse_id, 100, 0, "收货后")

    # 5) 下单 30 → 审核（锁库）
    so = expect_status(
        client.post(
            f"{API}/sales-orders",
            json={
                "shop_id": shop_id,
                "warehouse_id": warehouse_id,
                "receiver_name": "冒烟收件人",
                "receiver_phone": "13800000000",
                "receiver_address": "上海市冒烟路 1 号",
                "items": [{"sku_id": sku["id"], "qty": 30}],
            },
            headers={"Idempotency-Key": f"smoke-{suffix}"},
        ),
        201,
        "新建销售订单",
    )
    expect_status(client.post(f"{API}/sales-orders/{so['id']}/audit"), 200, "审核订单")
    assert_inventory(client, sku["id"], warehouse_id, 70, 30, "审核后")

    # 6) 发货（扣减锁定库存）
    expect_status(
        client.post(
            f"{API}/sales-orders/{so['id']}/ship",
            json={"logistics_company": "顺丰", "tracking_no": f"SMOKE{suffix}"},
        ),
        200,
        "发货",
    )
    assert_inventory(client, sku["id"], warehouse_id, 70, 0, "发货后")

    # 7) 售后退货 5：申请 → 审核 → 收货回补
    so_detail = expect_status(
        client.get(f"{API}/sales-orders/{so['id']}"), 200, "查订单明细"
    )
    item_id = so_detail["items"][0]["id"]
    rt = expect_status(
        client.post(
            f"{API}/return-orders",
            json={
                "sales_order_id": so["id"],
                "reason": "冒烟测试退货",
                "items": [{"sales_order_item_id": item_id, "qty": 5}],
            },
        ),
        201,
        "申请退货",
    )
    expect_status(
        client.post(f"{API}/return-orders/{rt['id']}/approve"), 200, "退货审核"
    )
    expect_status(
        client.post(f"{API}/return-orders/{rt['id']}/receive"), 200, "退货收货"
    )
    assert_inventory(client, sku["id"], warehouse_id, 75, 0, "退货回补后")

    print("冒烟通过：采购入库 → 下单锁库 → 发货扣减 → 售后回补 全链路 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
