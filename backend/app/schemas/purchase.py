"""采购相关 Schema：采购单创建、收货。

数量 ge=1 le=10**6：0、负数、超大值在参数层直接 422（审查重点 2 接口层）。
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field

_QTY = Field(ge=1, le=10**6)


class PurchaseOrderItemCreate(BaseModel):
    sku_id: int
    qty: int = _QTY
    price: Decimal | None = Field(default=None, ge=0)  # 缺省取 SKU 成本价


class PurchaseOrderCreate(BaseModel):
    supplier_id: int
    warehouse_id: int
    remark: str | None = Field(default=None, max_length=255)
    items: list[PurchaseOrderItemCreate] = Field(min_length=1)


class ReceiptItemCreate(BaseModel):
    purchase_order_item_id: int
    qty: int = _QTY


class ReceiptCreate(BaseModel):
    remark: str | None = Field(default=None, max_length=255)
    items: list[ReceiptItemCreate] = Field(min_length=1)
