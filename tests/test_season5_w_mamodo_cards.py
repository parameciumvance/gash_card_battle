"""第 5 賽季 W 魔物卡的效果(season5-w-mamodo-cards;card-effects「第 5 賽季的 W 魔物卡」等)。

W 魔物的放出等規則見 tests/test_w_mamodo_rules.py;這裡直接把 W 魔物放到場上。"""
import pytest

from gash.engine.engine import IllegalCommand, submit
from gash.engine.state import NO_MAMODO_EFFECTS, NO_SPELLS, PROTECT_ONLY, Standby
from tests.test_cards import HEADS, TAILS
from tests.test_coin_subphase import e005, pending, POS
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import ability, add_slot, attack, code, pass_effects, pass_turn, restrict


def choose(g, player, value):
    return submit(g, {"type": "choose", "player": player, "value": value})


# ---------------------------------------------------------------- M-103

def test_m103_reflips_own_coin():
    # 使用を宣言する→自分か相手が投げたコイン1個をふりなおす:自分が投げたコイン
    g = e005(TAILS, TAILS, HEADS, p0=("M-103",))
    assert pending(g) == ("coin_confirm", 0, [None, 0, 1])
    choose(g, 0, 0)                                                      # 第 1 枚重擲為正面 → 一正一反
    assert g.state.pending is None and g.state.players[0].pos == POS
    assert g.rng.calls == 3


def test_m103_reflips_opponent_coin_counted_for_flipper():
    # 相手が投げたコイン:那枚仍算對手擲的,對手的 M-072 增加 MP(比照 M-019,使用者 2026-11-28)
    g = e005(HEADS, TAILS, HEADS, p0=("M-072",), p1=("M-103",))
    st = g.state
    mp0, mp1 = st.players[0].mp, st.players[1].mp
    assert pending(g) == ("opp_coin_redo", 1, [None, 0, 1])
    choose(g, 1, 1)                                                      # 第 2 枚重擲為正面 → 正正
    assert st.pending is None and st.players[0].pos == POS - 4
    assert st.players[0].mp == mp0 + 1                                   # 重擲的 1 枚(最初 2 枚已在 e005 中計入)
    assert st.players[1].mp == mp1


def test_m103_once_per_turn_across_both_uses():
    g = e005(TAILS, TAILS, TAILS, p0=("M-103", "M-034"))
    choose(g, 0, 0)                                                      # 重擲,仍為反面
    p = g.state.pending
    assert p is not None and p.kind == "coin_confirm"
    assert {o["label"] for o in p.options if o["value"] is not None} == {"set_heads"}   # 只剩 M-034


def test_m103_once_per_turn_after_opponent_coin():
    g = e005(HEADS, TAILS, HEADS, p1=("M-103",))
    choose(g, 1, 1)
    assert g.state.pending is None
    assert "mamodo:M-103" in g.state.players[1].used_abilities


def test_m103_blocked_by_ex084():
    # Ex-084:相手は、投げたコインをふりなおす効果…を使えない
    g = e005(HEADS, TAILS, p0=("Ex-084",), p1=("M-103",))
    assert g.state.pending is None and g.state.players[0].pos == POS


def test_m103_blocked_by_mamodo_effect_restriction():
    from tests.test_cards import book as cbook, game, give
    from tests.test_effect_characterization import StrictRng
    g = game(book0=cbook(p10="E-005"))
    g.rng = StrictRng(HEADS, TAILS)
    give(g, 1, "M-103")
    restrict(g, 1, NO_MAMODO_EFFECTS, source="E-025")
    submit(g, {"type": "flip_pages", "player": 0, "count": 0})
    g.state.players[0].pos = POS
    submit(g, {"type": "use_book_card", "player": 0, "page": POS})
    assert g.state.pending is None and g.state.players[0].pos == POS


def test_m103_illegal_choice_rejected_and_kept():
    g = e005(HEADS, TAILS, p1=("M-103",))
    with pytest.raises(IllegalCommand) as e:
        choose(g, 1, 5)
    assert e.value.code == "choose.invalid"
    assert pending(g) == ("opp_coin_redo", 1, [None, 0, 1])


