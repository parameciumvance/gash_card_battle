"""誘發效果的中途決策(快照重跑):P-041、M-099 在回翻時當下解決(trigger-suspend-replay)。

規則書第 38 頁「指定された状況がおきれば、すぐにその効果が解決されます」;第 39 頁干擾在動作之後使用,
無效時回到解決前的狀態(途中誘發的效果一起還原,使用者 2026-11-28 決定)。"""
import pytest

from gash.engine.engine import IllegalCommand, submit
from tests.test_level2 import HEADS, TAILS, Rng, _end_turn, book, mk, to_battle
from tests.test_level3 import add_slot, choose


def types(events):
    return [e["type"] for e in events]


def _e005(partner="P-041", jammer=False, mamodo=None):
    """玩家 0 的 M-045 裝 partner(或場上有 mamodo);玩家 1 在自己的回合使用 E-005,擲得兩次正面回翻 2 頁。
    回傳 (g, 使用 E-005 的事件)。"""
    g, _ = mk(book("M-045"), book("M-001", "E-005"))
    st = g.state
    if partner:
        st.players[0].slots[0].partner = partner
    if mamodo:
        add_slot(g, 0, mamodo)
    if jammer:
        add_slot(g, 0, "M-032")
    add_slot(g, 1, "M-002")
    to_battle(g, 0)
    _end_turn(g)
    g.rng = Rng(HEADS, HEADS)
    st.players[1].mp, st.players[1].pos = 10, 6
    st.players[1].book[5] = "E-005"
    return g, submit(g, {"type": "use_book_card", "player": 1, "page": 6})


def test_p041_asked_during_e005_before_jammer():
    # 回翻之後、E-005 結束(之後才詢問干擾)之前,詢問 P-041
    g, events = _e005(jammer=True)
    st = g.state
    assert st.pending.kind == "pick_effect" and st.pending.player == 0
    kinds = types(events)
    turned = kinds.index("pages_turned")
    assert kinds[turned + 1:turned + 3] == ["trigger_resolving", "choice_required"]
    assert "standby_set" not in kinds
    choose(g, "book")                                                   # 對手魔書 1 傷害
    while st.pending is not None and st.pending.kind == "protect":
        choose(g, None)
    assert st.pending.kind == "jammer_negate"                           # P-041 解決完才詢問干擾


def test_p041_decisions_in_order_coin_flipped_once():
    # 選魔物 → 選對象 → 對手保護,依序詢問;E-005 的硬幣只擲一次
    g, _ = _e005()
    st = g.state
    target = st.players[1].slots[-1]
    choose(g, "mamodo")
    assert st.pending.player == 0
    choose(g, target.uid)
    assert st.pending.kind == "protect" and st.pending.player == 1
    choose(g, None)
    assert st.slot_by_uid(1, target.uid).injured                       # 回答後從快照重跑,魔物槽物件已換新
    assert st.pending is None
    flips = [e for e in g.events if e["type"] == "coin_flipped" and e.get("source") == "E-005"]
    assert len(flips) == 2
    assert st.players[1].pos == 2                                       # 回翻 2 頁只發生一次


def test_m099_coin_right_after_turn_back():
    # M-099「相手が相手の魔本をもどしたとき、コインを投げてオモテなら、相手の魔本を3枚めくる」
    g, _ = mk(book("M-045"), book("M-001"))
    st = g.state
    add_slot(g, 0, "M-099")
    holder = st.players[1].slots[0]
    holder.partner = "P-018"
    to_battle(g, 0)
    st.players[1].pos = 6
    submit(g, {"type": "pass", "player": 0})
    g.rng = Rng(HEADS)
    events = submit(g, {"type": "use_field_ability", "player": 1, "zone": "partner", "slot_uid": holder.uid})
    kinds = types(events)
    turned = kinds.index("pages_turned")
    assert (events[turned + 1]["type"], events[turned + 1]["card"]) == ("trigger_resolving", "M-099")
    assert events[turned + 2]["type"] == "coin_flipped" and events[turned + 2]["source"] == "M-099"
    assert st.players[1].pos == 4 + 3 * 2


def test_answers_do_not_resend_events_and_seq_unique():
    g, first = _e005()
    sent = list(first)
    sent += choose(g, "book")
    while g.state.pending is not None:
        sent += choose(g, None)
    seqs = [e["seq"] for e in sent]
    assert len(seqs) == len(set(seqs))                                  # 沒有重送
    assert [e["seq"] for e in g.events] == list(range(len(g.events)))   # 序號連續、各一次
    assert sum(1 for e in sent if e["type"] == "pages_turned" and e.get("source") == "E-005") == 1


