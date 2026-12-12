"""第 5 賽季魔物 C2a(card-effects「第 5 賽季的魔物(C2a)」與各卡需求、game-engine「非回合玩家場上的結束階段效果」,
season5-mamodo-c2a)。依日文效果文;解讀依使用者確認(2026-11-26)。
"""
import pytest

from gash.engine.cards import pending_cards
from gash.engine.engine import submit
from tests.test_cards import slot0
from tests.test_level2 import HEADS, Rng, book, mk, to_battle
from tests.test_level3 import ability, add_slot, attack, choose, code, events_of, pass_effects, pass_turn

BATCH = ("M-088", "M-091", "M-095", "M-107", "Ex-082", "PR-017", "S-157")


def setup(b0=("M-001",), b1=("M-001",), mp=10):
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def finish(g, protect=None):
    """處理保護 / 受傷順序:protect 為保護用魔物的 UID(None 為不保護),順序取第一項。"""
    st = g.state
    while st.pending is not None and st.pending.kind in ("protect", "damage_order"):
        if st.pending.kind == "damage_order":
            choose(g, 0)
        else:
            choose(g, protect)
            protect = None


def to_opponent_turn(g):
    """結束玩家 0 的回合,進入玩家 1 回合的戰鬥階段;玩家 1 pass 讓玩家 0 行動。"""
    pass_turn(g)
    submit(g, {"type": "pass", "player": 1})


def test_batch_open():
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- M-088

def _m088_attacked(g, slot):
    """玩家 0 在自己的回合以 slot 用 S-159(ウォンレイ、A、費用 1)攻擊並結束戰鬥。"""
    attack(g, 2, slot=slot)
    pass_effects(g)
    finish(g)
    assert g.state.battle is None


def _m088():
    # 翻開頁 2、3:S-159(ウォンレイ、A、費用 1)、S-029(ガッシュ・ベル);回合結束強制翻頁後翻開頁 4、5:S-079(D、費用 2)
    g = setup(("M-088", "S-159", "S-029", "S-079", "S-079"), ("M-001",), mp=10)
    return g, slot0(g, 0)


def test_m088_usable_on_opponent_turn_after_attacking():
    # この効果は、直前の自分のターンに、自分がこの魔物で攻撃をしていれば使える
    g, wong = _m088()
    _m088_attacked(g, wong)
    to_opponent_turn(g)
    submit(g, ability(0, wong))
    assert any(sb.kind == "spell_free" and sb.source == "M-088" for sb in g.state.standby)


def _defend(g, page=4):
    """玩家 1 以 S-029 攻擊、玩家 0 同意並以 page 防禦。"""
    st = g.state
    submit(g, {"type": "pass", "player": 0}) if st.action_player == 0 else None
    submit(g, {"type": "declare_attack", "player": 1, "page": st.players[1].open_pages()[0]})   # S-029
    submit(g, {"type": "battle_in_response", "player": 0, "allow": True})
    submit(g, {"type": "declare_defense", "player": 0, "page": page})


def _m088_ready():
    g, wong = _m088()
    _m088_attacked(g, wong)
    to_opponent_turn(g)
    submit(g, ability(0, wong))
    return g, wong


def test_m088_defense_spell_cost_zero_when_chosen():
    # 【スタンバイ】このターン中に1回、自分は、防御で使うこの魔物の術1つを、コスト0で使うことができる
    g, _ = _m088_ready()
    st = g.state
    mp = st.players[0].mp
    _defend(g)
    assert st.pending.kind == "spell_free" and st.pending.source == "M-088" and st.pending.player == 0
    assert {o["label"] for o in st.pending.options} == {"spell_free_use", "skip"}
    choose(g, True)
    assert st.players[0].mp == mp
    assert not any(sb.kind == "spell_free" for sb in st.standby)                # このターン中に1回


def test_m088_skip_pays_and_keeps_standby():
    g, _ = _m088_ready()
    st = g.state
    mp = st.players[0].mp
    _defend(g)
    choose(g, None)
    assert st.players[0].mp == mp - 2
    assert any(sb.kind == "spell_free" and sb.source == "M-088" for sb in st.standby)


