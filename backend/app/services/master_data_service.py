"""主数据通用增改查服务。

五个资源（SPU/SKU/仓库/供应商/店铺）结构相近，共用一套逻辑，
按资源配置实例化，避免五份重复代码。编码字段创建后不可修改。
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.master import Shop, Sku, Spu, Supplier, Warehouse


class MasterDataService:
    """单个主数据资源的增改查。

    - ``code_field``：唯一编码字段，创建时查重；
    - ``search_fields``：列表关键字模糊匹配的字段；
    - ``out_fields``：接口输出字段（白名单，敏感字段不输出）。
    """

    def __init__(
        self,
        *,
        model: type,
        label: str,
        code_field: str,
        out_fields: tuple[str, ...],
        search_fields: tuple[str, ...],
    ) -> None:
        self.model = model
        self.label = label
        self.code_field = code_field
        self.out_fields = out_fields
        self.search_fields = search_fields

    def _out(self, row: Any) -> dict:
        data: dict = {}
        for field in self.out_fields:
            value = getattr(row, field)
            # 金额统一 4 位小数字符串：新建/修改时来自内存值，详情来自 DB 回读，格式须一致
            data[field] = f"{value:.4f}" if isinstance(value, Decimal) else value
        return data

    async def _get_or_404(self, session: AsyncSession, row_id: int):
        row = await session.get(self.model, row_id)
        if row is None:
            raise NotFoundError(f"{self.label}不存在: {row_id}")
        return row

    async def list_rows(
        self,
        session: AsyncSession,
        page: int,
        page_size: int,
        keyword: str | None,
        filters: dict[str, Any] | None = None,
    ) -> dict:
        stmt = select(self.model)
        if keyword:
            like = f"%{keyword}%"
            stmt = stmt.where(
                or_(*(getattr(self.model, f).ilike(like) for f in self.search_fields))
            )
        for field, value in (filters or {}).items():
            if value is not None:
                stmt = stmt.where(getattr(self.model, field) == value)

        total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = (
            await session.scalars(
                stmt.order_by(self.model.id).offset((page - 1) * page_size).limit(page_size)
            )
        ).all()
        return {
            "items": [self._out(r) for r in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    async def create(self, session: AsyncSession, data: dict) -> dict:
        code_value = data.get(self.code_field)
        dup = await session.scalar(
            select(self.model.id).where(getattr(self.model, self.code_field) == code_value)
        )
        if dup:
            raise ConflictError(f"{self.label}编码已存在: {code_value}")
        row = self.model(**data)
        session.add(row)
        await session.commit()
        return self._out(row)

    async def get_detail(self, session: AsyncSession, row_id: int) -> dict:
        return self._out(await self._get_or_404(session, row_id))

    async def update(self, session: AsyncSession, row_id: int, changes: dict) -> dict:
        row = await self._get_or_404(session, row_id)
        changes.pop("id", None)
        changes.pop(self.code_field, None)  # 编码创建后不可改
        for field, value in changes.items():
            setattr(row, field, value)
        await session.commit()
        return self._out(row)


spu_service = MasterDataService(
    model=Spu,
    label="SPU",
    code_field="spu_code",
    out_fields=("id", "spu_code", "name", "category", "brand", "status"),
    search_fields=("spu_code", "name"),
)

sku_service = MasterDataService(
    model=Sku,
    label="SKU",
    code_field="sku_code",
    out_fields=(
        "id",
        "spu_id",
        "sku_code",
        "name",
        "spec",
        "unit",
        "cost_price",
        "sale_price",
        "safe_stock",
        "status",
    ),
    search_fields=("sku_code", "name"),
)

warehouse_service = MasterDataService(
    model=Warehouse,
    label="仓库",
    code_field="code",
    out_fields=("id", "code", "name", "address", "is_active"),
    search_fields=("code", "name"),
)

supplier_service = MasterDataService(
    model=Supplier,
    label="供应商",
    code_field="code",
    out_fields=("id", "code", "name", "contact", "phone"),
    search_fields=("code", "name"),
)

shop_service = MasterDataService(
    model=Shop,
    label="店铺",
    code_field="code",
    # platform_shop_token 是平台拉单凭据，不在列表/详情里输出
    out_fields=("id", "code", "name", "platform", "is_active"),
    search_fields=("code", "name"),
)