def test_illegal_answer_keeps_suspended_state():
    g, _ = _e005()
    st = g.state
    choose(g, "mamodo")
    pending, pos = st.pending, st.players[1].pos
    with pytest.raises(IllegalCommand):
        choose(g, 99999)
    assert st.pending.kind == pending.kind and st.pending.options == pending.options
    assert st.players[1].pos == pos


def test_jammer_restores_triggered_effect_too():
    # 以 M-032 無效 E-005:還原到 E-005 解決前,P-041 已造成的傷害也一起還原
    g, _ = _e005(jammer=True)
    st = g.state
    choose(g, "book")
    while st.pending is not None and st.pending.kind == "protect":
        choose(g, None)
    assert st.players[1].pos == 2 + 2                                   # 回翻後再受 1 傷害
    choose(g, "M-032")
    assert st.players[1].pos == 6
    assert st.pending is None


def test_m099_stops_at_coin_subphase_and_reflip_resumes():
    # 擲硬幣子階段(規則書第 47 頁):M-099 的硬幣擲完後,持有者可用 M-012 重擲;回答後從重跑接續
    g, _ = mk(book("M-045"), book("M-001"))
    st = g.state
    add_slot(g, 0, "M-099")
    add_slot(g, 0, "M-012")
    st.players[0].mp = 10
    holder = st.players[1].slots[0]
    holder.partner = "P-018"
    to_battle(g, 0)
    st.players[1].pos = 6
    submit(g, {"type": "pass", "player": 0})
    g.rng = Rng(TAILS, HEADS)                                           # 反面 → 重擲正面
    submit(g, {"type": "use_field_ability", "player": 1, "zone": "partner", "slot_uid": holder.uid})
    assert st.pending.kind == "coin_confirm" and st.pending.player == 0
    assert st.players[1].pos == 4                                       # 停在回翻之後
    choose(g, 0)                                                        # 以 M-012 重擲
    while st.pending is not None and st.pending.kind == "coin_confirm":
        choose(g, None)
    assert st.players[1].pos == 4 + 3 * 2                               # 正面:翻 3 頁
    flips = [e for e in g.events if e["type"] == "coin_flipped" and e.get("source") == "M-099"]
    assert [e["result"] for e in flips] == ["tails", "heads"]           # 第一次只擲一次(重跑沒有重擲),之後是 M-012 的重擲
    assert g.suspended is None


# ---------------------------------------------------------------- NPC 自我對戰

SELFPLAY_BOOKS = (
    ("M-045", "P-041", "M-099", "M-012", "M-045", "P-041", "M-099", "M-001", "S-001", "S-002", "S-003",
     "M-045", "P-041", "S-001", "S-002", "S-003", "S-004", "S-005", "M-099", "S-001", "S-002", "S-003",
     "S-004", "S-005", "S-001", "S-002", "S-003", "S-004", "S-005", "S-001", "S-002", "S-003"),
    ("M-030", "P-018", "E-005", "E-005", "M-030", "P-018", "E-005", "M-001", "S-001", "S-002", "E-005",
     "S-003", "P-018", "S-001", "S-002", "S-003", "E-005", "S-004", "S-005", "S-001", "S-002", "E-005",
     "S-003", "S-004", "S-005", "S-001", "S-002", "S-003", "S-004", "S-005", "S-001", "S-002"),
)


@pytest.mark.slow
@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_npc_selfplay_suspends_and_replays(seed):
    # 雙方 normal(dummy 不會放出 P-041,不會中止)
    import random

    from gash import npc
    from gash.engine.awaiting import awaited_player
    from gash.engine.engine import new_game
    from gash.engine.state import GAME_OVER
    books = [list(b) for b in SELFPLAY_BOOKS]
    assert all(len(b) == 32 for b in books)
    g = new_game(books[0], seed=seed, decks=(books[0], books[1]))
    rngs = [random.Random(f"{seed}:{p}") for p in (0, 1)]
    suspensions = 0
    for _ in range(3000):
        if g.state.phase == GAME_OVER:
            break
        suspensions += g.suspended is not None
        p = awaited_player(g)
        assert npc.submit_ranked(g, p, npc.decide(g, p, "normal", rngs[p])) is not None
    assert g.state.phase == GAME_OVER
    assert [e["seq"] for e in g.events] == list(range(len(g.events)))
    assert suspensions > 0                                              # 確實走到中止與重跑
