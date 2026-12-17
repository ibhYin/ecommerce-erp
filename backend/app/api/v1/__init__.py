"""v1 版本路由汇总，由 main.py 一次性注册。"""

from fastapi import APIRouter

from app.api.v1 import (
    audit_logs,
    auth,
    dashboard,
    exports,
    health,
    imports,
    inventory,
    mock_platform,
    permissions,
    platform_orders,
    purchase_orders,
    return_orders,
    roles,
    sales_orders,
    shops,
    skus,
    spus,
    suppliers,
    users,
    warehouses,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(roles.router)
api_router.include_router(permissions.router)
api_router.include_router(audit_logs.router)
api_router.include_router(dashboard.router)
api_router.include_router(inventory.router)
api_router.include_router(spus.router)
api_router.include_router(skus.router)
api_router.include_router(warehouses.router)
api_router.include_router(suppliers.router)
api_router.include_router(shops.router)
api_router.include_router(purchase_orders.router)
api_router.include_router(sales_orders.router)
api_router.include_router(return_orders.router)
api_router.include_router(mock_platform.router)
api_router.include_router(platform_orders.router)
api_router.include_router(imports.router)
api_router.include_router(exports.router)
