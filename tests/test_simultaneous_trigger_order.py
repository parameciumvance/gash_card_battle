"""同時誘發的順序(simultaneous-trigger-order):同一件事使 2 種以上卡號的效果誘發時,由回合玩家逐一選順序。

規則書第 45 頁「効果の競合」、第 47 頁 Q&A「さまざまな効果が同時に発生したときには…ターンプレイヤーが解決の順番を決めます」。"""
import random

import pytest

from gash import npc
from gash.engine import state as state_mod
from gash.engine.awaiting import awaited_player, default_command
from gash.engine.effects import registry as reg
from gash.engine.engine import IllegalCommand, _protect_outcome, _suspend_snapshot, submit
from gash.engine.state import GAME_OVER, NO_MAMODO_EFFECTS
from tests.test_level2 import HEADS, TAILS, Rng, _end_turn, book, mk, to_battle
from tests.test_level3 import add_slot, choose
from tests.test_passive_cannot_use import restrict


def order_options(g):
    """目前必須是順序決策;回傳選項的卡號。"""
    assert g.state.pending is not None and g.state.pending.kind == "effect_order"
    assert all(o["card"] == o["value"] for o in g.state.pending.options)
    return [o["value"] for o in g.state.pending.options]


def sources(events, *types):
    return [e.get("source") for e in events if e["type"] in types]


def discard_game(*stack, p0_extra=(), p1_extra=()):
    """玩家 0(回合玩家)以 M-029 棄掉玩家 1 的負傷魔物 stack;玩家 0 的 M-022 裝有 P-013。
    回傳 (g, 使用 M-029 的事件, 那隻魔物的 UID)。"""
    g, _ = mk(book("M-022"), book("M-001"))
    st = g.state
    st.players[0].slots[0].partner = "P-013"
    for number, partner in p0_extra:
        add_slot(g, 0, number, partner=partner)
    for number, partner in p1_extra:
        add_slot(g, 1, number, partner=partner)
    zeon = add_slot(g, 0, "M-029")
    target = add_slot(g, 1, *stack)
    target.injured = True
    to_battle(g, 0)
    st.players[0].mp, st.players[1].mp = 20, 10
    st.players[0].pos, st.players[1].pos = 10, 10
    return g, zeon.uid, target.uid


def discard(g, zeon_uid):
    return submit(g, {"type": "use_field_ability", "player": 0, "zone": "mamodo", "slot_uid": zeon_uid})


def turn_back_game(*mine, rng=(), restricted=False, coins=(HEADS, HEADS)):
    """玩家 1 在自己的回合用 E-005(coins,兩次正面)回翻 2 頁;mine 為玩家 0 場上的 (魔物, 搭檔)。"""
    g, _ = mk(book("M-001"), book("M-001", "E-005"))
    st = g.state
    for number, partner in mine:
        add_slot(g, 0, number, partner=partner)
    to_battle(g, 0)
    _end_turn(g)
    st.players[1].mp, st.players[1].pos = 10, 6
    st.players[1].book[5] = "E-005"
    if restricted:
        restrict(g, 0, NO_MAMODO_EFFECTS)
    g.rng = Rng(*coins, *rng)
    return g, submit(g, {"type": "use_book_card", "player": 1, "page": 6})


# ---------------------------------------------------------------- 同一次回翻

def test_turn_player_orders_m099_and_p041():
    # 兩張都是玩家 0 的,由回合玩家(玩家 1)選
    g, _ = turn_back_game(("M-099", None), ("M-045", "P-041"), rng=(HEADS,))
    assert g.state.pending.player == 1 and order_options(g) == ["M-099", "P-041"]
    choose(g, "P-041")
    assert g.state.pending.kind == "pick_effect" and g.state.pending.player == 0     # P-041 先
    assert "M-099" not in sources(g.events, "coin_flipped")
    choose(g, "book")
    while g.state.pending is not None and g.state.pending.kind == "protect":
        choose(g, None)
    assert g.state.pending is None                                                   # 只剩 M-099:不再詢問
    assert sources(g.events, "coin_flipped")[-3:] == ["E-005", "E-005", "M-099"]
    assert g.state.players[1].pos == 2 + 2 + 6                                       # 回翻 2 頁,1 傷害,翻 3 頁
    assert [e["seq"] for e in g.events] == list(range(len(g.events)))


