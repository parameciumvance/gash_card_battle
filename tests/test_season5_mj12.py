"""第 5 賽季的 MJ12 與 P-054(card-effects「第 5 賽季的 MJ12」「P-054 MJ12 總攻擊」、game-engine「場上卡的效果攻擊」
「指定回合的結束階段待命」、card-data「自家規則的卡片資料覆寫」,season5-mj12)。依日文效果文;MJ-007 的
「バトル攻撃」圖示由使用者決定補上(2026-11-21)。
"""
import csv
import json

import pytest

from gash.engine.cards import DATA_DIR

BATCH = ("MJ-007", "MJ-008", "MJ-009", "MJ-010", "MJ-011", "MJ-012", "P-054")


def test_batch_open():
    from gash.engine.cards import pending_cards
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- 資料

def test_mj007_house_rule_attack_icon():
    cards = {c["number"]: c for c in json.loads((DATA_DIR / "cards.json").read_text(encoding="utf-8"))}
    assert cards["MJ-007"]["ad"] == "A"
    with (DATA_DIR / "cards_ja.csv").open(encoding="utf-8-sig", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["number"] == "MJ-007")
    assert row["ad"] == ""                                                    # 來源維持與 atwiki 一致


def test_house_rule_list_separate_from_known_gaps():
    from tools.build_cards_json import HOUSE_RULE_FIELDS
    from tools.scrape_ja_effects import KNOWN_DATA_GAPS
    assert HOUSE_RULE_FIELDS == {"MJ-007": {"ad": "A"}}
    assert "MJ-007" not in KNOWN_DATA_GAPS


# ---------------------------------------------------------------- 共用

from gash.engine.engine import submit  # noqa: E402
from gash.engine.state import DUR_TURN, FIELD_LOCKED, FieldCard  # noqa: E402
from tests.test_level2 import HEADS, TAILS, Rng, book, mk, to_battle  # noqa: E402
from tests.test_level3 import ability, add_slot, choose, code, finish_damage, pass_effects  # noqa: E402


def game(p0=(), p1=(), mp0=10, mp1=10, coins=()):
    g, _ = mk(book("M-001", *p0), book("M-001", *p1))
    st = g.state
    g.rng = Rng(*coins)
    st.players[0].mp, st.players[1].mp = mp0, mp1
    to_battle(g, 0)
    return g


def put(g, player, *cards):
    out = []
    for card in cards:
        fc = FieldCard(uid=g.state.next_uid(), card=card)
        g.state.players[player].field_cards.append(fc)
        out.append(fc)
    return out[0] if len(out) == 1 else out


def field(g, player):
    return [f.card for f in g.state.players[player].field_cards]


def use(g, player, card):
    fc = next(f for f in g.state.players[player].field_cards if f.card == card)
    return submit(g, {"type": "use_field_ability", "player": player, "zone": "field", "field_uid": fc.uid})


def field_attack(fc, player=0):
    return {"type": "declare_attack", "player": player, "mode": "field", "field_uid": fc.uid}


def mj007_attack(g, fc, player=0):
    submit(g, field_attack(fc, player))
    submit(g, {"type": "battle_in_response", "player": 1 - player, "allow": True})


def showdown(g):
    return [e for e in g.events if e["type"] == "showdown"][-1]


# ---------------------------------------------------------------- MJ-007

def test_mj007_heads_attacks():
    # MPを1へらす→コインを投げる。オモテなら、合計魔力6000で攻撃(相手の魔本に1ダメージ)する
    g = game(coins=(HEADS,))
    st = g.state
    fc = put(g, 0, "MJ-007")
    pos = st.players[1].pos
    mj007_attack(g, fc)
    assert st.players[0].mp == 9
    assert st.battle is not None and st.battle.attack_slot is None
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    show = showdown(g)
    assert show["attacker_total"] == 6000 and show["attack_mamodo"] is None
    assert (st.players[1].pos - pos) // 2 == 1


def test_mj007_tails_no_battle():
    g = game(coins=(TAILS,))
    st = g.state
    fc = put(g, 0, "MJ-007")
    mj007_attack(g, fc)
    assert st.players[0].mp == 9 and st.battle is None
    assert not [e for e in g.events if e["type"] == "battle_started"]
    assert code(g, field_attack(fc)) == "attack.used"                        # 效果算已使用


def test_mj007_once_per_turn():
    g = game(coins=(HEADS,))
    st = g.state
    fc = put(g, 0, "MJ-007")
    mj007_attack(g, fc)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert st.battle is None
    assert code(g, field_attack(fc)) == "attack.used"


