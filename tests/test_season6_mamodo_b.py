"""第 6 賽季魔物第 2 批:石版魔物 M-115 / M-116 / M-117 / M-119 / M-120(card-effects「第 6 賽季的石版魔物(第 2 批)」等,
season6-mamodo-b)。依日文效果文;解讀由使用者確認(2026-12-20)。

除特別註明外,持有者是玩家 1(對手),被限制的是玩家 0(回合玩家)。"""
import inspect

import pytest

from gash.engine.cards import pending_cards
from gash.engine.effects import tree
from gash.engine.engine import _discard_slot, event_use_block, submit
from gash.engine.state import NO_MAMODO_EFFECTS
from tests.test_level2 import HEADS, TAILS, Rng
from tests.test_level3 import ability, add_slot, attack, choose, code, finish_damage, pass_effects, restrict
from tests.test_season6_mamodo_a import give_action, to_opponent_turn, use, values
from tests.test_season6_spells import resolve, run_selfplay, setup

BATCH = ("M-115", "M-116", "M-117", "M-119", "M-120")
STONES = ("Ex-056", "Ex-057")       # 另外 2 隻石版魔物:常駐效果只是追加可用的戰術


def locked(number, *mine, active=True, mp=10, coins=(), theirs=()):
    """玩家 1 場上有 number 與另外 2 隻石版魔物(active=False 時只有 1 隻);玩家 0 的魔書為 mine。"""
    g = setup(mine or ("M-001",), (number, *theirs), coins=coins, mp=mp)
    for n in STONES if active else STONES[:1]:
        add_slot(g, 1, n)
    return g


def blocked(g, category):
    return [e for e in g.events if e["type"] == "effect_blocked" and e.get("when") == category]


def pos(g, player=1):
    return g.state.players[player].pos


def test_batch_open():
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- 條件:自分の場の魔物が石版魔物3体のとき使える

def test_condition_needs_three_stone_tablets():
    g = locked("M-115", "M-001", "E-018", active=False)
    submit(g, use(g))
    assert g.state.players[1].mp == 6


def test_condition_petrified_not_counted():
    g = locked("M-115", "M-001", "E-018")
    assert event_use_block(g, 0, "E-018")[0] == "event.reduce_mp_locked"
    g.state.players[1].slots[2].petrified = True
    assert event_use_block(g, 0, "E-018") is None
    submit(g, use(g))
    assert g.state.players[1].mp == 6


def test_condition_mamodo_effects_restricted():
    # 被「魔物の効果を使えない」擋下時不生效
    g = locked("M-115", "M-001", "E-018")
    restrict(g, 1, NO_MAMODO_EFFECTS)
    submit(g, use(g))
    assert g.state.players[1].mp == 6


# ---------------------------------------------------------------- M-115 相手は自分のMPをへらす効果を使えない

def test_m115_event_rejected():
    g = locked("M-115", "M-001", "E-018")
    assert code(g, use(g)) == "event.reduce_mp_locked"
    assert (g.state.players[0].mp, g.state.players[1].mp) == (10, 10)


def test_m115_does_not_restrict_owner():
    g = locked("M-115", theirs=("E-018",))
    assert event_use_block(g, 1, "E-018") is None


def test_m115_either_or_event_only_other_option():
    # E-049:●自分と相手のMPをそれぞれ2ふやす ●自分と相手のMPをそれぞれ2へらす
    g = locked("M-115", "M-001", "E-049")
    submit(g, use(g))
    if g.state.pending is not None:
        assert values(g) == ["plus"]
        choose(g, "plus")
    assert (g.state.players[0].mp, g.state.players[1].mp) == (12, 12)


def test_m115_either_or_partner_only_other_option():
    # Ex-033:●自分のＭＰを3ふやす ●相手のＭＰを3へらす
    g = locked("M-115", "M-049")
    st = g.state
    st.players[0].slots[0].partner = "Ex-033"
    submit(g, ability(0, st.players[0].slots[0], zone="partner"))
    if st.pending is not None:
        assert values(g) == ["gain"]
        choose(g, "gain")
    assert (st.players[0].mp, st.players[1].mp) == (13, 10)


