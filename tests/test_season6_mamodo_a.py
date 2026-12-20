"""第 6 賽季魔物第 1 批(card-effects「第 6 賽季的魔物(第 1 批)」等,season6-mamodo-a)。依日文效果文;
解讀由使用者確認(2026-12-20),裁定引用 carddas 官方 FAQ 存檔與 atwiki 卡頁。"""
import random

import pytest

from gash import npc
from gash.engine.awaiting import awaited_player, default_command
from gash.engine.cards import card_db, pending_cards
from gash.engine.deck import DeckError, load_deck, validate_deck
from gash.engine.engine import event_use_block, submit
from gash.engine.state import PartnerCard
from tests.test_level2 import HEADS, TAILS, Rng, _end_turn, book, mk, to_battle
from tests.test_level3 import ability, add_slot, choose, code, finish_damage, pass_effects, restrict
from tests.test_season6_spells import run_selfplay, setup

BATCH = ("M-110", "M-111", "M-112", "M-113", "M-118", "M-122", "M-126", "M-127", "M-130")


def use(g, page=2, player=0):
    return {"type": "use_book_card", "player": player, "page": page}


def give_action(g, player):
    if g.state.action_player != player:
        submit(g, {"type": "pass", "player": g.state.action_player})


def values(g):
    return [o["value"] for o in g.state.pending.options]


def to_opponent_turn(g):
    """玩家 0 的回合結束,進入玩家 1 的戰鬥階段。"""
    _end_turn(g)
    assert g.state.turn_player == 1 and g.state.phase == "battle"


def test_batch_open():
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- M-110 相手は、コスト0で使うイベントカードを使えない

def event_game(mine, event, mp=10):
    """玩家 1(對手)場上有 mine;玩家 0 的第 2 頁為 event。"""
    g = setup(("M-001", event), ("M-001",), mp=mp)
    for n in mine:
        add_slot(g, 1, n)
    return g


def test_m110_blocks_free_event():
    g = event_game(["M-110"], "E-003")
    assert code(g, use(g)) == "event.free_cost_blocked"
    assert g.state.players[0].mp == 10


def test_m110_does_not_block_owner_or_paid_event():
    g = setup(("M-110", "E-003"))
    submit(g, use(g))
    assert g.state.players[0].mp == 12
    g = event_game(["M-110"], "E-018")                               # コスト2
    submit(g, use(g))
    assert g.state.players[0].mp == 8


@pytest.mark.parametrize("raiser, cost", [("M-040", 1), ("M-098", 2)])
def test_m110_raised_cost_can_be_used(raiser, cost):
    # 官方 FAQ:コスト0のイベントカードをコスト1で使う時は使えます;M-098 がある場合はコスト2になり使えます
    g = event_game(["M-110", raiser], "E-003")
    submit(g, use(g))
    assert g.state.players[0].mp == 10 - cost + 2


def test_m110_cost_lowered_to_zero_blocked():
    # 官方 FAQ:「僕の王様」の効果でコスト0で使う時、使えません(現有卡以 M-101 驗證)
    g = event_game([], "E-058", mp=0)                                # コスト1
    add_slot(g, 0, "M-101")
    assert event_use_block(g, 0, "E-058") is None                    # M-101 使費用變成 0,沒有 M-110 時可以用
    add_slot(g, 1, "M-110")
    assert code(g, use(g)) == "event.free_cost_blocked"


def test_m110_restricted_does_not_block():
    from gash.engine.state import NO_MAMODO_EFFECTS
    g = event_game(["M-110"], "E-003")
    restrict(g, 1, NO_MAMODO_EFFECTS)
    submit(g, use(g))
    assert g.state.players[0].mp == 12


def test_m110_blocks_event_jammer_at_zero():
    # 帶干擾圖示的事件卡(Ex-096,費用 0)也是「使うイベントカード」
    g = setup(("M-110",), ("M-001", "Ex-096"))
    assert event_use_block(g, 1, "Ex-096")[0] == "event.free_cost_blocked"