# ---------------------------------------------------------------- M-104

def m104_setup(*opp_partners, opp_mamodo="M-001"):
    g, _ = mk(book("M-001"), book("M-001"))
    st = g.state
    st.players[0].mp = st.players[1].mp = 10
    to_battle(g, 0)
    w = st.players[0].slots[0]
    w.stack = ["M-104"]
    st.players[1].slots[0].stack = [opp_mamodo]
    st.players[1].slots[0].partner = opp_partners[0] if opp_partners else None
    for p in opp_partners[1:]:
        add_slot(g, 1, "M-002" if p != "P-031" else "M-012", partner=p)
    return g, w


def test_m104_player_chooses_partner_to_discard():
    # 相手の「高嶺清麿」か「カフカ・サンビーム」1枚を選び、捨て札にする
    g, w = m104_setup("P-001", "Ex-083")
    st = g.state
    submit(g, ability(0, w))
    p = st.pending
    assert p is not None and p.player == 0
    opp = st.players[1].slots
    assert sorted(o["value"] for o in p.options) == sorted(s.uid for s in opp)
    choose(g, 0, opp[1].uid)
    assert "Ex-083" in st.players[1].discard and opp[0].partner == "P-001" and opp[1].partner is None


def test_m104_other_partner_not_target():
    g, w = m104_setup("P-003")                                           # シェリー
    assert code(g, ability(0, w)) == "ability.condition"
    assert g.state.players[1].slots[0].partner == "P-003"


def test_m104_exact_name_only():
    g, w = m104_setup("P-001", "P-003")
    st = g.state
    submit(g, ability(0, w))
    if st.pending is not None:                                           # 只有 1 個對象時可能直接解決
        assert [o["value"] for o in st.pending.options] == [st.players[1].slots[0].uid]
        choose(g, 0, st.players[1].slots[0].uid)
    assert "P-001" in st.players[1].discard and st.players[1].slots[1].partner == "P-003"


def test_m104_guarded_partner_not_target():
    # M-049:この魔物につけられたパートナーは、相手の効果では捨て札にならない
    g, w = m104_setup("P-001", opp_mamodo="M-049")
    assert code(g, ability(0, w)) == "ability.condition"


def test_m104_blocked_by_opponent_p031():
    # 這張 W 魔物也是「ウマゴン」:對手的 P-031「相手の場の『ウマゴン』の『魔物の効果』を使えない」
    g, w = m104_setup("P-001", "P-031")
    assert code(g, ability(0, w)) == "ability.mamodo_restricted"
    assert g.state.players[1].slots[0].partner == "P-001"


# ---------------------------------------------------------------- M-105

def m105_setup(*b0, mp=10):
    g, _ = mk(book("M-001", *b0), book("M-001"))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    w = st.players[0].slots[0]
    w.stack = ["M-105"]
    return g, w


def use_m105(g, w):
    submit(g, ability(0, w))
    submit(g, {"type": "pass", "player": 1})                            # 使用效果後行動權在對手


@pytest.mark.parametrize("spell", ["S-001", "S-159"])                  # ガッシュ・ベル / ウォンレイ の術
def test_m105_spells_usable_when_spells_blocked(spell):
    # 「術を使えない」ときにも、この魔物の術が使える
    g, w = m105_setup(spell)
    st = g.state
    use_m105(g, w)
    assert st.players[0].mp == 9                                         # MPを1へらす
    restrict(g, 0, NO_SPELLS, source="E-002")
    submit(g, {"type": "declare_attack", "player": 0, "page": 2, "slot_uid": w.uid})
    assert st.battle_in is not None


def test_m105_other_mamodo_spell_still_blocked():
    g, w = m105_setup("Ex-038")                                          # キャンチョメ(ポルク)の術
    st = g.state
    other = add_slot(g, 0, "M-012")
    use_m105(g, w)
    restrict(g, 0, NO_SPELLS, source="E-002")
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2, "slot_uid": other.uid}) == "spell.restricted"


def test_m105_blocked_without_use():
    g, w = m105_setup("S-001")
    restrict(g, 0, NO_SPELLS, source="E-002")
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2, "slot_uid": w.uid}) == "spell.restricted"


