"""效果的處理時機:現行行為的特性測試(game-engine「效果的使用與解決」「常駐效果的誘發」
「同時誘發的順序」「被防止的事件」;effect-resolution-model)。"""
from gash.engine.engine import _discard_slot, submit
from gash.engine.state import DUR_TURN
from tests.test_level2 import HEADS, Rng, _end_turn, book, mk, to_battle
from tests.test_level3 import ability, add_slot, choose, code, pass_turn


def types(events):
    return [e["type"] for e in events]


# ---------------------------------------------------------------- 效果的使用與解決

def test_cannot_use_effect_during_opponent_choice():
    # 「効果の割り込み」廢止(規則書第 40 頁):對手的效果等對手選擇時,玩家不能使用效果
    g, _ = mk(book("M-001", "E-030"), book("M-045"))
    st = g.state
    st.players[0].mp = 10
    st.players[1].slots[0].partner = "P-041"
    add_slot(g, 1, "M-002", partner="P-012")
    to_battle(g, 0)
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    pending = st.pending
    assert pending is not None and pending.player == 0
    assert code(g, {"type": "use_action_effect", "player": 1, "zone": "partner",
                    "slot_uid": st.players[1].slots[0].uid}) == "choice.required"
    assert st.pending is pending


# ---------------------------------------------------------------- 常駐效果的誘發

def test_p019_resolves_right_after_turn_back():
    # 「指定された状況がおきれば、すぐにその効果が解決されます」(規則書第 38 頁)
    g, _ = mk(book("M-001"), book("M-001", "E-005"))
    st = g.state
    st.players[0].slots[0].partner = "P-019"
    to_battle(g, 0)
    _end_turn(g)
    g.rng = Rng(HEADS, HEADS)
    st.players[1].mp, st.players[1].pos = 10, 6
    st.players[1].book[5] = "E-005"
    events = submit(g, {"type": "use_book_card", "player": 1, "page": 6})
    turned = types(events).index("pages_turned")
    assert (events[turned + 1]["type"], events[turned + 1]["card"]) == ("trigger_resolving", "P-019")
    after = events[turned + 2]
    assert after["type"] == "mp_changed" and after["player"] == 1 and after["delta"] == -4
    assert st.players[1].mp == 10 - g.db["E-005"].cost - 4


def test_p041_asked_right_after_turn_back():
    # P-041 在回翻時當下詢問(trigger-suspend-replay;原本延後到 P-018 解決後)
    g, _ = mk(book("M-045"), book("M-001"))
    st = g.state
    st.players[0].slots[0].partner = "P-041"
    holder = st.players[1].slots[0]
    holder.partner = "P-018"
    add_slot(g, 1, "M-002")
    to_battle(g, 0)
    st.players[1].pos = 6
    submit(g, {"type": "pass", "player": 0})
    events = submit(g, ability(1, holder, zone="partner"))
    assert st.players[1].pos == 4
    kinds = types(events)
    turned = kinds.index("pages_turned")
    assert kinds[turned + 1:turned + 3] == ["trigger_resolving", "choice_required"]
    assert "standby_set" not in kinds
    assert st.pending.kind == "pick_effect" and st.pending.player == 0


# ---------------------------------------------------------------- 同時誘發的順序

def test_two_p013_resolve_in_slot_order_without_asking():
    g, _ = mk(book("M-022"), book("M-001"))
    st = g.state
    st.players[0].slots[0].partner = "P-013"
    add_slot(g, 0, "M-022", partner="P-013")
    to_battle(g, 0)
    pos = st.players[1].pos
    batch = []
    _discard_slot(g, batch, 1, st.players[1].slots[0], reason="test")
    turns = [e for e in batch if e["type"] == "pages_turned" and e["source"] == "P-013"]
    assert [e["count"] for e in turns] == [1, 1]                         # 兩張各翻 1 頁
    at = types(batch).index("mamodo_discarded")
    assert types(batch)[at + 1:at + 5] == ["trigger_resolving", "pages_turned"] * 2   # 兩張各宣告一次
    assert st.players[1].pos == pos + 2 * 2                               # 1 枚 = pos 前進 2
    assert st.pending is None                                             # 不詢問順序


# ---------------------------------------------------------------- 被防止的事件

def test_prevented_mp_gain_emits_prevented_not_changed():
    # P-044「次のターン中、相手はＭＰをふやせない」
    g, _ = mk(book("M-001"), book("M-001"))
    st = g.state
    st.players[0].mp = st.players[1].mp = 10
    st.players[0].slots[0].stack = ["M-076"]
    st.players[0].slots[0].partner = "P-044"
    to_battle(g, 0)
    submit(g, ability(0, st.players[0].slots[0], zone="partner"))
    while st.turn_player == 0:
        submit(g, {"type": "pass", "player": st.action_player})
    mp = st.players[1].mp
    events = submit(g, {"type": "flip_pages", "player": 1, "count": 2})
    assert not [e for e in events if e["type"] == "mp_changed" and e["player"] == 1]
    assert [e for e in events if e["type"] == "mp_gain_prevented" and e["player"] == 1]
    assert st.players[1].mp == mp


def test_prevented_partner_discard_emits_prevented_not_discarded():
    # M-107「このターン中、自分と相手の場のパートナーは捨て札にならず」:S-090 的回合結束棄牌被擋下
    from gash.engine.effects.primitives import add_modifier
    g, _ = mk(book("M-107"), book("M-001"))
    st = g.state
    st.players[0].mp = 10
    slot = st.players[0].slots[0]
    slot.partner = "P-012"
    to_battle(g, 0)
    submit(g, ability(0, slot))
    add_modifier(g, [], kind="discard_partner_at_turn_end", source="S-090", owner=0, duration=DUR_TURN,
                 target_player=0, target_slot=slot.uid, data={"card": "P-012"})
    start = len(g.events)
    pass_turn(g)
    events = g.events[start:]
    assert [e for e in events if e["type"] == "partner_discard_prevented" and e["player"] == 0]
    assert not [e for e in events if e["type"] == "card_discarded" and e.get("card") == "P-012"]
    assert slot.partner == "P-012"
