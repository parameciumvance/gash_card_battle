"""W 魔物的規則(season5-w-mamodo-rules;game-engine「W魔物的放出」等,官方規則書第 36 頁)。

4 張 W 魔物卡尚未開放,測試直接把卡放進魔書與場上。"""
import pytest

from gash.engine.engine import IllegalCommand, submit
from gash.engine.state import DUR_TURN
from tests.test_level2 import book, mk, to_battle
from tests.test_level3 import add_slot, choose, code


def setup(b0=("M-001",), b1=("M-001",), mp=10):
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def play(g, page=2, player=0, **extra):
    return submit(g, {"type": "play_card", "player": player, "page": page, **extra})


def tops(g, player=0):
    return [s.top for s in g.state.players[player].slots]


# ---------------------------------------------------------------- 放出

def test_place_discarding_base_inherits_partner_not_state():
    # 片方の魔物を捨て札にしてW魔物を出せる;パートナーは引き継がれ、状態は引き継がれない
    g = setup(b0=("M-001", "M-103"))
    st = g.state
    base = st.players[0].slots[0]
    base.partner, base.injured = "P-001", True
    play(g)
    assert "M-001" in st.players[0].discard
    w = next(s for s in st.players[0].slots if s.top == "M-103")
    assert w.partner == "P-001" and not w.injured and w.uid != base.uid
    assert "P-001" not in st.players[0].discard


def test_petrified_base_allowed():
    g = setup(b0=("M-001", "M-103"))
    st = g.state
    st.players[0].slots[0].petrified = True
    play(g)
    w = next(s for s in st.players[0].slots if s.top == "M-103")
    assert not w.petrified and "M-001" in st.players[0].discard and len(st.players[0].slots) == 1


def test_rejected_when_both_names_on_field():
    g = setup(b0=("M-001", "M-103"))
    add_slot(g, 0, "M-012")                                              # キャンチョメ
    assert code(g, {"type": "play_card", "player": 0, "page": 2}).startswith("play.")
    assert "M-103" not in tops(g)


def test_rejected_without_base():
    g = setup(b0=("M-045", "M-103"))                                     # ウマゴンだけ
    assert code(g, {"type": "play_card", "player": 0, "page": 2}) == "play.no_base"


def test_same_name_blocked_while_w_on_field():
    g = setup(b0=("M-045", "M-001"))
    add_slot(g, 0, "M-103")
    assert code(g, {"type": "play_card", "player": 0, "page": 2}) == "play.same_name"


def test_w_to_w_swap_discards_mismatched_partner():
    # 「ガッシュ・ベル＆ブラゴ」についている「シェリー」は、入れ替える際に捨て札になる(atwiki pages/2078)
    g = setup(b0=("M-045", "M-103"))
    st = g.state
    pr015 = add_slot(g, 0, "PR-015", partner="P-003")
    play(g)
    assert "PR-015" in st.players[0].discard and "P-003" in st.players[0].discard
    w = next(s for s in st.players[0].slots if s.top == "M-103")
    assert w.partner is None and pr015 not in st.players[0].slots


def test_modifiers_on_base_not_inherited():
    from gash.engine.effects.primitives import add_power
    from gash.engine.engine import slot_power
    g = setup(b0=("M-001", "M-103"))
    st = g.state
    base = st.players[0].slots[0]
    add_power(g, [], source="TEST", owner=0, target_player=0, target_slot=base.uid, amount=2000, duration=DUR_TURN)
    play(g)
    w = next(s for s in st.players[0].slots if s.top == "M-103")
    assert slot_power(g, 0, w) == g.db["M-103"].power_base


def test_p048_blocks_placing():
    # P-048「相手は、相手自身の場の魔物を捨て札にできない」:放出時的棄掉也擋下
    g = setup(b0=("M-001", "M-103"), b1=("M-031",))
    g.state.players[1].slots[0].partner = "P-048"
    assert code(g, {"type": "play_card", "player": 0, "page": 2}) == "play.own_discard_blocked"


def test_e012_places_w_with_base_only():
    # E-012「自分の魔本の好きなページから魔物カードを1枚選び、場に出す」:W 魔物要有底
    from gash.engine.effects.tree import DeployableMamodoInOwnBook
    g = setup(b0=("M-001", "E-012", "S-029", "S-029", "M-103"))
    st = g.state
    assert 5 in [o["value"] for o in DeployableMamodoInOwnBook._targets(g, 0)]
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    if st.pending is not None:
        choose(g, 5)
    assert "M-103" in tops(g) and "M-001" in st.players[0].discard


def test_e012_lists_no_w_without_base():
    from gash.engine.effects.tree import DeployableMamodoInOwnBook
    g = setup(b0=("M-045", "E-012", "S-029", "S-029", "M-103", "M-002"))
    values = [o["value"] for o in DeployableMamodoInOwnBook._targets(g, 0)]
    assert 5 not in values and 6 in values


