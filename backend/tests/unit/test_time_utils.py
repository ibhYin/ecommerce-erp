"""时区工具测试。"""

from __future__ import annotations

from datetime import datetime, timezone

from app.utils.time_utils import shanghai_today_range


def test_shanghai_today_range():
    # 北京时间 2026-11-28 23:30 = UTC 15:30，对应的北京自然日是 11-28
    start, end = shanghai_today_range(datetime(2026, 11, 28, 15, 30, tzinfo=timezone.utc))
    assert start == datetime(2026, 11, 27, 16, 0, tzinfo=timezone.utc)
    assert end == datetime(2026, 11, 28, 16, 0, tzinfo=timezone.utc)


def test_shanghai_today_range_utc_midnight():
    # UTC 零点 = 北京早上 8 点，北京日还没换
    start, end = shanghai_today_range(datetime(2026, 11, 28, 0, 0, tzinfo=timezone.utc))
    assert start == datetime(2026, 11, 27, 16, 0, tzinfo=timezone.utc)
    assert end == datetime(2026, 11, 28, 16, 0, tzinfo=timezone.utc)


def test_shanghai_today_range_naive_input_treated_as_utc():
    start, _ = shanghai_today_range(datetime(2026, 11, 28, 15, 30))
    assert start == datetime(2026, 11, 27, 16, 0, tzinfo=timezone.utc)
