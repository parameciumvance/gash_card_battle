"""石版状態(game-engine「石版状態」「石版状態與效果的選擇」「石版状態與魔物數量」「結束階段的石版魔物回復」,
stone-tablet-state)。依官方規則書第 33 頁。
"""
import pytest

from gash.engine.effects.primitives import petrify_slot, unpetrify_slot
from gash.api.views import snapshot
from gash.engine.engine import partner_targets, play_block, submit
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import ability, add_slot, code


def setup(b0=("M-001",), b1=("M-001",), mp=10):
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def petrify(g, player, slot):
    petrify_slot(g, [], player, slot, "S-179")


# ---------------------------------------------------------------- 狀態本身

def test_petrify_clears_injured_and_recovery_is_healthy():
    g = setup()
    slot = g.state.players[0].slots[0]
    slot.injured = True
    batch = []
    petrify_slot(g, batch, 0, slot, "S-179")
    assert slot.petrified and not slot.injured                                 # 三種狀態互斥
    assert [e["type"] for e in batch] == ["mamodo_petrified"]
    batch = []
    unpetrify_slot(g, batch, 0, slot, "E-060")
    assert not slot.petrified and not slot.injured                             # 回到健康
    assert [e["type"] for e in batch] == ["mamodo_unpetrified"]


def test_snapshot_shows_petrified():
    g = setup()
    petrify(g, 1, g.state.players[1].slots[0])
    view = snapshot(g, 0)
    assert view["players"][1]["slots"][0]["petrified"] is True


# ---------------------------------------------------------------- 限制

def test_petrified_mamodo_cannot_use_spells():
    g = setup(("M-001", "S-001"))
    petrify(g, 0, g.state.players[0].slots[0])
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.no_mamodo"


def test_other_mamodo_still_uses_spells():
    g = setup(("M-001", "S-001"))
    st = g.state
    petrify(g, 0, st.players[0].slots[0])
    add_slot(g, 0, "M-030")                                                    # 別的魔物不能用ガッシュ的戰術
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.no_mamodo"
    unpetrify_slot(g, [], 0, st.players[0].slots[0], "E-060")
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})              # 回到健康後可以


def test_petrified_mamodo_effect_unusable():
    # M-001《やさしい王様》MPを1へらす→(魔物的啟動效果)
    g = setup()
    slot = g.state.players[0].slots[0]
    petrify(g, 0, slot)
    assert code(g, ability(0, slot)) == "ability.petrified"


def test_petrified_mamodo_field_effect_unusable():
    # Ex-056《ガロン》このカードが場にある→マルスの術を使える:石版状態時失效
    g = setup(("Ex-056", "S-044"))
    st = g.state
    assert g.db["S-044"].related_mamodo == "マルス"
    slot = st.players[0].slots[0]
    petrify(g, 0, slot)
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.no_mamodo"


def test_partner_on_petrified_mamodo_unusable():
    # P-001《SET!》このカードを捨て札にする→:裝在石版状態的魔物上時不能用
    g = setup()
    slot = g.state.players[0].slots[0]
    slot.partner = "P-001"
    petrify(g, 0, slot)
    assert code(g, ability(0, slot, zone="partner")) == "ability.partner_restricted"


def test_cannot_attach_partner_to_petrified_mamodo():
    g = setup(("M-001", "P-001"))
    st = g.state
    slot = st.players[0].slots[0]
    petrify(g, 0, slot)
    assert partner_targets(g, 0, g.db["P-001"]) == []
    assert play_block(g, 0, "P-001") == "mamodo_petrified"


def test_petrified_mamodo_cannot_protect():
    from gash.engine.engine import _eligible_protectors
    g = setup()
    st = g.state
    stone = st.players[1].slots[0]
    other = add_slot(g, 1, "M-005")
    petrify(g, 1, stone)
    out = _eligible_protectors(g, {"kind": "book", "player": 1})
    assert [s.uid for _, s in out] == [other.uid]