@pytest.mark.parametrize("event, opp_mp, allowed", [("E-004", 1, False), ("E-004", 0, True),
                                                    ("Ex-048", 5, False), ("Ex-048", 4, True)])
def test_m115_mp_threshold_of_note(event, opp_mp, allowed):
    # ※MPが1以上 / 5以上のとき、この効果は「MPをへらす」効果としてあつかう
    g = locked("M-115", "M-001", event)
    g.state.players[1].mp = opp_mp
    if not allowed:
        assert code(g, use(g)) == "event.reduce_mp_locked"
    else:
        submit(g, use(g))
        assert g.state.players[0].mp == (0 if event == "E-004" else 4) and g.state.players[1].mp == opp_mp


def test_m115_nonbattle_spell_rejected():
    # S-093 ポルク(非戰鬥):コインを投げてオモテなら、相手のMP3をへらす
    g = locked("M-115", "M-049", "S-093", coins=(HEADS,))
    assert code(g, use(g)) == "spell.reduce_mp_locked"
    assert g.state.players[0].mp == 10
    g = locked("M-115", "M-049", "S-093", coins=(HEADS,), active=False)
    submit(g, use(g))
    assert g.state.players[1].mp == 7


def test_m115_attack_spell_only_that_part():
    # S-133:相手のMPを3へらし、へらした数だけ自分のMPをふやす → 傷害照常,MP 都不變
    g = locked("M-115", "M-042", "S-133")
    st = g.state
    before = pos(g)
    attack(g, 2)
    mp = st.players[0].mp
    assert resolve(g)["winner"] == "attacker"
    assert pos(g) > before and st.players[0].mp == mp
    assert [(e["card"], e["by"], e["slot"]) for e in blocked(g, "reduce_mp")] == [("S-133", ["M-115"], None)]
    assert not [e for e in g.events if e["type"] == "mp_changed"
                                            and e.get("reason") == "S-133"]


def test_m115_blocked_part_not_counted_as_used():
    # E-018:直前のターンに、自分が相手のMPをへらす効果を使っているとき、へらせるMPは0 → 被擋下的 S-133 不算使用過
    g = locked("M-115", "M-042", "S-133")
    attack(g, 2)
    resolve(g)
    assert g.state.turn_no not in g.state.players[0].opp_mp_reduced_turns


def test_m115_passive_does_not_happen():
    # P-019:相手が相手自身の魔本のページを1枚もどすたびに、相手のMPを2へらす
    g = locked("M-115", "M-031")
    st = g.state
    st.players[0].slots[0].partner = "P-019"
    st.players[1].slots[0].partner = "P-018"
    st.players[1].pos = 10
    give_action(g, 1)
    submit(g, ability(1, st.players[1].slots[0], zone="partner"))
    assert pos(g) == 8 and st.players[1].mp == 10


def _present(g):
    """玩家 0 使用 E-059 後,到玩家 1 的結束階段。"""
    submit(g, use(g))
    assert g.state.players[1].mp == 11
    to_opponent_turn(g)
    g.state.players[1].mp = 8
    for _ in range(2):
        submit(g, {"type": "pass", "player": g.state.action_player})


def present_result(g):
    turned = sum(e["count"] for e in g.events if e["type"] == "pages_turned" and e.get("source") == "E-059")
    mp = [e["delta"] for e in g.events if e["type"] == "mp_changed" and e["player"] == 1 and e.get("reason") == "E-059"]
    return turned, mp


def test_m115_e059_turns_book_instead():
    # 「相手のMPを3へらせないとき(MPがへらせないとき…)」:M-115 生效中就改為翻魔書
    g = locked("M-115", "M-001", "E-059")
    _present(g)
    assert present_result(g) == (1, [1])
    g = locked("M-115", "M-001", "E-059", active=False)
    _present(g)
    assert present_result(g) == (0, [1, -3])


# ---------------------------------------------------------------- M-116 相手は自分の魔本をめくる効果(ダメージ以外)を使えない

def test_m116_event_rejected():
    g = locked("M-116", "M-001", "E-014")
    assert code(g, use(g)) == "event.turn_book_locked"


