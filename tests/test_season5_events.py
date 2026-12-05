"""第 5 賽季事件卡(card-effects「第 5 賽季的事件卡」「不能裝上搭檔的魔物」「封鎖使用時在場的卡的效果」
「讓 MP 之後加倍奉還的事件」「不會被對手的效果棄掉的指定搭檔」「交換場上與魔書的魔物」,season5-events)。
依日文效果文;解讀由使用者確認(2026-11-22)。
"""
import pytest

from gash.engine.cards import pending_cards
from gash.engine.effects.primitives import add_modifier, petrify_slot
from gash.engine.effects.tree import OpponentPartneredMamodo, PlayablePartnerInDiscard
from gash.engine.engine import mamodo_effect_block, play_block, submit
from gash.engine.state import DUR_TURN, NO_MP_GAIN, FieldCard
from tests.test_cards import slot0
from tests.test_level2 import HEADS, TAILS, Rng, book, mk, to_battle
from tests.test_level3 import ability, add_slot, choose, code
from tests.test_season4_mamodo_b import end_turn

BATCH = ("E-055", "E-056", "E-057", "E-058", "E-059", "Ex-093", "Ex-094", "Ex-095", "Ex-098", "PR-014", "PR-016")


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


def turned(g, player, source):
    return sum(e["count"] for e in g.events if e["type"] == "pages_turned" and e["player"] == player
               and e.get("source") == source)


def mp_delta(g, player, source):
    return sum(e["delta"] for e in g.events if e["type"] == "mp_changed" and e["player"] == player
               and e.get("reason") == source)


def test_batch_open():
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- E-055

def test_e055_opponent_cannot_attach_partner_this_game():
    # 相手のパートナーのついていない魔物1体を選ぶ。このゲーム中、相手はその魔物にパートナーカードをつけられない
    g = setup(("M-001", "E-055"))
    st = g.state
    target = slot0(g, 1)
    use(g)
    assert play_block(g, 1, "P-001") == "partner_blocked"
    st.players[1].discard.append("P-001")
    st.players[1].discarded_this_turn.append("P-001")
    assert PlayablePartnerInDiscard()._targets(g, 1) == []                # 效果裝上(E-011 類)也不行
    st.players[1].slots.remove(target)                                    # 那隻魔物離場後限制結束
    add_slot(g, 1, "M-001")
    assert play_block(g, 1, "P-001") is None


def test_e055_only_unpartnered_mamodo():
    g = setup(("M-001", "E-055"))
    slot0(g, 1).partner = "P-001"
    assert use_code(g) == "event.condition"


# ---------------------------------------------------------------- E-056

def test_e056_locks_cards_on_field_at_use():
    # 相手の場のカードをすべて選ぶ。このターン中、相手はそのカードの効果を使えない
    g = setup(("M-001", "E-056"), ("M-008",))
    st = g.state
    m008 = slot0(g, 1)
    m008.partner = "P-002"
    mj1 = FieldCard(uid=st.next_uid(), card="MJ-001")
    st.players[1].field_cards.append(mj1)
    later = add_slot(g, 1, "M-004")
    use(g)
    assert st.action_player == 1
    assert code(g, ability(1, m008)) == "ability.mamodo_locked"
    assert code(g, ability(1, m008, zone="partner")) == "ability.partner_restricted"
    assert code(g, {"type": "use_field_ability", "player": 1, "zone": "field", "field_uid": mj1.uid}) \
        == "ability.field_locked"
    later.partner = "P-051"                                               # 之後才裝上的搭檔不擋
    submit(g, ability(1, later, zone="partner"))
    assert "P-051" in st.players[1].discard


def test_e056_new_top_card_not_locked():
    # 被選的魔物之後疊上新卡:新的頂層卡不是被選的卡
    g = setup(("M-001", "E-056"), ("M-009",))
    slot = slot0(g, 1)
    use(g)
    assert mamodo_effect_block(g, 1, slot) == "mamodo_locked"
    slot.stack.append("M-010")
    assert mamodo_effect_block(g, 1, slot) is None


def test_e056_lasts_whole_turn():
    g = setup(("M-001", "E-056"), ("M-008",))
    use(g)
    assert g.state.phase == "battle" and mamodo_effect_block(g, 1, slot0(g, 1)) == "mamodo_locked"
    lock = next(m for m in g.state.modifiers if m.source == "E-056")
    assert not (lock.data or {}).get("phase")                             # 不限戰鬥階段


