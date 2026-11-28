"""結束階段的 phase 與「バトルフェイズ中」的判斷(end-phase-state)。

結束階段中 phase 為 "end";效果文的「バトルフェイズ中」「バトルフェイズに」在結束階段不成立
(game-engine「戰鬥階段中的判斷不含結束階段」)。"""
from gash.engine.engine import restriction_live, submit, turn_back_effects_blocked
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import add_slot, choose, pass_turn


def setup(b0=("M-001",), b1=("M-001",), mp=10):
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def use(g, page, player=0):
    return submit(g, {"type": "use_book_card", "player": player, "page": page})


def end_turn(g):
    """目前回合以雙方 pass 結束,停在結束階段的決策或下一回合。"""
    st = g.state
    turn = st.turn_player
    while st.turn_player == turn and st.pending is None and st.phase != "game_over":
        submit(g, {"type": "pass", "player": st.action_player})


def stop_in_end_phase(g):
    """玩家 0 使用 E-041,場上有 PR-011 且 MP 1:結束回合,停在結束階段效果的排序(回合玩家選)。"""
    st = g.state
    add_slot(g, 0, "PR-011")
    st.players[0].dealt_damage_this_turn = True                         # E-041 的使用條件
    use(g, 2)
    st.players[0].mp = 1                                                 # PR-011「自分のMPが1以下なら」
    end_turn(g)
    assert st.pending is not None and st.pending.kind == "end_phase_order"


def test_phase_is_end_while_deciding_in_end_phase():
    g = setup(b0=("M-001", "E-041"))
    st = g.state
    stop_in_end_phase(g)
    assert st.phase == "end"
    while st.pending is not None:
        choose(g, st.pending.options[0]["value"])
    assert st.turn_player == 1 and st.phase == "start"


def test_p020_does_not_block_end_phase_gain():
    # P-020「バトルフェイズ中、自分の効果で自分のＭＰがふえることはない」:E-038 在結束階段照常增加
    g = setup(b0=("M-001", "E-038"))
    st = g.state
    st.players[0].slots[0].partner = "P-020"
    use(g, 2)
    mp = st.players[0].mp
    end_turn(g)
    gains = [e for e in g.events if e["type"] == "mp_changed" and e.get("reason") == "E-038"]
    assert [e["delta"] for e in gains] == [4]
    assert st.players[0].mp >= mp + 4


def test_pr012_does_not_block_end_phase_page_turn():
    # PR-012「バトルフェイズに、ダメージ以外の効果で、魔本をめくることはできない」:E-041 在結束階段照常翻頁
    g = setup(b0=("M-001", "E-041"))
    st = g.state
    add_slot(g, 0, "PR-012")
    st.players[0].dealt_damage_this_turn = True
    use(g, 2)
    pos = st.players[1].pos
    end_turn(g)
    assert [e for e in g.events if e["type"] == "pages_turned" and e.get("source") == "E-041"]
    assert st.players[1].pos == pos + 2


def test_ex101_ignores_end_phase_mp_loss():
    # Ex-101「このターンのバトルフェイズ中にへった、自分のMPの数の半分」:結束階段被 E-059 減少的不算
    g = setup(b1=("M-001", "E-059"))
    st = g.state
    pass_turn(g)                                                         # 玩家 1 的回合
    use(g, 2, player=1)                                                  # E-059:次のターンのエンドフェイズに相手の MP -3
    while st.pending is not None:
        choose(g, st.pending.options[0]["value"])
    pass_turn(g)                                                         # 玩家 0 的回合
    st.players[0].book[st.players[0].pos - 1] = "Ex-101"
    use(g, st.players[0].pos)                                            # 費用 2:戰鬥階段中減少 2
    end_turn(g)
    while st.pending is not None and st.pending.kind == "end_phase_order":
        e059 = next(o["value"] for o in st.pending.options if o.get("card") == "E-059")
        choose(g, e059)                                                  # 先解決 E-059(結束階段減少 3)
    gains = [e for e in g.events if e["type"] == "mp_changed" and e.get("reason") == "Ex-101" and e["delta"] > 0]
    assert [e["delta"] for e in gains] == [g.db["Ex-101"].cost // 2]


def test_battle_phase_only_checks_off_in_end_phase():
    # M-086(バトルフェイズ中、魔本をもどす効果を使えない)、P-049 / PR-012 的翻頁限制、Ex-054 的限制:
    # 沒有在結束階段回翻 / 使用效果的卡可以實測,在實際的結束階段狀態下檢查判斷函式
    from gash.engine.effects import registry as reg
    from gash.engine.effects.primitives import _page_lock
    g = setup(b0=("M-001", "E-041"))
    st = g.state
    add_slot(g, 0, "M-086")
    add_slot(g, 1, "PR-012")
    st.players[1].slots[0].partner = "P-049"
    from tests.test_level3 import restrict
    from gash.engine.state import NO_MAMODO_EFFECTS
    lock = restrict(g, 1, NO_MAMODO_EFFECTS)
    lock.data = {"phase": "battle"}                                      # Ex-054「このターンのバトルフェイズ中」
    assert turn_back_effects_blocked(g) == "M-086" and restriction_live(g, lock)   # 對照:戰鬥階段中成立
    stop_in_end_phase(g)
    assert turn_back_effects_blocked(g) is None
    assert _page_lock(g, reg.BLOCK_EFFECT_PAGE_TURN, (0, 1)) is None
    assert _page_lock(g, reg.BLOCK_TURN_BACK, (0, 1)) is None
    assert not restriction_live(g, lock)
