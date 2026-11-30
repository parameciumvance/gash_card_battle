"""第 5 賽季戰術第 2 批(card-effects「第 5 賽季的戰術(第 2 批)」「逐隻擲幣傷害對手魔物的戰術」
「依正面數棄掉對手魔物以外的卡」「保護需付 MP 的攻擊」「不能保護時仍可保護魔書與コルル」,season5-spells-2)。
依日文效果文;解讀由使用者確認(2026-11-22)。
"""
import pytest

from gash.engine.cards import pending_cards
from gash.engine.effects.primitives import add_modifier, petrify_slot
from gash.engine.engine import submit
from gash.engine.state import DUR_TURN, FieldCard
from tests.test_level2 import HEADS, TAILS, Rng, book, mk, to_battle
from tests.test_level3 import ability, add_slot, battle_in, choose, code, finish_damage, no_protect, pass_effects

BATCH = ("S-155", "S-165", "S-166", "S-167", "S-168", "S-171", "S-172", "S-173")


def setup(att, deff=("M-001",), coins=(), mp=10):
    """玩家 0 的魔書 att(第 1 頁為場上魔物)、玩家 1 的魔書 deff;雙方 MP mp,進入玩家 0 的戰鬥階段。"""
    g, _ = mk(book(*att), book(*deff))
    st = g.state
    g.rng = Rng(*coins)
    st.players[0].mp, st.players[1].mp = mp, mp
    to_battle(g, 0)
    return g


def showdown(g):
    return [e for e in g.events if e["type"] == "showdown"][-1]


def book_damage(g, pos_before, player=1):
    return (g.state.players[player].pos - pos_before) // 2


def coins_of(g, source):
    return [e for e in g.events if e["type"] == "coin_flipped" and e.get("source") == source]


def use(g, page, player=0):
    """使用魔書的非戰鬥戰術,對手 pass(回應機會)。"""
    submit(g, {"type": "use_book_card", "player": player, "page": page})
    if g.state.pending is None and g.state.action_player != player:
        submit(g, {"type": "pass", "player": 1 - player})


def mamodo_attack(g, slot, player=0):
    submit(g, {"type": "declare_attack", "player": player, "mode": "mamodo", "slot_uid": slot.uid})
    submit(g, {"type": "battle_in_response", "player": 1 - player, "allow": True})


def test_batch_open():
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- S-173

@pytest.mark.parametrize("partners, damage", [(0, 0), (2, 2)])
def test_s173_damage_is_partner_count_in_opponent_discard(partners, damage):
    # この術のダメージは、相手の捨て札のパートナーカードの数×1になる
    g = setup(("M-022", "S-173"))
    st = g.state
    st.players[1].discard += ["P-001"] * partners + ["S-001", "M-002"]       # 搭檔以外的不算
    st.players[0].discard += ["P-002"]                                        # 自己的棄牌區不算
    pos = st.players[1].pos
    battle_in(g, 2)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert showdown(g)["winner"] == "attacker" and book_damage(g, pos) == damage


# ---------------------------------------------------------------- S-165 / S-171

@pytest.mark.parametrize("mamodo, spell, damage", [("Ex-032", "S-165", 2), ("Ex-031", "S-171", 1)])
def test_granted_attack(mamodo, spell, damage):
    # 自分の「キッド」/「パティ」は、以下の「魔物の効果」を持つ。●使用を宣言する→合計魔力6000で攻撃
    g = setup((mamodo, spell))
    st = g.state
    use(g, 2)
    pos, mp = st.players[1].pos, st.players[0].mp
    slot = st.players[0].slots[0]
    mamodo_attack(g, slot)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert showdown(g)["attacker_total"] == 6000 and book_damage(g, pos) == damage and st.players[0].mp == mp
    assert code(g, {"type": "declare_attack", "player": 0, "mode": "mamodo", "slot_uid": slot.uid}) == "attack.used"