# ---------------------------------------------------------------- E-057

def test_e057_discards_upper_cards_and_locks():
    # その魔物の一番下のカードを残し、上のカードすべてを捨て札にする。このターン中、相手はその魔物の「魔物の効果」を使えない
    g = setup(("M-001", "E-057"), ("M-009",))
    st = g.state
    slot = slot0(g, 1)
    slot.stack.append("M-010")
    slot.partner = "P-053"
    use(g)
    assert slot.stack == ["M-009"] and slot.partner == "P-053"
    assert "M-010" in st.players[1].discard
    assert mamodo_effect_block(g, 1, slot) == "mamodo_locked"


def test_e057_needs_stacked_mamodo():
    g = setup(("M-001", "E-057"))
    assert use_code(g) == "event.condition"


# ---------------------------------------------------------------- E-058

@pytest.mark.parametrize("coins, gain", [((TAILS,), 0), ((HEADS, HEADS, TAILS), 4), ((HEADS,) * 4 + (TAILS,), 8)])
def test_e058_gain_per_heads(coins, gain):
    # コインをウラが出るまで投げ続ける。オモテの回数×2、自分のMPをふやす
    g = setup(("M-001", "E-058"), coins=coins)
    st = g.state
    pos = st.players[0].pos
    use(g)
    assert st.players[0].mp == 10 - 1 + gain and st.players[0].pos == pos
    assert len([e for e in g.events if e["type"] == "coin_flipped" and e["source"] == "E-058"]) == len(coins)


def test_e058_five_heads_turns_own_book():
    # オモテが5回以上のときは、自分のMPをふやさず、自分の魔本を1枚めくる
    g = setup(("M-001", "E-058"), coins=(HEADS,) * 5 + (TAILS,))
    use(g)
    assert g.state.players[0].mp == 9 and turned(g, 0, "E-058") == 1


def test_e058_each_flip_has_coin_subphase():
    # 每一擲都經過擲硬幣子階段:M-012 把反面重擲成正面後繼續擲
    g = setup(("M-012", "E-058"), coins=(TAILS, HEADS, TAILS))
    st = g.state
    use(g)
    assert st.pending is not None and st.pending.kind == "coin_confirm"
    choose(g, 0)                                                          # 重擲第 1 枚
    assert st.pending is None
    assert st.players[0].mp == 9 + 2


# ---------------------------------------------------------------- E-059

def _e059(p0_mp=10, p1_mp=5):
    g = setup(("M-001", "E-059"))
    st = g.state
    st.players[0].mp, st.players[1].mp = p0_mp, p1_mp
    use(g)
    return g


def test_e059_give_then_take_back_3():
    # 自分のMPを1へらし、へらした数だけ相手のMPをふやす。次のターンのエンドフェイズに、相手のMPを3へらし…自分のMPを3ふやす
    g = _e059()
    st = g.state
    assert (st.players[0].mp, st.players[1].mp) == (9, 6)
    end_turn(g)                                                           # 玩家 1 的回合
    assert [sb for sb in st.standby if sb.source == "E-059"]
    st.players[0].mp, st.players[1].mp = 9, 6
    end_turn(g)                                                           # 玩家 1 的結束階段
    assert mp_delta(g, 1, "E-059") == -3 + 1 and mp_delta(g, 0, "E-059") == -1 + 3
    assert st.players[0].mp == 12 and turned(g, 1, "E-059") == 0
    assert not [sb for sb in st.standby if sb.source == "E-059"]


@pytest.mark.parametrize("how", ["low_mp", "guarded"])
def test_e059_turns_opponent_book_when_mp_cannot_be_reduced(how):
    # 相手のMPを3へらせないとき(MPがへらせないとき、MPが2以下のとき)、相手のMPをへらさず、相手の魔本を1枚めくる
    g = _e059()
    st = g.state
    end_turn(g)
    st.players[1].mp = 2 if how == "low_mp" else 6
    if how == "guarded":
        add_modifier(g, [], kind="mp_guard", source="P-021", owner=1, duration=DUR_TURN, target_player=1)
    end_turn(g)
    assert turned(g, 1, "E-059") == 1
    assert mp_delta(g, 1, "E-059") == 1 and mp_delta(g, 0, "E-059") == -1   # 只有使用時的 -1 / +1


