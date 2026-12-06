"""賦予的魔物效果攻擊(season6-granted-abilities;game-engine「魔物效果攻擊」「賦予的魔物效果」、
card-effects「賦予攻擊的第 6 賽季卡(M-114 / S-207 / S-208)」、battle-api「魔物效果攻擊清單」)。
依日文效果文與 atwiki 卡頁 FAQ;解讀由使用者確認(2026-12-06)。三張卡尚未開放,測試直接放進魔書。

Run: python -m pytest tests/test_granted_abilities.py -q
"""
import pytest

from gash.api.views import snapshot
from gash.engine.cards import pending_cards
from gash.engine.engine import submit
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import ability, add_slot, code, finish_damage, pass_effects

PATTY, GANZ_STONE, STONE, PLAIN = "M-114", "Ex-080", "M-120", "M-001"   # Ex-080 是ガンツ也是石版魔物


def setup(pages, field=(), mp=10):
    """玩家 0 第 1 頁(場上)為 pages[0],翻開的頁為 pages[1:];另放 field 的魔物。"""
    g, _ = mk(book(*pages), book("M-001"))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    for n in field:
        add_slot(g, 0, n)
    return g


def slot_of(g, number, player=0):
    return next(s for s in g.state.players[player].slots if s.top == number)


def attacks(g, slot, player=0):
    view = next(s for s in snapshot(g, player)["players"][player]["slots"] if s["uid"] == slot.uid)
    return view["mamodo_attacks"]


def ability_of(g, slot, source):
    return next(a["ability"] for a in attacks(g, slot) if a["source"] == source)


def respond(g, player=0):
    st = g.state
    if st.pending is None and st.action_player != player:
        submit(g, {"type": "pass", "player": 1 - player})


def use(g, page):
    submit(g, {"type": "use_book_card", "player": 0, "page": page})
    respond(g)


def hell_angel(g):
    submit(g, ability(0, slot_of(g, PATTY)))
    respond(g)


def declare(g, slot, ab=None):
    cmd = {"type": "declare_attack", "player": 0, "mode": "mamodo", "slot_uid": slot.uid}
    if ab is not None:
        cmd["ability"] = ab
    return cmd


def attack_through(g, slot, ab=None):
    """以魔物效果攻擊,對手不防禦,打完傷害。回傳 (攻方合計魔力, 對手魔書受到的傷害)。"""
    st = g.state
    pos = st.players[1].pos
    submit(g, declare(g, slot, ab))
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    show = [e for e in g.events if e["type"] == "showdown"][-1]
    return show["attacker_total"], (st.players[1].pos - pos) // 2


def to_next_turn(g):
    st = g.state
    while st.turn_player == 0:
        submit(g, {"type": "pass", "player": st.action_player})


def test_cards_implemented():
    assert not {PATTY, "S-207", "S-208"} & pending_cards()


# ---------------------------------------------------------------- M-114

def test_m114_fighting_on_stone_tablet():
    # 自分の石版魔物すべてを選ぶ。…●《格闘》MPを1へらす→合計魔力6000で攻撃(相手の魔本に2ダメージ)
    g = setup((PATTY,), field=(STONE,))
    st = g.state
    hell_angel(g)
    mp = st.players[0].mp
    assert attack_through(g, slot_of(g, STONE)) == (6000, 2)
    assert st.players[0].mp == mp - 1
    assert code(g, declare(g, slot_of(g, STONE))) == "attack.used"


def test_m114_not_on_patty_or_non_stone():
    # FAQ Q1:パティは石版魔物ではないので選べません
    g = setup((PATTY,), field=(PLAIN, STONE))
    hell_angel(g)
    assert code(g, declare(g, slot_of(g, PATTY))) == "attack.no_mamodo_attack"
    assert code(g, declare(g, slot_of(g, PLAIN))) == "attack.no_mamodo_attack"


def test_m114_usable_without_stone_tablets_and_later_ones_included():
    # 比照 Ex-069:沒有石版魔物也能宣告;之後放出的也擁有
    g = setup((PATTY,))
    hell_angel(g)
    later = add_slot(g, 0, STONE)
    assert attack_through(g, later) == (6000, 2)


def test_m114_only_this_turn():
    g = setup((PATTY,), field=(STONE,))
    hell_angel(g)
    to_next_turn(g)
    assert attacks(g, slot_of(g, STONE)) == []