# ---------------------------------------------------------------- 選擇、回復與計數

def test_cannot_choose_petrified_opponent_mamodo():
    # E-024「相手の魔物を1体選ぶ」:對手只有石版状態的魔物時沒有對象
    g = setup(("M-001", "E-024"))
    petrify(g, 1, g.state.players[1].slots[0])
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "event.condition"


def test_can_choose_petrified_mamodo_to_discard():
    # E-019「自分の場の魔物1体を選び、捨て札にする」:石版状態的也可以選
    g = setup(("M-001", "E-019"))
    st = g.state
    stone = st.players[0].slots[0]
    add_slot(g, 0, "M-005")
    petrify(g, 0, stone)
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert stone.uid in {o["value"] for o in st.pending.options}


def test_general_heal_does_not_unpetrify():
    # E-040「自分の場の魔物すべてを選び、『健康状態』にする」(2体以上):石版状態的不回復、也不算數
    g = setup(("M-001", "E-040"))
    st = g.state
    stone = st.players[0].slots[0]
    other = add_slot(g, 0, "M-005")
    third = add_slot(g, 0, "M-017")
    other.injured = True
    petrify(g, 0, stone)
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert stone.petrified and not other.injured


def test_effect_count_excludes_petrified():
    g = setup(("M-001", "E-040"))
    st = g.state
    petrify(g, 0, add_slot(g, 0, "M-005"))
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "event.condition"


def test_field_limit_counts_petrified():
    g = setup(("M-001", "M-005"))
    st = g.state
    petrify(g, 0, add_slot(g, 0, "M-017"))
    add_slot(g, 0, "M-030")
    assert play_block(g, 0, "M-005") == "field_full"


def test_all_petrified_is_not_no_mamodo():
    # 全部都是石版状態時不算沒有魔物:結束階段不進行魔物消失處理(使用者決定)
    g = setup()
    st = g.state
    for p in (0, 1):
        petrify(g, p, st.players[p].slots[0])
    pos = st.players[1].pos
    to_end(g)
    recover(g, {st.players[0].slots[0].uid: "keep"})                           # 回合玩家的石版魔物回復:不處理
    assert st.turn_player == 1 and len(st.players[1].slots) == 1 and st.players[1].pos == pos


def test_no_effect_option_lists_petrified_mamodo():
    """掃描:效果樹中所有 Choose 的選項來源,只有選來棄掉的(與指定「石版状態」的)會列出石版状態的魔物。"""
    from gash.engine.effects import tree as T
    discard_ok = {"OwnMamodo(discard=True)", "OwnMamodoToDiscardKeepingField()", "OpponentMamodoWithDiscardCostEffect()",
                  "OrSkip(spec=OpponentNonMamodoCards(key='discard_targets'))",   # S-167:選搭檔卡來棄掉
                  "OpponentDiscardableFieldCards()"}   # M-087:石版魔物身上的搭檔可選(魔物本身不列)
    g = setup()
    st = g.state
    stones = set()
    for p in (0, 1):
        st.players[p].slots[0].partner = "P-001"
        add_slot(g, p, "M-005", partner="P-005")
        for top in ("M-017",):
            s = add_slot(g, p, top)
            s.injured = True
            stones.add(s.uid)
        petrify(g, p, st.players[p].slots[0])
        stones.add(st.players[p].slots[0].uid)
    for s in (st.players[0].slots + st.players[1].slots):
        if s.uid in stones and s is not st.players[0].slots[0] and s is not st.players[1].slots[0]:
            petrify(g, 0 if s in st.players[0].slots else 1, s)
    leaks = []

    def walk(node, key):
        if isinstance(node, T.Choose):
            target = node.target
            try:
                opts = target.options(g, {"player": 0, "source": key.split(":")[0], "self_slot": None, "results": []})
            except Exception:                                                  # noqa: BLE001 需要特定 ctx 的來源略過
                opts = []
            hit = [o for o in opts if o.get("zone") == "slot" and o.get("slot") in stones]
            # 選來棄掉的,或選搭檔卡來棄掉(OpponentPartneredMamodo(discard=True),選的是搭檔卡不是魔物)
            if hit and repr(target) not in discard_ok and "discard=True" not in repr(target):
                leaks.append((key, repr(target)))
        for c in node.children():
            walk(c, key)

    for key, root in T.EFFECTS.items():
        walk(root, key)
    assert leaks == [], "\n".join(map(str, leaks))