def test_e059_no_standby_without_own_mp():
    g = _e059(p0_mp=0)
    st = g.state
    assert st.players[1].mp == 5 and not [sb for sb in st.standby if sb.source == "E-059"]


def test_e059_no_standby_when_opponent_cannot_gain():
    # 「そうしたなら」:自己與對手的 MP 都有變化才成立(使用者確認)
    g = setup(("M-001", "E-059"))
    st = g.state
    add_modifier(g, [], kind="restriction", source="P-044", owner=0, duration=DUR_TURN, target_player=1,
                 flag=NO_MP_GAIN)
    use(g)
    assert st.players[0].mp == 9 and st.players[1].mp == 10
    assert not [sb for sb in st.standby if sb.source == "E-059"]


# ---------------------------------------------------------------- Ex-093

def test_ex093_user_chooses_order():
    # 次の効果の両方を、好きな順で使う。●自分と相手の「負傷状態」の魔物すべてを…「健康状態」にする。●自分と相手のMPを2ふやす
    g = setup(("M-001", "Ex-093"))
    st = g.state
    slot0(g, 0).injured = slot0(g, 1).injured = True
    use(g)
    assert st.pending.kind == "pick_effect" and st.pending.player == 0
    assert {o["value"] for o in st.pending.options} == {"heal", "mp"}
    choose(g, "mp")
    assert not slot0(g, 0).injured and not slot0(g, 1).injured
    assert st.players[0].mp == 12 and st.players[1].mp == 12


def test_ex093_without_injured_just_gains():
    g = setup(("M-001", "Ex-093"))
    use(g)
    assert g.state.pending is None and g.state.players[0].mp == 12 and g.state.players[1].mp == 12


# ---------------------------------------------------------------- Ex-094

def test_ex094_deploys_mamodo_discarded_this_turn():
    # 自分の捨て札の、このターン中に捨て札になった魔物カード1枚を選び、場に出す
    g = setup(("M-001", "Ex-094"))
    st = g.state
    ps = st.players[0]
    ps.discard += ["M-008", "M-004"]                                    # M-008 是之前的回合進來的
    ps.discarded_this_turn.append("M-004")
    use(g)
    assert [s.top for s in ps.slots] == ["M-001", "M-004"] and ps.discard[0] == "M-008" and "M-004" not in ps.discard


def test_ex094_needs_mamodo_discarded_this_turn():
    g = setup(("M-001", "Ex-094"))
    g.state.players[0].discard.append("M-004")                          # 不是本回合進來的
    assert use_code(g) == "event.condition"


# ---------------------------------------------------------------- Ex-095

def test_ex095_power_zero_with_three_stone_tablets():
    # この効果は、自分の場に石版魔物が3体以上いるときに使える。相手の魔物1体を選ぶ。このターン中、その魔物の魔力を0にする
    g = setup(("Ex-056", "Ex-095"))
    add_slot(g, 0, "Ex-057")
    add_slot(g, 0, "Ex-058")
    use(g)
    from gash.engine.engine import slot_power
    assert slot_power(g, 1, slot0(g, 1)) == 0


def test_ex095_petrified_not_counted():
    g = setup(("Ex-056", "Ex-095"))
    add_slot(g, 0, "Ex-057")
    petrify_slot(g, [], 0, add_slot(g, 0, "Ex-058"), "test")
    assert use_code(g) == "event.condition"


# ---------------------------------------------------------------- Ex-098

def test_ex098_reduce_both_by_chosen_amount():
    # 自分のMPを好きなだけへらす。へらした数と同じ数、相手のMPをへらす
    g = setup(("M-001", "Ex-098"), mp=6)
    st = g.state
    st.players[1].mp = 10
    use(g)
    assert st.pending.kind == "pick_mp_amount" and [o["value"] for o in st.pending.options] == list(range(7))
    assert code(g, {"type": "choose", "player": 0, "value": 7}) == "choose.invalid"
    choose(g, 4)
    assert (st.players[0].mp, st.players[1].mp) == (2, 6)


def test_ex098_zero_does_nothing():
    g = setup(("M-001", "Ex-098"))
    use(g)
    choose(g, 0)
    assert g.state.players[0].mp == 10 and g.state.players[1].mp == 10


# ---------------------------------------------------------------- PR-014

