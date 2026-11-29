"""测试辅助函数：接口调用与造数。命名以实施计划「文件结构」一节为准。"""

from __future__ import annotations


async def login(client, username: str, password: str) -> dict:
    """登录并返回 data 字段；内部断言成功。"""
    resp = await client.post(
        "/api/v1/auth/login", json={"username": username, "password": password}
    )
    assert resp.status_code == 200, f"登录失败: {resp.status_code} {resp.text}"
    return resp.json()["data"]
