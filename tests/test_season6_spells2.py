"""第 6 賽季戰術第 2 批(card-effects「第 6 賽季的戰術(第 2 批)」等;game-engine「戰鬥中的效果傷害」
「攻擊失敗時的效果」,season6-spells-advanced)。依日文效果文;解讀由使用者確認(2026-12-06)。
"""
import pytest

from gash.engine.cards import pending_cards
from gash.engine.engine import restricted, spell_cost, submit
from gash.engine.effects.primitives import add_restriction
from gash.engine.state import DUR_TURN, NO_MAMODO_EFFECTS, PartnerCard
from tests.test_level2 import DB, HEADS, TAILS, Rng, book, mk, to_battle
from tests.test_level3 import add_slot, attack, battle_in, choose, code, end_turn, finish_damage, pass_effects, power_mod
from tests.test_season6_spells import book_damage, coins_of, resolve, run_selfplay, setup

BATCH = ("S-181", "S-185", "S-187", "S-188", "S-189", "S-191", "S-195", "S-197", "S-198", "S-210", "S-218",
         "S-219", "PR-023", "PR-024")

TIO, FEIN, MARS, KID, NORITO, DOGUMOS, ERUJO, VICTOREAM, GASH = (
    "M-014", "Ex-006", "M-112", "M-078", "M-082", "Ex-057", "Ex-058", "Ex-081", "M-001")


def damage_events(g, player=None):
    """依序列出受到的傷害:魔書為 "book"(damage_dealt),魔物為 "slot"(mamodo_injured 或因傷害入墓)。"""
    out = []
    for e in g.events:
        if player is not None and e.get("player") != player:
            continue
        if e["type"] == "damage_dealt" and e["target"] == "book":
            out.append("book")
        elif e["type"] == "mamodo_injured" or (e["type"] == "mamodo_discarded" and e.get("reason") == "damage"):
            out.append("slot")
    return out


def test_batch_open():
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- S-181

def test_s181_negates_two_damage_and_damages_attacker():
    # 魔力勝負の勝敗にかかわらず、相手の2ダメージ以上の攻撃を無効にする。そうしたなら、相手が攻撃に使った魔物にダメージ
    g = setup(("M-001", "S-029"), (TIO, "S-181"))
    st = g.state
    pos = st.players[1].pos
    attacker = st.players[0].slots[0]
    attack(g, 2, defend_page=2)
    show = resolve(g)
    assert show["attack_negated"] and book_damage(g, pos) == 0
    assert attacker.injured and st.battle is None


def test_s181_counter_keyword_is_house_rule():
    # 實體卡沒有【カウンター】:cards_ja.csv 維持 atwiki 原文,本專案以 HOUSE_RULE_FIELDS 補在「そうしたなら」之前
    import csv

    from gash.engine.cards import DATA_DIR
    from gash.engine.effects import registry as reg
    with (DATA_DIR / "cards_ja.csv").open(encoding="utf-8-sig", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["number"] == "S-181")
    assert "【カウンター】" not in row["effect_ja"]
    assert "。【カウンター】そうしたなら、" in DB["S-181"].effect_ja
    assert reg.SPELL_RIDERS["S-181"].counter


def test_s181_counter_damage_immunity_by_defense_total():
    # 【カウンター】的傷害:M-031「合計魔力6000以下の術のダメージを受けない」依防禦方的合計魔力判斷
    g = setup(("M-031", "S-054"), (TIO, "S-181"))                    # S-054:傷害 2
    st = g.state
    attacker = st.players[0].slots[0]
    attack(g, 2, defend_page=2)
    show = resolve(g)
    assert show["attack_negated"] and show["defender_total"] <= 6000
    assert not attacker.injured and st.battle is None
    assert any(e["type"] == "damage_prevented" and e.get("source") == "M-031" for e in g.events)


def test_s181_one_damage_not_negated():
    g = setup(("M-001", "S-001"), (TIO, "S-181"))
    attack(g, 2, defend_page=2)
    show = resolve(g)
    assert not show["attack_negated"]
    assert not g.state.players[0].slots[0].injured