def test_m088_cannot_pay_uses_free_directly():
    # 付不起原價(S-079 費用 2)時直接以費用 0 使用,不詢問(同 PR-001)
    g, _ = _m088_ready()
    st = g.state
    st.players[0].mp = 1
    _defend(g)
    assert st.pending is None or st.pending.kind != "spell_free"
    assert st.players[0].mp == 1 and st.battle.defense_spell == "S-079"


def test_m088_not_for_attack():
    # 「防御で使う」:攻擊時不適用
    g, wong = _m088()
    g.state.turn_no = 3
    g.state.players[0].attacked_slots_by_turn = {1: [wong.uid]}
    submit(g, ability(0, wong))
    submit(g, {"type": "pass", "player": 1})
    mp = g.state.players[0].mp
    submit(g, {"type": "declare_attack", "player": 0, "page": 2, "slot_uid": wong.uid})
    assert g.state.pending is None                                            # 沒有詢問費用 0
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    assert g.state.players[0].mp == mp - 1


def test_m088_own_turn_looks_at_previous_own_turn():
    # 自己的回合使用:「直前の自分のターン」為前兩回合
    g, wong = _m088()
    st = g.state
    st.turn_no = 3
    st.players[0].attacked_slots_by_turn = {2: [wong.uid]}                    # 前一回合是對手的回合
    assert code(g, ability(0, wong)) == "ability.condition"
    st.players[0].attacked_slots_by_turn = {1: [wong.uid]}
    submit(g, ability(0, wong))
    assert any(sb.kind == "spell_free" for sb in st.standby)


def test_m088_not_usable_without_attack():
    g, wong = _m088()
    to_opponent_turn(g)
    assert code(g, ability(0, wong)) == "ability.condition"


def test_m088_other_mamodo_attacked_not_enough():
    # 「この魔物で攻撃」:別隻魔物攻擊不算
    g, wong = _m088()
    other = add_slot(g, 0, "M-001")
    attack(g, 3, slot=other)                                                  # 頁 3 為 S-029(ガッシュ・ベル)
    pass_effects(g)
    finish(g)
    to_opponent_turn(g)
    assert code(g, ability(0, wong)) == "ability.condition"


def test_m088_mamodo_effect_attack_counts():
    # 魔物效果攻擊也算「この魔物で攻撃」:記錄攻擊用的魔物槽
    g = setup(("M-028",))
    slot = slot0(g, 0)
    slot.stack.append("M-027")
    submit(g, {"type": "declare_attack", "player": 0, "mode": "mamodo", "slot_uid": slot.uid})
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    assert slot.uid in g.state.players[0].attacked_slots_by_turn[g.state.turn_no]


# ---------------------------------------------------------------- M-091

def test_m091_can_use_zeon_zakeru():
    # 自分は、この魔物で「ゼオン」の術「ザケル」を使える
    g = setup(("M-091", "S-099"))
    attack(g, 2, slot=slot0(g, 0))
    assert g.state.battle is not None and g.state.battle.attack_spell == "S-099"


def _m091(spell, b1=("M-001", "M-002")):
    g = setup(("M-091", spell), b1)
    add_slot(g, 1, "M-004")
    gash = slot0(g, 0)
    submit(g, ability(0, gash))
    assert g.state.players[0].mp == 8                                         # MPを2へらす
    submit(g, {"type": "pass", "player": 1})
    attack(g, 2, slot=gash)
    pass_effects(g)
    return g


def test_m091_gash_spell_attack_cannot_be_protected():
    # このターン中の次のバトル中、相手は、この魔物の術による攻撃のダメージを「かばう」ことができない
    g = _m091("S-029")
    assert g.state.pending is None and g.state.battle is None                 # 有 M-004 可保護,但沒有詢問
    assert _book_damage(g) == g.db["S-029"].damage


def test_m091_zeon_zakeru_attack_can_be_protected():
    # 「この魔物の術」は名稱判定:ゼオン的ザケル不算(使用者確認)
    g = _m091("S-099")
    assert g.state.pending is not None and g.state.pending.kind == "protect"


# ---------------------------------------------------------------- M-095

def _m095(spell, mp=10):
    """玩家 0 以 M-095(スギナ)用 spell 攻擊,在效果的使用時使用 M-095(使用前的 MP 記在 g.mp_before)。"""
    g = setup(("M-095", spell), ("M-001",), mp=mp)
    sugina = slot0(g, 0)
    submit(g, {"type": "declare_attack", "player": 0, "page": 2, "slot_uid": sugina.uid})
    if g.state.pending is not None and g.state.pending.kind == "spell_extra_cost":    # S-152:不追加
        choose(g, 0)
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    g.mp_before = g.state.players[0].mp
    submit(g, ability(0, sugina))
    return g


