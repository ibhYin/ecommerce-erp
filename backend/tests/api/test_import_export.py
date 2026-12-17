"""数据导入导出测试。"""

from __future__ import annotations

import io

from openpyxl import Workbook

from tests.helpers import create_sales_order


def _xlsx(rows: list[list]) -> bytes:
    """构造商品导入用 xlsx（表头固定，数据行自定义）。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "products"
    ws.append(
        [
            "spu_code",
            "spu_name",
            "category",
            "sku_code",
            "sku_name",
            "spec",
            "unit",
            "cost_price",
            "sale_price",
            "safe_stock",
        ]
    )
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _stock_xlsx(rows: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "opening_stock"
    ws.append(["sku_code", "warehouse_code", "qty"])
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def test_import_products_creates_and_reports_errors(admin_client):
    """有效行全部落库；无效行逐行汇总报错。"""
    content = _xlsx(
        [
            [
                "IMP-SPU-001",
                "导入商品A",
                "数码",
                "IMP-SKU-001",
                "导入单品A1",
                "黑",
                "件",
                "10.00",
                "25.00",
                5,
            ],
            [
                "IMP-SPU-001",
                "导入商品A",
                "数码",
                "IMP-SKU-002",
                "导入单品A2",
                "白",
                "件",
                "12.00",
                "30.00",
                5,
            ],
            [
                "IMP-SPU-002",
                "导入商品B",
                "家居",
                "IMP-SKU-003",
                "负价单品",
                "红",
                "件",
                "1.00",
                "-5.00",
                5,
            ],  # 非法价格
            [
                "IMP-SPU-003",
                "导入商品C",
                "家居",
                "IMP-SKU-001",
                "重复编码",
                "蓝",
                "件",
                "1.00",
                "9.00",
                5,
            ],  # SKU 编码重复
        ]
    )
    resp = await admin_client.post(
        "/api/v1/imports/products",
        files={"file": ("products.xlsx", content, "application/vnd.openpyxl.worksheet.binary")},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["created_sku_count"] == 2
    assert data["created_spu_count"] == 1  # 失败行的 SPU 不建，只有有效行的 SPU-001 落库
    assert len(data["errors"]) == 2

    # 有效行确实落库
    resp = await admin_client.get("/api/v1/skus", params={"keyword": "IMP-SKU"})
    assert resp.json()["data"]["total"] == 2

    # 重复导入：编码重复的行报错，不翻倍
    resp = await admin_client.post(
        "/api/v1/imports/products",
        files={"file": ("products.xlsx", content, "application/octet-stream")},
    )
    data = resp.json()["data"]
    assert data["created_sku_count"] == 0
    assert len(data["errors"]) >= 3  # 两行重复 + 一行负价


async def test_import_opening_stock_creates_txns(admin_client, sku, warehouse):
    """期初库存导入走 InventoryService.increase，流水自洽。"""
    content = _stock_xlsx([[sku.sku_code, warehouse.code, 66]])
    resp = await admin_client.post(
        "/api/v1/imports/opening-stock",
        files={"file": ("stock.xlsx", content, "application/octet-stream")},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["imported_rows"] == 1

    resp = await admin_client.get(
        "/api/v1/inventory", params={"sku_id": sku.id, "warehouse_id": warehouse.id}
    )
    item = resp.json()["data"]["items"][0]
    assert item["qty_available"] == 66
    assert item["qty_locked"] == 0

    # 流水可追溯到导入单号
    resp = await admin_client.get(
        "/api/v1/inventory/txns", params={"sku_id": sku.id, "warehouse_id": warehouse.id}
    )
    txn = resp.json()["data"]["items"][0]
    assert txn["biz_no"].startswith("IMP-")
    assert txn["qty_available_change"] == 66


async def test_import_requires_permission(cs_client, sku, warehouse):
    content = _stock_xlsx([[sku.sku_code, warehouse.code, 5]])
    resp = await cs_client.post(
        "/api/v1/imports/opening-stock",
        files={"file": ("stock.xlsx", content, "application/octet-stream")},
    )
    assert resp.status_code == 403


async def test_export_orders_csv(admin_client, shop, warehouse, sku):
    await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 2)], key="exp-1")
    await create_sales_order(admin_client, shop.id, warehouse.id, [(sku.id, 1)], key="exp-2")

    resp = await admin_client.get("/api/v1/exports/orders.csv")
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"].startswith("text/csv")
    body = resp.content.decode("utf-8-sig")  # Excel 兼容 BOM
    assert "so_no" in body
    assert body.count("\n") >= 3  # 表头 + 2 行数据


async def test_export_inventory_txns_csv(admin_client, db_session, sku, warehouse, seed_stock):
    await seed_stock(sku.id, warehouse.id, 5)
    resp = await admin_client.get("/api/v1/exports/inventory-txns.csv", params={"sku_id": sku.id})
    assert resp.status_code == 200, resp.text
    body = resp.content.decode("utf-8-sig")
    assert "biz_no" in body
    assert "SEED-STOCK" in body
