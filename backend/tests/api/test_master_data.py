"""主数据接口测试。"""

from __future__ import annotations


def _sku_body(spu_id: int, code: str, **overrides) -> dict:
    body = {"spu_id": spu_id, "sku_code": code, "name": f"单品 {code}", "sale_price": "25.50"}
    body.update(overrides)
    return body


async def test_create_sku_with_duplicate_code_returns_409(admin_client, spu):
    body = _sku_body(spu["id"], "SKU-DUP-0001")
    resp = await admin_client.post("/api/v1/skus", json=body)
    assert resp.status_code == 201, resp.text

    resp = await admin_client.post("/api/v1/skus", json=body)
    assert resp.status_code == 409
    assert resp.json()["code"] == 409


async def test_sku_with_negative_price_returns_422(admin_client, spu):
    resp = await admin_client.post(
        "/api/v1/skus", json=_sku_body(spu["id"], "SKU-NEG-0001", sale_price="-1")
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == 422


async def test_list_skus_pagination(admin_client, spu):
    for i in range(3):
        resp = await admin_client.post(
            "/api/v1/skus", json=_sku_body(spu["id"], f"SKU-PG-{i:04d}")
        )
        assert resp.status_code == 201, resp.text

    resp = await admin_client.get("/api/v1/skus", params={"page": 1, "page_size": 2})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["total"] == 3
    assert data["page"] == 1
    assert data["page_size"] == 2
    assert len(data["items"]) == 2

    resp = await admin_client.get("/api/v1/skus", params={"page": 2, "page_size": 2})
    assert len(resp.json()["data"]["items"]) == 1


async def test_cs_cannot_create_sku(cs_client, spu):
    resp = await cs_client.post("/api/v1/skus", json=_sku_body(spu["id"], "SKU-CS-0001"))
    assert resp.status_code == 403
    assert resp.json()["code"] == 403


async def test_sku_crud_roundtrip(admin_client, spu):
    """列表关键字筛选、详情、修改各走一遍。"""
    resp = await admin_client.post(
        "/api/v1/skus",
        json=_sku_body(spu["id"], "SKU-RT-0001", name="圆珠笔红色", spec="0.5mm"),
    )
    sku_id = resp.json()["data"]["id"]

    resp = await admin_client.get("/api/v1/skus", params={"keyword": "圆珠笔"})
    assert resp.json()["data"]["total"] == 1

    resp = await admin_client.get(f"/api/v1/skus/{sku_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["sale_price"] == "25.5000"

    resp = await admin_client.put(
        f"/api/v1/skus/{sku_id}", json={"name": "圆珠笔蓝色", "sale_price": "26.00"}
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["name"] == "圆珠笔蓝色"
    assert data["sale_price"] == "26.0000"
