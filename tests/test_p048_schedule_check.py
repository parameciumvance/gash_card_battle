"""P-048 對排定棄牌的判斷時點與石版回復(game-engine「不能棄掉自己的魔物」「結束階段的石版魔物回復」;
card-effects「P-048 作用中不能使用的排定棄牌卡」,p048-schedule-check)。
P-048「相手は、相手自身の場の魔物を捨て札にできない」:在產生棄牌的動作(使用、放出)時判斷,已排定的棄牌照常執行。
"""
from gash.api.views import snapshot
from gash.engine.effects.primitives import petrify_slot
from gash.engine.engine import submit
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import add_slot, choose, code
from tests.test_season4_mamodo_b import end_turn


def setup(b0=("M-001",), b1=("M-001",), mp=10):
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def p048(g, player=1):
    """player 場上有 P-048(對手 1 - player 不能棄掉自己的魔物)。"""
    g.state.players[player].slots[0].partner = "P-048"


def use(g, page=2):
    return submit(g, {"type": "use_book_card", "player": 0, "page": page})


def to_end(g):
    st = g.state
    turn = st.turn_no
    while st.turn_no == turn and st.pending is None and st.phase == "battle":
        submit(g, {"type": "pass", "player": st.action_player})


# ---------------------------------------------------------------- Ex-021

def test_ex021_blocked_by_p048():
    g = setup(("M-001", "Ex-021"))
    add_slot(g, 0, "M-005")
    p048(g)
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "event.condition"


def test_ex021_usable_without_p048():
    g = setup(("M-001", "Ex-021"))
    add_slot(g, 0, "M-005")
    use(g)
    assert g.state.pending is not None and g.state.pending.kind == "pick_own_mamodo"


def test_ex021_p048_after_use_does_not_stop_discard():
    g = setup(("M-001", "Ex-021"))
    st = g.state
    a = st.players[0].slots[0]
    add_slot(g, 0, "M-005")
    use(g)
    choose(g, a.uid)
    p048(g)                                                                     # 使用後才有 P-048
    end_turn(g)
    assert a not in st.players[0].slots and "M-001" in st.players[0].discard


# ---------------------------------------------------------------- E-042

def test_e042_blocked_by_p048_with_two_own_mamodo():
    g = setup(("M-001", "E-042"))
    add_slot(g, 0, "M-005")
    p048(g)
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "event.condition"


def test_e042_single_own_mamodo_usable_under_p048():
    g = setup(("M-001", "E-042"))
    st = g.state
    own = st.players[0].slots[0]
    x = st.players[1].slots[0]
    y = add_slot(g, 1, "M-005")
    p048(g)
    use(g)
    assert st.pending.kind == "pick_mamodo_to_keep" and st.pending.player == 1   # 相手が決める
    choose(g, x.uid)
    end_turn(g)
    assert st.players[0].slots == [own]
    assert st.players[1].slots == [x] and y.top in st.players[1].discard


def test_e042_p048_after_use_does_not_stop_discard():
    g = setup(("M-001", "E-042"))
    st = g.state
    a = st.players[0].slots[0]
    b = add_slot(g, 0, "M-005")
    use(g)
    assert st.pending.kind == "pick_mamodo_to_keep" and st.pending.player == 0
    choose(g, a.uid)
    p048(g)                                                                     # 使用後才有 P-048
    end_turn(g)
    assert st.players[0].slots == [a] and b.top in st.players[0].discard


# ---------------------------------------------------------------- M-047

def test_m047_play_blocked_by_p048():
    g = setup(("M-001", "M-047"))
    p048(g)
    assert code(g, {"type": "play_card", "player": 0, "page": 2}) == "play.own_discard_blocked"
    entry = next(e for e in snapshot(g, 0)["players"][0]["open_pages"] if e["card"] == "M-047")
    assert entry["play_block"] == "own_discard_blocked"


def _e012_candidates(g):
    use(g)
    st = g.state
    assert st.pending is not None and st.pending.kind == "pick_mamodo_in_own_book"
    return {st.players[0].card_at(o["value"]) for o in st.pending.options}


def test_m047_not_candidate_for_effect_deploy_under_p048():
    g = setup(("M-001", "E-012", "M-047", "M-005", "M-030"))
    p048(g)
    assert _e012_candidates(g) == {"M-005", "M-030"}


def test_m047_candidate_for_effect_deploy_without_p048():
    g = setup(("M-001", "E-012", "M-047", "M-005", "M-030"))
    assert "M-047" in _e012_candidates(g)


def test_m047_p048_after_play_does_not_stop_detach():
    g = setup(("M-001", "M-047"))
    st = g.state
    gash = st.players[0].slots[0]
    submit(g, {"type": "play_card", "player": 0, "page": 2})
    assert gash.top == "M-047"
    p048(g)                                                                     # 放出後才有 P-048
    end_turn(g)
    end_turn(g)
    end_turn(g)                                                                 # 下一個自己回合結束
    assert gash.stack == ["M-001"] and "M-047" in st.players[0].discard


# ---------------------------------------------------------------- 石版魔物回復

def test_stone_recovery_discard_blocked_by_p048():
    g = setup()
    st = g.state
    a = st.players[0].slots[0]
    b = add_slot(g, 0, "M-005")
    petrify_slot(g, [], 0, b, "S-179")
    p048(g)
    to_end(g)
    assert st.pending.kind == "stone_recovery"
    opt = next(o for o in st.pending.options if o["slot"] == b.uid)
    assert opt["can_discard"] is False and opt["can_recover"] is True
    assert code(g, {"type": "choose", "player": 0, "value": {str(b.uid): "discard"}}) == "choose.invalid"
    assert st.pending.kind == "stone_recovery"                                  # 保留決策
    submit(g, {"type": "choose", "player": 0, "value": {str(b.uid): "recover"}})
    assert not b.petrified and st.players[0].slots == [a, b]


def test_stone_recovery_keep_under_p048():
    g = setup()
    st = g.state
    b = add_slot(g, 0, "M-005")
    petrify_slot(g, [], 0, b, "S-179")
    p048(g)
    to_end(g)
    submit(g, {"type": "choose", "player": 0, "value": {str(b.uid): "keep"}})
    assert b.petrified and b in st.players[0].slots and st.turn_player == 1


def test_stone_recovery_discard_allowed_without_p048():
    g = setup()
    st = g.state
    b = add_slot(g, 0, "M-005")
    petrify_slot(g, [], 0, b, "S-179")
    to_end(g)
    opt = next(o for o in st.pending.options if o["slot"] == b.uid)
    assert opt["can_discard"] is True
    submit(g, {"type": "choose", "player": 0, "value": {str(b.uid): "discard"}})
    assert b not in st.players[0].slots
