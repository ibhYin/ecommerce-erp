"""基础种子测试：幂等、角色权限符合设计文档 §6.5、主数据齐备。"""

from __future__ import annotations

from sqlalchemy import func, select

from app.core.permissions import PermissionCode
from app.db.init_data import seed_base
from app.models.master import Shop, Supplier, Warehouse
from app.models.system import Permission, Role, RolePermission, User


async def _table_count(session, model) -> int:
    return await session.scalar(select(func.count()).select_from(model))


async def test_seed_base_is_idempotent(db_session):
    await seed_base(db_session)
    before = {
        "permission": await _table_count(db_session, Permission),
        "role": await _table_count(db_session, Role),
        "user": await _table_count(db_session, User),
        "warehouse": await _table_count(db_session, Warehouse),
        "supplier": await _table_count(db_session, Supplier),
        "shop": await _table_count(db_session, Shop),
    }
    assert before["user"] == 3, "预置账号应为 admin/warehouse01/cs01 三个"

    await seed_base(db_session)
    after = {
        "permission": await _table_count(db_session, Permission),
        "role": await _table_count(db_session, Role),
        "user": await _table_count(db_session, User),
        "warehouse": await _table_count(db_session, Warehouse),
        "supplier": await _table_count(db_session, Supplier),
        "shop": await _table_count(db_session, Shop),
    }
    assert before == after


async def _role_permission_codes(session, role_code: str) -> set[str]:
    role = (await session.scalars(select(Role).where(Role.code == role_code))).one()
    return set(
        await session.scalars(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role.id)
        )
    )


async def test_seed_base_roles_match_spec(db_session):
    await seed_base(db_session)
    all_codes = {c.value for c in PermissionCode}

    # admin：全部权限
    assert await _role_permission_codes(db_session, "admin") == all_codes

    # warehouse（仓管）：设计文档 §6.5
    assert await _role_permission_codes(db_session, "warehouse") == {
        "dashboard:read",
        "inventory:read",
        "spu:read",
        "sku:read",
        "warehouse:read",
        "warehouse:create",
        "warehouse:update",
        "supplier:read",
        "supplier:create",
        "supplier:update",
        "purchase_order:create",
        "purchase_order:read",
        "purchase_order:submit",
        "purchase_order:approve",
        "purchase_order:cancel",
        "purchase_order:receive",
        "sales_order:read",
        "sales_order:ship",
        "return_order:read",
        "return_order:receive",
        "shop:read",
    }

    # cs（客服）：设计文档 §6.5
    assert await _role_permission_codes(db_session, "cs") == {
        "dashboard:read",
        "inventory:read",
        "spu:read",
        "sku:read",
        "sales_order:read",
        "sales_order:create",
        "sales_order:audit",
        "sales_order:cancel",
        "return_order:create",
        "return_order:read",
        "return_order:approve",
        "return_order:receive",
        "return_order:refund",
        "return_order:reject",
        "shop:read",
        "platform_order:read",
    }


async def test_seed_base_creates_master_data(db_session):
    await seed_base(db_session)
    warehouse = (await db_session.scalars(select(Warehouse))).one()
    assert warehouse.code == "WH001"
    supplier = (await db_session.scalars(select(Supplier))).one()
    assert supplier.code == "SUP001"
    shop = (await db_session.scalars(select(Shop))).one()
    assert shop.code == "SHOP001"
    assert shop.platform_shop_token, "店铺令牌必须已生成"