def test_e012_w_listed_when_field_full():
    # 場上已滿也能放出 W 魔物(底會被棄掉)
    from gash.engine.effects.tree import DeployableMamodoInOwnBook
    g = setup(b0=("M-001", "E-012", "S-029", "S-029", "M-103", "M-004"))
    add_slot(g, 0, "M-045")
    add_slot(g, 0, "M-031")
    values = [o["value"] for o in DeployableMamodoInOwnBook._targets(g, 0)]
    assert 5 in values and 6 not in values


def test_m092_base_triggers_discard_effect():
    # W魔物を出す際の「捨て札にする」処理でも M-092 の発動条件は満たせる(atwiki M-092 卡頁)
    g = setup(b0=("M-012", "M-103"))
    st = g.state
    st.players[0].slots[0].stack = ["M-092"]
    play(g)
    assert [sb for sb in st.standby if sb.source == "M-092" and sb.kind == "end_phase_tree"]


# ---------------------------------------------------------------- 視為兩隻魔物

@pytest.mark.parametrize("spell", ["S-001", "Ex-038"])                  # ガッシュ・ベル / キャンチョメ の術
def test_both_spells_usable(spell):
    g = setup(b0=("M-045", spell))
    st = g.state
    st.players[0].slots[0].stack = ["M-103"]
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})
    assert st.battle_in is not None


def test_only_one_partner():
    g = setup(b0=("M-045", "P-008"))
    st = g.state
    st.players[0].slots[0].stack = ["M-103"]
    st.players[0].slots[0].partner = "P-001"
    assert code(g, {"type": "play_card", "player": 0, "page": 2}) == "play.partner_exists"


def test_either_partner_attachable():
    g = setup(b0=("M-045", "P-008"))
    st = g.state
    st.players[0].slots[0].stack = ["M-103"]
    play(g)
    assert st.players[0].slots[0].partner == "P-008"


def test_counts_as_one():
    g = setup(b0=("M-045", "M-004"))
    st = g.state
    st.players[0].slots[0].stack = ["M-103"]
    add_slot(g, 0, "M-012")
    add_slot(g, 0, "M-031")
    assert code(g, {"type": "play_card", "player": 0, "page": 2}) == "play.field_full"


# ---------------------------------------------------------------- 以哪一方行動

def _showdown_items(g, spell):
    g2 = setup(b0=("M-045", spell))
    st = g2.state
    slot = st.players[0].slots[0]
    slot.stack, slot.partner = ["M-105"], "Ex-036"
    submit(g2, {"type": "declare_attack", "player": 0, "page": 2})
    submit(g2, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g2, {"type": "no_defense", "player": 1})
    while st.battle is not None and st.pending is None:
        submit(g2, {"type": "pass", "player": st.battle.data["effect_turn"]})
    show = [e for e in g2.events if e["type"] == "showdown"][-1]
    return [i.get("source") for i in show["attacker_breakdown"]]


def test_partner_effect_only_for_its_mamodo_spells():
    # リィエン(Ex-036)「自分が『ウォンレイ』で攻撃や防御するとき、そのバトルの合計魔力を+2000」:
    # W 魔物以ガッシュ・ベル的戰術攻擊時不是「ウォンレイで攻撃」
    assert "Ex-036" not in _showdown_items(None, "S-001")
    assert "Ex-036" in _showdown_items(None, "S-159")


# ---------------------------------------------------------------- 自我對戰

SELFPLAY_BOOKS = (
    # W 魔物與它們的底(ガッシュ・ベル、キャンチョメ、ウマゴン、ウォンレイ、ブラゴ)、搭檔與兩方的戰術
    ("M-001", "M-103", "P-001", "S-001", "M-012", "M-104", "P-008", "Ex-038", "M-105", "S-159", "PR-015",
     "M-103", "S-002", "Ex-036", "S-001", "M-104", "S-002", "M-105", "Ex-038", "PR-015", "S-001", "S-159",
     "S-002", "S-001", "Ex-038", "S-159", "S-002", "S-001", "M-045", "S-002", "S-001", "S-002"),
    ("M-001", "S-001", "S-002", "M-002", "S-001", "S-002", "S-003", "S-001", "S-002", "S-003", "M-004",
     "S-001", "S-002", "S-003", "S-004", "S-005", "S-001", "S-002", "S-003", "S-004", "S-005", "S-001",
     "S-002", "S-003", "S-004", "S-005", "S-001", "S-002", "S-003", "S-004", "S-005", "S-001"),
)


@pytest.mark.slow
def test_npc_selfplay_places_w_mamodo():
    import random

    from gash import npc
    from gash.engine.awaiting import awaited_player
    from gash.engine.engine import new_game
    from gash.engine.state import GAME_OVER
    books = [list(b) for b in SELFPLAY_BOOKS]
    assert all(len(b) == 32 for b in books)
    placed = 0
    for seed in range(1, 7):
        g = new_game(books[0], seed=seed, decks=(books[0], books[1]))
        rngs = [random.Random(f"{seed}:{p}") for p in (0, 1)]
        for _ in range(3000):
            if g.state.phase == GAME_OVER:
                break
            p = awaited_player(g)
            assert npc.submit_ranked(g, p, npc.decide(g, p, "normal", rngs[p])) is not None
        assert g.state.phase == GAME_OVER
        assert [e["seq"] for e in g.events] == list(range(len(g.events)))
        placed += sum(1 for e in g.events if e["type"] == "card_played" and e.get("w_base") is not None)
    assert placed > 0


