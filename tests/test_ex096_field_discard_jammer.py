"""Ex-096 大切な人(card-effects「無效棄掉自己場上的卡的效果(Ex-096)」;game-engine「ジャマー的使用時機與對應動作」,
ex096-field-discard-jammer)。依日文效果文;解讀依使用者 2026-11-29 確認(只算立即的棄牌、只數自己的卡、
一疊算 1 張、P-048 擋留下的選擇、可從任意頁待命使用)。
玩家 0 是行動的一方,玩家 1 的第 2 頁(翻開)是 Ex-096。
"""
import pytest

from gash.engine.effects.primitives import add_power, schedule_standby
from gash.engine.engine import submit
from gash.engine.state import DUR_TURN, NO_EVENTS, FieldCard
from tests.test_cards import slot0
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import ability, add_slot, choose, code, restrict, use_event
from tests.test_season4_mamodo_b import end_turn

KEEP = "pick_field_card_to_keep"


def setup(b0=("M-087",), b1=("M-001", "Ex-096"), mp0=10, mp1=10):
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    st.players[0].mp, st.players[1].mp = mp0, mp1
    to_battle(g, 0)
    return g


def field(g, player, *cards):
    for card in cards:
        g.state.players[player].field_cards.append(FieldCard(uid=g.state.next_uid(), card=card))


def m087_board(g, partner="P-001", extra_field=("MJ-001", "MJ-002", "MJ-003")):
    """玩家 1 場上:A = M-001(裝 partner)、B = M-005、獨立卡區 extra_field(合計 6 張以上)。"""
    st = g.state
    a = st.players[1].slots[0]
    a.partner = partner
    b = add_slot(g, 1, "M-005")
    field(g, 1, *extra_field)
    return a, b


def m087_discard(g, value):
    submit(g, ability(0, slot0(g, 0)))
    assert g.state.pending.kind == "pick_field_card"
    choose(g, value)


def offered(g):
    p = g.state.pending
    return p is not None and p.kind == "jammer_negate" and p.player == 1 and any(
        o.get("jammer") == "Ex-096" for o in p.options)


def use_ex096(g):
    assert offered(g)
    choose(g, "Ex-096")


# ---------------------------------------------------------------- 偵測

def test_asked_after_m087_choice_completes():
    # 相手が直前に使った、自分の場のカード1枚を捨て札にする効果(ダメージ以外)
    g = setup()
    st = g.state
    a, b = m087_board(g)
    submit(g, ability(0, slot0(g, 0)))
    assert st.pending.kind == "pick_field_card"                                  # 選擇前不詢問
    choose(g, f"1:mamodo:{b.uid}")
    assert b not in st.players[1].slots
    assert offered(g) and {"value": None, "label": "skip"} in st.pending.options


def test_skip_keeps_discard():
    g = setup()
    st = g.state
    a, b = m087_board(g)
    m087_discard(g, f"1:mamodo:{b.uid}")
    choose(g, None)
    assert b not in st.players[1].slots and st.pending is None


def test_not_asked_for_damage():
    # (ダメージ以外):《見はり》的傷害使負傷的魔物入墓
    g = setup(b0=("Ex-078",))
    st = g.state
    a = st.players[1].slots[0]
    a.injured = True
    add_slot(g, 1, "M-005")
    add_power(g, [], source="TEST", owner=0, target_player=1, target_slot=a.uid, amount=-3000, duration=DUR_TURN)
    submit(g, ability(0, slot0(g, 0)))
    while st.pending is not None and st.pending.kind in ("protect", "damage_order"):
        choose(g, 0 if st.pending.kind == "damage_order" else None)
    assert a not in st.players[1].slots and st.pending is None


