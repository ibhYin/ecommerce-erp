"""给模拟平台造 N 张订单：登录后对第一个启用店铺调 generate 接口。

用法：make mock-orders N=5（默认 5）。需要 make dev 在运行。
"""

from __future__ import annotations

import sys

import httpx

BASE = "http://127.0.0.1:8000"
API = f"{BASE}/api/v1"


def main() -> int:
    count = 5
    for arg in sys.argv[1:]:
        if arg.isdigit():
            count = int(arg)

    client = httpx.Client(base_url=BASE, timeout=15)
    resp = client.post(
        f"{API}/auth/login", json={"username": "admin", "password": "admin123456"}
    )
    if resp.status_code != 200:
        print(f"登录失败: {resp.status_code} {resp.text}")
        return 1
    token = resp.json()["data"]["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"

    shops = client.get(f"{API}/shops", params={"is_active": True}).json()["data"][
        "items"
    ]
    if not shops:
        print("没有启用中的店铺")
        return 1

    resp = client.post(
        f"{API}/mock/platform/orders/generate",
        json={"shop_id": shops[0]["id"], "count": count},
    )
    if resp.status_code != 200:
        print(f"生成失败: {resp.status_code} {resp.text}")
        return 1
    orders = resp.json()["data"]["orders"]
    print(f"已生成 {len(orders)} 张模拟订单（店铺 {shops[0]['name']}）：")
    for o in orders:
        print(f"  {o['platform_order_no']}  SKU {o['sku_code']} × {o['qty']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
