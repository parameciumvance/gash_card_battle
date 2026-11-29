"""第 5 賽季魔物 C1 後半(card-effects「第 5 賽季的魔物(C1)」「依場上卡片張數的效果」「對手全體魔力減少後傷害魔力 0 的魔物」,
season5-mamodo-c1b)。依日文效果文;解讀依日本玩家回覆與使用者確認(2026-11-24)。
"""
import pytest

from gash.engine.cards import pending_cards
from gash.engine.effects.primitives import add_modifier, petrify_slot
from gash.engine.engine import slot_power, submit
from gash.engine.state import DUR_GAME, FieldCard
from tests.test_cards import slot0
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import ability, add_slot, choose, code

BATCH = ("M-087", "Ex-078", "Ex-079", "Ex-080")


def setup(b0=("M-001",), b1=("M-001",), mp=10):
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def field(g, player, *cards):
    out = []
    for card in cards:
        fc = FieldCard(uid=g.state.next_uid(), card=card)
        g.state.players[player].field_cards.append(fc)
        out.append(fc)
    return out


def finish(g):
    st = g.state
    while st.pending is not None and st.pending.kind in ("protect", "damage_order"):
        choose(g, 0 if st.pending.kind == "damage_order" else None)


def test_batch_open():
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- M-087

def _m087(extra_field=("MJ-001", "MJ-002", "MJ-003")):
    """對手場上:M-009 疊 M-010(一疊算 1 張)、裝 P-053(1 張)、M-001(1 張),獨立卡區 extra_field。"""
    g = setup(("M-087",), ("M-009",))
    st = g.state
    stacked = slot0(g, 1)
    stacked.stack.append("M-010")
    stacked.partner = "P-053"
    other = add_slot(g, 1, "M-001")
    field(g, 1, *extra_field)
    return g, stacked, other


def test_m087_stacked_mamodo_counts_as_one_card():
    # 《殲滅》この効果は、相手の場のカードが6枚以上のとき使える(一疊算 1 張,使用者 2026-11-29)
    g, _, _ = _m087(extra_field=("MJ-001", "MJ-002"))                      # 1 + 1 + 1 + 2 = 5
    assert code(g, ability(0, slot0(g, 0))) == "ability.condition"


def test_m087_six_cards_usable():
    # 相手の場のカード1枚を選び、捨て札にする
    g, stacked, _ = _m087()                                                # 1 + 1 + 1 + 3 = 6
    submit(g, ability(0, slot0(g, 0)))
    assert g.state.players[0].mp == 8
    assert g.state.pending.kind == "pick_field_card" and g.state.pending.player == 0


def test_m087_petrified_mamodo_not_counted_but_partner_is():
    # 石版状態の魔物は数えない(日本玩家回覆);身上的搭檔照算(使用者確認)
    g, stacked, other = _m087(extra_field=("MJ-001", "MJ-002", "MJ-003"))
    petrify_slot(g, [], 1, stacked, "test")                               # 0 + 1 + 1 + 3 = 5
    assert code(g, ability(0, slot0(g, 0))) == "ability.condition"
    field(g, 1, "MJ-004")                                                  # 6
    submit(g, ability(0, slot0(g, 0)))
    values = {o["value"] for o in g.state.pending.options}
    assert f"1:mamodo:{stacked.uid}" not in values                         # 石版状態的魔物本身不能選
    assert f"1:partner:{stacked.uid}" in values and f"1:mamodo:{other.uid}" in values


def test_m087_choosing_mamodo_discards_whole_stack():
    # 選了疊放的魔物:整疊連同搭檔棄掉(使用者確認)
    g, stacked, other = _m087()
    st = g.state
    submit(g, ability(0, slot0(g, 0)))
    choose(g, f"1:mamodo:{stacked.uid}")
    assert stacked not in st.players[1].slots
    assert {"M-009", "M-010", "P-053"} <= set(st.players[1].discard)


