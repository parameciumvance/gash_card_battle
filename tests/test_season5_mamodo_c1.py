"""第 5 賽季魔物 C1(card-effects「第 5 賽季的魔物(C1)」「戰鬥階段中不能使用回翻魔書的效果」「事件卡的費用調整」
「攻擊次數的限制」「受到的傷害合計」,season5-mamodo-c1)。依日文效果文;解讀由使用者確認(2026-11-23)。
"""
import pytest

from gash.api.views import snapshot
from gash.engine.cards import pending_cards
from gash.engine.effects.primitives import add_modifier
from gash.engine.engine import event_cost, submit
from gash.engine.state import DUR_TURN, NO_EVENTS, NO_MAMODO_EFFECTS, FieldCard
from tests.test_cards import slot0
from tests.test_level2 import HEADS, TAILS, Rng, book, mk, to_battle
from tests.test_level3 import ability, add_slot, choose, code, pass_effects
from tests.test_season4_mamodo_b import end_turn

BATCH = ("M-086", "M-090", "PR-018", "M-093", "M-094", "M-096", "M-098", "M-099", "M-100", "M-101", "M-106",
         "Ex-075", "Ex-076", "Ex-081")


def setup(b0=("M-001",), b1=("M-001",), mp=10, coins=()):
    """玩家 0 的魔書 b0、玩家 1 的魔書 b1(第 1 頁為場上魔物);雙方 MP mp,進入玩家 0 的戰鬥階段。"""
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    g.rng = Rng(*coins)
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def use(g, page=2, player=0):
    return submit(g, {"type": "use_book_card", "player": player, "page": page})


def use_code(g, page=2, player=0):
    return code(g, {"type": "use_book_card", "player": player, "page": page})


def act(g, cmd):
    """提交行動;之後輪到對手的回應機會時對手 pass,行動權回到行動者。"""
    submit(g, cmd)
    st = g.state
    if st.pending is None and st.battle is None and st.battle_in is None and st.action_player != cmd["player"]:
        submit(g, {"type": "pass", "player": 1 - cmd["player"]})


def restrict(g, player, flag, source="E-025"):
    add_modifier(g, [], kind="restriction", source=source, owner=1 - player, duration=DUR_TURN,
                 target_player=player, flag=flag)


def mamodo_attack(g, slot, player=0):
    submit(g, {"type": "declare_attack", "player": player, "mode": "mamodo", "slot_uid": slot.uid})
    submit(g, {"type": "battle_in_response", "player": 1 - player, "allow": True})


def test_batch_open():
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- M-086

@pytest.mark.parametrize("holder", [0, 1])
def test_m086_blocks_turn_back_events_both_sides(holder):
    # 《前進あるのみ!》このカードが場にある→バトルフェイズ中、自分も相手も、魔本をもどす効果を使えない
    g = setup(("M-001", "E-005", "PR-007"))
    slot0(g, holder).stack = ["M-086"]
    assert use_code(g, 2) == "event.turn_back_blocked"
    assert use_code(g, 3) == "event.turn_back_blocked"


def test_m086_blocks_turn_back_partner_effect():
    g = setup(("M-086",))
    slot = slot0(g, 0)
    slot.partner = "P-018"
    assert code(g, ability(0, slot, zone="partner")) == "ability.turn_back_blocked"
    snap = snapshot(g, 0)["players"][0]["slots"][0]
    assert snap["partners"][0]["ability_block"] == "turn_back_blocked"


def test_m086_not_when_its_effect_blocked():
    # 「このカードが場にある→」:「魔物の効果を使えない」時沒有作用
    g = setup(("M-086", "E-005"), coins=(TAILS, TAILS))
    restrict(g, 0, NO_MAMODO_EFFECTS)
    use(g, 2)
    assert [e for e in g.events if e["type"] == "book_card_used" and e["card"] == "E-005"]


def test_m086_other_events_allowed():
    g = setup(("M-086", "E-003"))
    use(g, 2)
    assert g.state.players[0].mp == 12


# ---------------------------------------------------------------- M-090 / PR-018

