"""权限码枚举完整性测试（设计文档 §6.5 角色表与 §8 接口清单）。"""

from __future__ import annotations

from app.core.permissions import PermissionCode


def test_every_permission_code_has_resource_and_action():
    for code in PermissionCode:
        resource, action = code.value.split(":")
        assert resource and action


# 设计文档要求存在的权限码，一个都不能少
REQUIRED_CODES = {
    # 系统管理
    "user:read",
    "user:create",
    "user:update",
    "role:read",
    "role:create",
    "role:update",
    "audit_log:read",
    # 看板 / 库存
    "dashboard:read",
    "inventory:read",
    # 主数据
    "spu:read",
    "spu:create",
    "spu:update",
    "sku:read",
    "sku:create",
    "sku:update",
    "warehouse:read",
    "warehouse:create",
    "warehouse:update",
    "supplier:read",
    "supplier:create",
    "supplier:update",
    "shop:read",
    "shop:create",
    "shop:update",
    # 采购
    "purchase_order:create",
    "purchase_order:read",
    "purchase_order:submit",
    "purchase_order:approve",
    "purchase_order:cancel",
    "purchase_order:receive",
    # 销售
    "sales_order:create",
    "sales_order:read",
    "sales_order:audit",
    "sales_order:ship",
    "sales_order:complete",
    "sales_order:cancel",
    # 售后
    "return_order:create",
    "return_order:read",
    "return_order:approve",
    "return_order:receive",
    "return_order:refund",
    "return_order:reject",
    # 平台
    "platform_order:read",
    "platform_order:generate",
    "platform_order:retry",
}


def test_all_required_permission_codes_present():
    values = {c.value for c in PermissionCode}
    missing = REQUIRED_CODES - values
    assert not missing, f"缺少权限码: {sorted(missing)}"
