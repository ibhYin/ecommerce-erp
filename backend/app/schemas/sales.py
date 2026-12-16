"""销售相关 Schema：销售订单创建、发货、取消。

数量 ge=1 le=10**6：0、负数、超大值在参数层直接 422（审查重点 2 接口层）。
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field

_QTY = Field(ge=1, le=10**6)


class SalesOrderItemCreate(BaseModel):
    sku_id: int
    qty: int = _QTY
    price: Decimal | None = Field(default=None, ge=0)  # 缺省取 SKU 售价


class SalesOrderCreate(BaseModel):
    shop_id: int
    warehouse_id: int
    receiver_name: str | None = Field(default=None, max_length=64)
    receiver_phone: str | None = Field(default=None, max_length=32)
    receiver_address: str | None = Field(default=None, max_length=255)
    remark: str | None = Field(default=None, max_length=255)
    items: list[SalesOrderItemCreate] = Field(min_length=1)


class SalesOrderShip(BaseModel):
    logistics_company: str = Field(min_length=1, max_length=64)
    tracking_no: str = Field(min_length=1, max_length=64)


class SalesOrderCancel(BaseModel):
    reason: str = Field(min_length=1, max_length=255)