def test_granted_attack_requires_spell():
    g = setup(("Ex-032", "S-001"))
    assert code(g, {"type": "declare_attack", "player": 0, "mode": "mamodo",
                    "slot_uid": g.state.players[0].slots[0].uid}) == "attack.no_mamodo_attack"


def test_granted_attack_no_defense():
    # 攻撃のみ(【バトル攻撃】):對手回合不能以它防禦
    g = setup(("Ex-032", "S-165"), ("M-001", "S-001"))
    st = g.state
    use(g, 2)
    while st.turn_player == 0:
        submit(g, {"type": "pass", "player": st.action_player})
    to_battle(g, 1)
    battle_in(g, 2, player=1)
    assert code(g, {"type": "declare_defense", "player": 0, "mode": "mamodo",
                    "slot_uid": st.players[0].slots[0].uid}) == "defense.no_mamodo_defense"


def test_granted_attack_independent_of_own_effect():
    # 使用次數與魔物本身的效果分開:先用キッド的《本当?》,之後仍可用《巨大な腕》攻擊
    g = setup(("Ex-032", "S-165", "Ex-037"))
    st = g.state
    use(g, 2)
    kid = st.players[0].slots[0]
    submit(g, ability(0, kid))
    while st.pending is not None:
        choose(g, st.pending.options[0]["value"])
    if st.action_player != 0:
        submit(g, {"type": "pass", "player": 1})
    assert kid.partner == "Ex-037"
    mamodo_attack(g, kid)
    assert st.battle is not None and st.battle.data.get("attack_fixed_power") == 6000


def test_granted_attack_for_later_deployed_and_not_others():
    g = setup(("Ex-032", "S-165"))
    st = g.state
    use(g, 2)
    other = add_slot(g, 0, "M-078")                                          # 期間中上場的キッド
    gash = add_slot(g, 0, "M-001")
    assert code(g, {"type": "declare_attack", "player": 0, "mode": "mamodo",
                    "slot_uid": gash.uid}) == "attack.no_mamodo_attack"
    mamodo_attack(g, other)
    assert st.battle is not None and st.battle.data.get("attack_fixed_power") == 6000


# ---------------------------------------------------------------- S-166 / S-168

def _two_targets(g):
    st = g.state
    return st.players[1].slots[0], add_slot(g, 1, "M-002")


@pytest.mark.parametrize("first, coins, a_hit, b_hit", [
    ("a", (HEADS, TAILS), True, False), ("b", (HEADS, TAILS), False, True), ("a", (TAILS, HEADS), False, True),
])
def test_s166_coin_per_mamodo(first, coins, a_hit, b_hit):
    # 相手の魔物1体を選ぶ。コインを投げてオモテなら、その魔物にダメージ。これを相手の魔物すべてについておこなう
    g = setup(("Ex-032", "S-166"), coins=coins)
    st = g.state
    a, b = _two_targets(g)
    pos = st.players[1].pos
    battle_in(g, 2)
    assert st.pending.kind == "pick_opponent_mamodo" and st.pending.player == 0
    assert {o["value"] for o in st.pending.options} == {a.uid, b.uid}
    choose(g, a.uid if first == "a" else b.uid)                              # 剩 1 隻時自動選
    assert len(coins_of(g, "S-166")) == 2 and st.pending is None
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert showdown(g)["winner"] == "attacker"
    assert a.injured is a_hit and b.injured is b_hit and book_damage(g, pos) == 0


def test_s166_invalid_choice_keeps_pending():
    g = setup(("Ex-032", "S-166"), coins=(HEADS, HEADS))
    st = g.state
    _two_targets(g)
    battle_in(g, 2)
    assert code(g, {"type": "choose", "player": 0, "value": 9999}) == "choose.invalid"
    assert st.pending.kind == "pick_opponent_mamodo"
    assert code(g, {"type": "choose", "player": 1, "value": st.players[1].slots[0].uid}) != ""
    assert st.pending.kind == "pick_opponent_mamodo"


def test_s166_needs_selectable_opponent_mamodo():
    g = setup(("Ex-032", "S-166"))
    st = g.state
    petrify_slot(g, [], 1, st.players[1].slots[0], "S-179")
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.condition"