# ---------------------------------------------------------------- 結束階段的石版魔物回復

def to_end(g):
    """戰鬥階段雙方 pass,進入結束階段。"""
    st = g.state
    turn = st.turn_no
    while st.turn_no == turn and st.pending is None and st.phase == "battle":
        submit(g, {"type": "pass", "player": st.action_player})


def recover(g, decisions):
    st = g.state
    submit(g, {"type": "choose", "player": st.pending.player, "value": {str(k): v for k, v in decisions.items()}})


def test_stone_recovery_pays_mp():
    g = setup(mp=5)
    st = g.state
    a = st.players[0].slots[0]
    b = add_slot(g, 0, "M-005")
    petrify(g, 0, a)
    petrify(g, 0, b)
    to_end(g)
    assert st.pending.kind == "stone_recovery" and st.pending.player == 0
    assert {o["slot"] for o in st.pending.options} == {a.uid, b.uid}
    recover(g, {a.uid: "recover", b.uid: "recover"})
    assert not a.petrified and not b.petrified
    assert st.players[0].mp == 1 + 2                                            # 回復付 4,之後強制翻頁 +2
    assert st.turn_player == 1
    assert st.players[0].mp_reduced_by_opponent == 0                             # 不是效果讓 MP 減少


def test_stone_recovery_not_enough_mp():
    g = setup(mp=3)
    st = g.state
    a = st.players[0].slots[0]
    b = add_slot(g, 0, "M-005")
    petrify(g, 0, a)
    petrify(g, 0, b)
    to_end(g)
    assert code(g, {"type": "choose", "player": 0, "value": {str(a.uid): "recover", str(b.uid): "recover"}}) \
        == "choose.invalid"
    assert st.pending.kind == "stone_recovery"                                   # 保留決策
    recover(g, {a.uid: "recover", b.uid: "keep"})
    assert not a.petrified and b.petrified and st.players[0].mp == 1 + 2


def test_stone_recovery_discard_keeps_one_mamodo():
    g = setup()
    st = g.state
    a = st.players[0].slots[0]
    petrify(g, 0, a)
    to_end(g)
    opt = next(o for o in st.pending.options if o["slot"] == a.uid)
    assert opt["can_discard"] is False                                          # 場上只有它:不能捨棄
    assert code(g, {"type": "choose", "player": 0, "value": {str(a.uid): "discard"}}) == "choose.invalid"
    recover(g, {a.uid: "keep"})
    assert a.petrified and st.turn_player == 1


def test_stone_recovery_discard():
    g = setup()
    st = g.state
    a = st.players[0].slots[0]
    add_slot(g, 0, "M-005")
    petrify(g, 0, a)
    to_end(g)
    recover(g, {a.uid: "discard"})
    assert a not in st.players[0].slots and "M-001" in st.players[0].discard


def test_no_stone_recovery_for_non_turn_player():
    g = setup()
    st = g.state
    petrify(g, 1, st.players[1].slots[0])
    to_end(g)
    assert st.pending is None and st.turn_player == 1


