"""多魔物戰術與 PR-026 / PR-027「バルドフォルス」(season6-joint-spells;game-engine「多魔物戰術的使用者與所屬」
「戰術卡自身的每回合次數」「兩用戰術」、card-effects「バルドフォルス(PR-026 / PR-027)」)。
兩張卡尚未開放,測試直接把卡放進魔書。

Run: python -m pytest tests/test_joint_spells.py -q
"""
import pytest

from gash.api.views import snapshot
from gash.engine.effects.primitives import spell_names
from gash.engine.engine import _attack_damage_amount, side_breakdown, submit
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import add_slot, choose, code

GASH, TIO, KANCHOME, UMAGON = "Ex-001", "Ex-005", "M-012", "M-045"


def setup(field=(GASH,), pages=("PR-026", "PR-027"), opp=("M-001",), mp=10):
    """自己場上為 field;翻開的頁(2、3 頁)為 pages。"""
    g, _ = mk(book("M-001", *pages), book(*opp))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    st.players[0].slots.clear()
    for n in field:
        add_slot(g, 0, n)
    return g


def slot_of(g, number, player=0):
    return next(s for s in g.state.players[player].slots if s.top == number)


def attack(g, page, user):
    submit(g, {"type": "declare_attack", "player": 0, "page": page, "slot_uid": slot_of(g, user).uid})
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})


def end_battle(g):
    """對手不防禦、雙方 pass,處理到戰鬥結束。"""
    st = g.state
    if st.battle is not None and st.pending is None and st.battle.step == "defense":
        submit(g, {"type": "no_defense", "player": 1})
    while st.battle is not None:
        if st.pending is not None:
            choose(g, next((o["value"] for o in st.pending.options if o.get("value") is None),
                           st.pending.options[0].get("value", 0)))
            continue
        submit(g, {"type": "pass", "player": st.battle.data["effect_turn"]})


def boost(g, page, user, target=2):
    """非戰鬥使用(強化);target 為要強化的頁(有兩頁可選時)。"""
    st = g.state
    submit(g, {"type": "use_book_card", "player": 0, "page": page, "slot_uid": slot_of(g, user).uid})
    if st.pending is not None and st.pending.kind == "pick_card_in_own_book":
        assert st.pending.player == 0
        choose(g, target)
    if st.pending is None and st.action_player == 1:
        submit(g, {"type": "pass", "player": 1})


# ---------------------------------------------------------------- 1.1 使用者與所屬

def test_listed_mamodo_alone_can_attack():
    # 「1人だけで使用する事もできる」(atwiki PR-026 卡頁)
    g = setup(field=(TIO,))
    attack(g, 2, TIO)
    assert g.state.battle is not None and g.state.battle.attack_spell == "PR-026"


def test_unlisted_mamodo_cannot_use():
    g = setup(field=(UMAGON,))
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2,
                    "slot_uid": slot_of(g, UMAGON).uid}).startswith("spell.")


def test_joint_spell_belongs_to_every_listed_mamodo():
    g = setup()
    assert spell_names(g, g.db["PR-026"], None) == {"ガッシュ・ベル", "ティオ"}
    assert spell_names(g, g.db["PR-027"], None) == {"ガッシュ・ベル", "キャンチョメ", "ウマゴン"}


def test_p001_applies_when_tio_attacks_with_pr026():
    # 「『ガッシュ・ベル』の術で攻撃」:所屬看戰術卡,不看使用者
    g = setup(field=(GASH, TIO), pages=("P-001", "PR-026"))
    st = g.state
    gash = slot_of(g, GASH)
    submit(g, {"type": "play_card", "player": 0, "page": 2, "slot_uid": gash.uid})
    submit(g, {"type": "pass", "player": 1})
    submit(g, {"type": "use_field_ability", "player": 0, "zone": "partner", "slot_uid": gash.uid})
    if st.action_player == 1 and st.pending is None:
        submit(g, {"type": "pass", "player": 1})
    attack(g, 3, TIO)
    assert st.battle.attack_undefendable


# ---------------------------------------------------------------- 1.2 次數

def test_two_uses_when_both_present():
    g = setup(field=(GASH, TIO))
    boost(g, 2, GASH)
    attack(g, 2, TIO)
    end_battle(g)
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2,
                    "slot_uid": slot_of(g, GASH).uid}) == "spell.used"


def test_one_use_when_only_one_present():
    g = setup(field=(GASH,))
    boost(g, 2, GASH)
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2,
                    "slot_uid": slot_of(g, GASH).uid}) == "spell.used"
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2,
                    "slot_uid": slot_of(g, GASH).uid}) == "spell.used"


