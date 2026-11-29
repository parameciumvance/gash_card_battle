"""Ex-077 ウマゴン(シュドルク形態)與 S-086 依卡名選卡(card-effects「對手使自己 MP 減少時支付 MP 的干擾(Ex-077)」
「S-086 依卡名選疊放的卡」,ex077-umagon-jammer)。依日文效果文。
"""
from gash.engine.engine import submit
from gash.engine.state import NO_MAMODO_EFFECTS
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import ability, add_slot, choose, code, restrict, use_event


def _ex077(opp_mp=6, p0_extra=()):
    """玩家 0 第 2 頁 E-018(相手のMPを4へらす,費用 2);玩家 1 場上ウマゴン疊 Ex-077。"""
    g, _ = mk(book("M-001", "E-018"), book("M-045"))
    st = g.state
    st.players[1].slots[0].stack.append("Ex-077")
    for card in p0_extra:
        add_slot(g, 0, card)
    st.players[0].mp, st.players[1].mp = 10, opp_mp
    to_battle(g, 0)
    return g


# ---------------------------------------------------------------- 《金色のたてがみ》

def test_ex077_negates_opponent_mp_reduction():
    # 《金色のたてがみ》MPを1へらす→相手が直前に使った、自分のMPをへらす効果1つを無効にする
    g = _ex077()
    st = g.state
    use_event(g, 2)
    assert st.players[1].mp == 2
    assert st.pending.kind == "jammer_negate" and st.pending.player == 1 and st.pending.source == "Ex-077"
    assert {"value": None, "label": "skip"} in st.pending.options
    choose(g, "Ex-077")
    assert st.players[1].mp == 6 - 1 and st.players[0].mp == 10 - 2           # 還原後支付 1;對手的費用照算
    assert st.pending is None and st.action_player == 0


def test_ex077_skip_keeps_reduction():
    g = _ex077()
    st = g.state
    use_event(g, 2)
    choose(g, None)
    assert st.players[1].mp == 2 and st.pending is None


def test_ex077_not_offered_when_mp_reduced_to_zero():
    # MP 的判斷在減少之後(atwiki Ex-077 卡頁):減到 0 付不起
    g = _ex077(opp_mp=4)
    st = g.state
    use_event(g, 2)
    assert st.players[1].mp == 0 and st.pending is None


def test_ex077_once_per_turn():
    g = _ex077()
    st = g.state
    st.players[0].slots[0].partner = "P-002"                                   # 相手のMPを3へらす
    use_event(g, 2)
    choose(g, "Ex-077")
    assert st.players[1].mp == 5
    submit(g, ability(0, st.players[0].slots[0], zone="partner"))
    assert st.players[1].mp == 2 and st.pending is None


def test_ex077_blocked_by_mamodo_effect_restriction():
    g = _ex077()
    st = g.state
    restrict(g, 1, NO_MAMODO_EFFECTS)
    use_event(g, 2)
    assert st.players[1].mp == 2 and st.pending is None


def test_ex077_chained_by_m026():
    # Ex-077 是魔物的效果:對手可以 M-026《裏切り者》使它無效
    g = _ex077(p0_extra=("M-026",))
    st = g.state
    use_event(g, 2)
    choose(g, "Ex-077")
    assert st.pending.kind == "jammer_negate" and st.pending.player == 0 and st.pending.source == "M-026"
    choose(g, True)
    assert st.players[1].mp == 2 - 1 and st.players[0].mp == 10 - 2 - 2       # Ex-077 的費用照算


# ---------------------------------------------------------------- 疊放與 1 個行動

def test_ex077_cannot_be_played_directly():
    # 「シュドルク」を使わないと場に出せない
    g, _ = mk(book("M-045", "Ex-077"), book("M-001"))
    to_battle(g, 0)
    assert code(g, {"type": "play_card", "player": 0, "page": 2}) == "play.spell_only"


def test_ex077_action_discard_keeps_base():
    # 1アクションを使って、下のカードを残してこのカードを捨て札にできる
    g, _ = mk(book("M-045"), book("M-001"))
    st = g.state
    uma = st.players[0].slots[0]
    uma.stack.append("Ex-077")
    to_battle(g, 0)
    submit(g, {"type": "use_action_effect", "player": 0, "zone": "mamodo", "slot_uid": uma.uid})
    assert uma.stack == ["M-045"] and "Ex-077" in st.players[0].discard


# ---------------------------------------------------------------- S-086 依卡名

def _s086(*cards):
    g, _ = mk(book("M-045", "S-086", *cards), book("M-001"))
    st = g.state
    st.players[0].mp = 10
    to_battle(g, 0)
    return g, st.players[0].slots[0]


def test_s086_offers_both_shudoruk_forms():
    # 自分の魔本の好きなページから、「ウマゴン(シュドルク形態)」1枚を選び、自分の場の「ウマゴン」の上に重ねる
    g, uma = _s086("M-046", "Ex-077")
    st = g.state
    use_event(g, 2)
    assert st.pending.kind == "pick_mamodo_in_own_book" and st.pending.player == 0
    assert {st.players[0].card_at(o["value"]) for o in st.pending.options} == {"M-046", "Ex-077"}
    choose(g, 4)
    assert uma.stack == ["M-045", "Ex-077"]


def test_s086_only_ex077_in_book():
    g, uma = _s086("Ex-077")
    st = g.state
    use_event(g, 2)
    if st.pending is not None:
        assert st.pending.kind == "pick_mamodo_in_own_book"
        choose(g, 3)
    assert uma.stack == ["M-045", "Ex-077"]


def test_s086_rejects_other_page():
    g, _ = _s086("M-046", "Ex-077", "M-001")
    st = g.state
    use_event(g, 2)
    assert code(g, {"type": "choose", "player": 0, "value": 5}) == "choose.invalid"
    assert st.pending.kind == "pick_mamodo_in_own_book"