def test_turn_player_may_resolve_m099_first():
    g, _ = turn_back_game(("M-099", None), ("M-045", "P-041"), rng=(TAILS,))
    choose(g, "M-099")
    assert sources(g.events, "coin_flipped")[-3:] == ["E-005", "E-005", "M-099"]
    assert g.state.pending.kind == "pick_effect" and g.state.pending.player == 0


def test_three_cards_asked_until_one_number_left():
    g, _ = turn_back_game(("M-099", None), ("M-001", "P-019"), ("M-045", "P-041"), rng=(TAILS,))
    assert order_options(g) == ["M-099", "P-019", "P-041"]
    choose(g, "P-019")
    assert g.state.players[1].mp == 10 - 4
    assert order_options(g) == ["M-099", "P-041"]
    choose(g, "M-099")
    assert g.state.pending.kind == "pick_effect"


def test_forward_turn_does_not_ask():
    # 往前翻不是回翻:兩張都沒有誘發
    g, events = turn_back_game(("M-099", None), ("M-045", "P-041"), coins=(TAILS, TAILS))
    assert [e["count"] for e in events if e["type"] == "pages_turned"] == [2]
    assert g.state.pending is None and sources(events, "coin_flipped") == ["E-005", "E-005"]


def test_restricted_card_not_listed():
    g, _ = turn_back_game(("M-099", None), ("M-045", "P-041"), restricted=True)
    assert g.state.pending.kind == "pick_effect"                                     # 只有 P-041 誘發
    assert "M-099" not in sources(g.events, "coin_flipped")


def test_illegal_order_keeps_state():
    g, _ = turn_back_game(("M-099", None), ("M-045", "P-041"))
    before, n = g.state.players[1].pos, len(g.events)
    for value in ("P-013", None, 0):
        with pytest.raises(IllegalCommand) as e:
            choose(g, value)
        assert e.value.code == "choose.invalid"
        assert order_options(g) == ["M-099", "P-041"]
        assert (g.state.players[1].pos, len(g.events)) == (before, n)


def test_jammer_restores_ordered_triggers():
    g, _ = turn_back_game(("M-099", None), ("M-001", "P-019"), ("M-032", None), rng=(HEADS,))
    choose(g, "M-099")
    st = g.state
    assert st.pending.kind == "jammer_negate" and st.players[1].mp == 6
    choose(g, "M-032")
    assert (st.players[1].pos, st.players[1].mp) == (6, 10)


# ---------------------------------------------------------------- 魔物入墓

@pytest.mark.parametrize("first", ["P-013", "M-028"])
def test_detached_armor_orders_p013_and_m028(first):
    g, zeon, target = discard_game("M-028", "M-027")
    n = len(g.events)
    discard(g, zeon)
    assert g.state.pending.player == 0 and order_options(g) == ["P-013", "M-028"]
    choose(g, first)
    second = {"P-013": "M-028", "M-028": "P-013"}[first]
    assert g.state.pending is None
    assert sources(g.events[n:], "pages_turned") == [first, second]
    assert (g.state.players[0].pos, g.state.players[1].pos) == (10 + 4, 10 + 2)
    assert g.state.slot_by_uid(1, target).stack == ["M-028"]