def test_m110_listed_in_active_effects():
    from gash.api.views import snapshot
    g = event_game(["M-110"], "E-003")
    assert [(e["source"], e["target_player"]) for e in snapshot(g, 0)["effects"]
            if e["kind"] == "free_event_lock"] == [("M-110", 0)]


# ---------------------------------------------------------------- M-111 自分のバトルフェイズに、相手が使うイベントカードのコストは2ふえる

def test_m111_raises_cost_only_in_owner_battle_phase():
    from gash.engine.engine import event_cost
    g = setup(("M-111",), ("M-001",))
    card = g.db["E-018"]
    assert event_cost(g, 1, card) == 4 and event_cost(g, 0, card) == 2
    to_opponent_turn(g)
    assert event_cost(g, 1, card) == 2


def test_m111_pays_raised_cost():
    g = setup(("M-111",), ("M-001", "E-036"))                       # コスト0
    give_action(g, 1)
    submit(g, use(g, player=1))
    assert g.state.players[1].mp == 8


# ---------------------------------------------------------------- M-112 次のターン中、相手は、その魔物の「魔物の効果」を使えない

def test_m112_locks_chosen_mamodo_next_turn_only():
    g = setup(("M-112",), ("M-056",))
    st = g.state
    other = add_slot(g, 1, "M-130")
    target = st.players[1].slots[0]
    submit(g, ability(0, st.players[0].slots[0]))
    assert st.players[0].mp == 9 and st.pending.player == 0
    assert set(values(g)) == {target.uid, other.uid}
    choose(g, target.uid)
    to_opponent_turn(g)
    st.players[1].mp = 20
    assert code(g, ability(1, target)) == "ability.mamodo_locked"
    submit(g, ability(1, other))                                     # 其他魔物不受影響
    assert st.players[1].mp == 15


def test_m112_locks_in_play_effect_and_expires():
    from gash.engine.engine import card_effect_blocked
    g = setup(("M-112",), ("M-110",))
    st = g.state
    target = st.players[1].slots[0]
    submit(g, ability(0, st.players[0].slots[0]))
    assert st.pending is None and not card_effect_blocked(g, 1, target, "M-110")    # 這回合還沒生效
    to_opponent_turn(g)
    assert card_effect_blocked(g, 1, target, "M-110")                # 「このカードが場にある→」也封住
    _end_turn(g)
    assert g.state.turn_player == 0 and not card_effect_blocked(g, 1, target, "M-110")


def test_m112_can_be_removed():
    # E-036「ステイ」「スタンバイ」している「魔物の効果を使えない」すべてを取りのぞく
    from gash.engine.engine import card_effect_blocked
    g = setup(("M-112",), ("M-110", "E-036"))
    st = g.state
    submit(g, ability(0, st.players[0].slots[0]))
    st.players[1].slots[0].stack = ["M-056"]
    give_action(g, 1)
    submit(g, use(g, player=1))
    give_action(g, 0)
    to_opponent_turn(g)
    assert not card_effect_blocked(g, 1, st.players[1].slots[0], "M-056")


# ---------------------------------------------------------------- M-113 オモテなら、このターン中に捨て札になった「ナゾナゾ博士」1枚を選び、場に出す

def m113_game(coin, *, this_turn=True, card="Ex-037"):
    g = setup(("M-113",), coins=(coin,))
    ps = g.state.players[0]
    ps.discard.append(card)
    if this_turn:
        ps.discarded_this_turn.append(card)
    return g, ps


@pytest.mark.parametrize("coin, partners", [(HEADS, ["Ex-037"]), (TAILS, [])])
def test_m113_coin(coin, partners):
    g, ps = m113_game(coin)
    submit(g, ability(0, ps.slots[0]))
    assert g.state.pending is None and ps.mp == 9
    assert list(ps.slots[0].partner_cards) == partners
    assert ("Ex-037" in ps.discard) == (not partners)


