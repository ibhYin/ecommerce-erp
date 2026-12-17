"""基础种子测试：幂等、角色权限符合设计文档 §6.5、主数据齐备。"""

from __future__ import annotations

from sqlalchemy import func, select

from app.core.permissions import PermissionCode
from app.db.init_data import seed_base
from app.models.master import Shop, Sku, Supplier, Warehouse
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


# ---- 任务 6.2：演示数据 ----

from datetime import datetime, timedelta, timezone  # noqa: E402

from app.db.init_data import seed_demo  # noqa: E402
from app.models.inventory import Inventory, InventoryTxn  # noqa: E402
from app.models.purchase import PurchaseOrder  # noqa: E402
from app.models.sales import SalesOrder  # noqa: E402


async def test_seed_demo_is_consistent(db_session):
    """规模符合设计 §10；每个 (sku, warehouse) 的流水累计 == 当前余额。"""
    await seed_demo(db_session)

    assert await _table_count(db_session, Shop) == 3
    assert await _table_count(db_session, Sku) == 20
    assert await _table_count(db_session, PurchaseOrder) == 30
    assert await _table_count(db_session, SalesOrder) == 200

    # 订单时间铺开最近 30 天
    oldest = await db_session.scalar(select(func.min(SalesOrder.created_at)))
    newest = await db_session.scalar(select(func.max(SalesOrder.created_at)))
    now = datetime.now(timezone.utc)
    assert newest is not None and oldest is not None
    assert (now - oldest.replace(tzinfo=timezone.utc)) <= timedelta(days=31)
    assert (now - newest.replace(tzinfo=timezone.utc)) <= timedelta(days=31)

    # 对账：流水累计 == 余额
    inventories = (await db_session.scalars(select(Inventory))).all()
    assert inventories, "演示数据应有库存行"
    for inv in inventories:
        changes = (
            await db_session.execute(
                select(
                    func.coalesce(func.sum(InventoryTxn.qty_available_change), 0),
                    func.coalesce(func.sum(InventoryTxn.qty_locked_change), 0),
                ).where(
                    InventoryTxn.sku_id == inv.sku_id,
                    InventoryTxn.warehouse_id == inv.warehouse_id,
                )
            )
        ).one()
        assert (changes[0], changes[1]) == (inv.qty_available, inv.qty_locked), (
            f"库存与流水不平: sku={inv.sku_id} wh={inv.warehouse_id}"
        )


async def test_seed_demo_is_idempotent(db_session):
    await seed_demo(db_session)
    before = {
        "shop": await _table_count(db_session, Shop),
        "sku": await _table_count(db_session, Sku),
        "purchase": await _table_count(db_session, PurchaseOrder),
        "sales": await _table_count(db_session, SalesOrder),
    }
    await seed_demo(db_session)
    after = {
        "shop": await _table_count(db_session, Shop),
        "sku": await _table_count(db_session, Sku),
        "purchase": await _table_count(db_session, PurchaseOrder),
        "sales": await _table_count(db_session, SalesOrder),
    }
    assert before == after
