"""pytest 全局夹具。

任务 0.4 先提供 app/client（健康检查测试依赖）；任务 0.6 扩展数据库与 Redis 夹具。
"""

import os

# 必须在导入 app 之前设置：Settings 用它决定连测试库还是开发库
os.environ.setdefault("APP_ENV", "test")

import httpx
import pytest

from app.main import app as fastapi_app


@pytest.fixture
def app():
    return fastapi_app


@pytest.fixture
async def client(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