@pytest.mark.parametrize("kw", [{"this_turn": False}, {"card": "P-001"}])
def test_m113_without_candidate_cannot_be_used(kw):
    g, ps = m113_game(HEADS, **kw)
    if kw.get("card"):
        add_slot(g, 0, "M-001")                                      # 清麿裝得上,但不是「ナゾナゾ博士」
    assert code(g, ability(0, ps.slots[0])) == "ability.condition"
    assert ps.mp == 10


def test_m113_choose_card_when_several():
    g, ps = m113_game(HEADS)
    ps.discard.append("P-046")
    ps.discarded_this_turn.append("P-046")
    submit(g, ability(0, ps.slots[0]))
    assert g.state.pending.player == 0 and [o["card"] for o in g.state.pending.options] == ["Ex-037", "P-046"]
    assert code(g, {"type": "choose", "player": 0, "value": 99}) == "choose.invalid"
    choose(g, 1)
    assert list(ps.slots[0].partner_cards) == ["P-046"] and ps.discard == ["Ex-037"]


# ---------------------------------------------------------------- M-118 パートナーカードを好きなだけ選び、捨て札にする。枚数×3、MPをふやす

def m118_game(n=3):
    g = setup(("M-118",), mp=1)
    slots = [g.state.players[0].slots[0], add_slot(g, 0, "M-001"), add_slot(g, 0, "M-002")]
    for s, card in list(zip(slots, ("P-013", "P-001", "P-002")))[:n]:
        s.partners.append(PartnerCard(card))
    return g, slots


def labels(g):
    return [(o["value"], o.get("label"), o.get("count")) for o in g.state.pending.options if o.get("label")]


def test_m118_pick_two_of_three():
    g, slots = m118_game()
    ps = g.state.players[0]
    submit(g, ability(0, slots[0]))
    assert labels(g) == [(None, "pick_none", None)]
    choose(g, slots[1].uid)
    assert [s.partner for s in slots] == ["P-013", "P-001", "P-002"] and ps.mp == 1      # 選完才一起棄掉
    assert labels(g) == [(None, "pick_done", 1)]
    assert code(g, {"type": "choose", "player": 0, "value": slots[1].uid}) == "choose.invalid"
    choose(g, slots[2].uid)
    assert labels(g) == [(None, "pick_done", 2)]
    choose(g, None)
    assert g.state.pending is None and ps.mp == 7
    assert [s.partner for s in slots] == ["P-013", None, None] and ps.discard == ["P-001", "P-002"]


def test_m118_picking_all_ends_without_asking():
    g, slots = m118_game()
    submit(g, ability(0, slots[0]))
    for s in slots:
        choose(g, s.uid)
    assert g.state.pending is None and g.state.players[0].mp == 10


def test_m118_single_partner_still_asked_and_may_pick_none():
    g, slots = m118_game(1)
    submit(g, ability(0, slots[0]))
    assert values(g) == [slots[0].uid, None]
    choose(g, None)
    assert g.state.pending is None and g.state.players[0].mp == 1 and slots[0].partner == "P-013"


def test_m118_two_partners_on_one_mamodo():
    g, slots = m118_game(0)
    slots[1].stack = ["M-131"]
    slots[1].partners = [PartnerCard("P-003"), PartnerCard("P-002")]
    submit(g, ability(0, slots[0]))
    first, second = [v for v in values(g) if v is not None]
    choose(g, first)
    choose(g, second)
    assert g.state.pending is None and slots[1].partners == [] and g.state.players[0].mp == 7


def test_m118_without_partner_cannot_be_used():
    g, slots = m118_game(0)
    assert code(g, ability(0, slots[0])) == "ability.condition"


def test_m118_cannot_be_used_while_partners_cannot_be_discarded():
    from gash.engine.state import PARTNER_NO_DISCARD                 # M-107
    g, slots = m118_game()
    restrict(g, 0, PARTNER_NO_DISCARD)
    assert code(g, ability(0, slots[0])) == "ability.condition"