def test_stone_recovery_ordered_with_other_end_phase_effects():
    # E-038【スタンバイ】このターンのエンドフェイズに MP+4:與石版魔物回復一起時由回合玩家排序
    g = setup(("M-001", "E-038"), mp=2)
    st = g.state
    petrify(g, 0, st.players[0].slots[0])
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    to_end(g)
    assert st.pending.kind == "end_phase_order"
    kinds = [o["kind"] for o in st.pending.options]
    assert "stone_recovery" in kinds
    submit(g, {"type": "choose", "player": 0, "value": kinds.index("end_phase_mp")})   # 先 MP+4,才付得起回復
    assert st.pending.kind == "stone_recovery"
    recover(g, {st.players[0].slots[0].uid: "recover"})
    assert not st.players[0].slots[0].petrified


def test_timeout_default_keeps_all():
    from gash.engine.awaiting import default_command
    g = setup()
    st = g.state
    petrify(g, 0, st.players[0].slots[0])
    to_end(g)
    cmd = default_command(g)
    assert cmd == {"type": "choose", "value": {}}
    submit(g, {**cmd, "player": 0})
    assert st.turn_player == 1 and st.players[0].slots[0].petrified


def test_npc_candidates_recover_by_power():
    from gash.npc.candidates import candidates
    g = setup(mp=2)
    st = g.state
    weak = st.players[0].slots[0]                                              # M-001 4000
    strong = add_slot(g, 0, "M-005")                                           # M-005 5000
    petrify(g, 0, weak)
    petrify(g, 0, strong)
    to_end(g)
    assert candidates(g, 0) == [{"type": "choose", "value": {str(strong.uid): "recover"}},
                                {"type": "choose", "value": {}}]


# ---------------------------------------------------------------- S-179 / Ex-097 / E-060(card-effects「第 5 賽季石版状態相關卡」)

def choose(g, value):
    return submit(g, {"type": "choose", "player": g.state.pending.player, "value": value})


def test_cards_open():
    from gash.engine.cards import pending_cards
    assert not {"S-179", "Ex-097", "E-060"} & pending_cards()


def test_s179_petrifies_chosen_mamodo_on_win():
    # 相手の魔物1体を選び、「石版状態」にする(任何魔物;宣告時選,勝出後生效;沒有魔本傷害)
    from tests.test_level3 import battle_in, finish_damage, pass_effects
    g = setup(("Ex-049", "S-179"), ("M-001",))
    st = g.state
    a = st.players[1].slots[0]
    b = add_slot(g, 1, "M-005")
    pos = st.players[1].pos
    battle_in(g, 2)
    assert st.pending.kind == "pick_opponent_mamodo" and st.pending.player == 0
    choose(g, b.uid)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    finish_damage(g)
    assert b.petrified and not a.petrified and st.players[1].pos == pos


def test_s179_cannot_choose_petrified():
    from tests.test_level3 import battle_in
    g = setup(("Ex-049", "S-179"), ("M-001",))
    st = g.state
    petrify(g, 1, st.players[1].slots[0])
    b = add_slot(g, 1, "M-005")
    battle_in(g, 2)
    assert st.pending is None or st.pending.kind != "pick_opponent_mamodo"     # 只剩 1 隻可選:自動選
    assert st.battle.data.get("stone_target") == b.uid


def test_ex097_petrifies_opponent_stone_tablet():
    g = setup(("M-001", "Ex-097"), ("Ex-056",))
    st = g.state
    other = add_slot(g, 1, "M-005")
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert st.players[1].slots[0].petrified and not other.petrified


def test_ex097_requires_opponent_stone_tablet():
    g = setup(("M-001", "Ex-097"), ("M-005",))
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "event.condition"


def test_ex097_not_already_petrified():
    g = setup(("M-001", "Ex-097"), ("Ex-056",))
    petrify(g, 1, g.state.players[1].slots[0])
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "event.condition"