def test_s181_damage_to_attacker_can_be_protected():
    g = setup(("M-001", "S-029"), (TIO, "S-181"))
    st = g.state
    guard = add_slot(g, 0, "M-004")
    attack(g, 2, defend_page=2)
    pass_effects(g)
    p = st.pending
    assert p.kind == "protect" and p.player == 0
    choose(g, guard.uid)
    assert guard.injured and not st.players[0].slots[0].injured and st.battle is None


def test_s181_attacker_left_only_negates():
    # 攻擊用的魔物已不在場上(不是魔物發動的攻擊同樣只有無效)
    g = setup(("M-001", "S-029"), (TIO, "S-181"))
    st = g.state
    attack(g, 2, defend_page=2)
    st.players[0].slots.clear()
    show = resolve(g)
    assert show["attack_negated"] and st.battle is None and damage_events(g) == []


# ---------------------------------------------------------------- S-185

def test_s185_lost_damages_own_fein():
    # 魔力勝負に負けたとき、自分の「フェイン」にダメージをあたえる
    g = setup((FEIN, "S-185"), ("M-001", "S-029"))
    st = g.state
    fein = st.players[0].slots[0]
    attack(g, 2, defend_page=2)
    assert resolve(g)["winner"] == "defender"
    assert fein.injured and st.battle is None


def test_s185_won_no_self_damage():
    g = setup((FEIN, "S-185"))
    pos = g.state.players[1].pos
    attack(g, 2)
    assert resolve(g)["winner"] == "attacker" and book_damage(g, pos) == 2
    assert not g.state.players[0].slots[0].injured


def test_s185_user_not_fein_still_damages_fein():
    # 照名字判定:多隻フェイン時自己選 1 隻
    g = setup((FEIN, "S-185"), ("M-001", "S-029"))
    st = g.state
    second = add_slot(g, 0, "M-011")
    attack(g, 2, defend_page=2)
    pass_effects(g)
    p = st.pending
    assert p.kind == "pick_own_mamodo" and p.player == 0
    assert {o["value"] for o in p.options} == {st.players[0].slots[0].uid, second.uid}
    choose(g, second.uid)
    finish_damage(g)
    assert second.injured and not st.players[0].slots[0].injured


def _s185_vs_counter(fein_leaves=False):
    """S-185 攻擊、對手以【カウンター】(Ex-014)防禦獲勝:停在回合玩家選順序。"""
    g = setup((FEIN, "S-185"), ("M-001", "Ex-014"))                 # 4000 + 2000 對 4000 + 4000
    st = g.state
    attack(g, 2, defend_page=2)
    if fein_leaves:
        st.players[0].slots.clear()
    pass_effects(g)
    p = st.pending
    assert p.kind == "effect_order" and p.player == st.turn_player == 0
    assert [(o["value"], o["card"]) for o in p.options] == [("lose", "S-185"), ("counter", "Ex-014")]
    assert damage_events(g) == []
    return g


@pytest.mark.parametrize("first, order", [("lose", ["slot", "book"]), ("counter", ["book", "slot"])])
def test_s185_and_counter_order_chosen_by_turn_player(first, order):
    # 同時發生的效果由回合玩家決定解決順序(規則書第 47 頁)
    g = _s185_vs_counter()
    st = g.state
    choose(g, first)
    finish_damage(g)
    assert damage_events(g, player=0) == order
    assert st.players[0].slots[0].injured and st.battle is None


def test_s185_order_invalid_choice_keeps_pending():
    g = _s185_vs_counter()
    assert code(g, {"type": "choose", "player": 0, "value": "other"}) == "choose.invalid"
    assert g.state.pending.kind == "effect_order"