def test_m105_only_this_turn():
    g, w = m105_setup("S-001", "S-001", "S-001")
    st = g.state
    submit(g, ability(0, w))
    pass_turn(g)
    pass_turn(g)
    assert st.turn_player == 0
    restrict(g, 0, NO_SPELLS, source="E-002")
    assert code(g, {"type": "declare_attack", "player": 0, "page": st.players[0].pos, "slot_uid": w.uid}) \
        == "spell.restricted"


def test_m105_later_mamodo_effect_block_does_not_cancel():
    g, w = m105_setup("S-001")
    st = g.state
    use_m105(g, w)
    restrict(g, 0, NO_MAMODO_EFFECTS, source="E-025")
    restrict(g, 0, NO_SPELLS, source="E-002")
    submit(g, {"type": "declare_attack", "player": 0, "page": 2, "slot_uid": w.uid})
    assert st.battle_in is not None


def m105_defender(use):
    """玩家 1 的場上:M-105 與ガッシュ・ベル以外的魔物;P-026 類「その魔物以外で『かばう』ことができない」限定為後者。"""
    g, _ = mk(book("M-001", "S-001", "S-002"), book("M-001"))
    st = g.state
    st.players[0].mp = st.players[1].mp = 10
    to_battle(g, 0)
    w = st.players[1].slots[0]
    w.stack = ["M-105"]
    other = add_slot(g, 1, "M-031")
    if use:
        submit(g, {"type": "pass", "player": 0})
        submit(g, ability(1, w))
    restrict(g, 1, PROTECT_ONLY, slot=other.uid, source="P-026")
    attack(g, 2)
    pass_effects(g)
    assert st.pending is not None and st.pending.kind == "protect"
    return {o["value"] for o in st.pending.options if o["value"] is not None}, w, other


def test_m105_protects_even_when_restricted():
    # 「かばうことができない」ときにも、この魔物で「かばう」ことができ
    protectors, w, other = m105_defender(use=True)
    assert protectors == {w.uid, other.uid}


def test_m105_no_protect_without_use():
    protectors, w, other = m105_defender(use=False)
    assert protectors == {other.uid}


# ---------------------------------------------------------------- PR-015

def pr015_setup(*b0, b1=("M-001",)):
    g, _ = mk(book("M-001", *b0), book(*b1))
    st = g.state
    st.players[0].mp = st.players[1].mp = 10
    to_battle(g, 0)
    w = st.players[0].slots[0]
    w.stack = ["PR-015"]
    return g, w


def paid_to_attack(g, slot, page=2):
    st = g.state
    mp = st.players[0].mp
    submit(g, {"type": "declare_attack", "player": 0, "page": page, "slot_uid": slot.uid})
    assert st.battle_in is not None
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    return mp - st.players[0].mp


@pytest.mark.parametrize("spell, paid", [
    ("S-010", 2),    # ブラゴ 3 → 2
    ("Ex-040", 3),   # ブラゴ 4 → 3
    ("S-029", 2),    # ガッシュ・ベル 3 → 2
    ("S-002", 2),    # ガッシュ・ベル 2:1以下にはならない
    ("S-001", 1),    # 1:不減
])
def test_pr015_attack_cost(spell, paid):
    # 自分が攻撃で使う「ガッシュ・ベル」「ブラゴ」の術のコストは、1へる(1以下にはならない)
    g, w = pr015_setup(spell)
    assert paid_to_attack(g, w) == paid


def test_pr015_after_other_reduction():
    # PR-010:「ザケル」の本来のコストは1少なくなる → S-029 為 2,PR-015 不再減
    g, w = pr015_setup("PR-010", "S-029")
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert g.state.pending is None
    submit(g, {"type": "pass", "player": 1})
    assert paid_to_attack(g, w, page=3) == 2


def test_pr015_after_p056_increase():
    # P-056:次に相手が使う術カード1枚のコストを3ふやす → S-002 為 5,PR-015 → 4(使用者 2026-11-28)
    g, w = pr015_setup("S-002")
    st = g.state
    st.standby.append(Standby(kind="opponent_spell_cost_up", source="P-056", owner=1, created_turn=st.turn_no,
                              data={"amount": 3}))
    assert paid_to_attack(g, w) == 4


