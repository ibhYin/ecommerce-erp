"""主数据 Schema：SPU/SKU、仓库、供应商、店铺。

金额字段用 Decimal 且 ge=0：负数、非法格式在参数层直接 422。
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field

_STATUS = "^(active|inactive)$"


class SpuCreate(BaseModel):
    spu_code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    category: str | None = Field(default=None, max_length=64)
    brand: str | None = Field(default=None, max_length=64)
    status: str = Field(default="active", pattern=_STATUS)


class SpuUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    category: str | None = Field(default=None, max_length=64)
    brand: str | None = Field(default=None, max_length=64)
    status: str | None = Field(default=None, pattern=_STATUS)


class SkuCreate(BaseModel):
    spu_id: int
    sku_code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    spec: str | None = Field(default=None, max_length=64)
    unit: str = Field(default="件", max_length=16)
    cost_price: Decimal = Field(default=Decimal("0"), ge=0)
    sale_price: Decimal = Field(default=Decimal("0"), ge=0)
    safe_stock: int = Field(default=0, ge=0)
    status: str = Field(default="active", pattern=_STATUS)


class SkuUpdate(BaseModel):
    spu_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=128)
    spec: str | None = Field(default=None, max_length=64)
    unit: str | None = Field(default=None, max_length=16)
    cost_price: Decimal | None = Field(default=None, ge=0)
    sale_price: Decimal | None = Field(default=None, ge=0)
    safe_stock: int | None = Field(default=None, ge=0)
    status: str | None = Field(default=None, pattern=_STATUS)


class WarehouseCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    address: str | None = Field(default=None, max_length=255)
    is_active: bool = True


class WarehouseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    address: str | None = Field(default=None, max_length=255)
    is_active: bool | None = None


class SupplierCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    contact: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=32)


class SupplierUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    contact: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=32)


class ShopCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    platform: str = Field(max_length=32)
    platform_shop_token: str = Field(min_length=8, max_length=64)
    is_active: bool = True


class ShopUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    platform: str | None = Field(default=None, max_length=32)
    is_active: bool | None = None
