"""第 5 賽季的變身魔物(card-effects「第 5 賽季的變身魔物」「依家族疊放只看名字」、game-engine「MP 增加的限制」,
season5-mamodo-forms)。依日文效果文;解讀依使用者確認(2026-11-25)。
"""
import pytest

from gash.engine.cards import pending_cards
from gash.engine.effects.primitives import add_modifier, empties_own_field
from gash.engine.engine import _detach_top, _discard_slot, gain_mp, play_block, refund_mp, submit
from gash.engine.state import DUR_TURN, NO_MAMODO_EFFECTS
from tests.test_cards import slot0
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import add_slot, code

BATCH = ("M-097", "M-102", "S-175")


def setup(b0=("M-001",), b1=("M-001",), mp=10):
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def restrict(g, player, flag):
    add_modifier(g, [], kind="restriction", source="E-025", owner=1 - player, duration=DUR_TURN,
                 target_player=player, flag=flag)


def play(g, page=2):
    return submit(g, {"type": "play_card", "player": 0, "page": page})


def test_batch_open():
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- M-097

@pytest.mark.parametrize("base", ["M-009", "M-064", "M-096"])
def test_m097_stacks_on_any_koruru(base):
    # 自分の「コルル」に重ねる
    g = setup((base, "M-097"))
    play(g)
    assert slot0(g, 0).stack == [base, "M-097"]


def test_m097_not_on_m010_same_name():
    g = setup(("M-009", "M-097"))
    slot0(g, 0).stack.append("M-010")
    assert play_block(g, 0, "M-097") == "no_base"


def _koruru(g, partner="P-007"):
    slot = slot0(g, 0)
    slot.stack = ["M-009", "M-097"]
    slot.partner = partner
    g.state.players[0].pos = 6
    return slot


def test_m097_discarded_leaves_koruru_and_turns_book_back():
    # 《魔物の涙》このカードが捨て札になるとき、下の「コルル」を場に残す。そうしたなら、自分の魔本を1枚もどす
    g = setup()
    ps = g.state.players[0]
    slot = _koruru(g)
    mp = ps.mp
    _discard_slot(g, [], 0, slot, reason="damage")
    assert slot in ps.slots and slot.stack == ["M-009"] and slot.partner == "P-007"
    assert "M-097" in ps.discard and "M-009" not in ps.discard
    assert ps.pos == 4
    assert ps.mp == mp                                                     # 下層 M-009 沒有入墓,不 +4


def test_m097_keeps_injured_state():
    g = setup()
    slot = _koruru(g)
    slot.injured = True
    _discard_slot(g, [], 0, slot, reason="damage")
    assert slot.stack == ["M-009"] and slot.injured


def test_m097_blocked_discards_whole_stack():
    # 「このカードが場にある→」:「魔物の効果を使えない」時不生效
    g = setup()
    ps = g.state.players[0]
    slot = _koruru(g)
    restrict(g, 0, NO_MAMODO_EFFECTS)
    _discard_slot(g, [], 0, slot, reason="damage")
    assert slot not in ps.slots and {"M-009", "M-097", "P-007"} <= set(ps.discard)
    assert ps.pos == 6


def test_m097_turn_back_blocked_still_leaves_koruru():
    # M-086 在場:戰鬥階段中不能用回翻魔書的效果;コルル照樣留下(使用者確認)
    g = setup()
    ps = g.state.players[0]
    slot = _koruru(g)
    add_slot(g, 1, "M-086")
    _discard_slot(g, [], 0, slot, reason="damage")
    assert slot.stack == ["M-009"] and ps.pos == 6


def test_m097_detached_top_by_effect_turns_back():
    # E-057 等只棄上層的效果:M-097 被棄掉,同樣回翻(使用者確認)
    g = setup()
    ps = g.state.players[0]
    slot = _koruru(g)
    _detach_top(g, [], 0, slot, reason="E-057")
    assert slot.stack == ["M-009"] and ps.pos == 4


def test_m097_keeps_field_for_no_self_empty_rule():
    g = setup()
    slot = _koruru(g)
    assert not empties_own_field(g, 0, slot)
    restrict(g, 0, NO_MAMODO_EFFECTS)
    assert empties_own_field(g, 0, slot)


# ---------------------------------------------------------------- M-010 / M-007:依名稱疊放

def test_m010_stacks_on_other_koruru():
    # M-010「自分の『コルル』に重ねる」:不限 M-009
    g = setup(("M-064", "M-010"))
    play(g)
    assert slot0(g, 0).stack == ["M-064", "M-010"]


# ---------------------------------------------------------------- M-102 / S-175

def _risaputu(own_mp=10, opp_mp=9, base="Ex-027"):
    g = setup((base, "S-175", "S-001", "S-001", "S-001", "S-001", "S-001", "M-102"))
    g.state.players[0].mp, g.state.players[1].mp = own_mp, opp_mp
    return g


def _use_s175(g):
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    if g.state.pending is not None and g.state.pending.kind == "pick_mamodo_in_own_book":
        submit(g, {"type": "choose", "player": 0, "value": 8})