def test_s185_lose_first_pick_then_counter():
    # 先解決 S-185:多隻フェイン時先選 1 隻並處理完,才處理【カウンター】
    g = setup((FEIN, "S-185"), ("M-001", "Ex-014"))
    st = g.state
    second = add_slot(g, 0, "M-011")
    attack(g, 2, defend_page=2)
    pass_effects(g)
    choose(g, "lose")
    assert st.pending.kind == "pick_own_mamodo" and damage_events(g, player=0) == []
    choose(g, second.uid)
    finish_damage(g)
    assert damage_events(g, player=0) == ["slot", "book"]
    assert second.injured and st.battle is None


@pytest.mark.parametrize("first", ["lose", "counter"])
def test_s185_no_fein_counter_still_resolves(first):
    # 場上沒有フェイン(使用的フェイン已離場):S-185 沒有效果,【カウンター】照常處理
    g = _s185_vs_counter(fein_leaves=True)
    choose(g, first)
    finish_damage(g)
    assert damage_events(g, player=0) == ["book"] and g.state.battle is None


def test_s185_negated_attack_no_effect():
    g = setup((FEIN, "S-185"), (TIO, "S-181"))
    attack(g, 2, defend_page=2)
    resolve(g)
    finish_damage(g)
    # S-185 的傷害 2 被 S-181 無效;S-181 對攻擊魔物造成 1 次傷害,不是 S-185 的第 2 次
    assert len(damage_events(g, player=0)) == 1


# ---------------------------------------------------------------- S-187 / S-188 / S-198

def test_s187_heads_book_damage_unprotectable():
    g = setup((MARS, "S-187"), coins=(HEADS,))
    st = g.state
    add_slot(g, 1, "M-004")
    pos = st.players[1].pos
    attack(g, 2)
    pass_effects(g)
    assert st.pending is None and book_damage(g, pos) == 3


def test_s187_tails_chosen_mamodo_only():
    g = setup((MARS, "S-187"), coins=(TAILS,))
    st = g.state
    other = add_slot(g, 1, "M-004")
    pos = st.players[1].pos
    battle_in(g, 2)
    p = st.pending
    assert p.kind == "pick_opponent_mamodo" and p.player == 0
    choose(g, other.uid)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    assert st.pending is None                                  # 不能保護
    assert other.injured and book_damage(g, pos) == 0


def test_s187_tails_without_opponent_mamodo():
    g = setup((MARS, "S-187"), coins=(TAILS,))
    st = g.state
    st.players[1].slots.clear()
    pos = st.players[1].pos
    attack(g, 2)
    resolve(g)
    assert book_damage(g, pos) == 0 and st.battle is None


def test_s188_book_and_chosen_mamodo():
    # 相手の魔物1体を選ぶ。相手の魔本と、選んだ魔物にダメージをあたえる
    g = setup((KID, "S-188"))
    st = g.state
    first = st.players[1].slots[0]
    other = add_slot(g, 1, "M-004")
    pos = st.players[1].pos
    battle_in(g, 2)
    assert st.pending.kind == "pick_opponent_mamodo" and st.pending.player == 0
    choose(g, other.uid)
    submit(g, {"type": "no_defense", "player": 1})
    resolve(g)
    assert book_damage(g, pos) == 2 and other.injured and not first.injured


def test_s188_needs_opponent_mamodo():
    g = setup((KID, "S-188"))
    g.state.players[1].slots.clear()
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.condition"


def test_s188_defense_no_choice():
    g = setup(("M-001", "S-001"), (KID, "S-188"))
    battle_in(g, 2)
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    assert g.state.pending is None or g.state.pending.kind != "pick_opponent_mamodo"


@pytest.mark.parametrize("heads", [True, False])
def test_s198_coin_damage_or_partner(heads):
    # 相手の魔物1体を選ぶ。コインを投げる。●オモテ:その魔物にダメージ。●ウラ:その魔物についているパートナーを捨て札
    g = setup((ERUJO, "S-198"), coins=(HEADS if heads else TAILS,))
    st = g.state
    target = st.players[1].slots[0]
    target.partner = "P-001"
    pos = st.players[1].pos
    attack(g, 2)
    resolve(g)
    assert book_damage(g, pos) == 0 and st.battle is None
    if heads:
        assert target.injured and target.partner == "P-001"
    else:
        assert not target.injured and target.partner is None and "P-001" in st.players[1].discard


