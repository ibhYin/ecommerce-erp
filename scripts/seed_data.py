"""种子脚本入口：python scripts/seed_data.py

在仓库根目录或任意目录运行均可；内部走应用的异步引擎与配置。
演示数据入口在 Phase 6 加入。
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.db.async_engine import AsyncSessionLocal, engine
from app.db.init_data import seed_base


async def main() -> None:
    try:
        async with AsyncSessionLocal() as session:
            await seed_base(session)
    finally:
        # 在事件循环关闭前释放连接池，避免退出时 aiomysql 连接 GC 报错
        await engine.dispose()
    print("基础种子完成（权限/角色/账号/仓库/供应商/店铺）")


if __name__ == "__main__":
    asyncio.run(main())
