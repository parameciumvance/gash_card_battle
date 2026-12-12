"""勝負後處理的佇列(battle-resolution-queue):game-engine「勝負後處理的佇列」、effect-tree「效果樹的完成回呼」
「戰鬥出口節點」。"""
import pytest

from gash.engine.effects import registry as reg
from gash.engine.effects import tree as T
from gash.engine.effects.tree import (
    AttackBookDamage, Choose, CounterBookDamage, GainMp, OwnMamodo, ReduceOpponentMp, Sequence, run_effect,
)
from tests.test_level2 import HEADS, TAILS, mk, book
from tests.test_level3 import add_slot, attack, choose, events_of, finish_damage, pass_effects
from tests.test_season6_spells import setup


def _index(g, type_, **match):
    return next(i for i, e in enumerate(g.events)
                if e["type"] == type_ and all(e.get(k) == v for k, v in match.items()))


def _battle_ended_count(g):
    return len(events_of(g.events, "battle_ended"))


# ---------------------------------------------------------------- 「ダメージをあたえたとき」的效果解決完才結束戰鬥

def test_damage_trigger_choice_before_battle_end():
    # S-039「相手の魔本か魔物にダメージをあたえたとき、相手のパートナー1枚を選び、捨て札にする」
    g = setup(("M-022", "S-039"))
    st = g.state
    st.players[1].slots[0].partner = "P-001"
    add_slot(g, 1, "M-002", partner="P-002")
    attack(g, 2)
    pass_effects(g)
    finish_damage(g)
    assert st.pending.kind == "pick_opponent_partner" and st.pending.player == 0
    assert st.battle is not None and _battle_ended_count(g) == 0       # 選擇時戰鬥尚未結束
    choose(g, st.pending.options[0]["value"])
    assert st.pending is None and st.battle is None and _battle_ended_count(g) == 1
    assert _index(g, "card_discarded", zone="partner") < _index(g, "battle_ended")


def test_damage_trigger_book_pick_before_battle_end():
    # S-078「相手の魔本を見て、今のページのカード1枚を選び、捨て札にする」
    g = setup(("M-042", "S-078"), ("M-001", "S-001", "S-002"))
    st = g.state
    attack(g, 2)
    pass_effects(g)
    finish_damage(g)
    while st.pending is not None and st.pending.kind != "pick_opponent_book_card":
        choose(g, None)                                                  # 看魔書的確認
    assert st.pending.kind == "pick_opponent_book_card"
    assert st.battle is not None and _battle_ended_count(g) == 0
    choose(g, st.pending.options[0]["value"])
    assert st.battle is None and _battle_ended_count(g) == 1


@pytest.mark.parametrize("mamodo, spell", [("M-001", "S-004"), ("M-008", "S-014"), ("M-021", "S-037")])
def test_damage_trigger_coin_subphase_before_battle_end(mamodo, spell):
    # 「ダメージをあたえたとき、コインを投げて」:擲幣者場上有 M-012 時進入擲硬幣子階段
    g = setup((mamodo, spell), coins=(TAILS,))
    st = g.state
    add_slot(g, 0, "M-012")
    attack(g, 2)
    pass_effects(g)
    finish_damage(g)
    assert st.pending.kind == "coin_confirm" and st.pending.player == 0
    assert st.battle is not None and _battle_ended_count(g) == 0
    choose(g, None)                                                      # 不重擲
    assert st.pending is None and st.battle is None and _battle_ended_count(g) == 1
    assert _index(g, "coin_flipped", source=spell) < _index(g, "battle_ended")


# ---------------------------------------------------------------- 佇列:沒有傷害的步驟直接進行下一步

@pytest.mark.parametrize("heads", [True, False])
def test_counter_without_damage_ends_battle_once(heads):
    # S-109【カウンター】魔力勝負で勝ったとき、コインを投げてオモテなら、相手の魔本にダメージ
    g, _ = mk(book("M-012", "Ex-038"), book("M-001", "S-109"))
    st = g.state
    from tests.test_level2 import Rng, to_battle
    g.rng = Rng(HEADS if heads else TAILS)
    st.players[0].mp, st.players[1].mp = 10, 10
    to_battle(g, 0)
    pos0 = st.players[0].pos
    attack(g, 2, defend_page=2)
    pass_effects(g)
    finish_damage(g)
    assert st.pending is None and st.battle is None and _battle_ended_count(g) == 1
    assert st.players[0].pos == pos0 + (2 if heads else 0)


# ---------------------------------------------------------------- on_win 是否處理傷害(原 on_win_owns_damage)

# 2026-12-12 盤點時 on_win_owns_damage=True 的卡(拿掉旗標前的登記)
OWNS_DAMAGE = {"Ex-092", "S-036", "S-069", "S-070", "S-101", "S-115", "S-118", "S-146", "S-166", "S-168", "S-179",
               "S-187", "S-188", "S-189", "S-191", "S-198"}
NO_BOOK_DAMAGE_NOW = {"S-146", "S-179", "S-189"}    # 只用 FinishAttackWithoutDamage,改為 no_book_damage