def test_m087_can_choose_partner_or_field_card():
    g, stacked, _ = _m087()
    st = g.state
    submit(g, ability(0, slot0(g, 0)))
    mj = st.players[1].field_cards[0]
    assert f"1:field:{mj.uid}" in {o["value"] for o in st.pending.options}
    choose(g, f"1:partner:{stacked.uid}")
    assert stacked.partner is None and "P-053" in st.players[1].discard and stacked.stack == ["M-009", "M-010"]


def test_m087_guarded_partner_not_selectable():
    g, stacked, _ = _m087()
    add_modifier(g, [], kind="partner_guard", source="PR-014", owner=1, duration=DUR_GAME, target_player=1,
                 target_slot=stacked.uid, data={"card": "P-053"})
    submit(g, ability(0, slot0(g, 0)))
    assert f"1:partner:{stacked.uid}" not in {o["value"] for o in g.state.pending.options}


# ---------------------------------------------------------------- Ex-078〜080

@pytest.mark.parametrize("number", ["Ex-078", "Ex-079", "Ex-080"])
def test_watch_lowers_all_then_damages_zero_power(number):
    # 《見はり》●このターン中、相手の魔物すべての魔力を-1000する(0より小さくはならない)。
    # ●相手の、魔力0の魔物すべてを選び、その魔物にダメージをあたえる
    g = setup((number,), ("M-096",))
    st = g.state
    strong = add_slot(g, 1, "M-001")
    weak = slot0(g, 1)
    before = slot_power(g, 1, strong)
    submit(g, ability(0, slot0(g, 0)))
    finish(g)
    assert weak.injured and not strong.injured
    assert slot_power(g, 1, strong) == before - 1000 and slot_power(g, 1, weak) == 0


def test_watch_applies_to_later_mamodo_but_no_later_damage():
    # 之後才放出的對手魔物也 -1000,但傷害在使用時已解決(日本玩家回覆)
    g = setup(("Ex-078",), ("M-001",))
    st = g.state
    submit(g, ability(0, slot0(g, 0)))
    finish(g)
    later = add_slot(g, 1, "M-096")
    assert slot_power(g, 1, later) == 0 and not later.injured


def test_watch_stacks():
    g = setup(("Ex-078",), ("M-001",))
    st = g.state
    add_slot(g, 0, "Ex-079")
    target = slot0(g, 1)
    before = slot_power(g, 1, target)
    submit(g, ability(0, slot0(g, 0)))
    finish(g)
    if st.action_player != 0:
        submit(g, {"type": "pass", "player": 1})
    submit(g, ability(0, st.players[0].slots[1]))
    finish(g)
    assert slot_power(g, 1, target) == max(0, before - 2000)


def test_watch_not_on_own_mamodo():
    g = setup(("Ex-078",))
    mine = slot0(g, 0)
    before = slot_power(g, 0, mine)
    submit(g, ability(0, mine))
    finish(g)
    assert slot_power(g, 0, mine) == before


# ---------------------------------------------------------------- 自我對戰

SELFPLAY_BOOKS = (
    ("M-087", "Ex-078", "Ex-079", "Ex-080", "S-001", "M-001", "S-002", "S-003", "S-001", "S-002", "S-003",
     "S-004", "S-005", "S-001", "S-002", "S-003", "S-004", "S-005", "S-001", "S-002", "S-003", "S-004",
     "S-005", "S-001", "S-002", "S-003", "S-004", "S-005", "S-001", "S-002", "S-003", "S-004"),
    ("M-009", "M-010", "P-053", "M-096", "MJ-001", "MJ-002", "MJ-003", "S-016", "S-017", "M-001", "S-001",
     "S-002", "S-003", "S-016", "S-017", "S-001", "S-002", "S-003", "S-004", "S-005", "S-016", "S-017",
     "S-001", "S-002", "S-003", "S-004", "S-005", "S-016", "S-017", "S-001", "S-002", "S-003"),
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
