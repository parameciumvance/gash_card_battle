"""執行統計(battle-api「執行環境中繼資訊」的 runtime):NPC 思考時間與事件迴圈延遲。

只在記憶體,服務重啟後歸零;只有統計數字,不含房號、玩家或牌組。超過門檻時寫 WARNING
(沒有設定 logging,WARNING 以上才會出現在 docker logs;房號只寫進 log,不出現在 /api/meta)。
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections import deque
from contextlib import contextmanager

_log = logging.getLogger(__name__)

SLOW_NPC_S = 0.5              # NPC 一次思考超過這個時間就警告
SLOW_LAG_S = 0.5              # 事件迴圈延遲超過這個時間就警告
LAG_INTERVAL_S = 0.5          # 量測事件迴圈延遲的間隔
LAG_WINDOW_S = 600            # p95 的範圍:最近 10 分鐘


def _ms(seconds: float | None) -> int | None:
    return None if seconds is None else round(seconds * 1000)


def _quantile(values, q: float) -> float | None:
    """由小到大第 ⌈q·n⌉ 個(n 筆時 p50 為中間偏上、p95 不會落在最大值以外)。"""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * q))]


class RuntimeStats:
    def __init__(self, recent: int = 1000, lag_samples: int = round(LAG_WINDOW_S / LAG_INTERVAL_S)):
        self._lock = threading.Lock()      # NPC 的思考在別的執行緒記錄
        self._npc = deque(maxlen=recent)
        self._npc_count = self._npc_slow = self._thinking = 0
        self._lag = deque(maxlen=lag_samples)
        self._lag_max: float | None = None

    @contextmanager
    def thinking(self):
        with self._lock:
            self._thinking += 1
        try:
            yield
        finally:
            with self._lock:
                self._thinking -= 1

    def record_npc(self, seconds: float, *, room: str, level: str) -> None:
        with self._lock:
            self._npc.append(seconds)
            self._npc_count += 1
            slow = seconds >= SLOW_NPC_S
            self._npc_slow += slow
            thinking = self._thinking
        if slow:
            _log.warning("NPC 思考 %dms(房間 %s,難度 %s,同時思考中 %d)", _ms(seconds), room, level, thinking)

    def record_lag(self, seconds: float) -> None:
        with self._lock:
            self._lag.append(seconds)
            self._lag_max = seconds if self._lag_max is None else max(self._lag_max, seconds)
        if seconds >= SLOW_LAG_S:
            _log.warning("事件迴圈延遲 %dms", _ms(seconds))

    def snapshot(self) -> dict:
        with self._lock:
            npc, lag = list(self._npc), list(self._lag)
            return {
                "npc_decide": {"count": self._npc_count, "recent": len(npc), "p50_ms": _ms(_quantile(npc, .5)),
                               "p95_ms": _ms(_quantile(npc, .95)), "max_ms": _ms(max(npc, default=None)),
                               "slow": self._npc_slow, "thinking": self._thinking},
                "loop_lag": {"window_s": LAG_WINDOW_S, "p95_ms": _ms(_quantile(lag, .95)), "max_ms": _ms(self._lag_max)},
            }


async def monitor_loop_lag(stats: RuntimeStats, interval: float = LAG_INTERVAL_S) -> None:
    """每 interval 秒醒來一次,記錄實際晚了多久:其他請求在事件迴圈上要等的時間。"""
    loop = asyncio.get_running_loop()
    while True:
        start = loop.time()
        await asyncio.sleep(interval)
        stats.record_lag(max(0.0, loop.time() - start - interval))


def timed(fn, *args, **kwargs):
    """執行 fn,回傳 (結果, 經過秒數)。"""
    start = time.perf_counter()
    result = fn(*args, **kwargs)
    return result, time.perf_counter() - start