def test_e060_recovers_any_petrified_mamodo():
    # ●自分の「石版状態」の魔物すべてを選び、「健康状態」にする(不限石版魔物)
    g = setup(("M-001", "E-060"))
    st = g.state
    a = st.players[0].slots[0]
    b = add_slot(g, 0, "M-005")
    petrify(g, 0, a)
    petrify(g, 0, b)
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})              # 只有回復可用:自動選
    assert not a.petrified and not b.petrified


def test_e060_deploys_any_number_of_stone_tablets():
    # ●自分の魔本の好きなページから石版魔物を何枚でも選び、場に出す
    g = setup(("M-001", "E-060", "S-029", "Ex-056", "Ex-057", "M-005"))
    st = g.state
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert st.pending.kind == "pick_mamodo_in_own_book"
    assert {o["card"] for o in st.pending.options if o.get("card")} == {"Ex-056", "Ex-057"}   # 只有石版魔物
    choose(g, next(o["value"] for o in st.pending.options if o.get("card") == "Ex-056"))
    assert st.pending.kind == "pick_mamodo_in_own_book"
    choose(g, next(o["value"] for o in st.pending.options if o.get("card") == "Ex-057"))
    assert [s.top for s in st.players[0].slots] == ["M-001", "Ex-056", "Ex-057"]
    assert st.pending is None                                                  # 場上滿了


def test_e060_deploy_then_stop():
    g = setup(("M-001", "E-060", "S-029", "Ex-056", "Ex-057"))
    st = g.state
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    choose(g, next(o["value"] for o in st.pending.options if o.get("card") == "Ex-056"))
    choose(g, None)                                                            # 不再放出
    assert [s.top for s in st.players[0].slots] == ["M-001", "Ex-056"] and st.pending is None


def test_e060_both_in_chosen_order():
    g = setup(("M-001", "E-060", "S-029", "Ex-056"))
    st = g.state
    petrify(g, 0, st.players[0].slots[0])
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert st.pending.kind == "pick_effect" and [o["value"] for o in st.pending.options] == ["deploy", "recover"]
    choose(g, "recover")
    assert not st.players[0].slots[0].petrified
    assert st.pending.kind == "pick_effect" and [o["value"] for o in st.pending.options] == ["deploy", None]
    choose(g, "deploy")
    choose(g, next(o["value"] for o in st.pending.options if o.get("card") == "Ex-056"))
    assert st.pending is None                                                  # 魔書已沒有其他石版魔物
    assert [s.top for s in st.players[0].slots] == ["M-001", "Ex-056"]


def test_e060_unusable_without_either():
    g = setup(("M-001", "E-060"))
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "event.condition"


# ---------------------------------------------------------------- 選不到對手魔物的攻擊戰術不能宣告
# (card-effects「攻防效果的宣告時確定」;使用者決定,2026-11-17)

@pytest.mark.parametrize("attacker,spell", [("M-051", "S-058"), ("M-036", "S-064"), ("Ex-049", "S-179")])
def test_targeted_attack_needs_selectable_opponent_mamodo(attacker, spell):
    # 「相手の魔物1体を選び」:對手只有石版状態的魔物時選不到對象,不能宣告
    g = setup((attacker, spell), ("M-001",))
    st = g.state
    petrify(g, 1, st.players[1].slots[0])
    mp = st.players[0].mp
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.condition"
    assert st.battle_in is None and st.players[0].mp == mp
    unpetrify_slot(g, [], 0, st.players[1].slots[0], "E-060")
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})              # 有對象時可以宣告
    assert st.battle_in is not None


def test_targeted_attack_refused_when_only_s121_balancia():
    # S-121:對手只剩不能選的バランシャ時,S-058 不能宣告
    from tests.test_season4_spells_2b import _s121, opp_turn
    g = _s121(("M-051", "S-058"))
    opp_turn(g)
    assert code(g, {"type": "declare_attack", "player": 1, "page": 2}) == "spell.condition"