def test_m116_activated_ability_rejected():
    g = locked("M-116", "M-001")
    uma = add_slot(g, 0, "M-060")
    assert code(g, ability(0, uma)) == "ability.turn_book_locked"
    assert uma in g.state.players[0].slots
    g.state.players[1].slots[2].petrified = True
    before = pos(g)
    submit(g, ability(0, uma))
    assert pos(g) == before + 2


def test_m116_does_not_block_own_book():
    # 翻自己的魔書不受限制:E-058 コインをウラが出るまで投げ続ける…自分の魔本をめくる
    g = locked("M-116", "M-001", "E-058", coins=(TAILS,))
    assert event_use_block(g, 0, "E-058") is None
    assert event_use_block(g, 0, "E-018") is None       # 減 MP 是 M-115


def test_m116_damage_still_turns():
    g = locked("M-116", "M-001", "S-001")
    before = pos(g)
    attack(g, 2)
    resolve(g)
    assert pos(g) == before + 2


@pytest.mark.parametrize("active", [True, False])
def test_m116_attack_spell_only_that_part(active):
    # S-112:この術のダメージを「かばわれた」とき、相手の魔本を1枚めくる
    g = locked("M-116", "M-001", "S-112", active=active)
    guard = g.state.players[1].slots[1]
    before = pos(g)
    attack(g, 2)
    pass_effects(g)
    assert g.state.pending.kind == "protect"
    choose(g, guard.uid)
    finish_damage(g)
    assert guard.injured and pos(g) == before + (0 if active else 2)
    assert bool(blocked(g, "turn_book")) == active


@pytest.mark.parametrize("active", [True, False])
def test_m116_passive_does_not_happen(active):
    # P-013:相手の魔物カード1枚が捨て札になるたびに、相手の魔本を1枚めくる
    g = locked("M-116", "M-022", active=active)
    g.state.players[0].slots[0].partner = "P-013"
    victim = add_slot(g, 1, "M-004")                     # 入墓後仍有 3 隻石版魔物
    before = pos(g)
    _discard_slot(g, [], 1, victim, reason="test")
    assert pos(g) == before + (0 if active else 2)


@pytest.mark.parametrize("active", [True, False])
def test_m116_on_play_does_not_happen(active):
    # M-007:このカードが場に出たとき、相手の魔本を1枚めくる
    g = locked("M-116", "M-006", "M-007", active=active)
    before = pos(g)
    submit(g, {"type": "play_card", "player": 0, "page": 2})
    assert "M-007" in g.state.players[0].slots[0].stack
    assert pos(g) == before + (0 if active else 2)


@pytest.mark.parametrize("active", [True, False])
def test_m116_m099_does_not_flip_coin(active):
    # 含該類內容的常駐不誘發:M-099 不擲硬幣
    g = locked("M-116", "M-099", coins=(HEADS,), active=active)
    st = g.state
    st.players[1].slots[0].partner = "P-018"
    st.players[1].pos = 10
    give_action(g, 1)
    submit(g, ability(1, st.players[1].slots[0], zone="partner"))
    while st.pending is not None:
        choose(g, st.pending.options[0]["value"])
    coins = [e for e in g.events if e["type"] == "coin_flipped" and e.get("source") == "M-099"]
    assert bool(coins) != active and pos(g) == (8 if active else 14)


def test_m116_already_standing_by_resolves():
    # E-041 使用後 M-116 才生效:結束階段照常翻 1 張
    g = locked("M-116", "M-001", "S-001", "E-041", active=False)
    attack(g, 2)
    resolve(g)
    give_action(g, 0)
    submit(g, use(g, 3))
    add_slot(g, 1, STONES[1])
    before = pos(g)
    for _ in range(2):
        submit(g, {"type": "pass", "player": g.state.action_player})
    turned = [e for e in g.events if e["type"] == "pages_turned" and e.get("source") == "E-041"]
    assert [e["count"] for e in turned] == [1] and pos(g) >= before + 2


def test_m116_standby_event_rejected_while_active():
    g = locked("M-116", "M-001", "S-001", "E-041")
    attack(g, 2)
    resolve(g)
    give_action(g, 0)
    assert code(g, use(g, 3)) == "event.turn_book_locked"


