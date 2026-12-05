"""第 5 賽季魔物 C2b:M-089、M-092、S-153,以及 E-011 的裝備對象(season5-mamodo-c2b)。"""
import pytest

from gash.engine.engine import _discard_slot, refund_mp, submit
from gash.engine.state import NO_MAMODO_EFFECTS
from tests.test_level2 import HEADS, TAILS, Rng, book, mk, to_battle
from tests.test_level3 import add_slot, choose, events_of, pass_effects, pass_turn, restrict

BATCH = ("M-089", "M-092", "S-153")


def slot0(g, player):
    return g.state.players[player].slots[0]


def setup(b0=("M-001",), b1=("M-001",), mp=10):
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def to_opponent_turn(g):
    """結束玩家 0 的回合,進入玩家 1 回合的戰鬥階段;玩家 1 有行動權。"""
    pass_turn(g)


def keep_coins(g):
    """擲硬幣子階段:一律不改變。"""
    while g.state.pending is not None and g.state.pending.kind == "coin_confirm":
        choose(g, None)


def test_batch_open():
    from gash.engine.deck import pending_cards
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- M-089

def _m089(b1=("M-001", "E-032"), coins=(HEADS,)):
    """玩家 0 場上有 M-089;進入玩家 1 的回合,玩家 1 使用第 2 頁的 E-032(MP+5)。回傳 (g, 使用前雙方 MP)。"""
    g = setup(b1=b1)
    add_slot(g, 0, "M-089")
    to_opponent_turn(g)
    g.rng = Rng(*coins)
    before = (g.state.players[0].mp, g.state.players[1].mp)
    return g, before


def use_e032(g):
    return submit(g, {"type": "use_book_card", "player": 1, "page": 2})


def test_m089_heads_owner_gains_instead():
    # 相手のMPがふえるとき、自分がコインを投げてオモテなら、相手のMPではなく自分のMPがふえる
    g, (mp0, mp1) = _m089()
    events = use_e032(g)
    st = g.state
    assert st.players[0].mp == mp0 + 5
    assert st.players[1].mp == mp1 - g.db["E-032"].cost
    rep = events_of(events, "mp_gain_replaced")
    assert rep and (rep[0]["from_player"], rep[0]["to_player"], rep[0]["amount"], rep[0]["source"]) == (1, 0, 5, "M-089")
    assert [e for e in events if e["type"] == "coin_flipped" and e["source"] == "M-089"][0]["player"] == 0


def test_m089_tails_opponent_gains():
    g, (mp0, mp1) = _m089(coins=(TAILS,))
    events = use_e032(g)
    assert g.state.players[0].mp == mp0
    assert g.state.players[1].mp == mp1 - g.db["E-032"].cost + 5
    assert [e for e in events if e["type"] == "coin_flipped" and e["source"] == "M-089"]
    assert not events_of(events, "mp_gain_replaced")


def test_m089_own_effect_raising_opponent_mp():
    # E-049「自分と相手のMPをそれぞれ2ふやす」:對手 +2 被替代 → 自己 +4
    g = setup(b0=("M-001", "E-049"))
    add_slot(g, 0, "M-089")
    g.rng = Rng(HEADS)
    mp0, mp1 = g.state.players[0].mp, g.state.players[1].mp
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    choose(g, "plus")                                                    # ●自分と相手のMPをそれぞれ2ふやす
    assert g.state.players[0].mp == mp0 - g.db["E-049"].cost + 4
    assert g.state.players[1].mp == mp1


def test_m089_not_in_end_phase():
    # バトルフェイズ中に限る:E-038 結束階段的增加不誘發
    g = setup(b1=("M-001", "E-038"))
    add_slot(g, 0, "M-089")
    to_opponent_turn(g)
    submit(g, {"type": "use_book_card", "player": 1, "page": 2})
    mp1 = g.state.players[1].mp
    start = len(g.events)
    g.rng = Rng(HEADS)
    while g.state.turn_player == 1:
        submit(g, {"type": "pass", "player": g.state.action_player})
    assert not [e for e in g.events[start:] if e["type"] == "coin_flipped" and e.get("source") == "M-089"]
    assert g.state.players[1].mp >= mp1 + 4


def test_m089_reflip_in_coin_subphase():
    # 擲硬幣子階段:M-012 重擲(中止 → 重跑)
    g, (mp0, mp1) = _m089(coins=(TAILS, HEADS))
    add_slot(g, 0, "M-012")
    use_e032(g)
    assert g.state.pending.kind == "coin_confirm" and g.state.pending.player == 0
    assert g.suspended is not None
    choose(g, 0)
    keep_coins(g)
    assert g.state.players[0].mp == mp0 + 5
    assert g.state.players[1].mp == mp1 - g.db["E-032"].cost
    assert g.suspended is None