def test_pr015_other_mamodo_spell_not_reduced():
    g, w = pr015_setup("Ex-042")                                         # ウォンレイ 4
    wonrei = add_slot(g, 0, "M-042")
    assert paid_to_attack(g, wonrei) == 4


def test_pr015_blocked_by_mamodo_effect_restriction():
    g, w = pr015_setup("S-010")
    restrict(g, 0, NO_MAMODO_EFFECTS, source="E-025")
    assert paid_to_attack(g, w) == 3


def test_pr015_defense_not_reduced():
    g, _ = mk(book("M-001", "S-001"), book("M-001", "S-010"))
    st = g.state
    st.players[0].mp = st.players[1].mp = 10
    to_battle(g, 0)
    st.players[1].slots[0].stack = ["PR-015"]
    st.players[1].pos = 2
    mp = st.players[1].mp
    attack(g, 2, defend_page=2)
    assert mp - st.players[1].mp == 3


def test_pr015_displayed_cost_on_own_turn():
    from gash.engine.engine import spell_cost
    g, w = pr015_setup("S-010")
    card = g.db["S-010"]
    assert spell_cost(g, 0, 2, card, slot=w, attack=True) == 2
    assert spell_cost(g, 0, 2, card, slot=w) == 3


# ---------------------------------------------------------------- 自我對戰

SELFPLAY_OWN = ("M-001", "M-103", "P-001", "S-004", "S-108", "M-104", "P-008", "S-010", "M-105", "S-159", "PR-015",
                "M-103", "S-010", "Ex-036", "S-004", "M-104", "S-002", "M-105", "S-108", "S-029", "S-010", "S-159",
                "S-108", "S-001", "S-010", "S-159", "S-002", "S-004", "S-029", "S-108", "S-001", "S-002")
# 對手:M-104 的對象(高嶺清麿、カフカ・サンビーム)與擲硬幣的戰術(M-103 的對象)
_OPP_HEAD = ("M-001", "P-001", "S-004", "M-002", "P-001", "S-108", "S-004", "Ex-083", "S-002", "S-108", "M-004",
             "S-004", "P-010", "S-108", "S-004", "S-108")
_FILL = ("S-001", "S-002", "S-003", "S-029", "S-030", "S-059")
SELFPLAY_OPP = _OPP_HEAD + tuple(_FILL[i % len(_FILL)] for i in range(32 - len(_OPP_HEAD) - 3)) + ("S-005",) * 3


@pytest.mark.slow
def test_npc_selfplay_uses_w_mamodo_effects():
    # NPC 有 M-103 的重擲選項時都選不使用(依評估),重擲本身由單元測試涵蓋;這裡斷言有提供
    import random

    from gash import npc
    from gash.engine.awaiting import awaited_player
    from gash.engine.cards import card_db
    from gash.engine.deck import validate_deck
    from gash.engine.engine import new_game
    from gash.engine.state import GAME_OVER
    books = [list(SELFPLAY_OWN), list(SELFPLAY_OPP)]
    for b in books:
        validate_deck(b, card_db())
    used, offered = set(), 0
    for seed in range(1, 5):
        g = new_game(books[0], seed=seed, decks=(books[0], books[1]))
        rngs = [random.Random(f"w-cards:{seed}:{p}") for p in (0, 1)]
        for _ in range(3000):
            st = g.state
            if st.phase == GAME_OVER:
                break
            pd = st.pending
            if pd is not None and pd.kind in ("coin_confirm", "opp_coin_redo") and any(
                    s.top == "M-103" for s in st.players[pd.player].slots):
                offered += 1
            p = awaited_player(g)
            assert npc.submit_ranked(g, p, npc.decide(g, p, "normal", rngs[p])) is not None
        assert g.state.phase == GAME_OVER
        assert [e["seq"] for e in g.events] == list(range(len(g.events)))
        used |= {e["card"] for e in g.events if e["type"] == "ability_used" and e.get("card") in ("M-104", "M-105")}
    assert used == {"M-104", "M-105"} and offered > 0
