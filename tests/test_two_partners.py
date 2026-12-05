"""一隻魔物裝 2 張搭檔(season6-two-partners;game-engine「裝 2 張搭檔的魔物」、card-effects「指魔物身上搭檔的效果文」、
battle-api「魔物槽的搭檔清單」)。M-131 尚未開放,測試直接把卡放進魔書與場上。

Run: python -m pytest tests/test_two_partners.py -q
"""
import pathlib
import re

from gash.api.views import snapshot
from gash.engine.effects.primitives import add_modifier, partner_discard_guarded
from gash.engine.engine import _discard_slot, partner_effects_blocked, partner_targets, submit
from gash.engine.state import DUR_TURN, MAMODO_LOCKED, EFFECTS_LOCKED, PartnerCard
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import add_slot, choose, code


def setup(b0=("M-001",), b1=("M-001",), mp=10):
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def two(g, player=0, cards=("P-008", "P-009")):
    """player 場上的 M-131,裝著 cards。"""
    s = add_slot(g, player, "M-131")
    s.partners = [PartnerCard(c) for c in cards]
    return s


def play(g, page, player=0, **extra):
    return submit(g, {"type": "play_card", "player": player, "page": page, **extra})


def cards(slot):
    return [p.card for p in slot.partners]


def use_event(g, page=2, player=0):
    return submit(g, {"type": "use_book_card", "player": player, "page": page})


def respond_pass(g):
    if g.state.pending is None and g.state.action_player == 1:
        submit(g, {"type": "pass", "player": 1})


# ---------------------------------------------------------------- 1.1 規則

def test_m131_attaches_second_partner():
    # この魔物には2枚までパートナーカードをつけられる
    g = setup(b0=("M-001", "P-008", "P-009"))
    s = two(g, cards=())
    play(g, 2, slot_uid=s.uid)
    respond_pass(g)
    play(g, 3, slot_uid=s.uid)
    assert cards(s) == ["P-008", "P-009"]


def test_m131_same_name_rejected():
    # atwiki M-131 FAQ:「大海恵」は2枚つけられない(同名のカードは同時に場に置くことはできません)
    g = setup(b0=("M-001", "P-033"))
    s = two(g, cards=("P-009",))
    assert code(g, {"type": "play_card", "player": 0, "page": 2, "slot_uid": s.uid}) == "play.same_name"
    assert cards(s) == ["P-009"]


def test_full_m131_not_partner_target():
    g = setup()
    s = two(g)
    assert s not in partner_targets(g, 0, g.db["P-033"])
    s.partners = s.partners[:1]
    assert s in partner_targets(g, 0, g.db["P-033"])            # 恵はまだついていない


def test_single_partner_mamodo_still_limited_to_one():
    # 預設上限 1:W魔物 M-124 已裝フォルゴレ,不能再裝恵
    g = setup()
    s = add_slot(g, 0, "M-124", partner="P-008")
    assert s not in partner_targets(g, 0, g.db["P-009"])


def test_each_partner_effect_used_separately():
    # P-008《もげ!》を使っても P-009 は残り、P-009 の効果は別に使える
    g = setup(b1=("M-001",))
    st = g.state
    st.players[1].slots[0].partner = "P-001"
    s = two(g)
    submit(g, {"type": "use_field_ability", "player": 0, "zone": "partner", "slot_uid": s.uid, "card": "P-008"})
    if st.pending is not None and st.pending.player == 0:
        choose(g, st.players[1].slots[0].uid)
    respond_pass(g)
    assert cards(s) == ["P-009"] and "P-008" in st.players[0].discard
    view = next(v for v in snapshot(g, 0)["players"][0]["slots"] if v["uid"] == s.uid)
    assert [p["card"] for p in view["partners"]] == ["P-009"]
    assert view["partners"][0]["ability_used"] is False


def test_m131_leaving_discards_both_partners():
    g = setup()
    st = g.state
    s = two(g)
    _discard_slot(g, [], 0, s, reason="test")
    assert {"M-131", "P-008", "P-009"} <= set(st.players[0].discard)


def test_w_place_inherits_base_partner():
    # キャンチョメ(フォルゴレつき)を捨て札にして M-131 を出す:フォルゴレを引き継ぐ
    g = setup(b0=("M-001", "M-131"))
    st = g.state
    base = add_slot(g, 0, "M-012", partner="P-008")
    play(g, 2)
    w = next(s for s in st.players[0].slots if s.top == "M-131")
    assert cards(w) == ["P-008"] and base.uid != w.uid and "M-012" in st.players[0].discard