def test_m089_both_sides_ping_pong():
    # 替代後玩家的 MP 增加也是「相手のMPがふえるとき」:對手的 M-089 再擲
    g, (mp0, mp1) = _m089(coins=(HEADS, HEADS, TAILS))   # 玩家正 → 對手正 → 玩家反
    add_slot(g, 1, "M-089")
    events = use_e032(g)
    flips = [(e["player"], e["result"]) for e in events if e["type"] == "coin_flipped" and e["source"] == "M-089"]
    assert flips == [(0, "heads"), (1, "heads"), (0, "tails")]
    assert g.state.players[1].mp == mp1 - g.db["E-032"].cost + 5
    assert g.state.players[0].mp == mp0


def test_m089_two_copies_in_slot_order():
    # 同一方 2 張:第一張反面時第二張接著擲
    g, (mp0, mp1) = _m089(coins=(TAILS, HEADS))
    add_slot(g, 0, "M-089")
    events = use_e032(g)
    assert len([e for e in events if e["type"] == "coin_flipped" and e["source"] == "M-089"]) == 2
    assert g.state.players[0].mp == mp0 + 5


def test_m089_p020_blocks_replaced_gain():
    # 替代後算自己的效果:P-020「自分の効果で自分のＭＰがふえることはない」→ 誰都不增加
    g, (mp0, mp1) = _m089()
    slot0(g, 0).partner = "P-020"
    use_e032(g)
    assert g.state.players[0].mp == mp0
    assert g.state.players[1].mp == mp1 - g.db["E-032"].cost


def test_m089_cap_applies_to_new_recipient():
    g, _ = _m089()
    add_slot(g, 1, "M-102")
    g.state.players[0].mp = 4
    mp1 = g.state.players[1].mp = 4
    use_e032(g)
    assert g.state.players[0].mp == 5
    assert g.state.players[1].mp == mp1 - g.db["E-032"].cost


def test_m089_blocked_when_mamodo_effects_unusable():
    g, (mp0, mp1) = _m089()
    restrict(g, 0, NO_MAMODO_EFFECTS)
    events = use_e032(g)
    assert not [e for e in events if e["type"] == "coin_flipped" and e["source"] == "M-089"]
    assert g.state.players[1].mp == mp1 - g.db["E-032"].cost + 5


def test_m089_refund_is_not_mp_gain():
    g, (mp0, mp1) = _m089()
    batch = []
    refund_mp(g, batch, 1, 3)
    assert not [e for e in batch if e["type"] == "coin_flipped"]
    assert g.state.players[1].mp == mp1 + 3


# ---------------------------------------------------------------- M-092

def _m092(b0=("M-092",), partner="P-008"):
    g = setup(b0=b0)
    slot0(g, 0).partner = partner
    return g


def end_turn(g):
    """玩家 0 的回合以雙方 pass 結束,停在結束階段的決策(或下一回合)。"""
    st = g.state
    while st.turn_player == 0 and st.pending is None:
        submit(g, {"type": "pass", "player": st.action_player})


def test_m092_revives_with_folgore():
    # このカードが捨て札になったとき、【スタンバイ】このターンのエンドフェイズに、
    # 自分の捨て札の「キャンチョメ」1枚までと、「パルコ・フォルゴレ」1枚までを選び、自分の場に出す
    g = _m092()
    st = g.state
    add_slot(g, 0, "M-001")
    _discard_slot(g, [], 0, slot0(g, 0), reason="damage")
    assert "M-092" in st.players[0].discard and "P-008" in st.players[0].discard
    end_turn(g)
    assert st.pending.kind == "pick_card_in_own_discard" and st.pending.player == 0
    values = [o["value"] for o in st.pending.options]
    assert None in values                                                # 1枚まで:可以不選
    choose(g, next(o["value"] for o in st.pending.options if o.get("card") == "M-092"))
    assert st.pending.kind == "pick_partner_in_discard"
    choose(g, next(o["value"] for o in st.pending.options if o.get("card") == "P-008"))
    revived = next(s for s in st.players[0].slots if s.top == "M-092")
    assert revived.partner == "P-008"


def test_m092_choose_none():
    g = _m092()
    st = g.state
    add_slot(g, 0, "M-001")
    _discard_slot(g, [], 0, slot0(g, 0), reason="damage")
    end_turn(g)
    choose(g, None)
    assert st.pending is None or st.pending.kind != "pick_partner_in_discard"   # 沒有可裝的キャンチョメ
    assert "M-092" in st.players[0].discard and "P-008" in st.players[0].discard