@pytest.mark.parametrize("guard_active", [False, True])
def test_s198_tails_two_partners(guard_active):
    # 兩張搭檔都棄掉;M-131《スター&アイドル》作用時(相手の効果では捨て札にならない)留下
    g = setup((ERUJO, "S-198"), ("M-131",), coins=(TAILS,))
    st = g.state
    slot = st.players[1].slots[0]
    slot.partners = [PartnerCard("P-003"), PartnerCard("P-004")]
    if not guard_active:
        add_restriction(g, [], source="E-002", owner=0, target_player=1, flag=NO_MAMODO_EFFECTS, duration=DUR_TURN)
    attack(g, 2)
    resolve(g)
    assert slot.partner_cards == (["P-003", "P-004"] if guard_active else [])
    assert ("P-003" in st.players[1].discard) is not guard_active


# ---------------------------------------------------------------- S-189

def test_s189_attack_discards_target_and_kid():
    # 魔力勝負に勝ったとき、相手の魔物1体を捨て札にする。そうしたなら、この術を使うのに使った「キッド」を捨て札にする
    g = setup((KID, "S-189"))
    st = g.state
    target = st.players[1].slots[0]
    pos = st.players[1].pos
    attack(g, 2)
    resolve(g)
    assert target not in st.players[1].slots and st.players[0].slots == []
    assert book_damage(g, pos) == 0 and st.battle is None


def test_s189_target_gone_kid_stays():
    g = setup((KID, "S-189"))
    st = g.state
    attack(g, 2)
    st.players[1].slots.clear()
    resolve(g)
    assert len(st.players[0].slots) == 1


def test_s189_counter():
    g = setup(("M-001", "S-001"), (KID, "S-189"))
    st = g.state
    attacker = st.players[0].slots[0]
    battle_in(g, 2)
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    assert st.pending is None or st.pending.kind != "pick_opponent_mamodo"    # 唯一選項自動
    resolve(g)
    assert attacker not in st.players[0].slots and st.players[1].slots == []


def test_s189_needs_opponent_mamodo():
    g = setup((KID, "S-189"))
    g.state.players[1].slots.clear()
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.condition"


# ---------------------------------------------------------------- S-191

@pytest.mark.parametrize("coins, opp, own", [((HEADS, TAILS, TAILS), 4, 0), ((TAILS, TAILS, TAILS), 0, 4)])
def test_s191_heads_or_self_damage(coins, opp, own):
    # オモテが1回以上出れば、相手の魔本にダメージ。オモテが1回も出なければ、自分の魔本にダメージ
    g = setup((NORITO, "S-191"), coins=coins)
    st = g.state
    pos0, pos1 = st.players[0].pos, st.players[1].pos
    attack(g, 2)
    assert resolve(g)["winner"] == "attacker"
    assert book_damage(g, pos1) == opp and book_damage(g, pos0, player=0) == own
    assert st.battle is None


def test_s191_self_damage_protectable_and_no_attack_trigger():
    g = setup((NORITO, "S-191"), coins=(TAILS, TAILS, TAILS))
    st = g.state
    guard = add_slot(g, 0, "M-004")
    attack(g, 2)
    pass_effects(g)
    p = st.pending
    assert p.kind == "protect" and p.player == 0
    choose(g, guard.uid)
    assert guard.injured and st.battle is None
    assert not st.players[0].dealt_damage_this_turn          # 不算對對手造成傷害


# ---------------------------------------------------------------- S-195 / S-197 / S-210

def test_s195_no_mamodo_effects_on_opponent_next_turn():
    # 次の相手のターン中、相手は「魔物の効果」を使えない(スタートフェイズまでスタンバイ)
    g = setup((DOGUMOS, "S-195"))
    attack(g, 2)
    resolve(g)
    assert not restricted(g, 1, NO_MAMODO_EFFECTS)          # 這回合還不受限
    end_turn(g)
    assert g.state.turn_player == 1 and restricted(g, 1, NO_MAMODO_EFFECTS)


