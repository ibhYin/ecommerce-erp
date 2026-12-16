"""单号生成测试。"""

from __future__ import annotations

import re

from redis.exceptions import RedisError

from app.utils import order_no

_ORDER_NO_RE = re.compile(r"^(PO|PR|SO|RT)\d{8}\d{6}$")


async def test_order_no_format():
    no = await order_no.next_order_no("SO")
    assert _ORDER_NO_RE.match(no), no


async def test_sequence_increments():
    first = await order_no.next_order_no("SO")
    second = await order_no.next_order_no("SO")
    assert int(second[-6:]) == int(first[-6:]) + 1


async def test_fallback_without_redis(monkeypatch):
    """Redis 挂掉也要能给出格式合法的单号（靠唯一索引兜底防重）。"""

    def _broken():
        raise RedisError("connection refused")

    monkeypatch.setattr(order_no, "get_async_redis", _broken)
    no = await order_no.next_order_no("PO")
    assert _ORDER_NO_RE.match(no), no


def test_sync_version_fallback(monkeypatch):
    """Celery 用的同步版本，Redis 挂掉同样退化可用。"""

    def _broken():
        raise RedisError("connection refused")

    monkeypatch.setattr(order_no, "get_sync_redis", _broken)
    no = order_no.next_order_no_sync("PR")
    assert _ORDER_NO_RE.match(no), no
