"""种子脚本入口：python scripts/seed_data.py [--demo]

在仓库根目录或任意目录运行均可；内部走应用的异步引擎与配置。
--demo 追加演示数据（30 采购单 / 200 销售订单 / 10 退货单，已存在则跳过）。
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.db.async_engine import AsyncSessionLocal, engine
from app.db.init_data import seed_base, seed_demo


async def main(demo: bool) -> None:
    try:
        async with AsyncSessionLocal() as session:
            await seed_base(session)
            if demo:
                await seed_demo(session)
    finally:
        # 在事件循环关闭前释放连接池，避免退出时 aiomysql 连接 GC 报错
        await engine.dispose()
    if demo:
        print("种子完成（基础 + 演示数据；演示数据已存在时自动跳过）")
    else:
        print("基础种子完成（权限/角色/账号/仓库/供应商/店铺）")


if __name__ == "__main__":
    asyncio.run(main(demo="--demo" in sys.argv))