def test_m090_heads_negates_event():
    # 《不敵な笑み》MPを2へらす→コインを投げてオモテなら、相手が直前に使ったイベントカード1つを無効にする
    g = setup(("M-001", "E-003"), ("M-090",), coins=(HEADS,))
    st = g.state
    use(g, 2)
    assert st.players[0].mp == 12                                            # E-003(費用 0):MP +2
    assert st.pending.kind == "jammer_negate" and st.pending.player == 1
    choose(g, "M-090")
    assert st.players[1].mp == 8                                             # 干擾的 MP 2 照付
    assert st.players[0].mp == 10                                            # 增加的 MP 被還原
    assert "mamodo:M-090" in st.players[1].used_abilities                     # 每回合 1 次的紀錄也補回


def test_m090_tails_keeps():
    g = setup(("M-001", "E-003"), ("M-090",), coins=(TAILS,))
    st = g.state
    use(g, 2)
    gained = st.players[0].mp
    choose(g, "M-090")
    assert st.players[1].mp == 8 and st.players[0].mp == gained


def test_m090_is_zofis():
    from gash.engine.effects.primitives import mamodo_name
    g = setup(b1=("M-090",))
    assert mamodo_name(g, slot0(g, 1)) == "ゾフィス"


def test_pr018_heads_negates_mamodo_effect():
    # 《奇妙な作戦》使用を宣言する→コインを投げてオモテなら、相手が直前に使った「魔物の効果」1つを無効にする
    g = setup(("M-008",), ("PR-018",), coins=(HEADS,))
    st = g.state
    submit(g, ability(0, slot0(g, 0)))
    assert st.pending.kind == "jammer_negate"
    choose(g, "PR-018")
    assert st.players[1].mp == 10                                            # 不付費
    assert not [sb for sb in st.standby if sb.source == "M-008"]


# ---------------------------------------------------------------- M-093

def test_m093_opponent_attacks_once():
    # 《女の意地》MPを1へらす→【ステイ】このターン中、相手は、1ターンに1回までしか攻撃できない
    g = setup(("M-001", "S-001", "S-001"), ("M-093",))
    st = g.state
    submit(g, {"type": "pass", "player": 0})
    submit(g, ability(1, slot0(g, 1)))
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    while st.pending is not None:
        choose(g, st.pending.options[0]["value"])
    assert st.battle is None
    assert code(g, {"type": "declare_attack", "player": 0, "page": 3}) == "attack.limit"


def test_m093_counts_attack_before_use():
    # 在對手的回合使用時,本回合已攻擊過的那次也算
    g = setup(("M-001", "S-001", "S-001"), ("M-093",))
    st = g.state
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    while st.pending is not None:
        choose(g, st.pending.options[0]["value"])
    submit(g, {"type": "pass", "player": 0})
    submit(g, ability(1, slot0(g, 1)))
    assert code(g, {"type": "declare_attack", "player": 0, "page": 3}) == "attack.limit"


# ---------------------------------------------------------------- M-094

def test_m094_gain_when_opponent_mp_reaches_zero():
    # 《悪の喜び》自分が使ったカードの効果で、相手のMPが1以上から0になったとき、自分のMPを2ふやす
    g = setup(("M-094", "Ex-098"))
    st = g.state
    st.players[1].mp = 3
    use(g, 2)
    choose(g, 3)
    assert st.players[1].mp == 0 and st.players[0].mp == 10 - 3 + 2


def test_m094_not_when_not_reaching_zero_or_already_zero():
    g = setup(("M-094", "Ex-098"))
    st = g.state
    st.players[1].mp = 5
    use(g, 2)
    choose(g, 3)
    assert st.players[0].mp == 7


def test_m094_e004_counts():
    g = setup(("M-094", "E-004"))
    st = g.state
    st.players[1].mp = 4
    use(g, 2)
    assert st.players[1].mp == 0 and st.players[0].mp == 2


# ---------------------------------------------------------------- M-096

def test_m096_negates_own_attack_and_refunds():
    # 《やさしいコルル》MPを1へらす→このバトルの、自分の攻撃を無効にする。そうしたなら、攻撃のコストとしてへらしていた自分のMPはもどってくる
    g = setup(("M-096", "S-016"), ("M-001", "S-001"))
    st = g.state
    battle_cost = g.db["S-016"].cost
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    mp = st.players[0].mp
    submit(g, ability(0, slot0(g, 0)))
    assert st.battle.attack_negated
    assert st.players[0].mp == mp - 1 + battle_cost
    assert [e for e in g.events if e["type"] == "mp_changed" and e.get("reason") == "refund"]