def test_m092_folgore_listed_only_when_kanchome_available():
    # 不選キャンチョメ,場上也沒有可裝的キャンチョメ → 不詢問フォルゴレ;
    # 對照:場上已有沒有搭檔的キャンチョメ時,詢問フォルゴレ
    g = _m092(b0=("M-001",), partner=None)
    st = g.state
    m092 = add_slot(g, 0, "M-092")
    st.players[0].discard.append("P-008")
    _discard_slot(g, [], 0, m092, reason="damage")
    end_turn(g)
    choose(g, None)
    assert st.pending is None or st.pending.kind != "pick_partner_in_discard"


def test_m092_discarded_during_end_phase_resolves_same_end_phase():
    # E-042:結束階段才棄掉 M-092,同一個結束階段仍解決
    g = setup(b0=("M-001", "E-042"))
    st = g.state
    add_slot(g, 0, "M-092")
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    while st.pending is not None and st.pending.player == 0 and st.pending.kind != "pick_card_in_own_discard":
        keep = next((o["value"] for o in st.pending.options if o.get("card") == "M-001"), st.pending.options[0]["value"])
        choose(g, keep)
    while st.pending is not None and st.pending.player == 1:
        choose(g, st.pending.options[0]["value"])
    end_turn(g)
    while st.pending is not None and st.pending.kind == "end_phase_order":
        choose(g, 0)
    assert st.pending.kind == "pick_card_in_own_discard"
    assert "M-092" in [o.get("card") for o in st.pending.options]


def test_m092_not_scheduled_when_blocked():
    g = _m092()
    st = g.state
    add_slot(g, 0, "M-001")
    restrict(g, 0, NO_MAMODO_EFFECTS)
    _discard_slot(g, [], 0, slot0(g, 0), reason="damage")
    end_turn(g)
    assert st.pending is None or st.pending.kind != "pick_card_in_own_discard"


def test_m092_ordered_with_other_end_phase_effects():
    g = _m092(b0=("M-092", "E-038"))
    st = g.state
    add_slot(g, 0, "M-001")
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    _discard_slot(g, [], 0, slot0(g, 0), reason="damage")
    end_turn(g)
    assert st.pending.kind == "end_phase_order" and st.pending.player == 0
    assert {o["card"] for o in st.pending.options} == {"M-092", "E-038"}


# ---------------------------------------------------------------- S-153

def _s153(b1=("M-001", "S-001"), win=True):
    """玩家 0(M-095)以 S-153 攻擊;win 時對手不防禦而獲勝。之後進入玩家 1 的回合。"""
    g = setup(b0=("M-095", "S-153"), b1=b1)
    st = g.state
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    if not win:
        st.battle.attack_negated = True
    pass_effects(g)
    while st.pending is not None:
        choose(g, None)
    to_opponent_turn(g)
    return g


def opponent_attack(g, page=None, slot=None):
    """玩家 1 以翻開的第一頁(放上 S-001)宣告攻擊。"""
    ps = g.state.players[1]
    if page is None:
        page = ps.open_pages()[0]
        ps.book[page - 1] = "S-001"
        ps.consumed_pages.discard(page)
    cmd = {"type": "declare_attack", "player": 1, "page": page}
    if slot is not None:
        cmd["slot_uid"] = slot.uid
    return submit(g, cmd)


def test_s153_tails_negates_and_turns_pages():
    # 相手が攻撃するとき、相手はコインを投げる。ウラなら、相手の攻撃は無効になり、相手の魔本を2枚めくる
    g = _s153()
    st = g.state
    g.rng = Rng(TAILS)
    pos, mp = st.players[1].pos, st.players[1].mp
    opponent_attack(g)
    submit(g, {"type": "battle_in_response", "player": 0, "allow": True})
    flips = [e for e in g.events if e["type"] == "coin_flipped" and e.get("source") == "S-153"]
    assert flips and flips[-1]["player"] == 1                           # 由對手擲
    assert st.players[1].pos == pos + 2 * 2
    assert st.players[1].mp == mp - g.db["S-001"].cost                  # 費用不退
    assert st.battle is None or st.battle.attack_negated