def test_s166_skips_petrified():
    g = setup(("Ex-032", "S-166"), coins=(HEADS,))
    st = g.state
    a, b = _two_targets(g)
    petrify_slot(g, [], 1, a, "S-179")
    battle_in(g, 2)
    assert st.pending is None and len(coins_of(g, "S-166")) == 1
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert b.injured and not a.injured


def test_s168_book_first_then_mamodo():
    # 次の効果の両方を、この順で使う。●相手の魔本にダメージ。●相手の魔物1体を選ぶ。コインを投げて…
    g = setup(("Ex-032", "S-168"), coins=(HEADS, HEADS))
    st = g.state
    a, b = _two_targets(g)
    pos = st.players[1].pos
    battle_in(g, 2)
    choose(g, a.uid)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    assert st.pending.kind == "protect" and st.pending.info["damage"]["kind"] == "book"   # 先魔書,不詢問順序
    choose(g, None)
    assert book_damage(g, pos) == 2
    assert st.pending.kind == "damage_order"                                 # 魔物傷害之間由受方決定順序
    finish_damage(g)
    assert a.injured and b.injured


def test_s168_declarable_without_selectable_mamodo():
    g = setup(("Ex-032", "S-168"))
    st = g.state
    petrify_slot(g, [], 1, st.players[1].slots[0], "S-179")
    pos = st.players[1].pos
    battle_in(g, 2)
    assert st.pending is None and not coins_of(g, "S-168")
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert book_damage(g, pos) == 2


# ---------------------------------------------------------------- S-167

def _s167(coins):
    g = setup(("Ex-032", "S-167"), coins=coins)
    st = g.state
    a = st.players[1].slots[0]
    a.partner = "P-001"
    guarded = add_slot(g, 1, "M-049", partner="P-002")                       # 相手の効果では捨て札にならない
    mj = FieldCard(uid=st.next_uid(), card="MJ-002")
    st.players[1].field_cards.append(mj)
    return g, a, guarded, mj


def test_s167_discard_up_to_heads():
    # コインを3回投げる。オモテの数×1枚まで、相手の魔物以外のカードを選び、捨て札にする
    g, a, guarded, mj = _s167((HEADS, HEADS, TAILS))
    st = g.state
    pos = st.players[1].pos
    battle_in(g, 2)
    assert len(coins_of(g, "S-167")) == 3
    assert st.pending.kind == "pick_opponent_non_mamodo_card" and st.pending.player == 0
    values = {o["value"] for o in st.pending.options}
    assert values == {a.uid, mj.uid, None} and guarded.uid not in values
    choose(g, a.uid)
    assert {o["value"] for o in st.pending.options} == {mj.uid, None}
    choose(g, mj.uid)
    assert st.pending is None                                                # 已選滿正面數
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert showdown(g)["winner"] == "attacker" and book_damage(g, pos) == 0
    assert a.partner is None and not st.players[1].field_cards and guarded.partner == "P-002"
    assert {"P-001", "MJ-002"} <= set(st.players[1].discard)


def test_s167_may_pick_fewer():
    g, a, guarded, mj = _s167((HEADS, HEADS, HEADS))
    st = g.state
    battle_in(g, 2)
    choose(g, mj.uid)
    choose(g, None)
    assert st.pending is None
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert a.partner == "P-001" and not st.players[1].field_cards


def test_s167_no_heads_no_choice():
    g, a, guarded, mj = _s167((TAILS, TAILS, TAILS))
    st = g.state
    battle_in(g, 2)
    assert st.pending is None
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert a.partner == "P-001" and st.players[1].field_cards == [mj]


def test_s167_nothing_when_defender_wins():
    g = setup(("Ex-032", "S-167"), ("M-050", "S-022"), coins=(HEADS, HEADS, HEADS))
    st = g.state
    st.players[1].slots[0].partner = "P-001"
    battle_in(g, 2)
    choose(g, st.players[1].slots[0].uid)
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    pass_effects(g)
    finish_damage(g)
    assert showdown(g)["winner"] == "defender" and st.players[1].slots[0].partner == "P-001"


