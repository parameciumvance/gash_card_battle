"""NPC 依局面複本思考(online-room「NPC 座位的驅動」,npc-decide-off-loop):
複本與原局面得到相同的決定;複本與原局面互不影響。"""
import copy
import json
import pickle
import random

import pytest

from gash import npc
from gash.engine.awaiting import awaited_player
from gash.engine.cards import DATA_DIR
from gash.engine.engine import new_game
from gash.engine.state import GAME_OVER


def pages(name):
    return json.loads((DATA_DIR / f"decks/{name}.json").read_text(encoding="utf-8"))["pages"]


def decision_points(seed=3, a="zeon", b="gash-nakama", limit=400):
    """依序產生自我對戰中的局面(含戰鬥中與中途決策)。"""
    g = new_game(pages(a), seed=seed, decks=(pages(a), pages(b)))
    rngs = [random.Random(f"{seed}:{p}") for p in (0, 1)]
    for _ in range(limit):
        if g.state.phase == GAME_OVER:
            return
        p = awaited_player(g)
        yield g, p, rngs[p]
        npc.submit_ranked(g, p, npc.decide(g, p, "normal", rngs[p]))


def same_rng(rng):
    other = random.Random()
    other.setstate(rng.getstate())
    return other


def test_snapshot_decides_the_same_as_original():
    kinds = set()
    for n, (g, p, rng) in enumerate(decision_points()):
        if n % 3:
            continue
        kinds.add("pending" if g.state.pending else "battle" if g.state.battle else g.state.phase)
        assert npc.decide(npc.decision_snapshot(g), p, "normal", same_rng(rng)) == \
            npc.decide(g, p, "normal", same_rng(rng))
    assert {"pending", "battle"} <= kinds                                    # 涵蓋戰鬥中與中途決策


def test_snapshot_is_independent_of_original():
    g, p, rng = next(x for n, x in enumerate(decision_points()) if n == 40)
    before = pickle.dumps((g.state, g.jammer, g.suspended, g.rng.getstate(), len(g.events)))
    snap = npc.decision_snapshot(g)
    expected = npc.decide(snap, p, "normal", same_rng(rng))
    npc.decide(snap, p, "normal", same_rng(rng))                             # 依複本思考不改動原局面
    assert pickle.dumps((g.state, g.jammer, g.suspended, g.rng.getstate(), len(g.events))) == before
    snap2 = npc.decision_snapshot(g)
    state2 = copy.deepcopy(snap2.state)
    npc.submit_ranked(g, p, npc.decide(g, p, "normal", same_rng(rng)))      # 原局面前進
    assert pickle.dumps(snap2.state) == pickle.dumps(state2)                # 已建立的複本不受影響
    assert npc.decide(snap2, p, "normal", same_rng(rng)) == expected


def test_snapshot_shares_only_read_only_data():
    g, _, _ = next(decision_points())
    snap = npc.decision_snapshot(g)
    assert snap.db is g.db
    for name in ("state", "rng", "events"):
        assert getattr(snap, name) is not getattr(g, name)
    assert snap.events == g.events and snap.rng.getstate() == g.rng.getstate()
    assert snap.previewing == g.previewing