def _pick(g, *values):
    for v in values:
        assert g.state.pending.player == 0
        choose(g, v)


def _book_damage(g, player=1):
    return sum(e["amount"] for e in g.events
               if e["type"] == "damage_dealt" and e["target"] == "book" and e["player"] == player)


def test_m095_offers_own_and_opponent_then_up_down():
    # 次の効果の1つを使う。●自分が使った…●相手が使った…/「1ふやすか1へらす」
    g = _m095("S-151")
    st = g.state
    assert st.players[0].mp == g.mp_before - 1                                # MPを1へらす
    assert st.pending.kind == "pick_effect" and st.pending.player == 0
    assert {o["value"] for o in st.pending.options} == {"own", "opponent"}
    choose(g, "own")
    assert st.pending.kind == "pick_effect" and {o["value"] for o in st.pending.options} == {"up", "down"}


@pytest.mark.parametrize("delta, damage", [("up", 3), ("down", 1)])
def test_m095_own_wood_spell_damage(delta, damage):
    # S-151 ジュガロ:木屬性、傷害 2
    g = _m095("S-151")
    _pick(g, "own", delta)
    pass_effects(g)
    finish(g)
    assert _book_damage(g) == damage


def test_m095_non_wood_spell_damage_unchanged():
    # 對手(玩家 0)以非木屬性的 S-029 攻擊,玩家 1 選「相手」「+1」:傷害不變
    g = setup(("M-001", "S-029", "S-029"), ("M-095",))
    st = g.state
    sugina = slot0(g, 1)
    attack(g, 2)                                                              # 玩家 0 以 S-029(無屬性)攻擊
    submit(g, {"type": "pass", "player": 0})
    submit(g, ability(1, sugina))
    choose(g, "opponent")
    choose(g, "up")
    pass_effects(g)
    finish(g)
    assert _book_damage(g) == g.db["S-029"].damage


def test_m095_down_not_below_zero():
    # S-152 バルジュロン:木屬性、傷害 1;−1 → 0,沒有傷害
    g = _m095("S-152")
    _pick(g, "own", "down")
    pass_effects(g)
    finish(g)
    assert _book_damage(g) == 0


def test_m095_opponent_wood_attack_up():
    # 相手が使った「木」屬性の術:對手(玩家 0)以 S-151 攻擊,玩家 1 的 M-095 選「相手」「+1」
    g = setup(("M-095", "S-151"), ("M-095",))
    st = g.state
    attack(g, 2, slot=slot0(g, 0))
    submit(g, {"type": "pass", "player": 0})
    submit(g, ability(1, slot0(g, 1)))
    assert st.pending.player == 1
    choose(g, "opponent")
    choose(g, "up")
    pass_effects(g)
    finish(g)
    assert _book_damage(g) == 3


# ---------------------------------------------------------------- M-107

def _m107(b1=("M-001",)):
    g = setup(("M-107",), b1)
    st = g.state
    slot0(g, 0).partner = "P-012"
    slot0(g, 1).partner = "P-012"
    submit(g, ability(0, slot0(g, 0)))
    assert st.players[0].mp == 9                                              # MPを1へらす
    return g


def test_m107_opponent_effect_cannot_discard_partner():
    # 【ステイ】このターン中、自分と相手の場のパートナーは捨て札にならず:
    # 選來棄掉的對象不含這些搭檔(同 M-049),沒有對象時 E-030 不能使用
    g = setup(("M-107",), ("M-001", "E-030"))
    slot0(g, 0).partner = "P-012"
    to_opponent_turn(g)
    submit(g, ability(0, slot0(g, 0)))
    assert code(g, {"type": "use_book_card", "player": 1, "page": 2}) == "event.condition"


def test_m107_opponent_event_usable_without_m107():
    # 對照:沒有 M-107 時同樣的 E-030 可以使用(確認上面的測試走到 M-107 的路徑)
    g = setup(("M-107",), ("M-001", "E-030"))
    slot0(g, 0).partner = "P-012"
    pass_turn(g)
    submit(g, {"type": "use_book_card", "player": 1, "page": 2})                # 只有 1 個對象,自動選定
    assert "P-012" in g.state.players[0].discard