# ---------------------------------------------------------------- 疊放在 W 魔物上(FAQ「W魔物カード」Q4)
# 「ウマゴン」として扱いますので、ついていた「高嶺清麿」は捨て札にします(fix-w-mamodo-stack-anim)

def _on_w(b0, partner, base="M-104"):
    g = setup(b0=b0)
    slot = g.state.players[0].slots[0]
    slot.stack[:] = [base]
    slot.partner = partner
    return g, slot


def _partner_discards(g):
    return [e["card"] for e in g.events if e["type"] == "card_discarded" and e.get("zone") == "partner"]


@pytest.mark.parametrize("form", ["M-046", "Ex-077"])
def test_spell_stack_on_w_discards_unmatched_partner(form):
    g, slot = _on_w(("M-001", "S-086", form), "P-001")                   # 高嶺清麿
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert slot.stack == ["M-104", form]
    assert slot.partner is None and "P-001" in g.state.players[0].discard
    assert _partner_discards(g) == ["P-001"]


def test_spell_stack_on_w_keeps_matching_partner():
    g, slot = _on_w(("M-001", "S-086", "M-046"), "Ex-083")               # カフカ・サンビーム
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert slot.stack == ["M-104", "M-046"] and slot.partner == "Ex-083" and _partner_discards(g) == []


@pytest.mark.parametrize("partner,kept", [("Ex-083", False), ("P-001", True)])
def test_play_stack_on_w(partner, kept):
    g, slot = _on_w(("M-001", "M-047"), partner)                         # 疊上後只算ガッシュ・ベル
    play(g)
    assert slot.stack == ["M-104", "M-047"]
    assert (slot.partner == partner) is kept and _partner_discards(g) == ([] if kept else [partner])


def test_book_effect_stack_on_w_discards_unmatched_partner():
    g, slot = _on_w(("M-001", "E-012", "S-029", "S-029", "M-047"), "Ex-083")
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    if g.state.pending is not None:
        choose(g, 5)
    assert slot.stack == ["M-104", "M-047"] and slot.partner is None and _partner_discards(g) == ["Ex-083"]


def test_discard_effect_stack_on_w_discards_unmatched_partner():
    from gash.engine.engine import to_discard
    g, slot = _on_w(("M-001", "Ex-094"), "Ex-083")
    to_discard(g.state.players[0], "M-047")
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    if g.state.pending is not None:
        choose(g, next(o["value"] for o in g.state.pending.options if o["value"] is not None))
    assert slot.stack == ["M-104", "M-047"] and slot.partner is None and _partner_discards(g) == ["Ex-083"]


def test_stack_on_normal_mamodo_keeps_partner():
    # 疊在非 W 魔物上不判斷搭檔(以效果裝上的不對應搭檔也留著)
    g, slot = _on_w(("M-001", "M-047"), "Ex-083", base="M-001")
    play(g)
    assert slot.stack == ["M-001", "M-047"] and slot.partner == "Ex-083" and _partner_discards(g) == []


# ---------------------------------------------------------------- Ex-094(fix-ex094-w-mamodo;card-effects「從棄牌區放出 W 魔物」)

def _ex094(*field):
    """自己場上為 field,本回合進入棄牌區的 M-103 在棄牌區。"""
    from gash.engine.engine import to_discard
    g = setup(b0=("M-045", "Ex-094"))
    st = g.state
    st.players[0].slots.clear()
    slots = [add_slot(g, 0, n) for n in field]
    to_discard(st.players[0], "M-103")
    return g, slots


def _use_ex094(g):
    st = g.state
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    if st.pending is not None and st.pending.player == 0:
        choose(g, next(o["value"] for o in st.pending.options if o.get("card") == "M-103"))


def test_ex094_places_w_on_base_inheriting_partner():
    # 自分の捨て札の、このターン中に捨て札になった魔物カード1枚を選び、場に出す:W 魔物は底を捨て札にして出す
    g, (base,) = _ex094("M-012")                                         # キャンチョメ
    base.partner = "P-008"                                               # パルコ・フォルゴレ
    st = g.state
    _use_ex094(g)
    w = next(s for s in st.players[0].slots if s.top == "M-103")
    assert "M-012" in st.players[0].discard and "M-103" not in st.players[0].discard
    assert w.partner == "P-008" and len(st.players[0].slots) == 1


def test_ex094_w_without_base_not_selectable():
    g, _ = _ex094("M-045")                                               # ウマゴンだけ
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "event.condition"
    assert "M-103" in g.state.players[0].discard


def test_ex094_w_on_full_field():
    # 場上已滿 3 體也能放出(底會被棄掉)
    g, _ = _ex094("M-012", "M-045", "M-031")
    st = g.state
    _use_ex094(g)
    assert sorted(s.top for s in st.players[0].slots) == sorted(["M-103", "M-045", "M-031"])
    assert "M-012" in st.players[0].discard