@pytest.mark.parametrize("first,over,pos", [("M-097", False, 32), ("P-013", True, None)])
def test_order_decides_loss(first, over, pos):
    # 玩家 1 在最後一頁:先回翻 1 頁就不落敗,先被翻 1 頁就落敗,M-097 不再解決
    g, zeon, _ = discard_game("M-009", "M-097")
    g.state.players[1].pos = 32
    discard(g, zeon)
    assert order_options(g) == ["P-013", "M-097"]
    n = len(g.events)
    choose(g, first)
    assert (g.state.phase == GAME_OVER) is over
    if over:
        assert "M-097" not in sources(g.events[n:], "pages_turned")
    else:
        assert g.state.players[1].pos == pos


@pytest.mark.parametrize("first", ["P-013", "M-009"])
def test_own_discard_effect_is_ordered(first):
    g, zeon, target = discard_game("M-009")
    discard(g, zeon)
    assert order_options(g) == ["P-013", "M-009"]
    n = len(g.events)
    choose(g, first)
    kinds = [e["type"] for e in g.events[n:] if e["type"] in ("pages_turned", "mp_changed")]
    assert kinds == (["pages_turned", "mp_changed"] if first == "P-013" else ["mp_changed", "pages_turned"])
    assert (g.state.players[1].mp, g.state.players[1].pos) == (14, 12)
    assert g.state.slot_by_uid(1, target) is None


def test_m092_listed_like_any_other():
    g, zeon, _ = discard_game("M-092")
    discard(g, zeon)
    assert order_options(g) == ["P-013", "M-092"]
    choose(g, "M-092")
    assert [s.source for s in g.state.standby] == ["M-092"] and g.state.players[1].pos == 12


def test_blocked_discard_effect_not_listed():
    g, zeon, _ = discard_game("M-009")
    restrict(g, 1, NO_MAMODO_EFFECTS)
    events = discard(g, zeon)
    assert g.state.pending is None
    assert (g.state.players[1].mp, g.state.players[1].pos) == (10, 12)
    assert "effect_blocked" in [e["type"] for e in events]


def test_same_number_not_asked():
    g, zeon, _ = discard_game("M-001", p0_extra=[("M-022", "P-013")])
    events = discard(g, zeon)
    assert g.state.pending is None and sources(events, "pages_turned") == ["P-013", "P-013"]


def test_own_mamodo_discarded_does_not_trigger_p013():
    g, _, _ = discard_game("M-001", p0_extra=[("M-009", None)])
    from gash.engine.engine import _discard_slot
    batch = []
    _discard_slot(g, batch, 0, g.state.players[0].slots[1], reason="effect")
    assert g.state.pending is None and sources(batch, "pages_turned") == []


def test_newly_triggered_effect_resolves_before_the_rest():
    # M-097 的回翻使 P-019 誘發:P-019 先解決,再回到 P-013
    g, zeon, _ = discard_game("M-009", "M-097", p0_extra=[("M-001", "P-019")])
    discard(g, zeon)
    assert order_options(g) == ["P-013", "M-097"]
    n = len(g.events)
    choose(g, "M-097")
    got = [(e["type"], e.get("source")) for e in g.events[n:] if e["type"] in ("pages_turned", "mp_changed")]
    assert [t for t, _ in got] == ["pages_turned", "mp_changed", "pages_turned"]
    assert got[0][1] == "M-097" and got[2][1] == "P-013"
    assert (g.state.players[1].mp, g.state.players[1].pos) == (8, 10)


def test_nested_groups_are_ordered_separately():
    g, zeon, _ = discard_game("M-009", "M-097", p0_extra=[("M-001", "P-019"), ("M-045", "P-041")])
    discard(g, zeon)
    choose(g, "M-097")
    assert order_options(g) == ["P-019", "P-041"]                  # 不含還沒解決的 P-013
    choose(g, "P-041")
    assert g.state.pending.kind == "pick_effect"
    n = len(g.events)
    choose(g, "book")
    while g.state.pending is not None and g.state.pending.kind == "protect":
        choose(g, None)
    assert g.state.pending is None and g.state.players[1].mp == 8
    assert sources(g.events[n:], "pages_turned")[-1] == "P-013"
    assert [e["seq"] for e in g.events] == list(range(len(g.events)))