# ---------------------------------------------------------------- S-172

def _s172(def_mp):
    g = setup(("Ex-031", "S-172"))
    st = g.state
    st.players[1].mp = def_mp
    protector = add_slot(g, 1, "M-002")
    battle_in(g, 2)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    return g, protector


def test_s172_protect_costs_mp_3():
    # 相手は、相手自身のMPを3へらさなければ、このダメージを「かばう」ことができない
    g, protector = _s172(4)
    st = g.state
    pos = st.players[1].pos
    assert st.pending.kind == "protect" and st.pending.info["damage"]["protect_mp_cost"] == 3
    choose(g, protector.uid)
    assert st.players[1].mp == 1 and protector.injured and book_damage(g, pos) == 0
    assert st.players[1].mp_reduced_by_opponent == 0                         # 代價,不是效果讓 MP 減少


def test_s172_no_protect_without_mp():
    g = setup(("Ex-031", "S-172"))
    st = g.state
    st.players[1].mp = 2
    protector = add_slot(g, 1, "M-002")
    pos = st.players[1].pos
    battle_in(g, 2)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    assert st.pending is None and st.battle is None
    assert st.players[1].mp == 2 and not protector.injured and book_damage(g, pos) == 3


def test_s172_cost_not_blocked_by_mp_guard():
    # 代價不受「相手の効果によって自分のMPがへることはない」(P-021)影響
    g = setup(("Ex-031", "S-172"))
    st = g.state
    st.players[1].mp = 5
    protector = add_slot(g, 1, "M-002")
    add_modifier(g, [], kind="mp_guard", source="P-021", owner=1, duration=DUR_TURN, target_player=1)
    battle_in(g, 2)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    choose(g, protector.uid)
    assert st.players[1].mp == 2 and protector.injured


@pytest.mark.parametrize("def_mp", [5, 0])
def test_s172_protect_anyway_needs_no_mp(def_mp):
    # 使用者 2026-11-22:「かばうことができない」ときにも「かばう」ことができる(E-031)時,不付 MP 也能保護
    g = setup(("Ex-031", "S-172"))
    st = g.state
    st.players[1].mp = def_mp
    protector = add_slot(g, 1, "M-002")
    add_modifier(g, [], kind="protect_anyway", source="E-031", owner=1, duration=DUR_TURN, target_player=1)
    pos = st.players[1].pos
    battle_in(g, 2)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    assert st.pending.kind == "protect"
    assert "protect_mp_cost" not in st.pending.info["damage"]
    choose(g, protector.uid)
    assert st.players[1].mp == def_mp and protector.injured and book_damage(g, pos) == 0


def test_s172_cost_only_for_protectors_without_exemption():
    # M-042 只讓指定的魔物在不能保護時保護:那隻免付,其他魔物仍要付 MP 3
    g = setup(("Ex-031", "S-172"))
    st = g.state
    st.players[1].mp = 5
    free = add_slot(g, 1, "M-042")
    paid = add_slot(g, 1, "M-002")
    add_modifier(g, [], kind="protect_anyway", source="M-042", owner=1, duration=DUR_TURN, target_player=1,
                 target_slot=free.uid)
    battle_in(g, 2)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    costs = {o["value"]: o.get("mp_cost", 0) for o in st.pending.options if o["value"] is not None}
    assert costs == {st.players[1].slots[0].uid: 3, free.uid: 0, paid.uid: 3}
    choose(g, paid.uid)
    assert st.players[1].mp == 2


def test_s172_is_protect_restriction():
    # 使用者 2026-11-22:可付代價解除的「かばうことができない」限制(E-045 等的對象)
    from gash.engine.effects.tree import restriction_kinds
    assert restriction_kinds("S-172") == {"protect"}


def test_s172_no_cost_when_used_for_defense():
    g = setup(("M-001", "S-001"), ("Ex-031", "S-172"))
    st = g.state
    battle_in(g, 2)
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    assert "protect_mp_cost" not in st.battle.data


