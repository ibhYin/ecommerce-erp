"""平台相关 Schema：生成模拟订单、确认拉单。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class GenerateMockOrdersRequest(BaseModel):
    shop_id: int
    count: int = Field(ge=1, le=50)
    sku_codes: list[str] | None = None


class AckOrdersRequest(BaseModel):
    platform_order_nos: list[str] = Field(min_length=1)
