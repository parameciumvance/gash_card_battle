"""執行統計(battle-api「執行環境中繼資訊」,npc-decide-off-loop):NPC 思考時間與事件迴圈延遲。
只有統計數字,不含房號、玩家或牌組等對局資訊。"""
import asyncio
import logging
import time

from fastapi.testclient import TestClient

from gash.api import app as api
from gash.api.runtime_stats import LAG_WINDOW_S, RuntimeStats, monitor_loop_lag

EMPTY = {"npc_decide": {"count": 0, "recent": 0, "p50_ms": None, "p95_ms": None, "max_ms": None, "slow": 0,
                        "thinking": 0},
         "loop_lag": {"window_s": LAG_WINDOW_S, "p95_ms": None, "max_ms": None}}


def test_empty_snapshot():
    assert RuntimeStats().snapshot() == EMPTY


def test_npc_decide_stats():
    stats = RuntimeStats(recent=4)
    for ms in (10, 20, 30, 40, 900):
        stats.record_npc(ms / 1000, room="R1", level="normal")
    npc = stats.snapshot()["npc_decide"]
    assert npc["count"] == 5 and npc["recent"] == 4                       # 近期只保留最近 4 次
    assert npc["p50_ms"] == 40 and npc["p95_ms"] == 900 and npc["max_ms"] == 900
    assert npc["slow"] == 1                                               # 超過 0.5 秒


def test_thinking_counter():
    stats = RuntimeStats()
    with stats.thinking():
        with stats.thinking():
            assert stats.snapshot()["npc_decide"]["thinking"] == 2
    assert stats.snapshot()["npc_decide"]["thinking"] == 0


def test_slow_decisions_and_lag_are_warned(caplog):
    stats = RuntimeStats()
    with caplog.at_level(logging.WARNING, logger="gash.api.runtime_stats"):
        stats.record_npc(0.1, room="R1", level="normal")
        stats.record_lag(0.1)
        assert caplog.records == []
        stats.record_npc(0.6, room="R2", level="normal")
        stats.record_lag(0.7)
    text = caplog.text
    assert "R2" in text and "600" in text and "700" in text and "R1" not in text


def test_lag_stats_window_and_max():
    stats = RuntimeStats(lag_samples=3)
    for ms in (5, 400, 6, 7, 8):
        stats.record_lag(ms / 1000)
    lag = stats.snapshot()["loop_lag"]
    assert lag["p95_ms"] == 8 and lag["max_ms"] == 400                    # p95 只看近期,max 是啟動以來


def test_monitor_measures_blocking():
    stats = RuntimeStats()

    async def run():
        task = asyncio.create_task(monitor_loop_lag(stats, interval=0.01))
        await asyncio.sleep(0.05)
        time.sleep(0.2)                                                   # 卡住事件迴圈
        await asyncio.sleep(0.05)
        task.cancel()

    asyncio.run(run())
    assert stats.snapshot()["loop_lag"]["max_ms"] >= 150


def test_meta_reports_runtime(monkeypatch):
    stats = RuntimeStats()
    for _ in range(3):
        stats.record_npc(0.02, room="R9", level="normal")
    monkeypatch.setattr(api, "STATS", stats)
    meta = TestClient(api.app).get("/api/meta").json()
    assert set(meta) == {"assets", "version", "runtime", "first_page_blocked"}
    npc = meta["runtime"]["npc_decide"]
    assert npc["count"] == 3 and npc["p50_ms"] == 20 and npc["max_ms"] == 20
    assert "R9" not in str(meta["runtime"])                                # 不含房號