def test_m118_usable_in_opponent_turn():
    g, slots = m118_game(1)
    to_opponent_turn(g)
    give_action(g, 0)
    mp = g.state.players[0].mp
    submit(g, ability(0, slots[0]))
    choose(g, slots[0].uid)
    assert g.state.pending is None and g.state.players[0].mp == mp + 3


def test_m118_npc_and_timeout_answer():
    g, slots = m118_game()
    submit(g, ability(0, slots[0]))
    ranked = npc.decide(g, 0, "normal", random.Random(1))
    assert npc.submit_ranked(g, 0, ranked) is not None
    while g.state.pending is not None:
        assert awaited_player(g) == 0
        submit(g, {**default_command(g), "player": 0})
    assert g.state.battle is None


# ---------------------------------------------------------------- M-122 このカードを捨て札にする→相手の魔物1体を選び、「石版状態」にする

def test_m122_petrifies_chosen_mamodo():
    g = setup(("M-122",), ("M-001",))
    st = g.state
    add_slot(g, 0, "M-001")
    other = add_slot(g, 1, "M-002")
    submit(g, ability(0, st.players[0].slots[0]))
    assert st.pending.player == 0
    choose(g, other.uid)
    assert other.petrified and not st.players[1].slots[0].petrified
    assert st.players[0].discard == ["M-122"] and [s.top for s in st.players[0].slots] == ["M-001"]


def test_m122_once_per_turn_even_with_another_copy():
    g = setup(("M-122",), ("M-001",))
    st = g.state
    add_slot(g, 0, "M-001")
    add_slot(g, 1, "M-002")
    submit(g, ability(0, st.players[0].slots[0]))
    choose(g, st.players[1].slots[0].uid)
    again = add_slot(g, 0, "M-122")
    give_action(g, 0)
    assert code(g, ability(0, again)) == "ability.used"


def test_m122_only_mamodo_cannot_be_used():
    g = setup(("M-122",))
    slot = g.state.players[0].slots[0]
    assert code(g, ability(0, slot)) == "ability.last_mamodo"
    assert g.state.players[0].slots == [slot]


def test_m122_needs_selectable_target_and_own_turn():
    g = setup(("M-122",), ("M-001",))
    st = g.state
    add_slot(g, 0, "M-001")
    st.players[1].slots[0].petrified = True
    assert code(g, ability(0, st.players[0].slots[0])) == "ability.condition"
    st.players[1].slots[0].petrified = False
    to_opponent_turn(g)
    give_action(g, 0)
    assert code(g, ability(0, st.players[0].slots[0])) == "ability.timing"


# ---------------------------------------------------------------- M-126 自分の魔物2体がいるとき場に出せる

def play(page=2, player=0):
    return {"type": "play_card", "player": player, "page": page}


def test_m126_play_needs_two_mamodo():
    g = setup(("M-012", "M-126"))
    st = g.state
    assert code(g, play()) == "play.needs_mamodo"
    second = add_slot(g, 0, "M-014")
    second.petrified = True                                          # 數魔物的數量時石版状態的不算
    assert code(g, play()) == "play.needs_mamodo"
    second.petrified = False
    submit(g, play())
    assert [s.top for s in st.players[0].slots] == ["M-012", "M-014", "M-126"]
    del st.players[0].slots[:2]                                      # 官方 FAQ:捨て札になりません
    to_opponent_turn(g)
    assert [s.top for s in st.players[0].slots] == ["M-126"]


def test_m126_deploy_from_book_needs_two():
    # E-012「自分の魔本から魔物カード1枚を選び、場に出す」
    from gash.engine.effects.tree import DeployableMamodoInOwnBook
    g = setup(("M-012", "E-012", "M-126", "M-014"))

    def cards():
        return [o["card"] for o in DeployableMamodoInOwnBook().options(g, {"player": 0})]
    assert cards() == ["M-014"]
    add_slot(g, 0, "M-130")
    assert cards() == ["M-126", "M-014"]