def test_m107_own_effect_cannot_discard_own_partner():
    # 自分の場のパートナーも捨て札にならない:自己的效果棄自己的搭檔也被擋下
    from gash.engine.effects.primitives import discard_partner
    g = _m107()
    st = g.state
    batch = []
    assert discard_partner(g, batch, 0, slot0(g, 0), "P-012", "TEST") is None
    assert slot0(g, 0).partner == "P-012"
    assert [e["type"] for e in batch] == ["partner_discard_prevented"]


def test_m107_partner_discard_cost_rejected_both_players():
    # 自分も相手もパートナーを捨て札にできない:「このカードを捨て札にする→」不能用
    g = _m107()
    assert code(g, ability(1, slot0(g, 1), zone="partner")) == "ability.partner_no_discard"
    submit(g, {"type": "pass", "player": 1})
    assert code(g, ability(0, slot0(g, 0), zone="partner")) == "ability.partner_no_discard"


def test_m107_action_discard_partner_rejected():
    g = _m107()
    slot0(g, 1).partner = "P-020"                                             # 以 1 個行動棄掉的搭檔
    assert code(g, {"type": "use_action_effect", "player": 1, "zone": "partner",
                    "slot_uid": slot0(g, 1).uid}) == "ability.partner_no_discard"


def test_m107_p039_set_heads_not_offered():
    # P-039「このカードを捨て札にする→」把硬幣改成正面:M-107 作用中不能棄掉搭檔,不列入擲硬幣子階段的選項
    from gash.engine.effects.primitives import _set_heads_sources
    g = setup(("M-107",))
    slot0(g, 0).partner = "P-039"
    assert [c for c, _s, _z in _set_heads_sources(g, 0)] == ["P-039"]
    submit(g, ability(0, slot0(g, 0)))
    assert _set_heads_sources(g, 0) == []


def test_m107_mamodo_discarded_takes_partner():
    # (魔物が捨て札になったときは、そのパートナーは捨て札になる)
    from gash.engine.engine import _discard_slot
    g = _m107()
    st = g.state
    slot = slot0(g, 0)
    add_slot(g, 0, "M-002")
    _discard_slot(g, [], 0, slot, reason="damage")
    assert "P-012" in st.players[0].discard and "M-107" in st.players[0].discard


def test_m107_turn_end_discard_blocked():
    # S-090「このターンが終わると捨て札になる」:回合結束時仍在「このターン中」,不棄(Inferred)
    from gash.engine.effects.primitives import add_modifier
    from gash.engine.state import DUR_TURN
    g = _m107()
    st = g.state
    add_modifier(g, [], kind="discard_partner_at_turn_end", source="S-090", owner=0, duration=DUR_TURN,
                 target_player=0, target_slot=slot0(g, 0).uid, data={"card": "P-012"})
    pass_turn(g)
    assert slot0(g, 0).partner == "P-012"


def test_m107_ends_with_turn():
    g = _m107()
    pass_turn(g)
    submit(g, {"type": "pass", "player": 1})
    submit(g, ability(0, slot0(g, 0), zone="partner"))                        # 下一回合可以用 P-012
    assert "P-012" in g.state.players[0].discard


# ---------------------------------------------------------------- Ex-082

def _ex082(b0=("Ex-082", "S-029")):
    g = setup(b0, ("M-001",))
    return g, slot0(g, 0)


def _end_phase_mp(g, player=0):
    st = g.state
    before = st.players[player].mp
    turn = st.turn_player
    while st.turn_player == turn:
        if st.pending is not None:
            choose(g, st.pending.options[0]["value"])
        elif st.phase == "battle" and st.battle is None:
            submit(g, {"type": "pass", "player": st.action_player})
        else:
            break
    return st.players[player].mp - before


def test_ex082_own_turn_spell_gains_two():
    # このターン中に、自分の魔物がコマンド以外の術を使っていれば…このターンのエンドフェイズに、自分のMPを2ふやす
    g, leila = _ex082()
    st = g.state
    st.players[0].slots[0].stack = ["M-001"]                                  # ガッシュ・ベル用 S-029 攻擊
    add_slot(g, 0, "Ex-082")
    attack(g, 2)
    pass_effects(g)
    finish(g)
    mp = st.players[0].mp
    pass_turn(g)
    assert st.players[0].mp == mp + 2 + 2                                     # 強制翻頁 +2、Ex-082 +2