def test_s172_no_protect_option_keeps_mp():
    g, protector = _s172(5)
    st = g.state
    pos = st.players[1].pos
    no_protect(g)
    assert st.players[1].mp == 5 and book_damage(g, pos) == 3


# ---------------------------------------------------------------- S-155

def _s155(defend=True, extra=("M-001",)):
    """玩家 0 以 S-035(2 次正面:相手はかばうことができない)攻擊;玩家 1 的コルル以 S-155 防禦(或不防禦)。"""
    g = setup(("M-033", "S-035"), ("M-009", "S-155"), coins=(HEADS, HEADS))
    st = g.state
    others = [add_slot(g, 1, n) for n in extra]
    battle_in(g, 2)
    if defend:
        submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    else:
        submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    return g, st.players[1].slots[0], others


def test_s155_protect_even_when_forbidden():
    # 「かばうことができない」ときにも、自分の魔本…へのダメージを、自分の場の他の魔物で「かばう」ことができる
    g, korulu, (other,) = _s155()
    st = g.state
    assert showdown(g)["winner"] == "attacker"                               # 勝敗にかかわらず
    assert st.pending.kind == "protect"
    assert {o["value"] for o in st.pending.options} == {None, other.uid}     # コルル自身は「他の魔物」でない
    pos = st.players[1].pos
    choose(g, other.uid)
    assert other.injured and book_damage(g, pos) == 0


def test_s155_without_defense_cannot_protect():
    g, korulu, (other,) = _s155(defend=False)
    st = g.state
    assert st.pending is None and not other.injured


def test_s155_cannot_protect_with_m051():
    g, korulu, (zeon,) = _s155(extra=("M-051",))
    assert g.state.pending is None


def test_s155_protects_korulu_damage():
    # 自分の「コルル」へのダメージも:E-013(相手はかばうことができない)後,S-166 傷害コルル
    g = setup(("Ex-032", "S-166", "E-013"), ("M-009", "S-155"), coins=(HEADS, TAILS))
    st = g.state
    korulu = st.players[1].slots[0]
    other = add_slot(g, 1, "M-001")
    use(g, 3)
    battle_in(g, 2)
    choose(g, korulu.uid)
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    pass_effects(g)
    assert showdown(g)["winner"] == "attacker"
    assert st.pending.kind == "protect" and st.pending.info["damage"]["slot"] == korulu.uid
    assert {o["value"] for o in st.pending.options} == {None, other.uid}
    choose(g, other.uid)
    assert other.injured and not korulu.injured


def test_s155_only_book_and_korulu():
    # 對象以外的魔物受到的傷害仍不能保護
    g = setup(("Ex-032", "S-166", "E-013"), ("M-009", "S-155"), coins=(HEADS, TAILS))
    st = g.state
    korulu = st.players[1].slots[0]
    other = add_slot(g, 1, "M-001")
    use(g, 3)
    battle_in(g, 2)
    choose(g, other.uid)
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    pass_effects(g)
    assert st.pending is None and other.injured and not korulu.injured


# ---------------------------------------------------------------- 自我對戰

SELFPLAY_BOOKS = (
    ("Ex-032", "S-165", "S-166", "S-167", "S-168", "M-078", "S-001", "Ex-031", "S-171", "S-172", "M-009",
     "S-155", "M-022", "S-173", "S-001", "S-002", "S-003", "S-005", "P-001", "S-166", "S-167", "S-172",
     "S-155", "S-173", "S-002", "S-003", "S-001", "S-002", "S-003", "S-004", "S-005", "S-022"),
    ("M-009", "S-155", "S-155", "Ex-031", "S-171", "S-172", "Ex-032", "S-165", "S-166", "S-168", "M-022",
     "S-173", "P-002", "M-001", "S-001", "S-002", "S-003", "S-004", "S-005", "S-022", "S-167", "S-168",
     "S-171", "S-001", "S-002", "S-003", "S-001", "S-002", "S-003", "S-004", "S-005", "P-001"),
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
