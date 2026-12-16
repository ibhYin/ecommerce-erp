"""时区工具：「今日」等业务口径按北京自然日计算，存储仍是 UTC。

Phase 4 的看板先用到；Phase 5 会补单元测试与趋势接口。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

_SHANGHAI = timezone(timedelta(hours=8))
_UTC = timezone.utc


def shanghai_today_range(now_utc: datetime) -> tuple[datetime, datetime]:
    """北京时间「今日」对应的 UTC 起止区间，左闭右开 [start, end)。

    传入 naive datetime 时按 UTC 处理。
    """
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=_UTC)
    beijing = now_utc.astimezone(_SHANGHAI)
    start_beijing = beijing.replace(hour=0, minute=0, second=0, microsecond=0)
    start = start_beijing.astimezone(_UTC)
    return start, start + timedelta(days=1)