@pytest.mark.parametrize("spell", ["PR-023", "PR-024"])
def test_m116_zaguruzemu_judged_when_scheduled(spell):
    g = locked("M-116", "M-001", spell, "S-001")
    attack(g, 2)
    resolve(g)
    assert not [s for s in g.state.standby if s.source == spell] and blocked(g, "turn_book")
    # 排定之後 M-116 才生效:照常翻
    g = locked("M-116", "M-001", spell, "S-001", active=False)
    attack(g, 2)
    resolve(g)
    assert [s for s in g.state.standby if s.source == spell]
    add_slot(g, 1, STONES[1])
    before = pos(g)
    attack(g, 3)
    resolve(g)
    assert pos(g) == before + 2 * 3


def _s153(active):
    g = locked("M-116", "M-095", "S-153", active=active, theirs=("S-001",))
    add_slot(g, 1, "M-001")
    attack(g, 2)
    resolve(g)
    assert [s for s in g.state.standby if s.source == "S-153"]
    return g


def _s153_opponent_attacks(g):
    st = g.state
    to_opponent_turn(g)
    g.rng = Rng(TAILS)
    ps = st.players[1]
    page = ps.open_pages()[0]
    ps.book[page - 1] = "S-001"
    ps.consumed_pages.discard(page)
    before = ps.pos
    slot = next(s for s in ps.slots if s.top == "M-001")
    submit(g, {"type": "declare_attack", "player": 1, "page": page, "slot_uid": slot.uid})
    submit(g, {"type": "battle_in_response", "player": 0, "allow": True})
    assert [e for e in g.events if e["type"] == "coin_flipped" and e.get("source") == "S-153"]
    assert st.battle is None or st.battle.attack_negated
    return ps.pos - before


def test_m116_s153_negates_but_does_not_turn():
    g = _s153(active=True)
    assert _s153_opponent_attacks(g) == 0 and blocked(g, "turn_book")


def test_m116_s153_judged_when_scheduled():
    g = _s153(active=False)
    add_slot(g, 1, STONES[1])                            # 排定後才生效
    assert _s153_opponent_attacks(g) == 2 * 2


def test_m116_does_not_block_e059():
    # E-059 已使用:結束階段改翻魔書時不受 M-116 阻擋
    g = locked("M-116", "M-001", "E-059")
    submit(g, use(g))
    to_opponent_turn(g)
    g.state.players[1].mp = 2
    for _ in range(2):
        submit(g, {"type": "pass", "player": g.state.action_player})
    assert present_result(g)[0] == 1


# ---------------------------------------------------------------- M-117 相手は相手自身の魔本をもどす効果を使えない

def test_m117_rejects_opponent_turn_back():
    g = locked("M-117", "M-030")
    st = g.state
    slot = st.players[0].slots[0]
    slot.partner = "P-018"
    st.players[0].pos = 10
    assert code(g, ability(0, slot, zone="partner")) == "ability.turn_back_locked"
    assert st.players[0].pos == 10 and slot.partner == "P-018"
    st.players[1].slots[2].petrified = True
    submit(g, ability(0, slot, zone="partner"))
    assert st.players[0].pos == 8


def test_m117_owner_can_turn_back():
    g = locked("M-117")
    st = g.state
    st.players[1].slots[0].partner = "P-018"
    st.players[1].pos = 10
    give_action(g, 1)
    submit(g, ability(1, st.players[1].slots[0], zone="partner"))
    assert st.players[1].pos == 8


# ---------------------------------------------------------------- M-119 「かばうことができない」ときでも「かばう」ことができる

@pytest.mark.parametrize("active", [True, False])
def test_m119_can_protect_from_unprotectable_attack(active):
    # S-035:オモテが2回出れば、相手は、この術のダメージを「かばう」ことができない
    g = locked("M-119", "M-005", "S-035", coins=(HEADS, HEADS), active=active)
    before = pos(g)
    attack(g, 2)
    pass_effects(g)
    if not active:
        assert g.state.pending is None and pos(g) > before
        return
    assert g.state.pending.kind == "protect" and g.state.pending.player == 1
    assert {v for v in values(g) if v is not None} == {s.uid for s in g.state.players[1].slots}


