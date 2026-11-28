"""应用入口：create_app 组装中间件、异常处理器与路由。"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.health import router as health_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.core.request_id import RequestIDMiddleware

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    setup_logging()
    app = FastAPI(
        title="电商 ERP Demo",
        version="0.1.0",
        description="面试演示项目：采购 → 入库 → 库存 → 销售订单 → 发货 → 售后",
    )
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(health_router, prefix=API_PREFIX)
    return app


app = create_app()