def test_m114_twice_does_not_stack():
    # FAQ Q2:カードの効果で1ターンに2回使ったときも《格闘》は1つしか持ちません。
    # 目前卡池沒有能讓《地獄の天使》再用的卡(場上兩張 M-114 也是同一效果,每回合 1 次),以重複的賦予模擬
    import copy
    g = setup((PATTY,), field=(PATTY, STONE))
    st = g.state
    first, second = [s for s in st.players[0].slots if s.top == PATTY]
    submit(g, ability(0, first))
    respond(g)
    assert code(g, ability(0, second)) == "ability.used"
    granted = next(m for m in st.modifiers if m.kind == "granted_attack")
    st.modifiers.append(copy.deepcopy(granted))
    assert len(attacks(g, slot_of(g, STONE))) == 1
    attack_through(g, slot_of(g, STONE))
    assert code(g, declare(g, slot_of(g, STONE))) == "attack.used"


def test_m114_needs_mp():
    g = setup((PATTY,), field=(STONE,))
    hell_angel(g)
    g.state.players[0].mp = 0
    assert code(g, declare(g, slot_of(g, STONE))) == "attack.mp"


# ---------------------------------------------------------------- S-207 / S-208

@pytest.mark.parametrize("spell, damage", [("S-207", 2), ("S-208", 3)])
def test_ganz_granted_attack(spell, damage):
    g = setup((GANZ_STONE, spell))
    use(g, 2)
    assert attack_through(g, slot_of(g, GANZ_STONE)) == (6000, damage)


def test_s207_s208_are_separate_effects():
    # 「別々の『魔物の効果』として扱われるため、同時に使えば連続で攻撃」(atwiki S-207 / S-208 卡頁)
    g = setup((GANZ_STONE, "S-207", "S-208"))
    use(g, 2)
    use(g, 3)
    ganz = slot_of(g, GANZ_STONE)
    assert code(g, declare(g, ganz)) == "attack.ability_required"
    a207, a208 = ability_of(g, ganz, "S-207"), ability_of(g, ganz, "S-208")
    assert attack_through(g, ganz, a207) == (6000, 2)
    assert code(g, declare(g, ganz, a207)) == "attack.used"
    assert {a["source"]: a["used"] for a in attacks(g, ganz)} == {"S-207": "turn", "S-208": False}
    assert attack_through(g, ganz, a208) == (6000, 3)


def test_unknown_ability_rejected():
    g = setup((GANZ_STONE, "S-207"))
    use(g, 2)
    assert code(g, declare(g, slot_of(g, GANZ_STONE), "granted_attack:S-208:0")) == "attack.no_mamodo_attack"


def test_m114_and_s207_on_same_ganz():
    # FAQ Q3 同旨:不同卡賦予的是不同效果;Ex-080 是ガンツ也是石版魔物
    g = setup((PATTY, "S-207"), field=(GANZ_STONE,))
    use(g, 2)
    hell_angel(g)
    ganz = slot_of(g, GANZ_STONE)
    assert {a["source"] for a in attacks(g, ganz)} == {"S-207", PATTY}
    assert attack_through(g, ganz, ability_of(g, ganz, PATTY)) == (6000, 2)
    assert attack_through(g, ganz, ability_of(g, ganz, "S-207")) == (6000, 2)


def test_ganz_attack_lasts_until_own_next_turn():
    g = setup((GANZ_STONE, "S-207"))
    use(g, 2)
    to_next_turn(g)
    ganz = slot_of(g, GANZ_STONE)
    assert [a["source"] for a in attacks(g, ganz)] == ["S-207"]


# ---------------------------------------------------------------- 只有一個時照舊

def test_single_ability_may_omit():
    g = setup(("Ex-032", "S-165"))
    use(g, 2)
    kid = slot_of(g, "Ex-032")
    assert attacks(g, kid)[0]["source"] == "S-165"
    assert attack_through(g, kid) == (6000, 2)


# ---------------------------------------------------------------- 舞台與記錄用的來源

def test_battle_records_granting_card():
    g = setup((GANZ_STONE, "S-207"))
    use(g, 2)
    ganz = slot_of(g, GANZ_STONE)
    submit(g, declare(g, ganz))
    assert snapshot(g, 1)["battle_in"]["granted_by"] == "S-207"
    assert [e for e in g.events if e["type"] == "battle_in_check"][-1]["granted_by"] == "S-207"
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    battle = snapshot(g, 1)["battle"]
    assert battle["attack_granted_by"] == "S-207"
    assert [i for i in battle["attacker_breakdown"] if i["kind"] == "fixed"][0]["source"] == "S-207"
    assert [e for e in g.events if e["type"] == "battle_started"][-1]["granted_by"] == "S-207"


def test_own_mamodo_attack_has_no_granting_card():
    g, _ = mk(book("M-027"), book("M-001"))
    st = g.state
    st.players[0].mp = 10
    to_battle(g, 0)
    submit(g, declare(g, st.players[0].slots[0]))
    assert "granted_by" not in snapshot(g, 1)["battle_in"]
