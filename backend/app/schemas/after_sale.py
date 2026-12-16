"""售后相关 Schema：退货单创建、驳回。"""

from __future__ import annotations

from pydantic import BaseModel, Field

_QTY = Field(ge=1, le=10**6)


class ReturnOrderItemCreate(BaseModel):
    sales_order_item_id: int
    qty: int = _QTY


class ReturnOrderCreate(BaseModel):
    sales_order_id: int
    reason: str = Field(min_length=1, max_length=255)
    remark: str | None = Field(default=None, max_length=255)
    items: list[ReturnOrderItemCreate] = Field(min_length=1)


class ReturnOrderReject(BaseModel):
    reason: str = Field(min_length=1, max_length=255)