def test_m096_only_when_attacking():
    g = setup(("M-001", "S-001"), ("M-096",))
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    submit(g, {"type": "pass", "player": 0})
    assert code(g, ability(1, slot0(g, 1))) == "ability.condition"


# ---------------------------------------------------------------- M-098 / M-101

def test_m098_zero_cost_events_cost_two():
    # 《小さな軍師》このカードが場にある→相手がコスト0で使うイベントカードのコストは2になる
    g = setup(("M-001",), ("M-098",))
    assert g.db["E-003"].cost == 0 and event_cost(g, 0, g.db["E-003"]) == 2
    assert event_cost(g, 0, g.db["E-004"]) == g.db["E-004"].cost            # 卡面不是 0 的不變


def test_m101_free_events_at_zero_mp():
    # 《貧乏生活》この効果は、自分のMPが0のとき使える。コスト1までのイベントカードを、コスト0で使える
    g = setup(("M-101",))
    st = g.state
    st.players[0].mp = 0
    cost1 = next(n for n, c in g.db.items() if c.type == "event" and c.cost == 1)
    cost2 = next(n for n, c in g.db.items() if c.type == "event" and c.cost == 2)
    assert event_cost(g, 0, g.db[cost1]) == 0 and event_cost(g, 0, g.db[cost2]) == 2
    st.players[0].mp = 1
    assert event_cost(g, 0, g.db[cost1]) == 1


def test_m101_then_m098():
    g = setup(("M-101",), ("M-098",))
    g.state.players[0].mp = 0
    cost1 = next(n for n, c in g.db.items() if c.type == "event" and c.cost == 1)
    assert event_cost(g, 0, g.db[cost1]) == 2


# ---------------------------------------------------------------- M-099

def test_m099_heads_turns_opponent_book_3():
    # 《乙女のポリシー》相手が相手の魔本をもどしたとき、コインを投げてオモテなら、相手の魔本を3枚めくる
    g, _ = mk(book("M-099"), book("M-001"))
    st = g.state
    holder = st.players[1].slots[0]
    holder.partner = "P-018"
    to_battle(g, 0)
    st.players[1].pos = 10
    g.rng = Rng(HEADS)
    submit(g, {"type": "pass", "player": 0})
    submit(g, ability(1, holder, zone="partner"))
    while st.pending is not None:
        choose(g, st.pending.options[0]["value"])
    assert st.players[1].pos == 10 - 2 + 6


def test_m099_tails_nothing():
    g, _ = mk(book("M-099"), book("M-001"))
    st = g.state
    holder = st.players[1].slots[0]
    holder.partner = "P-018"
    to_battle(g, 0)
    st.players[1].pos = 10
    g.rng = Rng(TAILS)
    submit(g, {"type": "pass", "player": 0})
    submit(g, ability(1, holder, zone="partner"))
    while st.pending is not None:
        choose(g, st.pending.options[0]["value"])
    assert st.players[1].pos == 8


# ---------------------------------------------------------------- M-100

def test_m100_after_mp_reduced_heads_discards():
    # 《報復》この効果は、このターン中に、相手の効果で自分のMPがへらされていれば使える。コインを投げてオモテなら、相手の魔物1体を選び、捨て札にする
    g = setup(("M-001", "E-018"), ("M-100",), coins=(HEADS,))
    st = g.state
    add_slot(g, 0, "M-004")
    use(g, 2)
    if st.pending is not None and st.pending.kind == "jammer_negate":
        choose(g, None)
    submit(g, ability(1, slot0(g, 1)))
    assert st.pending.kind == "pick_opponent_mamodo" and st.pending.player == 1
    choose(g, slot0(g, 0).uid)
    assert [s.top for s in st.players[0].slots] == ["M-004"]


def test_m100_needs_mp_reduced():
    g = setup(b1=("M-100",))
    submit(g, {"type": "pass", "player": 0})
    assert code(g, ability(1, slot0(g, 1))) == "ability.condition"


# ---------------------------------------------------------------- M-106