def test_not_asked_for_book_discard():
    # 魔本破壊:對象是「自分の場のカード」,魔書中的卡不算(atwiki Ex-096 卡頁)
    g = setup(b0=("M-001", "E-016"), b1=("M-001", "Ex-096", "S-001"))
    st = g.state
    use_event(g, 2)
    assert st.pending is not None and st.pending.player == 0
    choose(g, next(o["value"] for o in st.pending.options if st.players[1].card_at(o["page"]) == "S-001"))
    assert "S-001" in st.players[1].discard and not offered(g)


def test_not_asked_for_scheduled_discard():
    # 排定的棄牌(E-042)在結束階段執行時不詢問(使用者 Q1 = A)
    g = setup(b0=("M-001", "E-042"))
    st = g.state
    keep = st.players[1].slots[0]
    other = add_slot(g, 1, "M-005")
    use_event(g, 2)
    assert not offered(g)
    while st.pending is not None:
        choose(g, keep.uid if st.pending.player == 1 else st.pending.options[0]["value"])
    turn = st.turn_no
    while st.turn_no == turn:
        assert not offered(g)
        if st.pending is not None:
            choose(g, st.pending.options[0]["value"])
        else:
            submit(g, {"type": "pass", "player": st.action_player})
    assert other not in st.players[1].slots


def test_not_asked_when_opponent_discards_only_own():
    # P-002 以棄掉自己的搭檔為費用:不是玩家場上的卡
    g = setup(b0=("M-001",))
    st = g.state
    st.players[0].slots[0].partner = "P-002"
    submit(g, ability(0, st.players[0].slots[0], zone="partner"))
    assert st.pending is None


# ---------------------------------------------------------------- 使用條件

def test_cannot_be_used_proactively():
    g = setup(b0=("M-001", "Ex-096"))
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "event.jammer_only"


def test_not_asked_when_event_limit_reached():
    g = setup()
    st = g.state
    a, b = m087_board(g)
    st.players[1].events_used_this_turn = 1
    m087_discard(g, f"1:mamodo:{b.uid}")
    assert b not in st.players[1].slots and st.pending is None


def test_not_asked_when_events_restricted():
    g = setup()
    st = g.state
    a, b = m087_board(g)
    restrict(g, 1, NO_EVENTS)
    m087_discard(g, f"1:mamodo:{b.uid}")
    assert b not in st.players[1].slots and st.pending is None


def test_use_counts_as_event():
    g = setup()
    st = g.state
    a, b = m087_board(g)
    m087_discard(g, f"1:mamodo:{b.uid}")
    use_ex096(g)
    assert st.players[1].events_used_this_turn == 1
    assert any(e["type"] == "book_card_used" and e["card"] == "Ex-096" and e["player"] == 1 for e in g.events)


def test_any_page_standby_allows_other_page():
    # Ex-037:選定的那一頁的事件卡本回合可用,費用 +1
    g = setup(b1=("M-001", "S-001", "S-001", "S-001", "S-001", "S-001", "S-001", "S-001", "S-001", "Ex-096"))
    st = g.state
    a, b = m087_board(g)
    schedule_standby(g, [], kind="spell_any_page", source="Ex-037", owner=1,
                     data={"event_page": 10, "cost_delta": 1})
    m087_discard(g, f"1:mamodo:{b.uid}")
    use_ex096(g)
    assert b in st.players[1].slots and st.players[1].mp == 9
    assert not any(sb.kind == "spell_any_page" for sb in st.standby)


# ---------------------------------------------------------------- 1 張:整個無效

def test_single_card_negates_whole_effect():
    g = setup()
    st = g.state
    a, b = m087_board(g)
    m087_discard(g, f"1:mamodo:{b.uid}")
    use_ex096(g)
    assert st.pending is None and b in st.players[1].slots
    assert st.players[0].mp == 10 - 2                                                # 對手的費用照算
    assert any(e["type"] == "effect_negated" and e["source"] == "Ex-096" for e in g.events)


