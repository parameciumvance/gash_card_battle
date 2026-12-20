"""攻擊失敗時的效果的順序(attack-lost-effect-order,game-engine「攻擊失敗時的效果」):M-071、攻擊戰術「魔力勝負に負けたとき」
的效果與【カウンター】同時發生,由回合玩家逐一選順序(規則書第 47 頁)。

現有的卡組不出 M-071 配 S-185 / S-100(M-071 是ブラゴ),這些情境在宣告後直接換掉場上的魔物來驗證規則。"""
import json
import random

import pytest

from gash import npc
from gash.engine.awaiting import awaited_player, default_command
from gash.engine.engine import submit
from gash.engine.state import NO_MAMODO_EFFECTS
from tests.test_level3 import add_slot, attack, choose, code, finish_damage, pass_effects, power_mod, restrict
from tests.test_season6_spells import book_damage, setup

KYANCHOME, TIO, GASH, FEIN = "M-012", "M-014", "M-001", "Ex-006"


def lost_game(defender=(KYANCHOME, "S-180"), mp=0, attacker=("M-071", "S-008")):
    """玩家 0(回合玩家)攻擊、玩家 1 以 defender 防禦並在魔力勝負獲勝;停在戰鬥中效果的時機,玩家 0 的 MP 為 mp。"""
    g = setup(attacker, defender)
    attack(g, 2, defend_page=2)
    power_mod(g, 1, g.state.players[1].slots[0], 20000)
    g.state.players[0].mp = mp
    return g


def order(g):
    """目前必須是回合玩家的順序決策;回傳 [(選項值, 卡號)]。"""
    p = g.state.pending
    assert p is not None and p.kind == "effect_order" and p.player == g.state.turn_player == 0
    return [(o["value"], o["card"]) for o in p.options]


def asked(g):
    return sum(e["type"] == "choice_required" and e.get("kind") == "effect_order" for e in g.events)


def log(g, *types):
    """依序列出指定種類的事件:(種類, 卡號)。"""
    return [(e["type"], e.get("card") or e.get("source")) for e in g.events if e["type"] in types]


# ---------------------------------------------------------------- M-071 與【カウンター】

@pytest.mark.parametrize("first, mp_left", [("counter", 3), ("attack_lost_mp", 0)])
def test_m071_and_mp_counter_order_matters(first, mp_left):
    # M-071:自分のMPを3ふやす;S-180:相手のMPを3へらす。MP 0 時順序影響結果
    g = lost_game()
    pass_effects(g)
    assert order(g) == [("attack_lost_mp", "M-071"), ("counter", "S-180")]
    assert g.state.players[0].mp == 0                                # 選之前都還沒解決
    choose(g, first)
    assert g.state.pending is None and g.state.battle is None
    assert g.state.players[0].mp == mp_left


@pytest.mark.parametrize("value", ["lose", "M-071", None, 0])
def test_invalid_choice_keeps_pending(value):
    g = lost_game()
    pass_effects(g)
    assert code(g, {"type": "choose", "player": 0, "value": value}) == "choose.invalid"
    assert order(g) == [("attack_lost_mp", "M-071"), ("counter", "S-180")] and g.state.players[0].mp == 0
    choose(g, "counter")                                             # 拒絕後仍可正常作答
    assert g.state.players[0].mp == 3 and g.state.battle is None


def test_m071_still_gains_after_leaving_by_counter():
    # 誘發在判定當下判斷一次:S-219 的反擊使負傷的 M-071 入墓後,仍然 MP +3
    g = lost_game((GASH, "S-219"))
    st = g.state
    add_slot(g, 0, GASH)
    st.players[0].slots[0].injured = True
    pass_effects(g)
    assert order(g) == [("attack_lost_mp", "M-071"), ("counter", "S-219")]
    choose(g, "counter")
    finish_damage(g)
    assert st.pending is None and st.battle is None
    assert [s.top for s in st.players[0].slots] == [GASH] and st.players[0].mp == 3


@pytest.mark.parametrize("first", ["attack_lost_mp", "counter"])
def test_negated_attack_can_be_ordered(first):
    # S-181 無效攻擊(攻撃失敗),它的【カウンター】對 M-071 造成傷害
    g = lost_game((TIO, "S-181"))
    pass_effects(g)
    assert order(g) == [("attack_lost_mp", "M-071"), ("counter", "S-181")]
    assert [e for e in g.events if e["type"] == "showdown"][-1]["attack_negated"]
    choose(g, first)
    finish_damage(g)
    kinds = [t for t, _ in log(g, "mp_changed", "mamodo_injured")][-2:]
    assert kinds == (["mp_changed", "mamodo_injured"] if first == "attack_lost_mp" else ["mamodo_injured", "mp_changed"])
    assert g.state.players[0].slots[0].injured and g.state.players[0].mp == 3 and g.state.battle is None


def test_restricted_m071_not_listed():
    g = lost_game(mp=5)
    restrict(g, 0, NO_MAMODO_EFFECTS)
    pass_effects(g)
    assert g.state.pending is None and g.state.battle is None and asked(g) == 0
    assert g.state.players[0].mp == 2                                # 只有 S-180 的 -3


def test_m071_alone_not_asked():
    g = lost_game((GASH, "S-001"))
    pass_effects(g)
    assert g.state.pending is None and g.state.battle is None and asked(g) == 0
    assert g.state.players[0].mp == 3


# ---------------------------------------------------------------- 三個同時、S-100(直接設定戰鬥狀態)