@pytest.mark.parametrize("bonus, negated", [(0, True), (2000, False)])
def test_s197_defense_negates_low_total(bonus, negated):
    # 防御に使ったとき相手の攻撃が合計魔力7500以下なら、その攻撃を無効にする(4000 + 3000 = 7000)
    g = setup(("M-001", "S-029"), (ERUJO, "S-197"))
    power_mod(g, 0, g.state.players[0].slots[0], bonus)
    attack(g, 2, defend_page=2)
    assert resolve(g)["attack_negated"] is negated


def test_s197_attack_book_damage():
    g = setup((ERUJO, "S-197"))
    pos = g.state.players[1].pos
    attack(g, 2)
    resolve(g)
    assert book_damage(g, pos) == 2


def test_s210_second_use_free():
    # この術は1ターンに2回まで使える。2回目に使うとき、この術のコストは0になる
    g = setup((VICTOREAM, "S-210"))
    st = g.state
    attack(g, 2)
    resolve(g)
    assert st.players[0].mp == 10 - 2
    assert spell_cost(g, 0, 2, DB["S-210"]) == 0
    attack(g, 2)
    resolve(g)
    assert st.players[0].mp == 10 - 2
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.used"


# ---------------------------------------------------------------- S-218 / S-219

@pytest.mark.parametrize("heads", [True, False])
def test_s218_protector_discarded(heads):
    # コインを投げてオモテなら、この術のダメージを「かばった」魔物は捨て札になる
    g = setup((GASH, "S-218"), coins=(HEADS if heads else TAILS,))
    st = g.state
    guard = add_slot(g, 1, "M-004")
    attack(g, 2)
    pass_effects(g)
    assert st.pending.kind == "protect" and st.pending.player == 1
    choose(g, guard.uid)
    assert (guard not in st.players[1].slots) is heads


def test_s218_no_coin_on_defense():
    g = setup(("M-001", "S-001"), (GASH, "S-218"), coins=(HEADS,))
    attack(g, 2, defend_page=2)
    resolve(g)
    assert coins_of(g, "S-218") == []


def test_s219_counter_damages_attacking_mamodo():
    # 【カウンター】魔力勝負で勝ったとき、相手が攻撃で使った魔物にダメージをあたえる
    g = setup(("M-001", "S-001"), (GASH, "S-219"))
    st = g.state
    attacker = st.players[0].slots[0]
    pos0 = st.players[0].pos
    attack(g, 2, defend_page=2)
    assert resolve(g)["winner"] == "defender"
    assert attacker.injured and st.players[0].pos == pos0 and st.battle is None


# ---------------------------------------------------------------- PR-023 / PR-024

def _zaguruzemu(g, page=2):
    attack(g, page)
    resolve(g)
    assert g.state.battle is None


def thunder_flips(g):
    return [s for s in g.state.standby if s.source in ("PR-023", "PR-024")]


def test_pr023_next_thunder_damage_flips_two_more():
    # このゲーム中の次に相手の魔本が「雷」属性の術のダメージを受けたとき、相手の魔本をさらに2枚めくる
    g = setup((GASH, "PR-023", "S-001"))
    st = g.state
    pos = st.players[1].pos
    _zaguruzemu(g)
    assert st.players[1].pos == pos and len(thunder_flips(g)) == 1    # ザグルゼム 本身沒有傷害
    attack(g, 3)
    resolve(g)
    assert book_damage(g, pos) == 1 + 2 and thunder_flips(g) == []


def test_pr023_persists_across_turns():
    g = setup((GASH, "PR-023", "S-029", "S-001"))
    st = g.state
    _zaguruzemu(g)
    end_turn(g)
    end_turn(g)                                                       # 自己的下一回合(第 4、5 頁)
    assert st.turn_player == 0 and len(thunder_flips(g)) == 1
    pos = st.players[1].pos
    attack(g, 4)
    resolve(g)
    assert book_damage(g, pos) == 1 + 2 and thunder_flips(g) == []