# ---------------------------------------------------------------- 收集到的都解決、深度上限

class _Always:
    def test(self, game, ctx):
        return True


def _chain(monkeypatch, length):
    """測試用:T 事件使場上的 M-001 誘發,再發出下一個 T 事件,共 length 層。回傳解決過的層數。"""
    done = []

    def handler(game, batch, owner, slot, ev):
        done.append(ev["n"])
        if ev["n"] < length:
            game.emit(batch, "t_chain", n=ev["n"] + 1)
    monkeypatch.setitem(reg.TRIGGERS, "t_chain", [reg.Trigger("M-001", _Always(), handler)])
    return done


def test_deep_chain_all_resolved(monkeypatch):
    g, _ = mk(book("M-001"), book("M-002"))
    done = _chain(monkeypatch, state_mod.MAX_TRIGGER_DEPTH)
    g.emit([], "t_chain", n=1)
    assert state_mod.MAX_TRIGGER_DEPTH == 20 and done == list(range(1, 21))


def test_too_deep_chain_raises(monkeypatch):
    g, _ = mk(book("M-001"), book("M-002"))
    _chain(monkeypatch, 21)
    with pytest.raises(RuntimeError, match="誘發"):
        g.emit([], "t_chain", n=1)
    assert g._trigger_depth == 0


def test_collected_effect_resolves_after_source_left(monkeypatch):
    # 誘發當下判斷一次:第一個效果使另一個的來源離場,另一個照樣解決
    g, _ = mk(book("M-001"), book("M-002"))
    add_slot(g, 0, "M-001")
    done = []

    def handler(game, batch, owner, slot, ev):
        done.append(slot.uid)
        game.state.players[0].slots = [s for s in game.state.players[0].slots if s is slot]
    uids = [s.uid for s in g.state.players[0].slots]
    monkeypatch.setitem(reg.TRIGGERS, "t_gone", [reg.Trigger("M-001", _Always(), handler)])
    g.emit([], "t_gone")
    assert done == uids


# ---------------------------------------------------------------- 快照、代打、NPC、預告

def test_snapshot_only_when_order_may_be_asked():
    g, _ = mk(book("M-001"), book("M-002"))
    assert _suspend_snapshot(g) is None
    g.state.players[0].slots[0].partner = "P-013"
    assert _suspend_snapshot(g) is None                            # 只有 1 種:不可能詢問
    g.state.players[1].book[20] = "M-009"
    assert _suspend_snapshot(g) is not None


def test_every_orderable_table_counts():
    want = {t.number for ts in reg.TRIGGERS.values() for t in ts} | set(reg.ON_DISCARD) | set(reg.KEEP_UNDER_ON_DISCARD)
    assert {"P-013", "P-019", "P-030", "M-028", "M-009", "M-092", "M-097"} <= want
    assert reg.orderable_cards() == want


def test_timeout_default_answers_order():
    g, zeon, _ = discard_game("M-009")
    discard(g, zeon)
    assert awaited_player(g) == 0
    submit(g, {**default_command(g), "player": 0})
    assert g.state.pending is None and g.state.players[1].mp == 14


def test_npc_answers_order():
    g, zeon, _ = discard_game("M-009", "M-097")
    discard(g, zeon)
    ranked = npc.decide(g, 0, "normal", random.Random(1))
    assert ranked[0]["type"] == "choose" and ranked[0]["value"] in ("P-013", "M-097")
    assert npc.submit_ranked(g, 0, ranked) is not None
    assert g.state.pending is None