@pytest.mark.parametrize("base", ["Ex-027", "M-101"])
def test_s175_stacks_m102_and_sets_mp_to_five(base):
    # 自分の魔本の好きなページから「グリサ（変身後）」1枚を選び、自分の場の「グリサ」の上に重ねる。
    # 《灼熱地獄》このカードが場に出たとき、自分か相手のMPが6以上なら、5にする
    g = _risaputu(base=base)
    st = g.state
    _use_s175(g)
    assert slot0(g, 0).stack == [base, "M-102"]
    assert st.players[0].mp == 5 and st.players[1].mp == 5
    assert st.players[1].mp_reduced_by_opponent == 4                     # 對手的部分算「MPをへらす」


def test_m102_low_mp_unchanged():
    g = _risaputu(own_mp=7, opp_mp=3)
    _use_s175(g)
    assert g.state.players[0].mp == 5 and g.state.players[1].mp == 3


def test_m102_opponent_guarded_keeps_mp():
    g = _risaputu()
    add_modifier(g, [], kind="mp_guard", source="P-021", owner=1, duration=DUR_TURN, target_player=1)
    _use_s175(g)
    assert g.state.players[1].mp == 9


def test_s175_needs_grisa_and_m102():
    g = setup(("M-001", "S-175", "S-001", "S-001", "S-001", "S-001", "S-001", "M-102"))
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "spell.no_mamodo"   # 場上沒有グリサ
    g = setup(("Ex-027", "S-175"))
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "spell.condition"


def test_m102_cannot_be_played_directly():
    g = setup(("Ex-027", "M-102"))
    assert play_block(g, 0, "M-102") == "spell_only"


def _capped(holder=0):
    g = setup()
    slot0(g, holder).stack = ["Ex-027", "M-102"]
    g.state.players[0].mp = g.state.players[1].mp = 3
    return g


@pytest.mark.parametrize("holder", [0, 1])
@pytest.mark.parametrize("player", [0, 1])
def test_m102_caps_both_players_at_five(holder, player):
    # 自分も相手も、MPが5より上にならない(5まではふやせる)
    g = _capped(holder)
    gain_mp(g, [], player, 4, "test")
    assert g.state.players[player].mp == 5


def test_m102_caps_page_flip_gain():
    # 結束階段強制翻頁的 +2 也受限
    from tests.test_season4_mamodo_b import end_turn
    g = _capped()
    g.state.players[0].mp = 4
    end_turn(g)
    assert g.state.players[0].mp == 5


def test_m102_caps_refund():
    # 退回的費用也不超過 5(使用者確認)
    g = _capped()
    g.state.players[0].mp = 4
    refund_mp(g, [], 0, 3)
    assert g.state.players[0].mp == 5


def test_m102_above_five_stays_but_cannot_increase():
    # 已超過 5 時維持原值,只是不能再增加(使用者確認)
    g = _capped()
    g.state.players[1].mp = 9
    gain_mp(g, [], 1, 2, "test")
    assert g.state.players[1].mp == 9


def test_m102_cap_off_when_effect_blocked():
    g = _capped()
    restrict(g, 0, NO_MAMODO_EFFECTS)
    gain_mp(g, [], 0, 4, "test")
    assert g.state.players[0].mp == 7
    gain_mp(g, [], 1, 4, "test")
    assert g.state.players[1].mp == 7



# ---------------------------------------------------------------- MP 增加被擋的紀錄原因

def _prevented(batch):
    return [e for e in batch if e["type"] == "mp_gain_prevented"]


def test_prevented_event_why_cap():
    g = _capped()
    batch = []
    gain_mp(g, batch, 0, 4, "test")
    assert [(e["source"], e["why"], e["cap"]) for e in _prevented(batch)] == [("M-102", "cap", 5)]


def test_prevented_event_why_no_gain():
    from gash.engine.state import NO_MP_GAIN
    g = setup()
    add_modifier(g, [], kind="restriction", source="P-044", owner=1, duration=DUR_TURN, target_player=0,
                 flag=NO_MP_GAIN)
    batch = []
    gain_mp(g, batch, 0, 2, "test")
    assert [(e["source"], e["why"]) for e in _prevented(batch)] == [("P-044", "no_gain")]
    assert "cap" not in _prevented(batch)[0]


def test_prevented_event_why_start_cap():
    g, _ = mk(book("M-001"), book("M-076"))
    g.state.turn_no = 3
    submit(g, {"type": "flip_pages", "player": 0, "count": 3})
    assert [(e["source"], e["why"], e["cap"]) for e in _prevented(g.events)] == [("M-076", "start_cap", 2)]

# ---------------------------------------------------------------- 自我對戰

SELFPLAY_BOOKS = (
    ("Ex-027", "S-175", "M-102", "M-009", "M-097", "S-001", "S-002", "S-003", "S-001", "S-002", "S-003",
     "S-004", "S-005", "S-175", "S-002", "S-003", "S-004", "S-005", "S-001", "S-002", "S-003", "S-004",
     "S-005", "S-001", "S-002", "S-003", "S-004", "S-005", "S-001", "S-002", "S-003", "S-004"),
    ("M-064", "M-097", "M-010", "M-001", "S-016", "S-017", "S-001", "S-002", "S-003", "S-016", "S-017",
     "S-001", "S-002", "S-003", "S-004", "S-005", "S-016", "S-017", "S-001", "S-002", "S-003", "S-004",
     "S-005", "S-016", "S-017", "S-001", "S-002", "S-003", "S-004", "S-005", "S-001", "S-002"),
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