def test_w_mamodo_counts_both_names():
    # ガッシュ・ベル＆ティオ 1 體就是「ガッシュ・ベル」と「ティオ」がいる
    g = setup(field=("M-123",))
    boost(g, 2, "M-123")
    boost(g, 2, "M-123")
    assert g.state.players[0].spell_page_uses.get(2) == 2


def test_limit_checked_at_each_declaration():
    from gash.engine.engine import _discard_slot
    g = setup(field=(GASH, TIO))
    boost(g, 2, GASH)
    _discard_slot(g, [], 0, slot_of(g, TIO), reason="test")
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2,
                    "slot_uid": slot_of(g, GASH).uid}) == "spell.used"


def test_attack_once_per_turn_but_boost_still_usable():
    # 相手の魔本にダメージ。この効果は1ターンに1回しか使えない
    g = setup(field=(GASH, TIO), mp=20)
    st = g.state
    attack(g, 2, GASH)
    end_battle(g)
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2,
                    "slot_uid": slot_of(g, TIO).uid}) == "spell.attack_used"
    boost(g, 2, TIO, target=2)
    assert st.players[0].spell_page_uses.get(2) == 2


# ---------------------------------------------------------------- 1.3 強化

def test_boost_is_nonbattle_spell_paying_cost():
    g = setup(field=(GASH,))
    st = g.state
    boost(g, 2, GASH, target=3)
    assert st.battle is None and st.players[0].mp == 9
    assert any(sb.kind == "spell_page_boost" and sb.data["spell_page"] == 3 for sb in st.standby)


def test_boost_rejected_on_opponent_turn():
    g = setup(field=(GASH,))
    st = g.state
    st.turn_player = 1
    st.action_player = 0
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2,
                    "slot_uid": slot_of(g, GASH).uid}) == "spell.timing"


def test_boost_page_chosen_by_user_invalid_rejected():
    g = setup(field=(GASH,))
    st = g.state
    submit(g, {"type": "use_book_card", "player": 0, "page": 2, "slot_uid": slot_of(g, GASH).uid})
    assert st.pending.kind == "pick_card_in_own_book" and st.pending.player == 0
    assert {o["value"] for o in st.pending.options} == {2, 3}
    assert code(g, {"type": "choose", "player": 0, "value": 1}) == "choose.invalid"
    assert st.pending.kind == "pick_card_in_own_book"


def test_boost_applies_to_chosen_page_attack():
    g = setup(field=(GASH,))
    st = g.state
    boost(g, 2, GASH, target=3)
    attack(g, 3, GASH)
    assert side_breakdown(g, st.battle, "attack")[0] == 4500 + 3000 + 3000
    assert _attack_damage_amount(g, st.battle) == 4


def test_boost_lost_when_next_battle_uses_other_spell():
    g = setup(field=(GASH,), pages=("PR-026", "PR-027", "S-029"))
    st = g.state
    boost(g, 2, GASH, target=3)
    st.players[0].pos = 3                                                 # 翻開 3、4 頁
    attack(g, 4, GASH)                                                    # S-029(ガッシュ・ベル的戰術)
    end_battle(g)
    assert not any(sb.kind == "spell_page_boost" for sb in st.standby)
    attack(g, 3, GASH)
    assert side_breakdown(g, st.battle, "attack")[0] == 4500 + 3000
    assert _attack_damage_amount(g, st.battle) == 2


def test_mp4_eight_damage_combo():
    # atwiki PR-026 卡頁:PR-027 と組み合わせれば合計MP4で8ダメージ
    g = setup(field=("M-123", KANCHOME, UMAGON), mp=4)
    st = g.state
    boost(g, 2, "M-123", target=3)
    boost(g, 2, "M-123", target=3)
    boost(g, 3, KANCHOME, target=3)
    attack(g, 3, UMAGON)
    assert st.players[0].mp == 0
    assert side_breakdown(g, st.battle, "attack")[0] == g.db[UMAGON].power_base + 3000 + 9000
    assert _attack_damage_amount(g, st.battle) == 8


# ---------------------------------------------------------------- 1.5 API / NPC

def test_snapshot_dual_mode_and_used_attack_pages():
    g = setup(field=(GASH, TIO))
    view = snapshot(g, 0)["players"][0]
    entry = next(e for e in view["open_pages"] if e["page"] == 2)
    assert entry["dual_mode"] is True and view["used_attack_pages"] == []
    assert next(e for e in snapshot(g, 1)["players"][0]["open_pages"] if e["page"] == 2).get("dual_mode") \
        in (True, None)                                                    # 對手看得到頁時也帶
    attack(g, 2, GASH)
    end_battle(g)
    assert snapshot(g, 0)["players"][0]["used_attack_pages"] == [2]


def test_npc_candidates_include_boost():
    from gash.npc.candidates import candidates
    g = setup(field=(GASH,))
    assert any(c["type"] == "use_book_card" and c.get("page") == 2 for c in candidates(g, 0))