def three_way():
    g = lost_game(attacker=(FEIN, "S-185"))
    g.state.players[0].slots[0].stack = ["M-071"]
    fein = add_slot(g, 0, FEIN)
    pass_effects(g)
    return g, fein


ALL = [("attack_lost_mp", "M-071"), ("lose", "S-185"), ("counter", "S-180")]


@pytest.mark.parametrize("first, second, last", [
    ("attack_lost_mp", "counter", "lose"), ("lose", "counter", "attack_lost_mp"), ("counter", "attack_lost_mp", "lose"),
    ("counter", "lose", "attack_lost_mp"),
])
def test_three_effects_chosen_one_by_one(first, second, last):
    g, fein = three_way()
    assert order(g) == ALL
    choose(g, first)
    finish_damage(g)                                                 # S-185 先處理完傷害,才問下一個
    assert order(g) == [o for o in ALL if o[0] != first]
    assert code(g, {"type": "choose", "player": 0, "value": first}) == "choose.invalid"    # 解決過的不能再選
    choose(g, second)
    finish_damage(g)
    assert g.state.pending is None and g.state.battle is None and asked(g) == 2
    cards = dict(ALL)
    assert log(g, "trigger_resolving") == [("trigger_resolving", cards[v]) for v in (first, second, last)]
    assert fein.injured


def test_s100_damage_is_not_ordered():
    # S-100「魔力勝負の勝敗にかかわらず」是攻擊本身的解決,時機不同(使用者 2026-12-20 確認)
    g = setup(("M-051", "S-100"), (GASH,))
    st = g.state
    attack(g, 2)
    st.players[0].slots[0].stack = ["M-071"]
    power_mod(g, 0, st.players[0].slots[0], -20000)
    st.players[0].mp, pos = 0, st.players[1].pos
    pass_effects(g)
    finish_damage(g)
    assert [e for e in g.events if e["type"] == "showdown"][-1]["winner"] == "defender"
    assert asked(g) == 0 and st.pending is None and st.battle is None
    assert st.players[0].mp == 3 and book_damage(g, pos) == 2
    shown = [t for t, _ in log(g, "showdown", "trigger_resolving", "damage_dealt")]
    assert shown == ["showdown", "trigger_resolving", "damage_dealt"]


# ---------------------------------------------------------------- 給畫面的資訊

def test_order_tells_showdown_cause():
    g = lost_game()
    pass_effects(g)
    cause = g.state.pending.info["cause"]
    show = [e for e in g.events if e["type"] == "showdown"][-1]
    assert cause == show and cause["winner"] == "defender"
    json.dumps(g.state.battle.data["steps"])                         # 佇列維持純資料


@pytest.mark.parametrize("first, cards", [("counter", ["S-180", "M-071"]), ("attack_lost_mp", ["M-071", "S-180"])])
def test_each_effect_announced_before_its_result(first, cards):
    g = lost_game(mp=5)
    pass_effects(g)
    assert log(g, "trigger_resolving") == []
    choose(g, first)
    n = next(i for i, e in enumerate(g.events) if e["type"] == "showdown")
    shown = [(e["type"], e.get("card") or e.get("reason")) for e in g.events[n:]
             if e["type"] in ("trigger_resolving", "mp_changed")]
    assert shown == [(t, c) for c in cards for t in ("trigger_resolving", "mp_changed")]
    owners = {"S-180": 1, "M-071": 0}
    assert [e["player"] for e in g.events if e["type"] == "trigger_resolving"] == [owners[c] for c in cards]


def test_single_counter_not_announced():
    # 只有【カウンター】時是戰術平常的解決,不多停一格
    g = lost_game(attacker=(GASH, "S-001"), mp=5)
    pass_effects(g)
    assert g.state.players[0].mp == 2 and g.state.battle is None
    assert log(g, "trigger_resolving") == []


# ---------------------------------------------------------------- NPC 與逾時代打

def test_timeout_default_answers_order():
    g = lost_game()
    pass_effects(g)
    order(g)
    assert awaited_player(g) == 0
    submit(g, {**default_command(g), "player": 0})
    assert g.state.pending is None and g.state.battle is None


@pytest.mark.parametrize("level", ["easy", "normal", "hard"])
def test_npc_answers_order(level):
    g = lost_game()
    pass_effects(g)
    ranked = npc.decide(g, 0, level, random.Random(1))
    assert ranked[0]["type"] == "choose" and ranked[0]["value"] in ("attack_lost_mp", "counter")
    assert npc.submit_ranked(g, 0, ranked) is not None
    assert g.state.pending is None and g.state.battle is None


# ---------------------------------------------------------------- 既有順序:入墓誘發先於「ダメージをあたえたとき」

def test_discard_trigger_before_on_damage():
    # 使用者 2026-12-20:不算同時。P-013 在入墓當下先解決,再解決 S-133 的 MP 增減
    g = setup(("M-042", "S-133"), (GASH,))
    st = g.state
    add_slot(g, 0, "M-022", partner="P-013")
    guard = add_slot(g, 1, "M-002")
    guard.injured = True
    attack(g, 2)
    pass_effects(g)
    assert st.pending.kind == "protect" and st.pending.player == 1
    choose(g, guard.uid)
    assert st.pending is None and st.battle is None and asked(g) == 0
    n = next(i for i, e in enumerate(g.events) if e["type"] == "showdown")
    shown = [(e["type"], e["player"], e.get("source") or e.get("delta")) for e in g.events[n:]
             if e["type"] in ("pages_turned", "mp_changed")]
    assert shown == [("pages_turned", 1, "P-013"), ("mp_changed", 1, -3), ("mp_changed", 0, 3)]