def test_w_place_over_two_partners_owner_picks_kept():
    # M-131(2 張)を捨て札にして M-124(上限 1)を出す:両方対応するので持ち主が残す 1 枚を選ぶ(使用者確認 2026-12-05)
    g = setup(b0=("M-001", "M-124"))
    st = g.state
    g.state.players[0].slots.clear()
    two(g)
    play(g, 2)
    assert st.pending.kind == "pick_partner_to_keep" and st.pending.player == 0
    assert {o["card"] for o in st.pending.options} == {"P-008", "P-009"}
    assert code(g, {"type": "choose", "player": 0, "value": "P-001"}) == "choose.invalid"
    assert st.pending.kind == "pick_partner_to_keep"
    choose(g, "P-009")
    w = next(s for s in st.players[0].slots if s.top == "M-124")
    assert cards(w) == ["P-009"]
    assert "P-008" in st.players[0].discard and "P-009" not in st.players[0].discard


def test_e012_w_place_over_two_partners_owner_picks_kept():
    # 効果で W 魔物を出す場合も同じ:E-012 で M-131(2 枚)を捨て札にして M-124 を出す
    g = setup(b0=("M-001", "E-012", "S-029", "S-029", "M-124"))
    st = g.state
    st.players[0].slots.clear()
    two(g)
    use_event(g)
    respond_pass(g)
    if st.pending is not None and st.pending.kind != "pick_partner_to_keep":
        choose(g, 5)
    assert st.pending.kind == "pick_partner_to_keep" and st.pending.player == 0
    assert {o["card"] for o in st.pending.options} == {"P-008", "P-009"}
    assert code(g, {"type": "choose", "player": 0, "value": "P-001"}) == "choose.invalid"
    choose(g, "P-008")
    w = next(s for s in st.players[0].slots if s.top == "M-124")
    assert cards(w) == ["P-008"] and "P-009" in st.players[0].discard


def test_effect_attach_respects_room():
    # P-036:自分の魔本からパートナーを場に出す;M-131 にもう 1 枚つけられる
    g = setup(b0=("M-001", "P-009"))
    st = g.state
    gash = st.players[0].slots[0]
    gash.partner = "P-036"
    s = two(g, cards=("P-008",))
    submit(g, {"type": "use_field_ability", "player": 0, "zone": "partner", "slot_uid": gash.uid})
    while st.pending is not None and st.pending.player == 0:
        opt = next(o for o in st.pending.options if o["value"] is not None
                   and (o.get("card") == "P-009" or o.get("slot") == s.uid or o["value"] == s.uid))
        choose(g, opt["value"])
    respond_pass(g)
    assert cards(s) == ["P-008", "P-009"]


# ---------------------------------------------------------------- 1.2 效果文的解讀

def _e030_options(g):
    st = g.state
    use_event(g)
    assert st.pending.player == 0
    return {o.get("card") for o in st.pending.options if o["value"] is not None}


def test_e030_cannot_discard_m131_partners():
    # 《スター&アイドル》この魔物につけられたパートナーは、相手の効果では捨て札にならない(2 張とも)
    g = setup(b0=("M-001", "E-030"))
    st = g.state
    st.players[1].slots[0].partner = "P-001"
    s = two(g, player=1)
    use_event(g)                                                    # 選択肢は P-001 だけ
    respond_pass(g)
    assert "P-001" in st.players[1].discard and cards(s) == ["P-008", "P-009"]


def test_m131_guard_lost_when_mamodo_effects_blocked():
    # 「このカードが場にある→」も効果の使用:「魔物の効果を使えない」なら保護されない
    g = setup(b0=("M-001", "E-030"))
    s = two(g, player=1)
    assert partner_discard_guarded(g, 1, s, "P-008") and partner_discard_guarded(g, 1, s, "P-009")
    add_modifier(g, [], kind="restriction", source="E-024", owner=0, duration=DUR_TURN, target_player=1,
                 target_slot=s.uid, flag=MAMODO_LOCKED)
    assert not partner_discard_guarded(g, 1, s, "P-008")
    assert _e030_options(g) >= {"P-008", "P-009"}


def test_e030_options_per_card_when_unguarded():
    # 「パートナー1枚を選び」はカード単位:M-124 と違い 2 枚とも別々の選択肢
    g = setup(b0=("M-001", "E-030"))
    st = g.state
    s = two(g, player=1)
    add_modifier(g, [], kind="restriction", source="E-024", owner=0, duration=DUR_TURN, target_player=1,
                 target_slot=s.uid, flag=MAMODO_LOCKED)
    use_event(g)
    values = {o["value"] for o in st.pending.options if o["value"] is not None}
    assert {f"{s.uid}:P-008", f"{s.uid}:P-009"} <= values
    choose(g, f"{s.uid}:P-009")
    respond_pass(g)
    assert cards(s) == ["P-008"] and "P-009" in st.players[1].discard