def test_s153_every_attack_flips():
    g = _s153()
    st = g.state
    add_slot(g, 1, "M-002")
    g.rng = Rng(HEADS)
    opponent_attack(g, slot=slot0(g, 1))
    submit(g, {"type": "battle_in_response", "player": 0, "allow": True})
    while st.battle is not None:
        if st.pending is not None:
            choose(g, None)
        elif st.battle.step == "defense":
            submit(g, {"type": "no_defense", "player": 0})
        else:
            submit(g, {"type": "pass", "player": st.battle.data["effect_turn"]})
    first = len([e for e in g.events if e["type"] == "coin_flipped" and e.get("source") == "S-153"])
    assert first == 1
    if st.action_player != 1:
        submit(g, {"type": "pass", "player": st.action_player})
    ps = st.players[1]
    page = ps.open_pages()[-1]
    ps.book[page - 1] = "S-001"
    ps.consumed_pages.discard(page)
    opponent_attack(g, page=page, slot=ps.slots[0])
    submit(g, {"type": "battle_in_response", "player": 0, "allow": True})
    assert len([e for e in g.events if e["type"] == "coin_flipped" and e.get("source") == "S-153"]) == 2


def test_s153_not_scheduled_when_attack_fails():
    g = _s153(win=False)
    assert not [sb for sb in g.state.standby if sb.source == "S-153"]
    assert [sb for sb in _s153().state.standby if sb.source == "S-153"]   # 對照:攻擊成功時有排定


def test_s153_not_after_next_turn():
    g = _s153()
    st = g.state
    assert [sb for sb in st.standby if sb.source == "S-153"]             # 對手的回合中待命存在
    pass_turn(g)                                                         # 對手的回合結束
    pass_turn(g)                                                         # 玩家的下一個回合結束
    assert st.turn_player == 1
    g.rng = Rng(TAILS)
    opponent_attack(g)
    submit(g, {"type": "battle_in_response", "player": 0, "allow": True})
    assert not [e for e in g.events if e["type"] == "coin_flipped" and e.get("source") == "S-153"]


def test_s153_opponent_can_reflip():
    # 擲幣者是對手:對手的 M-012 可以重擲
    g = _s153()
    st = g.state
    add_slot(g, 1, "M-012")
    g.rng = Rng(TAILS, HEADS)
    opponent_attack(g)
    submit(g, {"type": "battle_in_response", "player": 0, "allow": True})
    assert st.pending.kind == "coin_confirm" and st.pending.player == 1


def test_s153_mamodo_effect_attack():
    # 魔物效果攻擊(M-027 裝甲疊在 M-028 上)也是「攻撃」
    g = _s153(b1=("M-028",))
    st = g.state
    slot0(g, 1).stack = ["M-028", "M-027"]
    g.rng = Rng(TAILS)
    pos = st.players[1].pos
    submit(g, {"type": "declare_attack", "player": 1, "mode": "mamodo", "slot_uid": slot0(g, 1).uid})
    submit(g, {"type": "battle_in_response", "player": 0, "allow": True})
    assert [e for e in g.events if e["type"] == "coin_flipped" and e.get("source") == "S-153"]
    assert st.players[1].pos == pos + 2 * 2


# ---------------------------------------------------------------- E-011

def test_e011_chooses_mamodo_to_attach():
    # 「自分の捨て札のパートナーカード1枚を選び、場に出す」:可裝的魔物有多隻時由使用者選
    g = setup(b0=("M-001", "E-011"))
    st = g.state
    second = add_slot(g, 0, "M-001")
    st.players[0].discard.append("P-001")
    g.rng = Rng(HEADS)
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    if st.pending is not None and st.pending.kind == "pick_partner_in_discard":
        choose(g, st.pending.options[0]["value"])
    assert st.pending is not None and st.pending.kind == "pick_mamodo_for_partner"
    choose(g, second.uid)
    assert st.slot_by_uid(0, second.uid).partner == "P-001"
    assert slot0(g, 0).partner is None


def test_m092_folgore_listed_for_kanchome_on_field():
    # 對照:不選キャンチョメ,但場上有沒有搭檔的キャンチョメ(M-012)時,詢問フォルゴレ並裝在它身上
    g = _m092(b0=("M-001",), partner=None)
    st = g.state
    m092 = add_slot(g, 0, "M-092")
    kanchome = add_slot(g, 0, "M-012")
    st.players[0].discard.append("P-008")
    _discard_slot(g, [], 0, m092, reason="damage")
    end_turn(g)
    # 場上已有同名的キャンチョメ:M-092 不能放出,略過キャンチョメ的選擇,直接詢問フォルゴレ
    assert st.pending.kind == "pick_partner_in_discard"
    choose(g, next(o["value"] for o in st.pending.options if o.get("card") == "P-008"))
    assert st.slot_by_uid(0, kanchome.uid).partner == "P-008"