def test_stacked_mamodo_counts_as_one_card():
    # 一疊算 1 張:疊 2 張、沒有搭檔的魔物整個回來,不用選
    g = setup()
    st = g.state
    a, b = m087_board(g)
    c = add_slot(g, 1, "M-009", "M-010")
    m087_discard(g, f"1:mamodo:{c.uid}")
    use_ex096(g)
    assert st.pending is None
    assert any(s.uid == c.uid and s.stack == ["M-009", "M-010"] for s in st.players[1].slots)


def test_single_card_usable_under_p048():
    # 1 張時只是無效,不用重新棄卡:P-048 作用中照常可用
    g = setup()
    st = g.state
    a, b = m087_board(g)
    st.players[0].slots[0].partner = "P-048"
    m087_discard(g, f"1:mamodo:{b.uid}")
    use_ex096(g)
    assert b in st.players[1].slots


# ---------------------------------------------------------------- 2 張以上:選 1 張留下

def test_mamodo_with_partner_keeps_mamodo():
    # 2枚以上のカードが捨て札になるときは、捨て札になるカードを1枚選び、そのカードを残して残りのカードを捨て札にする
    g = setup()
    st = g.state
    a, b = m087_board(g)
    m087_discard(g, f"1:mamodo:{a.uid}")
    use_ex096(g)
    assert st.pending.kind == KEEP and st.pending.player == 1
    values = {o["value"] for o in st.pending.options}
    assert values == {f"1:mamodo:{a.uid}"}                                          # 搭檔不能單獨留下
    assert code(g, {"type": "choose", "player": 1, "value": f"1:partner:{a.uid}"}) == "choose.invalid"
    assert st.pending.kind == KEEP                                                   # 保留決策
    choose(g, f"1:mamodo:{a.uid}")
    restored = st.slot_by_uid(1, a.uid)
    assert restored is not None and restored.partner is None and "P-001" in st.players[1].discard
    ev = next(e for e in reversed(g.events) if e["type"] == "card_discarded" and e["card"] == "P-001")
    assert ev["reason"] == "effect" and ev.get("source") == "Ex-096"


def _e027_board(g):
    """玩家 1 場上 3 隻各裝搭檔;玩家 0 只有 1 張搭檔(E-027 後半不棄)。"""
    st = g.state
    a = st.players[1].slots[0]
    a.partner = "P-001"
    b = add_slot(g, 1, "M-005", partner="P-003")
    c = add_slot(g, 1, "M-006", partner="P-010")
    st.players[0].slots[0].partner = "P-002"
    return a, b, c


def _e027(g, keep_uid):
    st = g.state
    use_event(g, 2)
    while st.pending is not None and st.pending.kind != "jammer_negate":
        if st.pending.player == 1:
            choose(g, next(o["value"] for o in st.pending.options if str(keep_uid) in str(o["value"])))
        else:
            choose(g, st.pending.options[0]["value"])


def test_two_partners_holder_chooses():
    # E-027:相手は、相手の場のパートナーカードを1枚残してすべて選び、捨て札にする → 玩家 1 的 2 張搭檔被棄掉
    g = setup(b0=("M-001", "E-027"))
    st = g.state
    a, b, c = _e027_board(g)
    _e027(g, a.uid)
    assert b.partner is None and c.partner is None
    use_ex096(g)
    assert st.pending.kind == KEEP and st.pending.player == 1
    assert {o["value"] for o in st.pending.options} == {f"1:partner:{b.uid}", f"1:partner:{c.uid}"}
    choose(g, f"1:partner:{c.uid}")
    assert st.slot_by_uid(1, c.uid).partner == "P-010" and st.slot_by_uid(1, b.uid).partner is None
    assert st.slot_by_uid(1, a.uid).partner == "P-001"
    assert st.slot_by_uid(0, st.players[0].slots[0].uid).partner == "P-002"         # 對手的部分隨還原回來


def _e057_board(g, layers):
    st = g.state
    uma = st.players[1].slots[0]
    uma.stack[:] = layers
    add_slot(g, 1, "M-005")
    return uma