def test_mj007_only_turn_player():
    g = game()
    fc = put(g, 1, "MJ-007")
    submit(g, {"type": "pass", "player": 0})                                  # 對手取得行動權
    assert g.state.action_player == 1
    assert code(g, field_attack(fc, player=1)) == "attack.not_turn_player"


def test_mj007_needs_mp():
    g = game(mp0=0)
    fc = put(g, 0, "MJ-007")
    assert code(g, field_attack(fc)) == "attack.mp"


def test_mj007_field_lock():
    from gash.engine.effects.primitives import add_restriction
    g = game()
    fc = put(g, 0, "MJ-007")
    m = add_restriction(g, [], source="Ex-054", owner=1, target_player=0, flag=FIELD_LOCKED, duration=DUR_TURN)
    m.data["field_uid"] = fc.uid
    assert code(g, field_attack(fc)) == "attack.field_locked"


def test_mj007_insert_action_then_redeclare():
    # 進入戰鬥確認時對手插入行動:攻擊作廢,費用未付,之後可重新宣告
    g = game(p1=("MJ-004",), coins=(HEADS,))
    st = g.state
    fc = put(g, 0, "MJ-007")
    submit(g, field_attack(fc))
    submit(g, {"type": "play_card", "player": 1, "page": 2})
    assert st.battle_in is None and st.players[0].mp == 10
    mj007_attack(g, fc)
    assert st.battle is not None and st.players[0].mp == 9


def test_mj007_mj005_bonus():
    # MJ-005「自分の攻撃すべての合計魔力を+2000」:場上卡的攻擊也是攻擊
    g = game(coins=(HEADS,))
    st = g.state
    put(g, 0, "MJ-005")
    use(g, 0, "MJ-005")
    submit(g, {"type": "pass", "player": 1})
    fc = put(g, 0, "MJ-007")
    mj007_attack(g, fc)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert showdown(g)["attacker_total"] == 8000


def test_mj007_ex086_negates():
    # Ex-086「相手の合計魔力8000以下の攻撃は無効」:6000 的攻擊無效
    g = game(p1=("Ex-086",), coins=(HEADS,))
    st = g.state
    pos = st.players[1].pos
    fc = put(g, 0, "MJ-007")
    mj007_attack(g, fc)
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    pass_effects(g)
    finish_damage(g)
    assert showdown(g)["attack_negated"] is True and st.players[1].pos == pos


def test_mj007_not_mamodo_effect_for_m026():
    # M-026《裏切り者》は「魔物の効果」に対するジャマー:場上卡的攻擊不詢問
    g = game(coins=(HEADS,))
    st = g.state
    add_slot(g, 1, "M-026")
    fc = put(g, 0, "MJ-007")
    mj007_attack(g, fc)
    assert st.pending is None or st.pending.kind != "jammer_negate"
    assert st.battle is not None and st.battle.step == "defense"


def test_mj007_counter_hits_attacker_book():
    # 【カウンター】S-003:防方獲勝時反擊傷害打攻方魔書(沒有攻擊的魔物)
    g = game(p1=("S-003",), coins=(HEADS,))
    st = g.state
    pos0 = st.players[0].pos
    fc = put(g, 0, "MJ-007")
    mj007_attack(g, fc)
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    pass_effects(g)
    finish_damage(g)
    assert showdown(g)["winner"] == "defender"
    assert st.players[0].pos > pos0 and not any(s.injured for s in st.players[0].slots)


def test_mj007_tails_keeps_next_battle_standby():
    # 反面不建立戰鬥:「次のバトル」的待命(E-013)不被沒發生的攻擊消耗
    g = game(p0=("E-013",), coins=(TAILS,))
    st = g.state
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})              # 次のバトル中、相手はかばえない
    submit(g, {"type": "pass", "player": 1})
    assert any(sb.source == "E-013" for sb in st.standby)
    fc = put(g, 0, "MJ-007")
    mj007_attack(g, fc)
    assert st.battle is None and any(sb.source == "E-013" for sb in st.standby)


# ---------------------------------------------------------------- MJ-008 / 010 / 011

def attack_total(g, page, player_book):
    """玩家 0 以第 page 頁攻擊、對手不防禦,回傳攻方合計魔力。"""
    st = g.state
    submit(g, {"type": "declare_attack", "player": 0, "page": page})
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    return showdown(g)["attacker_total"]


