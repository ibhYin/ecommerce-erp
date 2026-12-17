"""容器内一次性入口：迁移后灌基础种子 + 演示数据（幂等）。

由 deploy/docker-compose.yml 的 migrate 服务调用，等价于宿主机的
`make migrate && make seed-demo`。
"""

from __future__ import annotations

import asyncio

from app.db.async_engine import AsyncSessionLocal, engine
from app.db.init_data import seed_base, seed_demo


async def main() -> None:
    try:
        async with AsyncSessionLocal() as session:
            await seed_base(session)
            await seed_demo(session)
    finally:
        # 事件循环关闭前释放连接，避免 aiomysql 连接 GC 报错
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