def test_detached_layers_count_as_one_card():
    # E-057 分離的上層(M-046、M-074)在場上是同一疊:合起來算 1 張,整個無效(使用者 2026-11-30 選 C)
    g = setup(b0=("M-001", "E-057"), b1=("M-045", "Ex-096"))
    st = g.state
    uma = _e057_board(g, ["M-045", "M-046", "M-074"])
    use_event(g, 2)
    while st.pending is not None and not offered(g):
        choose(g, st.pending.options[0]["value"])
    assert uma.stack == ["M-045"]
    use_ex096(g)
    assert st.pending is None
    assert st.slot_by_uid(1, uma.uid).stack == ["M-045", "M-046", "M-074"]


def test_detached_layers_usable_under_p048():
    # 1 張時只是無效,不用重新棄卡:P-048 作用中照常可用
    g = setup(b0=("M-001", "E-057"), b1=("M-045", "Ex-096"))
    st = g.state
    uma = _e057_board(g, ["M-045", "M-046", "M-074"])
    st.players[0].slots[0].partner = "P-048"
    use_event(g, 2)
    while st.pending is not None and not offered(g):
        choose(g, st.pending.options[0]["value"])
    use_ex096(g)
    assert st.slot_by_uid(1, uma.uid).stack == ["M-045", "M-046", "M-074"]


def test_p048_two_mamodo_not_asked():
    # P-048 作用中,留哪一隻都要棄掉另一隻自己的魔物:沒有合法選項,不提供 Ex-096(使用者 2026-11-29)
    import copy

    from gash.engine.engine import _jammer_holders, ex096_keep_options
    g = setup()
    st = g.state
    a = st.players[1].slots[0]
    b = add_slot(g, 1, "M-005")
    st.players[0].slots[0].partner = "P-048"
    discarded = [{"kind": "slot", "slot": a.uid, "cards": list(a.stack)},
                 {"kind": "slot", "slot": b.uid, "cards": list(b.stack)}]
    assert ex096_keep_options(g, 1, discarded) == []
    offer = {"player": 1, "snapshot": copy.deepcopy(st), "discarded": discarded}
    assert not [h for h in _jammer_holders(g, 1, "field_discard", offer) if h[0] == "Ex-096"]
    st.players[0].slots[0].partner = None                                         # 對照:沒有 P-048 時提供
    offer["snapshot"] = copy.deepcopy(st)
    assert [h for h in _jammer_holders(g, 1, "field_discard", offer) if h[0] == "Ex-096"]


def test_p048_mamodo_with_partner_keeps_mamodo():
    g = setup()
    st = g.state
    a, b = m087_board(g)
    st.players[0].slots[0].partner = "P-048"
    m087_discard(g, f"1:mamodo:{a.uid}")
    use_ex096(g)
    assert {o["value"] for o in st.pending.options} == {f"1:mamodo:{a.uid}"}
    choose(g, f"1:mamodo:{a.uid}")
    assert st.slot_by_uid(1, a.uid).partner is None and "P-001" in st.players[1].discard


def test_keep_options_exclude_emptying_field():
    # 其餘棄掉後自己場上沒有魔物的選項不能選(直接檢查選項函式:同一行動同時棄掉唯一的魔物與獨立卡區的卡)
    from gash.engine.engine import ex096_keep_options
    g = setup()
    st = g.state
    a = st.players[1].slots[0]
    field(g, 1, "MJ-001")
    fc = st.players[1].field_cards[0]
    discarded = [{"kind": "slot", "slot": a.uid, "cards": list(a.stack)},
                 {"kind": "field", "uid": fc.uid, "card": fc.card}]
    assert {o["value"] for o in ex096_keep_options(g, 1, discarded)} == {f"1:mamodo:{a.uid}"}


# ---------------------------------------------------------------- 連鎖

