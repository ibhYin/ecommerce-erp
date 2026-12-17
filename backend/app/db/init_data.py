"""种子数据：基础种子（权限、角色、账号、主数据）与演示数据。"""

from __future__ import annotations

import random
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.core.permissions import PermissionCode
from app.core.security import hash_password
from app.models.inventory import Inventory
from app.models.master import Shop, Sku, Spu, Supplier, Warehouse
from app.models.sales import SalesOrder
from app.models.system import Permission, Role, RolePermission, User, UserRole

logger = get_logger(__name__)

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


# ---- 演示数据（任务 6.2）：固定随机种子保证每次生成一致；必须走 service 层，
#      保证库存与流水自洽。规模与状态分布按设计文档 §10。----

from app.schemas.after_sale import ReturnOrderCreate, ReturnOrderItemCreate  # noqa: E402
from app.schemas.purchase import (  # noqa: E402
    PurchaseOrderCreate,
    PurchaseOrderItemCreate,
    ReceiptCreate,
    ReceiptItemCreate,
)
from app.schemas.sales import SalesOrderCreate, SalesOrderItemCreate  # noqa: E402
from app.services import (  # noqa: E402
    after_sale_service,
    purchase_service,
    sales_order_service,
)

_DEMO_SEED = 20261217


async def seed_demo(session: AsyncSession) -> None:
    """演示数据：3 店铺、2 仓库、3 供应商、20 SKU、30 采购单、
    最近 30 天 200 张销售订单、约 10 张退货单。已存在则跳过（幂等）。"""
    rng = random.Random(_DEMO_SEED)

    # 幂等判定：seed_base 只建 1 个店铺，第 2 个店铺存在即说明演示数据已灌过
    shop_count = await session.scalar(select(func.count()).select_from(Shop))
    if (shop_count or 0) > 1:
        return

    await seed_base(session)

    # 1) 主数据：再建 2 店铺、1 仓库、2 供应商、SPU×4 + SKU×20
    warehouses = list((await session.scalars(select(Warehouse).order_by(Warehouse.id))).all())
    suppliers = list((await session.scalars(select(Supplier).order_by(Supplier.id))).all())
    warehouses.append(
        Warehouse(code="WH002", name="华东分仓", address="苏州市工业园区 2 号", is_active=True)
    )
    suppliers.append(
        Supplier(code="SUP002", name="华东供应商", contact="李四", phone="13900000001")
    )
    suppliers.append(
        Supplier(code="SUP003", name="华南供应商", contact="王五", phone="13900000002")
    )
    session.add_all(warehouses[1:] + suppliers[1:])  # 新增的仓库与供应商落库
    session.add_all(
        [
            Shop(
                code=f"SHOP{i:03d}",
                name=f"演示店铺{i}",
                platform="mock",
                platform_shop_token=secrets.token_hex(16),
                is_active=True,
            )
            for i in (2, 3)
        ]
    )
    spus = [
        Spu(
            spu_code=f"DEMO-SPU-{cat:02d}",
            name=f"演示商品·{name}",
            category=cat_name,
            brand="演示品牌",
            status="active",
        )
        for cat, (name, cat_name) in enumerate(
            [("T恤", "服饰"), ("马克杯", "家居"), ("蓝牙耳机", "数码"), ("笔记本", "文具")], start=1
        )
    ]
    session.add_all(spus)
    await session.flush()

    skus: list[Sku] = []
    for i in range(20):
        spu = spus[i % len(spus)]
        sku = Sku(
            spu_id=spu.id,
            sku_code=f"DEMO-SKU-{i + 1:03d}",
            name=f"{spu.name} 规格{i % 4 + 1}",
            spec=f"规格 {i % 4 + 1}",
            unit="件",
            cost_price=Decimal(rng.randint(5, 40)).quantize(Decimal("0.01")),
            sale_price=Decimal(rng.randint(30, 120)).quantize(Decimal("0.01")),
            safe_stock=rng.choice([5, 10, 20]),
            status="active",
        )
        skus.append(sku)
    session.add_all(skus)
    await session.commit()
    warehouses = list((await session.scalars(select(Warehouse).order_by(Warehouse.id))).all())

    # 2) 采购：30 张单，绝大多数走完全流程（收货入库）
    for i in range(30):
        supplier = rng.choice(suppliers)
        warehouse = rng.choice(warehouses)
        picked = rng.sample(skus, rng.randint(1, 3))
        items = [PurchaseOrderItemCreate(sku_id=s.id, qty=rng.randint(20, 80)) for s in picked]
        po = await purchase_service.create_purchase_order(
            session,
            1,
            PurchaseOrderCreate(
                supplier_id=supplier.id,
                warehouse_id=warehouse.id,
                remark="演示采购",
                items=items,
            ),
        )
        await purchase_service.submit_purchase_order(session, 1, po["id"])
        await purchase_service.approve_purchase_order(session, 1, po["id"])
        # 27 张收齐，3 张部分收货（停住演示 partially_received）
        full = i < 27
        receipt_items = []
        for item in po["items"]:
            qty = item["qty"] if full else max(1, item["qty"] // 2)
            receipt_items.append(ReceiptItemCreate(purchase_order_item_id=item["id"], qty=qty))
        await purchase_service.receive_purchase_order(
            session, 1, po["id"], ReceiptCreate(remark="演示收货", items=receipt_items)
        )

    # 3) 销售：最近 30 天 200 张，状态分布 60% completed / 20% shipped /
    #    10% audited / 5% pending / 5% cancelled；created_at 回写铺开时间线
    status_plan = (
        ["completed"] * 120
        + ["shipped"] * 40
        + ["audited"] * 20
        + ["pending"] * 10
        + ["cancelled"] * 10
    )
    rng.shuffle(status_plan)

    completed_ids: list[int] = []
    for i, plan in enumerate(status_plan):
        shop_row = await _random_shop(session, rng)
        qty = rng.randint(1, 3)
        # 从有足够可用库存的行里选 (sku, warehouse)，保证审核锁库能成功
        inv_row = await _pick_stocked_inventory(session, rng, qty)
        result = await sales_order_service.create_sales_order(
            session,
            1,
            SalesOrderCreate(
                shop_id=shop_row.id,
                warehouse_id=inv_row.warehouse_id,
                receiver_name=f"演示收件人{i}",
                receiver_phone="13800000000",
                receiver_address="演示地址 1 号",
                items=[SalesOrderItemCreate(sku_id=inv_row.sku_id, qty=qty)],
            ),
            idempotency_key=f"demo-{i:04d}",
        )
        so_id = result.order.id
        days_ago = rng.randint(0, 29)
        await _backdate_order(session, so_id, days_ago)

        if plan == "pending":
            continue
        if plan == "cancelled":
            await sales_order_service.cancel_sales_order(session, 1, so_id, "演示取消")
            await _backdate_order(session, so_id, days_ago)
            continue
        await sales_order_service.audit_sales_order(session, 1, so_id)
        if plan == "audited":
            continue
        await sales_order_service.ship_sales_order(session, 1, so_id, "顺丰", f"DEMO{i:06d}")
        if plan == "shipped":
            continue
        await sales_order_service.complete_sales_order(session, 1, so_id)
        completed_ids.append(so_id)

    # 4) 售后：从已完成订单挑 10 张走 退货全流程
    for so_id in completed_ids[:10]:
        detail = await sales_order_service.get_sales_order_detail(session, so_id)
        item = detail["items"][0]
        rt = await after_sale_service.create_return_order(
            session,
            1,
            ReturnOrderCreate(
                sales_order_id=so_id,
                reason="演示退货",
                items=[ReturnOrderItemCreate(sales_order_item_id=item["id"], qty=item["qty"])],
            ),
        )
        await after_sale_service.approve_return_order(session, 1, rt["id"])
        await after_sale_service.receive_return_order(session, 1, rt["id"])
        await after_sale_service.refund_return_order(session, 1, rt["id"])

    logger.info("演示数据灌入完成：30 采购单 / 200 销售订单 / 10 退货单")


async def _random_shop(session: AsyncSession, rng) -> Shop:
    shops = (await session.scalars(select(Shop).where(Shop.is_active).order_by(Shop.id))).all()
    return rng.choice(shops)


async def _pick_stocked_inventory(session: AsyncSession, rng, qty: int) -> Inventory:
    """随机挑一行可用库存 >= qty 的库存行；没有则退化为任意一行（兜底不抛错）。"""
    rows = (
        await session.scalars(
            select(Inventory).where(Inventory.qty_available >= qty).order_by(Inventory.id)
        )
    ).all()
    if rows:
        return rng.choice(rows)
    return rng.choice((await session.scalars(select(Inventory).order_by(Inventory.id))).all())


async def _backdate_order(session: AsyncSession, so_id: int, days_ago: int) -> None:
    """把订单 created_at 回写到「北京现在 - days_ago 天的中午」，铺开 30 天时间线。"""
    from sqlalchemy import update

    now_utc = datetime.now(timezone.utc)
    beijing = now_utc.astimezone(timezone(timedelta(hours=8)))
    noon = beijing.replace(hour=12, minute=0, second=0, microsecond=0) - timedelta(days=days_ago)
    await session.execute(
        update(SalesOrder)
        .where(SalesOrder.id == so_id)
        .values(created_at=noon.astimezone(timezone.utc))
    )
    await session.commit()