def test_m126_deploy_from_discard_needs_two():
    from gash.engine.effects import tree as T
    g = setup(("M-012",))
    ps = g.state.players[0]
    ps.discard.append("M-126")
    ps.discarded_this_turn.append("M-126")
    spec = T.OwnDiscardMamodoNamed(name="ガッシュ・ベル")
    this_turn = T.MamodoDiscardedThisTurn
    assert spec.options(g, {"player": 0}) == [] and this_turn._targets(g, 0) == []
    add_slot(g, 0, "M-014")
    assert [o["card"] for o in spec.options(g, {"player": 0})] == ["M-126"]
    assert [o["card"] for o in this_turn._targets(g, 0)] == ["M-126"]


def test_m126_second_of_two_deployed_by_ex046():
    # 先放出的算進「2体」:場上 1 隻時 M-126 只能是第 2 隻
    g = setup(("M-012", "Ex-046", "M-126", "M-014"))
    st = g.state
    submit(g, use(g))                                                # 第 1 隻只能是 M-014、第 2 隻只能是 M-126:自動選
    assert st.pending is None and [s.top for s in st.players[0].slots] == ["M-012", "M-014", "M-126"]
    g = setup(("M-012", "Ex-046", "M-126", "M-001"))                 # 另一隻同名時湊不成兩隻
    assert code(g, use(g)) == "event.condition"


def test_m126_after_discarding_own_mamodo():
    # M-062:2 隻時先棄 1 隻,剩 1 隻就不能放出 M-126;3 隻時棄 1 隻後可以
    g = setup(("M-062", "M-126"))
    st = g.state
    add_slot(g, 0, "M-014")
    submit(g, ability(0, st.players[0].slots[0]))
    choose(g, st.players[0].slots[0].uid)
    assert st.pending is None and [s.top for s in st.players[0].slots] == ["M-014"]
    g = setup(("M-062", "M-126"))
    st = g.state
    add_slot(g, 0, "M-014")
    add_slot(g, 0, "M-012")
    submit(g, ability(0, st.players[0].slots[0]))
    choose(g, st.players[0].slots[0].uid)
    assert "M-126" in [o.get("card") for o in st.pending.options]


def test_m126_not_forced_out_when_no_mamodo():
    # 結束階段沒有魔物:翻開的頁有 M-126 也不能放出,繼續找下一張
    g = setup(("M-002", "M-126", "S-001", "M-014"))
    st = g.state
    st.players[0].slots.clear()
    submit(g, {"type": "pass", "player": st.action_player})
    submit(g, {"type": "pass", "player": st.action_player})
    assert [s.top for s in st.players[0].slots] == ["M-014"]


def test_m126_attack_and_defense():
    g = setup(("M-126",), ("M-001", "S-001"))
    st = g.state
    slot = st.players[0].slots[0]
    pos = st.players[1].pos
    submit(g, {"type": "declare_attack", "player": 0, "mode": "mamodo", "slot_uid": slot.uid})
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert st.players[0].mp == 9 and st.players[1].pos == pos + 4
    assert [e for e in g.events if e["type"] == "showdown"][-1]["attacker_total"] == 7000
    give_action(g, 0)
    to_opponent_turn(g)
    mp = st.players[0].mp
    st.players[1].pos = pos                                          # 翻回 S-001 所在的頁
    submit(g, {"type": "declare_attack", "player": 1, "page": 2})
    submit(g, {"type": "battle_in_response", "player": 0, "allow": True})
    submit(g, {"type": "declare_defense", "player": 0, "mode": "mamodo", "slot_uid": slot.uid})
    pass_effects(g)
    finish_damage(g)
    assert st.players[0].mp == mp - 1
    assert [e for e in g.events if e["type"] == "showdown"][-1]["defender_total"] == 7000