@pytest.mark.parametrize("mj, mamodo, spell, base", [
    ("MJ-008", "Ex-027", "S-174", 1000 + 1000),       # 火
    ("MJ-010", "M-004", "S-006", 3000 + 2000),        # 氷
    ("MJ-011", "M-037", "S-065", 3500 + 4000),        # 土
])
def test_attr_spell_power(mj, mamodo, spell, base):
    # このカードが場にある→自分の〇属性の術すべての魔力を+2000する
    g, _ = mk(book(mamodo, spell), book("M-001"))
    g.state.players[0].mp = 10
    to_battle(g, 0)
    put(g, 0, mj)
    assert attack_total(g, 2, None) == base + 2000


def test_attr_spell_power_other_attr_and_defense():
    # 他の属性には加わらない;防御でも加わる
    g = game(p1=("S-003",))                                                  # S-003 ラシルド:雷
    put(g, 0, "MJ-010")
    put(g, 1, "MJ-010")
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})             # S-029:属性なし
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    pass_effects(g)
    finish_damage(g)
    show = showdown(g)
    vanilla = g.db["S-029"].power_bonus
    assert show["attacker_total"] == 4000 + vanilla and show["defender_total"] == 4000 + 4000


def test_ice_spell_defense_bonus():
    g, _ = mk(book("M-001", "S-001"), book("M-004", "S-147"))
    st = g.state
    st.players[0].mp = st.players[1].mp = 10
    to_battle(g, 0)
    put(g, 1, "MJ-010")
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    pass_effects(g)
    finish_damage(g)
    assert showdown(g)["defender_total"] == 3000 + 4000 + 2000


def test_attr_spell_power_field_locked():
    from gash.engine.effects.primitives import add_restriction
    g, _ = mk(book("M-004", "S-006"), book("M-001"))
    g.state.players[0].mp = 10
    to_battle(g, 0)
    fc = put(g, 0, "MJ-010")
    m = add_restriction(g, [], source="Ex-054", owner=1, target_player=0, flag=FIELD_LOCKED, duration=DUR_TURN)
    m.data["field_uid"] = fc.uid
    assert attack_total(g, 2, None) == 3000 + 2000


# ---------------------------------------------------------------- MJ-009

def test_mj009_discards_all_mj12():
    # このカードを捨て札にする→自分と相手の場のMJ12カードすべてを捨て札にする
    g = game()
    st = g.state
    put(g, 0, "MJ-009", "MJ-004")
    put(g, 1, "MJ-001")
    use(g, 0, "MJ-009")
    assert field(g, 0) == [] and field(g, 1) == []
    assert {"MJ-009", "MJ-004"} <= set(st.players[0].discard) and "MJ-001" in st.players[1].discard


# ---------------------------------------------------------------- MJ-012

def book_with(page, card, first="M-001"):
    b = book(first)
    b[page - 1] = card
    return b


def test_mj012_deploys_mj12_from_any_page():
    # このカードを捨て札にする→自分の魔本の好きなページから、MJ12カード1枚を選び、場に出す
    g, _ = mk(book_with(20, "MJ-004"), book("M-001"))
    st = g.state
    to_battle(g, 0)
    put(g, 0, "MJ-012")
    use(g, 0, "MJ-012")
    if st.pending is not None:                                                # 只有 1 張可選時自動選
        assert st.pending.player == 0
        choose(g, 20)
    assert field(g, 0) == ["MJ-004"] and 20 in st.players[0].consumed_pages


def test_mj012_new_copy_cannot_use_this_turn():
    g, _ = mk(book_with(20, "MJ-012"), book("M-001"))
    st = g.state
    to_battle(g, 0)
    put(g, 0, "MJ-012")
    use(g, 0, "MJ-012")
    if st.pending is not None:
        choose(g, 20)
    assert field(g, 0) == ["MJ-012"]
    submit(g, {"type": "pass", "player": 1})
    fc = st.players[0].field_cards[0]
    assert code(g, {"type": "use_field_ability", "player": 0, "zone": "field", "field_uid": fc.uid}) == "ability.used"


def test_mj012_needs_deployable_mj12():
    g, _ = mk(book_with(20, "MJ-004"), book("M-001"))
    st = g.state
    to_battle(g, 0)
    put(g, 0, "MJ-012", "MJ-004")                                             # 同名限 1 張:MJ-004 放不出
    fc = st.players[0].field_cards[0]
    assert code(g, {"type": "use_field_ability", "player": 0, "zone": "field", "field_uid": fc.uid}) \
        == "ability.condition"


# ---------------------------------------------------------------- P-054

ALL_MJ12 = tuple(f"MJ-{i:03d}" for i in range(1, 13))


def p054_game():
    g = game()
    st = g.state
    kid = add_slot(g, 0, "M-078", partner="P-054")
    return g, kid