def test_pr014_partner_not_discarded_by_opponent():
    # 自分のパートナー1枚を選ぶ。このゲーム中、そのパートナーは相手の効果では捨て札にならない
    g = setup(("M-001", "PR-014"))
    slot = slot0(g, 0)
    slot.partner = "P-001"
    use(g)
    opp_ctx = {"player": 1}
    assert OpponentPartneredMamodo(discard=True).options(g, opp_ctx) == []
    from gash.engine.engine import discard_attached_partner
    discard_attached_partner(g, [], 0, slot, slot.partner, reason="test")             # 離場後保護結束
    slot.partner = "P-001"
    assert OpponentPartneredMamodo(discard=True).options(g, opp_ctx) != []


# ---------------------------------------------------------------- PR-016

def test_pr016_swap_mamodo_with_book():
    # ●自分の場の魔物1体を選び、自分の魔本の空いているページにもどす(ついていたパートナーカードは捨て札にする)
    # ●自分の魔本の好きなページから魔物カード1枚を選び、場に出す
    g = setup(("M-001", "PR-016", "M-004"))
    st = g.state
    ps = st.players[0]
    slot0(g, 0).partner = "P-001"
    use(g)
    if st.pending is not None and st.pending.kind == "pick_own_empty_page":
        choose(g, 1)
    assert [s.top for s in ps.slots] == ["M-004"] and "P-001" in ps.discard
    assert "M-001" in ps.book and 1 not in ps.consumed_pages


def test_pr016_returned_mamodo_not_redeployed():
    g = setup(("M-001", "PR-016"))
    st = g.state
    ps = st.players[0]
    add_slot(g, 0, "M-004")
    use(g)
    assert st.pending.kind == "pick_own_mamodo"
    choose(g, slot0(g, 0).uid)
    if st.pending is not None and st.pending.kind == "pick_own_empty_page":
        choose(g, 1)
    assert [s.top for s in ps.slots] == ["M-004"]


def test_pr016_single_mamodo_needs_another_in_book():
    # 場上只有 1 隻時,魔書中要有可放出的其他魔物
    g = setup(("M-001", "PR-016"))
    assert use_code(g) == "event.condition"


# ---------------------------------------------------------------- 自我對戰

SELFPLAY_BOOKS = (
    ("M-001", "E-055", "E-056", "M-004", "E-058", "E-059", "Ex-093", "S-001", "PR-016", "Ex-098", "M-002",
     "P-001", "PR-014", "S-002", "S-003", "S-001", "E-057", "Ex-094", "S-004", "S-005", "S-001", "S-002",
     "S-003", "S-001", "S-002", "S-003", "S-004", "S-005", "S-001", "S-002", "E-058", "E-059"),
    ("Ex-056", "Ex-057", "Ex-058", "Ex-095", "M-009", "M-010", "P-053", "S-016", "S-017", "E-057", "E-056",
     "Ex-093", "S-016", "S-017", "M-008", "S-014", "S-015", "E-055", "Ex-098", "PR-016", "S-016", "S-017",
     "S-014", "S-015", "S-016", "S-017", "S-014", "S-015", "Ex-095", "E-058", "S-016", "S-017"),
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


def test_ex054_also_blocks_mj12_ability():
    # 共用節點:Ex-054「このターンのバトルフェイズ中、相手はそのカードの効果を使えない」也擋 MJ12 的啟動效果
    g = setup(("Ex-054",))
    st = g.state
    mj1 = FieldCard(uid=st.next_uid(), card="MJ-001")
    st.players[1].field_cards.append(mj1)
    from gash.engine.effects.primitives import run_on_play
    run_on_play(g, [], 0, slot0(g, 0), "Ex-054")
    submit(g, {"type": "pass", "player": 0})
    assert code(g, {"type": "use_field_ability", "player": 1, "zone": "field", "field_uid": mj1.uid}) \
        == "ability.field_locked"


def test_ex054_new_top_card_not_locked():
    # 與 E-056 一致(使用者 2026-11-23):被選的魔物之後疊上新卡,新的頂層卡不是被選的卡
    g = setup(("Ex-054",), ("M-009",))
    from gash.engine.effects.primitives import run_on_play
    run_on_play(g, [], 0, slot0(g, 0), "Ex-054")
    slot = slot0(g, 1)
    assert mamodo_effect_block(g, 1, slot) == "mamodo_locked"
    slot.stack.append("M-010")
    assert mamodo_effect_block(g, 1, slot) is None