def test_m119_mamodo_that_never_protects_excluded():
    # M-051 は「かばうことができる」ときにも「かばう」ことができない;石版状態的魔物也不能
    g = locked("M-119", "M-005", "S-035", coins=(HEADS, HEADS))
    zeon = add_slot(g, 1, "M-051")
    stone = add_slot(g, 1, "Ex-058")
    stone.petrified = True
    attack(g, 2)
    pass_effects(g)
    assert g.state.pending.kind == "protect"
    assert zeon.uid not in values(g) and stone.uid not in values(g)


def test_m119_only_for_owner():
    g = setup(("M-119", "S-001"), ("M-001", "S-001"))
    for n in STONES:
        add_slot(g, 0, n)
    g.state.players[0].slots.append(g.state.players[0].slots.pop(0))
    from gash.engine.engine import _protect_anyway
    assert _protect_anyway(g, 0, g.state.players[0].slots[0])
    assert not _protect_anyway(g, 1, g.state.players[1].slots[0])


# ---------------------------------------------------------------- M-120 相手のカードの効果で、魔本からカードを場に出すことはできない

def test_m120_event_only_deploying_rejected():
    g = locked("M-120", "M-001", "E-012", "S-001", "S-001", "M-004")
    assert code(g, use(g)) == "event.condition"
    g.state.players[1].slots[2].petrified = True
    submit(g, use(g))
    assert g.state.players[0].slots[-1].top == "M-004" or g.state.pending is not None


def test_m120_stacking_from_book_rejected():
    # S-086:自分の魔本から「ウマゴン(シュドルク形態)」を「ウマゴン」の上に重ねる
    from gash.engine.cards import card_db
    form = next(n for n, c in card_db().items() if c.name_ja == "ウマゴン(シュドルク形態)" or
                c.name_ja == "ウマゴン（シュドルク形態）")
    g = locked("M-120", "M-060", "S-086", "S-001", "S-001", form)
    assert code(g, use(g)) == "spell.condition"
    g = locked("M-120", "M-060", "S-086", "S-001", "S-001", form, active=False)
    submit(g, use(g))
    if g.state.pending is not None:
        choose(g, g.state.pending.options[0]["value"])
    assert g.state.players[0].slots[0].top == form


def test_m120_other_part_still_usable():
    # E-060:●自分の魔本の好きなページから石版魔物を何枚でも選び、場に出す ●石版状態の魔物すべてを「健康状態」にする
    g = locked("M-120", "M-001", "E-060", "S-001", "S-001", "Ex-078")
    st = g.state
    stone = add_slot(g, 0, "Ex-058")
    stone.petrified = True
    submit(g, use(g))
    while st.pending is not None:
        assert "Ex-078" not in [o.get("card") for o in st.pending.options]
        labels = [o.get("value") for o in st.pending.options]
        choose(g, next(v for v in labels if v is not None))
    assert not stone.petrified and [s.top for s in st.players[0].slots] == ["M-001", "Ex-058"]


def test_m120_e060_without_petrified_rejected():
    g = locked("M-120", "M-001", "E-060", "S-001", "S-001", "Ex-078")
    assert code(g, use(g)) == "event.condition"


def test_m120_normal_deploy_allowed():
    g = locked("M-120", "M-001", "M-004")
    submit(g, {"type": "play_card", "player": 0, "page": 2})
    assert [s.top for s in g.state.players[0].slots] == ["M-001", "M-004"]


def test_m120_deploy_from_discard_allowed():
    # E-011:自分の捨て札のパートナーカード1枚を選び、場に出す
    g = locked("M-120", "M-001", "E-011", coins=(HEADS,))
    st = g.state
    st.players[0].discard.append("P-001")
    submit(g, use(g))
    while st.pending is not None:
        choose(g, st.pending.options[0]["value"])
    assert st.players[0].slots[0].partner == "P-001"


def _e027(holder):
    """玩家 0 使用 E-027,雙方場上都沒有搭檔、魔書都有 P-001;holder 有 M-120。"""
    g = setup(("M-001", "E-027", "S-001", "S-001", "P-001"), ("M-001", "S-001", "S-001", "S-001", "P-001"))
    for n in ("M-120", *STONES):
        add_slot(g, holder, n)
    submit(g, use(g))
    while g.state.pending is not None:
        choose(g, next((o["value"] for o in g.state.pending.options if o["value"] is not None), None))
    return [any(s.partner == "P-001" for s in ps.slots) for ps in g.state.players]