def end_turn(g):
    st = g.state
    turn = st.turn_no
    while st.turn_no == turn and st.phase != "game_over":
        if st.pending is not None:
            choose(g, st.pending.options[0]["value"])
            continue
        if st.phase == "start":
            submit(g, {"type": "flip_pages", "player": st.turn_player, "count": 0})
            continue
        submit(g, {"type": "pass", "player": st.action_player})


def to_battle_phase(g):
    st = g.state
    if st.phase == "start":
        submit(g, {"type": "flip_pages", "player": st.turn_player, "count": 0})


def test_p054_assault_at_next_opponent_end_phase():
    # 【スタンバイ】次の相手のターンのエンドフェイズに、自分の場にＭＪ12カードが12枚あれば、相手の魔本を12枚めくる
    g, kid = p054_game()
    st = g.state
    submit(g, ability(0, kid, zone="partner"))
    put(g, 0, *ALL_MJ12)
    pos = st.players[1].pos
    end_turn(g)                                                               # 自分のエンドフェイズ:まだ
    assert st.players[1].pos == pos and st.turn_player == 1
    to_battle_phase(g)
    pos = st.players[1].pos
    end_turn(g)                                                               # 相手のエンドフェイズ
    assert st.phase == "game_over" or st.players[1].pos >= pos + 24


def test_p054_less_than_12():
    g, kid = p054_game()
    st = g.state
    submit(g, ability(0, kid, zone="partner"))
    put(g, 0, *ALL_MJ12[:11])
    end_turn(g)
    to_battle_phase(g)
    pos = st.players[1].pos
    end_turn(g)
    assert st.phase != "game_over" and st.players[1].pos == pos + 2          # 結束階段的強制翻頁只有 1 張


def test_p054_used_in_opponent_turn_waits_for_their_next_turn():
    g, kid = p054_game()
    st = g.state
    end_turn(g)                                                               # 相手のターンへ
    to_battle_phase(g)
    submit(g, {"type": "pass", "player": 1})
    assert st.action_player == 0
    submit(g, ability(0, kid, zone="partner"))
    put(g, 0, *ALL_MJ12)
    pos = st.players[1].pos
    end_turn(g)                                                               # この相手のターン:まだ
    assert st.players[1].pos == pos + 2
    to_battle_phase(g)
    end_turn(g)                                                               # 自分のターン
    to_battle_phase(g)
    pos = st.players[1].pos
    end_turn(g)                                                               # 相手の次のターン
    assert st.phase == "game_over" or st.players[1].pos >= pos + 24


# ---------------------------------------------------------------- NPC 自我對戰

SELFPLAY_BOOKS = (
    ("M-078", "MJ-007", "MJ-008", "MJ-009", "P-054", "MJ-010", "MJ-011", "MJ-012", "MJ-001", "MJ-002", "MJ-003",
     "MJ-004", "MJ-005", "MJ-006", "M-004", "S-006", "S-147", "S-149", "M-001", "S-001", "S-002", "S-003",
     "M-037", "S-065", "S-066", "MJ-007", "S-001", "S-002", "S-003", "S-004", "S-006", "S-005"),
    ("Ex-027", "S-174", "MJ-008", "MJ-012", "MJ-007", "M-004", "S-006", "MJ-010", "M-001", "S-001", "MJ-009",
     "S-002", "MJ-011", "S-003", "M-037", "S-065", "MJ-004", "S-001", "S-006", "S-174", "S-065", "S-002",
     "MJ-005", "S-003", "S-001", "S-004", "S-006", "S-002", "S-003", "S-001", "S-004", "S-005"),
)


@pytest.mark.slow
@pytest.mark.parametrize("levels", [("normal", "normal"), ("normal", "dummy"), ("dummy", "normal")])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_npc_selfplay_with_mj12(levels, seed):
    import random

    from gash import npc
    from gash.engine.awaiting import awaited_player
    from gash.engine.engine import new_game
    from gash.engine.state import GAME_OVER
    books = [list(b) for b in SELFPLAY_BOOKS]
    assert all(len(b) == 32 for b in books)
    g = new_game(books[0], seed=seed, decks=(books[0], books[1]))
    rngs = [random.Random(f"{seed}:{p}") for p in (0, 1)]
    for _ in range(3000):
        if g.state.phase == GAME_OVER:
            break
        p = awaited_player(g)
        assert npc.submit_ranked(g, p, npc.decide(g, p, levels[p], rngs[p])) is not None
    assert g.state.phase == GAME_OVER