# ---------------------------------------------------------------- 自我對戰

SELFPLAY_BOOKS = (
    # スギナ的攻擊戰術只放 S-153(沒有傷害,有其他攻擊戰術時 NPC 不會選它)
    ("M-089", "M-092", "P-008", "M-095", "S-153", "E-032", "M-089", "Ex-033", "S-153", "E-049", "S-153",
     "M-092", "P-008", "S-153", "E-032", "S-153", "E-049", "E-032", "S-153", "Ex-033", "S-153", "E-049",
     "E-032", "S-153", "S-153", "E-049", "E-032", "S-153", "S-153", "E-049", "E-032", "S-153"),
    ("M-001", "E-032", "E-032", "M-089", "S-001", "E-049", "S-002", "E-032", "S-003", "S-001", "E-049",
     "M-002", "S-002", "S-003", "E-032", "S-001", "S-002", "S-003", "E-049", "S-004", "S-005", "S-001",
     "S-002", "E-032", "S-003", "S-004", "S-005", "S-001", "S-002", "S-003", "S-004", "S-005"),
)


@pytest.mark.slow
def test_npc_selfplay_with_batch_cards():
    import random

    from gash import npc
    from gash.engine.awaiting import awaited_player
    from gash.engine.engine import new_game
    from gash.engine.effects.primitives import schedule_standby
    from gash.engine.state import GAME_OVER
    books = [list(b) for b in SELFPLAY_BOOKS]
    assert all(len(b) == 32 for b in books)
    seen = {"replaced": 0, "revived": 0, "s153": 0}
    for seed in range(1, 7):
        g = new_game(books[0], seed=seed, decks=(books[0], books[1]))
        rngs = [random.Random(f"{seed}:{p}") for p in (0, 1)]
        armed = set()
        for _ in range(3000):
            if g.state.phase == GAME_OVER:
                break
            # NPC 不會用沒有傷害的 S-153 攻擊:玩家 0 的每個回合直接排定它的待命(等同攻擊成功),
            # 讓對手的 NPC 在待命下照常攻擊
            st = g.state
            if st.turn_player == 0 and st.turn_no not in armed and st.pending is None:
                armed.add(st.turn_no)
                schedule_standby(g, [], kind="on_attack", source="S-153", owner=0,
                                 data={"expires": "next_turn", "opponent_attack": True})
            p = awaited_player(g)
            assert npc.submit_ranked(g, p, npc.decide(g, p, "normal", rngs[p])) is not None
        assert g.state.phase == GAME_OVER
        assert [e["seq"] for e in g.events] == list(range(len(g.events)))
        seen["replaced"] += sum(1 for e in g.events if e["type"] == "mp_gain_replaced")
        seen["revived"] += sum(1 for e in g.events if e["type"] == "card_played" and e.get("from_discard")
                               and e.get("card") == "M-092")
        seen["s153"] += sum(1 for e in g.events if e["type"] == "coin_flipped" and e.get("source") == "S-153")
    assert all(seen.values()), seen


# ---------------------------------------------------------------- S-090 / E-022(比照 E-011,使用者 2026-11-28)

def test_s090_chooses_mamodo_to_attach():
    # 「自分の捨て札のパートナーカード1枚を選び、場に出す」:可裝的魔物有多隻時由使用者選
    g = setup(b0=("M-001", "S-090"))
    st = g.state
    second = add_slot(g, 0, "M-001")
    st.players[0].discard.append("P-001")
    g.rng = Rng(HEADS)
    submit(g, {"type": "use_book_card", "player": 0, "page": 2, "slot_uid": slot0(g, 0).uid})
    assert st.pending is not None and st.pending.kind == "pick_mamodo_for_partner"
    choose(g, second.uid)
    assert st.slot_by_uid(0, second.uid).partner == "P-001"
    assert slot0(g, 0).partner is None


def test_e022_chooses_mamodo_to_attach():
    # 「このターン中に捨て札になったパートナーカード1枚を選び、場に出す」:同上
    g = setup(b0=("M-001", "E-022"))
    st = g.state
    first = slot0(g, 0)
    second = add_slot(g, 0, "M-001")
    first.partner = "P-001"
    from gash.engine.effects.primitives import discard_partner
    discard_partner(g, [], 0, first, "P-001", "TEST")
    assert "P-001" in st.players[0].discarded_this_turn
    g.rng = Rng(HEADS)
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert st.pending is not None and st.pending.kind == "pick_mamodo_for_partner"
    choose(g, second.uid)
    assert st.slot_by_uid(0, second.uid).partner == "P-001"
    assert slot0(g, 0).partner is None