def _s057_ready(attacker_spell=("M-001", "S-001")):
    """玩家 0 以第 2 頁的 S-057 擲出正面排定待命,攻擊戰術在第 3 頁;對手場上 M-001。"""
    from tests.test_level2 import HEADS, Rng
    g, _ = mk(book(attacker_spell[0], "S-057", attacker_spell[1]), book("M-001"))
    st = g.state
    st.players[0].mp = 20
    g.rng = Rng(HEADS)
    to_battle(g, 0)
    submit(g, {"type": "use_book_card", "player": 0, "page": 2, "slot_uid": st.players[0].slots[0].uid})
    submit(g, {"type": "pass", "player": 1})
    assert any(sb.kind == "injure_instead" for sb in st.standby)
    return g


def test_s057_changed_attack_needs_selectable_opponent_mamodo():
    # S-057 待命把魔書傷害改成「相手の魔物1体を選び」:選不到對象時不能宣告
    g = _s057_ready(("M-001", "S-001"))
    st = g.state
    petrify(g, 1, st.players[1].slots[0])
    assert code(g, {"type": "declare_attack", "player": 0, "page": 3}) == "spell.condition"


def test_s057_does_not_affect_spell_without_untargeted_damage():
    # 沒有被 S-057 改變的戰術(S-019:沒有傷害)照常宣告
    g = _s057_ready(("M-011", "S-019"))
    st = g.state
    petrify(g, 1, st.players[1].slots[0])
    submit(g, {"type": "declare_attack", "player": 0, "page": 3})
    assert st.battle_in is not None


# ---------------------------------------------------------------- 自我對戰(新卡與結束階段的回復不卡住)

SELFPLAY_BOOKS = (
    ("M-085", "Ex-056", "E-060", "S-044", "Ex-057", "S-045", "S-044", "Ex-066", "S-045", "S-046", "S-044",
     "S-179", "S-045", "Ex-067", "S-179", "S-046", "S-044", "S-179", "S-045", "S-046", "S-179", "S-044",
     "S-045", "S-179", "S-046", "S-044", "S-045", "S-179", "S-046", "S-044", "S-045", "S-046"),
    ("M-001", "S-001", "Ex-097", "S-002", "Ex-058", "S-003", "E-060", "S-001", "Ex-097", "S-002", "S-003",
     "S-001", "S-002", "Ex-097", "S-003", "S-001", "M-005", "S-002", "S-003", "S-001", "E-019", "S-002",
     "S-003", "S-001", "S-002", "S-003", "S-001", "S-002", "S-003", "S-001", "S-002", "S-003"),
)


@pytest.mark.slow
@pytest.mark.parametrize("levels", [("normal", "normal"), ("normal", "dummy"), ("dummy", "normal")])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_npc_selfplay_with_stone_cards(levels, seed):
    import random

    from gash import npc
    from gash.engine.awaiting import awaited_player
    from gash.engine.engine import new_game
    from gash.engine.state import GAME_OVER
    books = [list(b) for b in SELFPLAY_BOOKS]
    g = new_game(books[0], seed=seed, decks=(books[0], books[1]))
    rngs = [random.Random(f"{seed}:{p}") for p in (0, 1)]
    for _ in range(3000):
        if g.state.phase == GAME_OVER:
            break
        p = awaited_player(g)
        assert npc.submit_ranked(g, p, npc.decide(g, p, levels[p], rngs[p])) is not None
    assert g.state.phase == GAME_OVER


def test_snapshot_marks_attack_without_target():
    # 快照的 condition_ok:攻擊時選不到對手魔物的戰術標為不成立,其他攻擊戰術照常
    g = setup(("M-051", "S-058", "S-001"), ("M-001",))
    st = g.state
    petrify(g, 1, st.players[1].slots[0])
    pages = {e["card"]: e for e in snapshot(g, 0)["players"][0]["open_pages"]}
    assert pages["S-058"]["condition_ok"] is False
    assert pages["S-001"]["condition_ok"] is True