def test_m032_negates_ex096():
    # Ex-096 是事件卡:對手可以 M-032 使它無效,回到 Ex-096 使用前
    g = setup()
    st = g.state
    a, b = m087_board(g)
    add_slot(g, 0, "M-032")
    m087_discard(g, f"1:mamodo:{b.uid}")
    use_ex096(g)
    assert st.pending.kind == "jammer_negate" and st.pending.player == 0
    assert any(o.get("jammer") == "M-032" for o in st.pending.options)
    choose(g, "M-032")
    assert b not in st.players[1].slots and st.players[1].events_used_this_turn == 1
    assert not any(s.top == "M-032" for s in st.players[0].slots)


def test_ex034_redoes_ex096():
    # Ex-034:Ex-096 的使用者再付 3,重新解決(重新選擇留下的卡)
    g = setup()
    st = g.state
    a, b = m087_board(g)
    st.players[0].slots[0].partner = "Ex-034"
    m087_discard(g, f"1:mamodo:{a.uid}")
    use_ex096(g)
    choose(g, f"1:mamodo:{a.uid}")
    assert st.pending.kind == "jammer_negate" and st.pending.player == 0
    choose(g, "Ex-034")
    assert "Ex-034" in st.players[0].discard and st.players[1].mp == 10 - 3
    assert st.pending.kind == KEEP and st.pending.player == 1
    choose(g, f"1:mamodo:{a.uid}")
    assert st.slot_by_uid(1, a.uid) is not None and st.players[1].mp == 7
    assert st.slot_by_uid(0, st.players[0].slots[0].uid).partner is None


def test_ex034_negates_ex096_when_cannot_pay():
    g = setup(mp1=2)
    st = g.state
    a, b = m087_board(g)
    st.players[0].slots[0].partner = "Ex-034"
    m087_discard(g, f"1:mamodo:{b.uid}")
    use_ex096(g)
    choose(g, "Ex-034")
    assert b not in st.players[1].slots and st.players[1].mp == 0 and st.pending is None


# ---------------------------------------------------------------- 自我對戰

def _deck(head):
    """head 之後以 ガッシュ・ベル 的戰術補滿 32 頁(同編號不超過 4 張,上級卡 S-005 放在最後 3 頁)。"""
    pool = ("S-001", "S-002", "S-003", "S-004", "S-029", "S-030", "S-059", "S-108")
    out = list(head)
    for card in pool * 4:
        if len(out) == 29:
            break
        if out.count(card) < 4:
            out.append(card)
    return tuple(out) + ("S-005",) * 3


SELFPLAY_HOLDER = _deck(("M-001", "Ex-096", "P-001", "S-001", "Ex-096", "M-002", "P-001", "S-002", "Ex-096", "M-004",
                         "P-010", "S-004"))
SELFPLAY_ACTOR = _deck(("M-001", "E-030", "S-001", "E-030", "M-002", "S-002", "E-030", "S-004", "M-004"))


@pytest.mark.slow
def test_npc_selfplay_with_ex096():
    import random

    from gash import npc
    from gash.engine.awaiting import awaited_player
    from gash.engine.cards import card_db
    from gash.engine.deck import validate_deck
    from gash.engine.engine import new_game
    from gash.engine.state import GAME_OVER
    books = [list(SELFPLAY_HOLDER), list(SELFPLAY_ACTOR)]
    for b in books:
        validate_deck(b, card_db())
    offered = 0
    for seed in range(1, 7):
        order = books if seed % 2 else books[::-1]
        g = new_game(order[0], seed=seed, decks=(order[0], order[1]))
        rngs = [random.Random(f"ex096:{seed}:{p}") for p in (0, 1)]
        for _ in range(3000):
            st = g.state
            if st.phase == GAME_OVER:
                break
            pd = st.pending
            if pd is not None and pd.kind == "jammer_negate" and any(o.get("jammer") == "Ex-096" for o in pd.options):
                offered += 1
            p = awaited_player(g)
            assert npc.submit_ranked(g, p, npc.decide(g, p, "normal", rngs[p])) is not None
        assert g.state.phase == GAME_OVER
        assert [e["seq"] for e in g.events] == list(range(len(g.events)))
    assert offered > 0
