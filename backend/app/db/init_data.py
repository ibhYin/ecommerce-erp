"""种子数据：基础种子（权限、角色、账号、主数据）。演示数据在 Phase 6 实现。"""

from __future__ import annotations

import secrets

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.permissions import PermissionCode
from app.core.security import hash_password
from app.models.master import Shop, Supplier, Warehouse
from app.models.system import Permission, Role, RolePermission, User, UserRole

# 角色定义：code -> (名称, 描述, 权限码集合)，与设计文档 §6.5 一致
_ROLE_DEFINITIONS: dict[str, tuple[str, str, set[PermissionCode]]] = {
    "admin": ("管理员", "全部权限", set(PermissionCode)),
    "warehouse": (
        "仓管",
        "库存、采购与发货",
        {
            PermissionCode.DASHBOARD_READ,
            PermissionCode.INVENTORY_READ,
            PermissionCode.SPU_READ,
            PermissionCode.SKU_READ,
            PermissionCode.WAREHOUSE_READ,
            PermissionCode.WAREHOUSE_CREATE,
            PermissionCode.WAREHOUSE_UPDATE,
            PermissionCode.SUPPLIER_READ,
            PermissionCode.SUPPLIER_CREATE,
            PermissionCode.SUPPLIER_UPDATE,
            PermissionCode.PURCHASE_ORDER_CREATE,
            PermissionCode.PURCHASE_ORDER_READ,
            PermissionCode.PURCHASE_ORDER_SUBMIT,
            PermissionCode.PURCHASE_ORDER_APPROVE,
            PermissionCode.PURCHASE_ORDER_CANCEL,
            PermissionCode.PURCHASE_ORDER_RECEIVE,
            PermissionCode.SALES_ORDER_READ,
            PermissionCode.SALES_ORDER_SHIP,
            PermissionCode.RETURN_ORDER_READ,
            PermissionCode.RETURN_ORDER_RECEIVE,
            PermissionCode.SHOP_READ,
        },
    ),
    "cs": (
        "客服",
        "订单与售后",
        {
            PermissionCode.DASHBOARD_READ,
            PermissionCode.INVENTORY_READ,
            PermissionCode.SPU_READ,
            PermissionCode.SKU_READ,
            PermissionCode.SALES_ORDER_READ,
            PermissionCode.SALES_ORDER_CREATE,
            PermissionCode.SALES_ORDER_AUDIT,
            PermissionCode.SALES_ORDER_CANCEL,
            PermissionCode.RETURN_ORDER_CREATE,
            PermissionCode.RETURN_ORDER_READ,
            PermissionCode.RETURN_ORDER_APPROVE,
            PermissionCode.RETURN_ORDER_RECEIVE,
            PermissionCode.RETURN_ORDER_REFUND,
            PermissionCode.RETURN_ORDER_REJECT,
            PermissionCode.SHOP_READ,
            PermissionCode.PLATFORM_ORDER_READ,
        },
    ),
}

# 预置账号：用户名 -> (角色 code, 姓名)
_ACCOUNTS: dict[str, tuple[str, str]] = {
    "admin": ("admin", "管理员"),
    "warehouse01": ("warehouse", "仓管员"),
    "cs01": ("cs", "客服"),
}


async def seed_base(session: AsyncSession) -> None:
    """基础种子：权限、角色与账号、仓库/供应商/店铺各 1 个。幂等，可重复执行。"""
    # 1) 权限：以 PermissionCode 枚举为唯一来源同步（不删除库中多出的）
    code_to_id: dict[str, int] = {}
    existing_permissions = {p.code: p for p in (await session.scalars(select(Permission))).all()}
    for code in PermissionCode:
        row = existing_permissions.get(code.value)
        if row is None:
            row = Permission(code=code.value, name=code.value, module=code.value.split(":")[0])
            session.add(row)
            await session.flush()
        code_to_id[code.value] = row.id

    # 2) 角色 + 角色-权限关联（补齐缺失的，不删除已存在的）
    existing_roles = {r.code: r for r in (await session.scalars(select(Role))).all()}
    role_ids: dict[str, int] = {}
    for role_code, (name, description, codes) in _ROLE_DEFINITIONS.items():
        role = existing_roles.get(role_code)
        if role is None:
            role = Role(code=role_code, name=name, description=description)
            session.add(role)
            await session.flush()
        role_ids[role_code] = role.id

        granted = set(
            await session.scalars(
                select(RolePermission.permission_id).where(RolePermission.role_id == role.id)
            )
        )
        for code in codes:
            permission_id = code_to_id[code.value]
            if permission_id not in granted:
                session.add(RolePermission(role_id=role.id, permission_id=permission_id))

    # 3) 预置账号 + 用户-角色关联
    existing_users = {u.username: u for u in (await session.scalars(select(User))).all()}
    for username, (role_code, real_name) in _ACCOUNTS.items():
        user = existing_users.get(username)
        if user is None:
            user = User(
                username=username,
                password_hash=hash_password(settings.seed_admin_password),
                real_name=real_name,
            )
            session.add(user)
            await session.flush()
        linked = set(
            await session.scalars(select(UserRole.role_id).where(UserRole.user_id == user.id))
        )
        if role_ids[role_code] not in linked:
            session.add(UserRole(user_id=user.id, role_id=role_ids[role_code]))

    # 4) 主数据：仓库、供应商、店铺各 1 个（前端没有这三类主数据的页面，靠种子提供）
    if not await session.scalar(select(Warehouse.id).limit(1)):
        session.add(
            Warehouse(
                code="WH001", name="主仓库", address="上海市青浦区示范区 1 号", is_active=True
            )
        )
    if not await session.scalar(select(Supplier.id).limit(1)):
        session.add(Supplier(code="SUP001", name="示例供应商", contact="张三", phone="13800000000"))
    if not await session.scalar(select(Shop.id).limit(1)):
        session.add(
            Shop(
                code="SHOP001",
                name="示例旗舰店",
                platform="mock",
                platform_shop_token=secrets.token_hex(16),
                is_active=True,
            )
        )

    await session.commit()


async def seed_demo(session: AsyncSession) -> None:
    """演示数据：Phase 6 实现。"""
    raise NotImplementedError