def test_m120_holder_e027_lets_opponent_deploy():
    # 「相手のカードの効果で」:持有者自己的 E-027 讓對手放出搭檔時不擋
    assert _e027(holder=0) == [True, True]


def test_m120_opponent_e027_only_own_deploy_blocked():
    # 對手(玩家 0)的 E-027:持有者照常放出,玩家 0 自己的部分不能放出
    assert _e027(holder=1) == [False, True]


# ---------------------------------------------------------------- 歸類:新增節點時漏掉會被抓到

PRIMITIVES = {"reduce_opponent_mp(": "reduce_mp", "mp_counter_after_reduction(": "reduce_mp",
              "turn_pages(": "turn_book", "end_phase_turn_opponent": "turn_book", "end_phase_mj12_assault": "turn_book",
              "thunder_book_flip": "turn_book"}
TURN_BACK_NODES = {"TurnPagesBack", "TurnOwnPagesBackOncePerTurn"}


def _all_nodes():
    seen = {}

    def walk(node, effect_id):
        seen.setdefault(type(node), []).append((node, effect_id))
        for child in node.children():
            walk(child, effect_id)
    for effect_id, root in tree.EFFECTS.items():
        walk(root, effect_id)
    return seen


def test_all_nodes_classified():
    wrong = []
    checked = set()
    for cls, uses in _all_nodes().items():
        source = inspect.getsource(cls)
        wanted = {c for text, c in PRIMITIVES.items() if text in source}
        if cls.__name__ in TURN_BACK_NODES:
            wanted = {"turn_back"}
        if "end_phase_present" in source:
            wanted = set()                               # E-059:可以使用(D3)
        for node, effect_id in uses:
            part = tree._restricted_part(node)
            expected = set() if getattr(node, "target", None) == "self" and wanted == {"turn_book"} else wanted
            if {part[0]} - expected if part else expected:
                wrong.append((effect_id, cls.__name__, expected, part and part[0]))
            elif part:
                checked.add(part[0])
    assert wrong == [] and checked == {"reduce_mp", "turn_book", "turn_back"}


# ---------------------------------------------------------------- 狀態檢視

def test_listed_in_active_effects():
    from gash.api.views import snapshot
    kinds = {"M-115": "reduce_mp_lock", "M-116": "turn_book_lock", "M-117": "turn_back_lock",
             "M-119": "protect_anyway", "M-120": "deploy_from_book_lock"}
    for number, kind in kinds.items():
        for active in (True, False):
            g = locked(number, active=active)
            found = [(e["kind"], e["target_player"]) for e in snapshot(g, 0)["effects"] if e["source"] == number]
            assert found == ([(kind, 1 if number == "M-119" else 0)] if active else []), (number, active)


def test_open_page_carries_lock_reason():
    from gash.api.views import snapshot
    g = locked("M-115", "M-049", "E-018", "S-093")
    text = repr(snapshot(g, 0))
    assert text.count("'effect_lock': 'reduce_mp'") >= 1
    g.state.players[1].slots[2].petrified = True
    assert "'effect_lock'" not in repr(snapshot(g, 0))


# ---------------------------------------------------------------- 自我對戰

def _pages(*cards):
    fill = ("S-001", "S-002", "S-003", "S-004", "S-005")
    return list(cards) + [fill[i % 5] for i in range(32 - len(cards))]


SELFPLAY_BOOKS = (
    _pages("M-115", "M-116", "M-117", "M-119", "M-120", "Ex-056", "E-060", "E-031", "E-012", "E-018", "E-049", "PR-023",
           "P-018", "M-001"),
    _pages("M-001", "E-014", "E-018", "E-049", "E-004", "E-059", "M-060", "M-120", "M-119", "M-116", "Ex-058", "E-060",
           "E-027", "P-001", "S-112", "E-012"),
)


@pytest.mark.slow
@pytest.mark.parametrize("levels", [("easy", "easy"), ("normal", "normal"), ("hard", "normal")])
@pytest.mark.parametrize("seed", [1, 2])
def test_npc_selfplay_with_batch_cards(levels, seed):
    run_selfplay(SELFPLAY_BOOKS, levels, seed)