def test_protect_preview_still_tells_leaving_when_order_is_asked():
    # 負傷的 M-009 保護會離場;離場後要問順序,預告仍說得出會離場
    g, _ = mk(book("M-022", "S-001"), book("M-001"))
    g.state.players[0].slots[0].partner = "P-013"
    guard = add_slot(g, 1, "M-009")
    guard.injured = True
    g.state.players[0].mp = 10
    to_battle(g, 0)
    from gash.engine.engine import _start_damage
    batch = []
    _start_damage(g, batch, [{"kind": "book", "player": 1, "amount": 1}],
                  {"cause": "effect", "source": "T", "source_player": 0, "amount": 1})
    assert g.state.pending.kind == "protect"
    assert _protect_outcome(g, 1, guard.uid, 0) is not None


# ---------------------------------------------------------------- 給畫面的資訊

def test_order_choice_tells_cause():
    g, zeon, _ = discard_game("M-009", "M-097")
    discard(g, zeon)
    cause = g.state.pending.info["cause"]
    assert (cause["type"], cause["player"], cause["card"]) == ("card_discarded", 1, "M-097")


def test_nested_order_choice_tells_its_own_cause():
    g, _ = turn_back_game(("M-099", None), ("M-001", "P-041"))
    cause = g.state.pending.info["cause"]
    assert cause["type"] == "pages_turned" and cause["player"] == 1 and cause["count"] < 0


@pytest.mark.parametrize("first", ["P-013", "M-028"])
def test_each_effect_announced_once_before_resolving(first):
    g, zeon, _ = discard_game("M-028", "M-027")
    n = len(g.events)
    discard(g, zeon)
    assert "trigger_resolving" not in [e["type"] for e in g.events[n:]]                # 還在問順序,沒有開始解決
    choose(g, first)
    second = {"P-013": "M-028", "M-028": "P-013"}[first]
    owner = {"P-013": 0, "M-028": 1}
    shown = [(e["type"], e.get("card") or e.get("source")) for e in g.events[n:]
             if e["type"] in ("trigger_resolving", "pages_turned")]
    assert shown == [("trigger_resolving", first), ("pages_turned", first),
                     ("trigger_resolving", second), ("pages_turned", second)]
    assert [e["player"] for e in g.events[n:] if e["type"] == "trigger_resolving"] == [owner[first], owner[second]]


def test_single_effect_announced_before_its_coin():
    g, batch = turn_back_game(("M-099", None))
    types = [(e["type"], e.get("card") or e.get("source")) for e in g.events]
    at = types.index(("trigger_resolving", "M-099"))
    assert types[at + 1] == ("coin_flipped", "M-099")


# ---------------------------------------------------------------- NPC 自我對戰

def _pages(*cards):
    """32 頁魔書:cards 重複 2 次,其餘以香草戰術補滿。"""
    fill = ("S-001", "S-002", "S-003", "S-004", "S-005")
    out = list(cards) * 2
    return out + [fill[i % 5] for i in range(32 - len(out))]


SELFPLAY_BOOKS = (
    _pages("M-022", "P-013", "M-029", "M-099", "M-045", "P-041", "P-019", "M-001"),
    _pages("M-009", "M-097", "M-028", "S-048", "M-027", "E-005", "M-092", "P-018"),
)


def selfplay(seed, books=SELFPLAY_BOOKS):
    """雙方 normal NPC 對戰到結束;回傳 (Game, 問過的順序決策數)。"""
    from gash.engine.engine import new_game
    g = new_game(books[0], seed=seed, decks=tuple(list(b) for b in books))
    rngs = [random.Random(f"{seed}:{p}") for p in (0, 1)]
    asked = 0
    for _ in range(3000):
        if g.state.phase == GAME_OVER:
            break
        asked += g.state.pending is not None and g.state.pending.kind == "effect_order"
        p = awaited_player(g)
        assert npc.submit_ranked(g, p, npc.decide(g, p, "normal", rngs[p])) is not None
    assert g.state.phase == GAME_OVER
    return g, asked


@pytest.mark.slow
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_npc_selfplay_asks_order(seed):
    g, asked = selfplay(seed)
    assert [e["seq"] for e in g.events] == list(range(len(g.events)))
    assert asked > 0                                                # 確實走到順序決策