def test_ex082_no_spell_no_gain():
    g, _ = _ex082()
    st = g.state
    mp = st.players[0].mp
    pass_turn(g)
    assert st.players[0].mp == mp + 2                                         # 只有強制翻頁


def test_ex082_opponent_turn_defense_counts():
    # 雙方的回合都適用:對手回合以防禦戰術防禦後,對手回合的結束階段 +2
    g = setup(("M-001", "S-029", "S-029", "S-029", "S-029"), ("M-001", "S-001"))
    st = g.state
    add_slot(g, 0, "Ex-082")
    pass_turn(g)
    submit(g, {"type": "declare_attack", "player": 1, "page": 2})
    submit(g, {"type": "battle_in_response", "player": 0, "allow": True})
    submit(g, {"type": "declare_defense", "player": 0, "page": 4})
    pass_effects(g)
    finish(g)
    mp = st.players[0].mp
    pass_turn(g)
    assert st.players[0].mp == mp + 2


def test_ex082_both_players_ordered_by_turn_player():
    # 雙方的 Ex-082 都成立:結束階段的效果有 2 個,由回合玩家決定順序
    from gash.engine.engine import _record_spell_attr
    g = setup(("Ex-082",), ("Ex-082",))
    st = g.state
    for p in (0, 1):
        _record_spell_attr(g, p, g.db["S-029"])
    mp = [ps.mp for ps in st.players]
    while st.phase == "battle" and st.pending is None:
        submit(g, {"type": "pass", "player": st.action_player})
    assert st.pending.kind == "end_phase_order" and st.pending.player == 0
    assert [o["card"] for o in st.pending.options] == ["Ex-082", "Ex-082"]
    choose(g, 1)
    assert [ps.mp for ps in st.players] == [mp[0] + 2 + 2, mp[1] + 2]       # 玩家 0 另有強制翻頁 +2


def test_ex082_command_spell_does_not_count():
    from gash.engine.engine import _record_spell_attr
    g, _ = _ex082()
    st = g.state
    command = next(c for c in g.db.values() if c.is_command_spell)
    _record_spell_attr(g, 0, command)
    mp = st.players[0].mp
    pass_turn(g)
    assert st.players[0].mp == mp + 2


def test_ex082_blocked_effect_no_gain():
    from gash.engine.engine import _record_spell_attr
    from gash.engine.state import NO_MAMODO_EFFECTS
    from tests.test_level3 import restrict
    g, _ = _ex082()
    st = g.state
    _record_spell_attr(g, 0, g.db["S-029"])
    restrict(g, 0, NO_MAMODO_EFFECTS)
    mp = st.players[0].mp
    pass_turn(g)
    assert st.players[0].mp == mp + 2


# ---------------------------------------------------------------- PR-017

def _pr017(partner="P-012", spell="S-008"):
    # ブラゴ PR-017 頁 1、S-008(ブラゴ)頁 2;對手有兩隻,M-004 用來保護
    g = setup(("PR-017", spell), ("M-001",))
    brago = slot0(g, 0)
    brago.partner = partner
    protector = add_slot(g, 1, "M-004")
    return g, brago, protector


def test_pr017_needs_sherry():
    # この効果は、この魔物に「シェリー」がついていないと使えない
    g, brago, _ = _pr017(partner=None)
    assert code(g, ability(0, brago)) == "ability.condition"


def _pr017_attack(g, brago):
    submit(g, ability(0, brago))
    assert g.state.players[0].mp == 8                                         # MPを2へらす
    submit(g, {"type": "pass", "player": 1})
    attack(g, 2, slot=brago)
    pass_effects(g)


def test_pr017_protector_discarded():
    # この魔物による攻撃のダメージを「かばった」魔物は捨て札になる
    g, brago, protector = _pr017()
    _pr017_attack(g, brago)
    assert g.state.pending.kind == "protect"
    finish(g, protect=protector.uid)
    assert protector not in g.state.players[1].slots and "M-004" in g.state.players[1].discard


