"""pytest 全局夹具。

- 测试库 erp_test：表结构由 Alembic 迁移建出（不用 create_all），会话开始时重建，
  保证迁移脚本每次跑测试都被验证。
- 每个测试开始前：清空全部业务表 + 清空 Redis 15 号库；
  基础种子（seed_base）在 Phase 1 任务 1.3 完成后接入本钩子。
"""

import os

# 必须在导入 app 之前设置：Settings 用它决定连测试库还是开发库
os.environ.setdefault("APP_ENV", "test")

from pathlib import Path

import httpx
import pymysql
import pytest
import redis.asyncio as aioredis
from alembic.config import Config
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from alembic import command
from app.core.config import settings
from app.db.base import Base
from app.db.init_data import seed_base
from app.main import app as fastapi_app
from app.models.enums import BizType
from app.models.master import Shop, Sku, Supplier, Warehouse
from app.services.inventory_service import InventoryService
from tests.helpers import login

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _recreate_test_db() -> None:
    """DROP + CREATE 测试库（同步短连接；erp 账号有 erp_test 的全部权限）。"""
    conn = pymysql.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password,
    )
    try:
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {settings.db_test_name}")
            cur.execute(
                f"CREATE DATABASE {settings.db_test_name} "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
            )
        conn.commit()
    finally:
        conn.close()


def _run_migrations() -> None:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", settings.sync_db_url)
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
async def db_engine() -> AsyncEngine:
    _recreate_test_db()
    _run_migrations()
    engine = create_async_engine(settings.async_db_url, poolclass=NullPool)
    yield engine
    await engine.dispose()


@pytest.fixture(autouse=True)
async def _clean_data(db_engine):
    """每个测试开始前：清空业务表 → 重灌基础种子 → 清空 Redis。"""
    async with db_engine.begin() as conn:
        await conn.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())
        await conn.execute(text("SET FOREIGN_KEY_CHECKS=1"))
    async with AsyncSession(db_engine, expire_on_commit=False) as session:
        await seed_base(session)
    redis_client = aioredis.from_url(settings.redis_url_effective)
    try:
        await redis_client.flushdb()
    finally:
        await redis_client.aclose()
    yield


@pytest.fixture
async def db_session(db_engine):
    async with AsyncSession(db_engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def app():
    return fastapi_app


@pytest.fixture
async def client(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _authed_client(app, username: str):
    """以预置账号登录并返回带令牌头的独立客户端（各夹具实例互不影响）。"""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        data = await login(c, username, settings.seed_admin_password)
        c.headers["Authorization"] = f"Bearer {data['access_token']}"
        yield c


@pytest.fixture
async def admin_user(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        return await login(c, "admin", settings.seed_admin_password)


@pytest.fixture
async def admin_client(app):
    async for c in _authed_client(app, "admin"):
        yield c


@pytest.fixture
async def warehouse_client(app):
    async for c in _authed_client(app, "warehouse01"):
        yield c


@pytest.fixture
async def cs_client(app):
    async for c in _authed_client(app, "cs01"):
        yield c


# ---- Phase 2 夹具：supplier/warehouse/shop 直接取基础种子的那一条（顺带验证种子），
#      spu/sku 通过接口新建（顺带验证主数据接口）。
#      注意都用独立短会话查询：共享的 db_session 一旦先开查询，
#      REPEATABLE READ 快照会看不到之后 API 写入的数据。----


async def _fetch_one(db_engine, model):
    async with AsyncSession(db_engine, expire_on_commit=False) as session:
        return (await session.scalars(select(model))).one()


@pytest.fixture
async def warehouse(db_engine):
    return await _fetch_one(db_engine, Warehouse)


@pytest.fixture
async def supplier(db_engine):
    return await _fetch_one(db_engine, Supplier)


@pytest.fixture
async def shop(db_engine):
    return await _fetch_one(db_engine, Shop)


@pytest.fixture
async def spu(admin_client):
    resp = await admin_client.post(
        "/api/v1/spus", json={"spu_code": "SPU-T-0001", "name": "测试 SPU"}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]


@pytest.fixture
async def sku(admin_client, spu, db_engine):
    resp = await admin_client.post(
        "/api/v1/skus",
        json={
            "spu_id": spu["id"],
            "sku_code": "SKU-T-0001",
            "name": "测试 SKU",
            "sale_price": "25.50",
        },
    )
    assert resp.status_code == 201, resp.text
    # 回查 ORM 对象：服务层/并发测试直接用属性访问（sku.id）
    async with AsyncSession(db_engine, expire_on_commit=False) as session:
        return await session.get(Sku, resp.json()["data"]["id"])


@pytest.fixture
def seed_stock(db_engine):
    """灌库存：`await seed_stock(sku_id, warehouse_id, qty)`。

    内部走 InventoryService.increase 并提交，保证流水与余额自洽。
    """

    async def _seed(sku_id: int, warehouse_id: int, qty: int) -> None:
        async with AsyncSession(db_engine, expire_on_commit=False) as session:
            await InventoryService.increase(
                session, sku_id, warehouse_id, qty, BizType.PURCHASE_RECEIPT, "SEED-STOCK"
            )
            await session.commit()

    return _seed