# ---------------------------------------------------------------- 第 1 頁(準備階段放不出的魔物)

@pytest.mark.parametrize("number, ok", [("M-126", False), ("M-046", False), ("M-131", False), ("M-001", True)])
def test_first_page(number, ok):
    from gash.engine.cards import DATA_DIR
    pages = list(load_deck(next(iter(sorted((DATA_DIR / "decks").glob("level1*.json")))), card_db()).pages)
    pages[0] = number
    if ok:
        validate_deck(pages, card_db())
        return
    with pytest.raises(DeckError) as e:
        validate_deck(pages, card_db())
    assert e.value.code == "deck.first_page_condition"


# ---------------------------------------------------------------- M-127 自分の「キャンチョメ」と「ティオ」がいれば、自分のMPを2ふやす

@pytest.mark.parametrize("others, gain", [
    (["M-012", "M-014"], 2), (["M-131"], 2), (["M-012"], 0), (["M-014"], 0), ([], 0),
])
def test_m127_start_phase(others, gain):
    g, _ = mk(book("M-127"), book("M-001"))
    for n in others:
        add_slot(g, 0, n)
    mp = g.state.players[0].mp
    submit(g, {"type": "flip_pages", "player": 0, "count": 0})
    assert g.state.players[0].mp == mp + gain


def test_m127_petrified_still_there_and_opponent_field_does_not_count():
    g, _ = mk(book("M-127"), book("M-001"))
    add_slot(g, 0, "M-012").petrified = True
    add_slot(g, 1, "M-014")
    submit(g, {"type": "flip_pages", "player": 0, "count": 0})
    assert g.state.players[0].mp == 2                                # ティオ在對手場上不算
    g, _ = mk(book("M-127"), book("M-001"))
    add_slot(g, 0, "M-012").petrified = True
    add_slot(g, 0, "M-014")
    submit(g, {"type": "flip_pages", "player": 0, "count": 0})
    assert g.state.players[0].mp == 4


# ---------------------------------------------------------------- M-130 自分のバトルフェイズに、相手の魔本を1枚めくる

def test_m130_turns_opponent_book():
    g = setup(("M-130",), mp=5)
    st = g.state
    pos = st.players[1].pos
    submit(g, ability(0, st.players[0].slots[0]))
    assert st.players[0].mp == 0 and st.players[1].pos == pos + 2
    give_action(g, 0)
    st.players[0].mp = 5
    assert code(g, ability(0, st.players[0].slots[0])) == "ability.used"


def test_m130_own_turn_and_mp():
    g = setup(("M-130",), mp=4)
    st = g.state
    assert code(g, ability(0, st.players[0].slots[0])) == "ability.mp"
    to_opponent_turn(g)
    give_action(g, 0)
    st.players[0].mp = 10
    assert code(g, ability(0, st.players[0].slots[0])) == "ability.timing"


# ---------------------------------------------------------------- 自我對戰

def _pages(*cards):
    fill = ("S-001", "S-002", "S-003", "S-004", "S-005")
    return list(cards) + [fill[i % 5] for i in range(32 - len(cards))]


SELFPLAY_BOOKS = (
    _pages("M-127", "M-012", "M-014", "M-113", "M-126", "M-118", "P-001", "P-003", "E-019", "Ex-037", "P-046", "M-131", "E-012"),
    _pages("M-110", "M-111", "M-112", "M-122", "M-130", "E-003", "E-003", "P-002", "E-018", "M-126", "Ex-046", "E-022"),
)


@pytest.mark.slow
@pytest.mark.parametrize("levels", [("easy", "easy"), ("normal", "normal"), ("hard", "normal")])
@pytest.mark.parametrize("seed", [1, 2])
def test_npc_selfplay_with_batch_cards(levels, seed):
    run_selfplay(SELFPLAY_BOOKS, levels, seed)