def test_pr017_protector_discarded_even_without_damage():
    # 「かばった」魔物:受けなくても捨て札(S-079 でダメージを受けないとき)
    from gash.engine.effects.primitives import add_modifier
    from gash.engine.state import DUR_BATTLE
    g, brago, _ = _pr017()
    wong = add_slot(g, 1, "M-042")
    _pr017_attack(g, brago)
    add_modifier(g, [], kind="guard_immune", source="S-079", owner=1, duration=DUR_BATTLE,
                 target_player=1, data={"mamodo": "ウォンレイ"})
    finish(g, protect=wong.uid)
    assert any(e["type"] == "damage_prevented" and e.get("reason") == "guard" for e in g.events)
    assert wong not in g.state.players[1].slots


def test_pr017_other_mamodo_attack_not_affected():
    g, brago, protector = _pr017()
    other = add_slot(g, 0, "M-001")
    submit(g, ability(0, brago))
    submit(g, {"type": "pass", "player": 1})
    attack(g, 3, slot=other)                                                  # S-029(ガッシュ・ベル)
    pass_effects(g)
    finish(g, protect=protector.uid)
    assert protector in g.state.players[1].slots


# ---------------------------------------------------------------- S-157

def _s157(mamodo_attack):
    """玩家 1 攻擊、玩家 0 以 S-157 防禦並獲勝(S-157 +6000)。"""
    g = setup(("M-064", "S-029", "S-029", "S-157", "S-157"), ("M-028", "S-029"))
    st = g.state
    pass_turn(g)
    attacker = slot0(g, 1)
    if mamodo_attack:
        attacker.stack.append("M-027")
        submit(g, {"type": "declare_attack", "player": 1, "mode": "mamodo", "slot_uid": attacker.uid})
    else:
        attacker.stack = ["M-001"]
        submit(g, {"type": "declare_attack", "player": 1, "page": 2, "slot_uid": attacker.uid})
    submit(g, {"type": "battle_in_response", "player": 0, "allow": True})
    submit(g, {"type": "declare_defense", "player": 0, "page": 4})
    pass_effects(g)
    return g, attacker


def test_s157_damages_attacking_mamodo_on_mamodo_effect_attack():
    # 【カウンター】魔力勝負で勝ったとき、相手が「魔物の効果」で攻撃していれば、相手が攻撃で使った魔物にダメージ
    g, attacker = _s157(True)
    finish(g)
    assert attacker.injured
    assert _book_damage(g) == 0


def test_s157_damage_to_mamodo_regardless_of_damage_amount(monkeypatch):
    # 對魔物的傷害與傷害量無關:傷害欄合計為 0 時,仍對攻擊用的魔物造成傷害
    from gash.engine import engine
    monkeypatch.setattr(engine, "counter_damage_amount", lambda game, battle, amount: 0)
    g, attacker = _s157(True)
    finish(g)
    assert attacker.injured
    assert _book_damage(g) == 0


def test_s157_no_counter_on_spell_attack():
    g, attacker = _s157(False)
    finish(g)
    assert not attacker.injured
    assert _book_damage(g) == 0 and g.state.battle is None


# ---------------------------------------------------------------- 自我對戰

SELFPLAY_BOOKS = (
    ("M-088", "S-159", "S-079", "M-095", "S-151", "S-152", "M-107", "S-159", "S-079", "S-151", "S-152",
     "S-159", "S-079", "S-151", "S-152", "Ex-082", "S-159", "S-079", "S-151", "S-152", "S-159", "S-079",
     "S-151", "S-152", "S-159", "S-079", "S-151", "S-152", "S-159", "S-079", "S-151", "S-152"),
    ("PR-017", "S-008", "M-091", "S-029", "M-064", "S-157", "M-028", "S-048", "M-027", "S-008", "S-029",
     "S-157", "S-008", "S-029", "S-157", "S-008", "S-029", "S-157", "S-008", "S-029", "S-157", "S-008",
     "S-029", "S-157", "S-008", "S-029", "S-157", "S-008", "S-029", "S-157", "S-008", "S-029"),
)


@pytest.mark.slow
@pytest.mark.parametrize("levels", [("normal", "normal"), ("normal", "dummy"), ("dummy", "normal")])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_npc_selfplay_with_batch_cards(levels, seed):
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