def test_m106_five_damage_at_last_page():
    # 《Vの体勢を取れ!》この効果は、自分のバトルフェイズに、自分の魔本が最後のページのときに使える。相手に5ダメージ
    g = setup(("M-106",))
    st = g.state
    st.players[0].pos = 32
    pos = st.players[1].pos
    submit(g, ability(0, slot0(g, 0)))
    while st.pending is not None and st.pending.kind == "protect":
        choose(g, None)
    assert st.players[1].pos == pos + 10


def test_m106_needs_last_page():
    g = setup(("M-106",))
    assert code(g, ability(0, slot0(g, 0))) == "ability.condition"


def test_m106_only_own_battle_phase():
    g = setup(b1=("M-106",))
    g.state.players[1].pos = 32
    submit(g, {"type": "pass", "player": 0})
    assert code(g, ability(1, slot0(g, 1))) in ("ability.timing", "ability.condition")


# ---------------------------------------------------------------- Ex-075

def test_ex075_negates_mamodo_effect_attack():
    # 《ここは通さぬ!》MPを1へらす→このバトルの、相手の、術以外による攻撃1つを無効にする
    g = setup(("M-039",), ("Ex-075",))
    st = g.state
    mamodo_attack(g, slot0(g, 0))
    submit(g, {"type": "no_defense", "player": 1})
    submit(g, {"type": "pass", "player": 0})
    submit(g, ability(1, slot0(g, 1)))
    assert st.battle.attack_negated


def test_ex075_not_against_spell_attack():
    g = setup(("M-001", "S-001"), ("Ex-075",))
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    submit(g, {"type": "pass", "player": 0})
    assert code(g, ability(1, slot0(g, 1))) == "ability.condition"


# ---------------------------------------------------------------- Ex-076

def test_ex076_after_three_damage():
    # 《焦燥》この効果は、このターン中に、自分が合計3以上のダメージを受けていれば使える。相手の魔本に2ダメージ
    g = setup(b1=("Ex-076",))
    st = g.state
    st.players[1].book_damage_this_turn = 3
    pos = st.players[0].pos
    submit(g, {"type": "pass", "player": 0})
    submit(g, ability(1, slot0(g, 1)))
    while st.pending is not None and st.pending.kind == "protect":
        choose(g, None)
    assert st.players[0].pos == pos + 4


def test_ex076_counts_book_damage_only():
    g = setup(("M-001", "S-001", "S-001"), ("Ex-076",))
    st = g.state
    for page in (2, 3):
        submit(g, {"type": "declare_attack", "player": 0, "page": page})
        submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
        submit(g, {"type": "no_defense", "player": 1})
        pass_effects(g)
        while st.pending is not None:
            choose(g, st.pending.options[0]["value"] if st.pending.kind != "protect" else None)
    assert st.players[1].book_damage_this_turn == 2
    submit(g, {"type": "pass", "player": 0})
    assert code(g, ability(1, slot0(g, 1))) == "ability.condition"


# ---------------------------------------------------------------- Ex-081

def test_ex081_both_no_events():
    # 《バカだが強い!》MPを3へらす→【ステイ】このターン中、自分も相手も、イベントカードを使えない
    g = setup(("Ex-081", "E-003"), ("M-001", "E-003"))
    st = g.state
    act(g, ability(0, slot0(g, 0)))
    assert st.players[0].mp == 7
    assert use_code(g, 2) == "event.restricted"
    from gash.engine.engine import restricted
    assert restricted(g, 1, NO_EVENTS)


# ---------------------------------------------------------------- 自我對戰

SELFPLAY_BOOKS = (
    ("M-086", "M-093", "M-094", "Ex-098", "M-096", "S-016", "S-017", "M-098", "M-001", "S-001", "S-002",
     "M-106", "E-004", "S-016", "S-017", "S-001", "S-002", "S-003", "Ex-081", "S-001", "S-002", "S-003",
     "S-004", "S-005", "S-016", "S-017", "S-001", "S-002", "S-003", "S-004", "E-005", "S-001"),
    ("M-090", "PR-018", "M-099", "M-100", "M-101", "Ex-075", "Ex-076", "E-018", "M-039", "S-001", "S-002",
     "S-003", "E-003", "S-001", "S-002", "S-003", "S-004", "S-005", "P-018", "M-001", "S-001", "S-002",
     "S-003", "S-004", "S-005", "S-001", "S-002", "S-003", "S-004", "S-005", "S-001", "S-002"),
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
