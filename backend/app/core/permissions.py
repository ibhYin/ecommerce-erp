"""权限码枚举：全部权限码的唯一来源，种子脚本据此同步 permission 表。

格式：资源:动作。新增接口时先在这里加码，再进角色定义。
"""

from __future__ import annotations

import enum


class PermissionCode(str, enum.Enum):
    # 系统管理
    USER_READ = "user:read"
    USER_CREATE = "user:create"
    USER_UPDATE = "user:update"
    ROLE_READ = "role:read"
    ROLE_CREATE = "role:create"
    ROLE_UPDATE = "role:update"
    AUDIT_LOG_READ = "audit_log:read"

    # 看板
    DASHBOARD_READ = "dashboard:read"

    # 主数据
    SPU_READ = "spu:read"
    SPU_CREATE = "spu:create"
    SPU_UPDATE = "spu:update"
    SKU_READ = "sku:read"
    SKU_CREATE = "sku:create"
    SKU_UPDATE = "sku:update"
    WAREHOUSE_READ = "warehouse:read"
    WAREHOUSE_CREATE = "warehouse:create"
    WAREHOUSE_UPDATE = "warehouse:update"
    SUPPLIER_READ = "supplier:read"
    SUPPLIER_CREATE = "supplier:create"
    SUPPLIER_UPDATE = "supplier:update"
    SHOP_READ = "shop:read"
    SHOP_CREATE = "shop:create"
    SHOP_UPDATE = "shop:update"

    # 库存
    INVENTORY_READ = "inventory:read"

    # 采购
    PURCHASE_ORDER_CREATE = "purchase_order:create"
    PURCHASE_ORDER_READ = "purchase_order:read"
    PURCHASE_ORDER_SUBMIT = "purchase_order:submit"
    PURCHASE_ORDER_APPROVE = "purchase_order:approve"
    PURCHASE_ORDER_CANCEL = "purchase_order:cancel"
    PURCHASE_ORDER_RECEIVE = "purchase_order:receive"

    # 销售
    SALES_ORDER_CREATE = "sales_order:create"
    SALES_ORDER_READ = "sales_order:read"
    SALES_ORDER_AUDIT = "sales_order:audit"
    SALES_ORDER_SHIP = "sales_order:ship"
    SALES_ORDER_COMPLETE = "sales_order:complete"
    SALES_ORDER_CANCEL = "sales_order:cancel"

    # 售后
    RETURN_ORDER_CREATE = "return_order:create"
    RETURN_ORDER_READ = "return_order:read"
    RETURN_ORDER_APPROVE = "return_order:approve"
    RETURN_ORDER_RECEIVE = "return_order:receive"
    RETURN_ORDER_REFUND = "return_order:refund"
    RETURN_ORDER_REJECT = "return_order:reject"

    # 平台
    PLATFORM_ORDER_READ = "platform_order:read"
    PLATFORM_ORDER_GENERATE = "platform_order:generate"
    PLATFORM_ORDER_RETRY = "platform_order:retry"