def test_pr023_and_pr024_both_trigger():
    g = setup((GASH, "PR-023", "PR-024", "S-001"))
    st = g.state
    _zaguruzemu(g, 2)
    _zaguruzemu(g, 3)
    assert len(thunder_flips(g)) == 2
    end_turn(g)
    end_turn(g)                                                       # 自己的下一回合(第 4、5 頁)
    pos = st.players[1].pos
    attack(g, 4)
    resolve(g)
    assert book_damage(g, pos) == 1 + 2 + 2 and thunder_flips(g) == []


def test_pr023_fully_protected_no_trigger():
    g = setup((GASH, "PR-023", "S-001"))
    st = g.state
    guard = add_slot(g, 1, "M-004")
    _zaguruzemu(g)
    pos = st.players[1].pos
    attack(g, 3)
    pass_effects(g)
    assert st.pending.kind == "protect"
    choose(g, guard.uid)
    assert st.players[1].pos == pos and len(thunder_flips(g)) == 1


def test_pr023_non_thunder_no_trigger():
    # 木屬性的 S-151 造成傷害不觸發
    g = setup((GASH, "PR-023", "S-151"))
    st = g.state
    sugina = add_slot(g, 0, "M-008")
    _zaguruzemu(g)
    pos = st.players[1].pos
    attack(g, 3, slot=sugina)
    resolve(g)
    assert book_damage(g, pos) == 2 and len(thunder_flips(g)) == 1


# ---------------------------------------------------------------- 自我對戰

SELFPLAY_BOOKS = (
    (TIO, "S-181", FEIN, "S-185", MARS, "S-187", KID, "S-188", "S-189", NORITO, "S-191", DOGUMOS, "S-195",
     "S-181", "S-185", "S-187", "S-188", "S-189", "S-191", "S-195", "S-001", "S-002", "S-003", "S-004",
     "S-181", "S-185", "S-187", "S-188", "S-189", "S-191", "S-195", "S-005"),
    (ERUJO, "S-197", "S-198", VICTOREAM, "S-210", GASH, "S-218", "S-219", "PR-023", "PR-024", "S-001", "S-029",
     "S-197", "S-198", "S-210", "S-218", "S-219", "PR-023", "PR-024", "S-001", "S-029", "S-002", "S-003",
     "S-197", "S-198", "S-210", "S-218", "S-219", "S-001", "S-029", "S-004", "S-005"),
)


@pytest.mark.slow
@pytest.mark.parametrize("levels", [("normal", "normal"), ("normal", "dummy"), ("dummy", "normal")])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_npc_selfplay_with_batch_cards(levels, seed):
    run_selfplay(SELFPLAY_BOOKS, levels, seed)


@pytest.mark.parametrize("first", ["lose", "counter"])
def test_on_lose_without_exit_still_finishes_battle(monkeypatch, first):
    # 效果樹沒有開始傷害就完成時,由完成回呼接著勝負後的處理(反擊照常、戰鬥結束;effect-tree「效果樹的完成回呼」)
    import dataclasses

    from gash.engine.effects import registry as reg
    from gash.engine.effects import tree as T
    monkeypatch.setattr(T, "TREE_HOOKS", set(T.TREE_HOOKS))
    monkeypatch.setattr(T, "EFFECTS", dict(T.EFFECTS))
    monkeypatch.setitem(reg.SPELL_RIDERS, "S-185", dataclasses.replace(
        reg.SPELL_RIDERS["S-185"], on_lose=T.rider_hook("S-TEST-LOSE", "on_lose", T.Nothing())))
    g = _s185_vs_counter()
    choose(g, first)
    finish_damage(g)
    assert damage_events(g, player=0) == ["book"]
    assert g.state.pending is None and g.state.battle is None