def test_effects_locked_blocks_both_partners():
    # Ex-071 / P-067「その魔物につけられたパートナーの効果を使えない」:2 張とも
    g = setup()
    s = two(g)
    assert not partner_effects_blocked(g, 0, s, "P-008")
    add_modifier(g, [], kind="restriction", source="Ex-071", owner=1, duration=DUR_TURN, target_player=0,
                 target_slot=s.uid, flag=EFFECTS_LOCKED)
    assert partner_effects_blocked(g, 0, s, "P-008") and partner_effects_blocked(g, 0, s, "P-009")
    view = next(v for v in snapshot(g, 0)["players"][0]["slots"] if v["uid"] == s.uid)
    assert all(p["ability_block"] is not None for p in view["partners"])


def test_pr014_options_per_card():
    # 【ステイ】自分のパートナー1枚を選ぶ:2 張各自是選項,保護綁在選的那張
    g = setup(b0=("M-001", "PR-014"))
    st = g.state
    s = two(g)
    use_event(g)
    respond_pass(g)
    assert st.pending.kind and st.pending.player == 0
    values = {o["value"] for o in st.pending.options if o["value"] is not None}
    assert {f"{s.uid}:P-008", f"{s.uid}:P-009"} <= values
    choose(g, f"{s.uid}:P-008")
    respond_pass(g)
    guards = [m for m in st.modifiers if m.kind == "partner_guard"]
    assert [(m.target_slot, m.data.get("card")) for m in guards] == [(s.uid, "P-008")]


def test_e027_keeps_one_card_not_one_mamodo():
    # 「パートナーカードを1枚残してすべて」:M-131 の 2 枚も 1 枚ずつ数える
    g = setup(b0=("M-001", "E-027"))
    st = g.state
    st.players[1].slots[0].partner = "P-001"
    s = two(g)
    use_event(g)
    respond_pass(g)
    while st.pending is not None and st.pending.player == 1:          # 相手側(1 枚なのでそのまま)
        choose(g, st.pending.options[0]["value"])
    assert st.pending.kind == "pick_partner_to_keep" and st.pending.player == 0
    values = {o["value"] for o in st.pending.options}
    assert {f"{s.uid}:P-008", f"{s.uid}:P-009"} <= values
    choose(g, f"{s.uid}:P-009")
    assert cards(s) == ["P-009"] and "P-008" in st.players[0].discard


# ---------------------------------------------------------------- 1.3 API

def test_snapshot_partner_list():
    g = setup()
    s = two(g)
    mine = next(v for v in snapshot(g, 0)["players"][0]["slots"] if v["uid"] == s.uid)
    theirs = next(v for v in snapshot(g, 1)["players"][0]["slots"] if v["uid"] == s.uid)
    assert [p["card"] for p in mine["partners"]] == ["P-008", "P-009"]
    for p in mine["partners"]:
        assert {"card", "owner", "ability", "ability_used", "action_discard", "ability_block"} <= set(p)
    for p in theirs["partners"]:
        assert "ability_block" not in p
    for key in ("partner", "partner_owner", "partner_ability", "partner_ability_block",
                "partner_ability_used", "partner_action_discard"):
        assert key not in mine


def test_command_without_card_ambiguous_with_two():
    g = setup()
    s = two(g)
    base = {"type": "use_field_ability", "player": 0, "zone": "partner", "slot_uid": s.uid}
    assert code(g, base) == "ability.partner_ambiguous"
    assert code(g, {**base, "card": "P-001"}) == "ability.target"
    assert code(g, {"type": "use_action_effect", "player": 0, "zone": "partner",
                    "slot_uid": s.uid}) == "action_effect.partner_ambiguous"
    assert cards(s) == ["P-008", "P-009"] and g.state.pending is None


def test_command_card_optional_with_one():
    g = setup(b1=("M-001",))
    st = g.state
    st.players[1].slots[0].partner = "P-001"
    s = add_slot(g, 0, "M-012", partner="P-008")
    submit(g, {"type": "use_field_ability", "player": 0, "zone": "partner", "slot_uid": s.uid})
    assert "P-008" in st.players[0].discard


# ---------------------------------------------------------------- 1.4 掃描

def test_src_does_not_use_single_partner_attributes():
    # design 1:src 只用 partners 清單,相容屬性只給測試(避免只看第 1 張而忽略第 2 張)
    root = pathlib.Path(__file__).resolve().parents[1] / "src"
    bad = []
    for f in root.rglob("*.py"):
        if f.name == "state.py":
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\.partner(_owner)?\b(?!s|_)", line):
                bad.append(f"{f.relative_to(root)}:{i}: {line.strip()}")
    assert bad == []


# ---------------------------------------------------------------- 1.5 NPC

def test_npc_candidates_cover_both_partners():
    from gash.npc.candidates import candidates
    g = setup(b1=("M-001",))
    g.state.players[1].slots[0].partner = "P-001"
    s = two(g)
    picked = {c.get("card") for c in candidates(g, 0)
              if c.get("zone") == "partner" and c.get("slot_uid") == s.uid}
    assert {"P-008", "P-009"} <= picked