def test_on_win_damage_ownership_matches_previous_flag():
    """效果樹含 BattleExit ⇔ 原本的 on_win_owns_damage(S-146 / S-179 / S-189 改為 no_book_damage)。"""
    for number, rider in reg.SPELL_RIDERS.items():
        if rider.on_win is None:
            continue
        owns = reg.on_win_handles_damage(number)
        expected = number in OWNS_DAMAGE - NO_BOOK_DAMAGE_NOW
        assert owns == expected, number
        if number in NO_BOOK_DAMAGE_NOW:
            assert rider.no_book_damage, number


# ---------------------------------------------------------------- 效果樹的完成回呼

@pytest.fixture
def done_log(monkeypatch):
    log = []
    monkeypatch.setitem(reg.CHOICE_RESOLVERS, "test_done", lambda game, batch, value, data: log.append(data))
    return log


def _install(monkeypatch, tree):
    monkeypatch.setitem(T.EFFECTS, "TEST:done", tree)
    return "TEST:done"


def test_done_called_once_on_sync_completion(monkeypatch, done_log):
    g, _ = mk(book("M-001"), book("M-001"))
    eid = _install(monkeypatch, Sequence(steps=(GainMp(amount=1), GainMp(amount=1))))
    mp = g.state.players[0].mp
    run_effect(g, [], eid, {"player": 0, "source": "TEST"}, done="test_done")
    assert g.state.players[0].mp == mp + 2 and len(done_log) == 1


def test_done_called_after_choice(monkeypatch, done_log):
    g, _ = mk(book("M-001"), book("M-001"))
    add_slot(g, 0, "M-002")
    eid = _install(monkeypatch, Sequence(steps=(
        Choose(OwnMamodo(), bind="slot", prompt="pick_own_mamodo", auto_single=False, then=GainMp(amount=1)),
        GainMp(amount=1),
    )))
    mp = g.state.players[0].mp
    run_effect(g, [], eid, {"player": 0, "source": "TEST"}, done="test_done")
    assert g.state.pending.kind == "pick_own_mamodo" and done_log == []
    choose(g, g.state.pending.options[0]["value"])
    assert g.state.players[0].mp == mp + 2 and len(done_log) == 1


def test_no_done_without_name(monkeypatch, done_log):
    g, _ = mk(book("M-001"), book("M-001"))
    eid = _install(monkeypatch, GainMp(amount=1))
    run_effect(g, [], eid, {"player": 0, "source": "TEST"})
    assert done_log == []


# ---------------------------------------------------------------- 戰鬥出口節點的登記檢查

def test_battle_exit_must_be_last():
    with pytest.raises(ValueError):
        reg.spell_rider("S-TEST-1", counter=True,
                        on_counter=Sequence(steps=(CounterBookDamage(), ReduceOpponentMp(amount=1))))
    assert "S-TEST-1" not in reg.SPELL_RIDERS and ("S-TEST-1", "rider.on_counter") not in T.TREE_HOOKS


def test_battle_exit_only_in_resolution_hooks():
    with pytest.raises(ValueError):
        reg.spell_rider("S-TEST-2", on_damage=AttackBookDamage())
    assert "S-TEST-2" not in reg.SPELL_RIDERS


def test_battle_exit_nested_last_is_allowed(monkeypatch):
    monkeypatch.setattr(reg, "SPELL_RIDERS", dict(reg.SPELL_RIDERS))
    monkeypatch.setattr(T, "TREE_HOOKS", set(T.TREE_HOOKS))
    monkeypatch.setattr(T, "EFFECTS", dict(T.EFFECTS))
    reg.spell_rider("S-TEST-3", counter=True, on_counter=Sequence(steps=(
        ReduceOpponentMp(amount=1),
        Choose(OwnMamodo(), bind="slot", prompt="pick_own_mamodo", then=CounterBookDamage()),
    )))
    assert "S-TEST-3" in reg.SPELL_RIDERS


# ---------------------------------------------------------------- 出口節點交給傷害流程後效果樹不算完成

@pytest.mark.parametrize("att, deff, coins, defend", [
    (("M-005", "S-036"), ("M-001",), (), False),                 # DamageOpponentBookAndAllMamodo
    (("M-082", "S-191"), ("M-001",), (TAILS,) * 3, False),       # DamageOwnBookWithThisSpell(自己魔書)
    (("M-001", "S-001"), ("M-001", "S-219"), (), True),          # CounterDamageAttackingMamodo
    (("M-001", "S-001"), ("M-001", "S-109"), (HEADS,), True),    # CounterBookDamage
    (("M-022", "S-039"), ("M-001",), (), False),                 # 預設的魔書傷害 + on_damage 的選擇
])
def test_battle_continues_while_damage_pending(att, deff, coins, defend):
    """出口節點開始傷害後,等保護等決定時戰鬥仍在;全部解決後只結束一次。"""
    g = setup(att, deff, coins=coins)
    st = g.state
    for player in (0, 1):
        add_slot(g, player, "M-004", partner="P-001")             # 可保護、可被棄搭檔
    attack(g, 2, defend_page=2 if defend else None)
    pass_effects(g)
    seen = []
    while st.pending is not None:
        assert st.battle is not None and _battle_ended_count(g) == 0, st.pending.kind
        seen.append(st.pending.kind)
        if st.pending.kind == "damage_order":
            choose(g, 0)
        elif st.pending.kind == "protect":
            choose(g, None)
        else:
            choose(g, next(o["value"] for o in st.pending.options if o.get("value") is not None))
    assert "protect" in seen
    assert st.battle is None and _battle_ended_count(g) == 1
