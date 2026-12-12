"""第 6 賽季戰術第 1 批(card-effects「第 6 賽季的戰術(第 1 批)」「第 6 賽季第 1 批的擲幣戰術」
「非反擊防禦不提供增加傷害的選項」「第 6 賽季第 1 批的其他戰術」,season6-spells-basic)。依日文效果文。
"""
import pytest

from gash.engine.cards import pending_cards
from gash.engine.engine import IllegalCommand, restricted, submit
from gash.engine.state import NO_PARTNER_EFFECTS
from tests.test_level2 import DB, HEADS, TAILS, Rng, book, mk, to_battle
from tests.test_level3 import add_slot, attack, battle_in, choose, code, finish_damage, pass_effects, power_mod
from tests.test_opponent_book_search import end_review, revealed

BATCH = ("S-192", "S-193", "S-200", "S-209", "S-215", "S-182", "S-186",
         "S-184", "S-217", "S-205", "S-194", "S-196", "S-201", "S-202",
         "S-180", "S-183", "S-190", "S-203", "S-216", "S-220", "S-221", "S-206", "S-199", "S-204")

# 各家族的魔物卡(已開放的版本優先)
FEIN, MARS, KANCHOME, TIO, GASH = "Ex-006", "M-112", "M-049", "M-014", "M-001"
NORITO, BORUBORA, DOGUMOS, ERUJO, ARUMU, GERYUOS, VICTOREAM = (
    "M-082", "Ex-056", "Ex-057", "Ex-058", "Ex-078", "Ex-079", "Ex-081")


def setup(att, deff=("M-001",), coins=(), mp=10):
    """玩家 0 的魔書 att(第 1 頁為場上魔物)、玩家 1 的魔書 deff;雙方 MP mp,進入玩家 0 的戰鬥階段。"""
    g, _ = mk(book(*att), book(*deff))
    st = g.state
    g.rng = Rng(*coins)
    st.players[0].mp, st.players[1].mp = mp, mp
    to_battle(g, 0)
    return g


def resolve(g):
    """戰鬥中效果雙方 pass,不保護,回傳魔力勝負事件。"""
    pass_effects(g)
    finish_damage(g)
    return [e for e in g.events if e["type"] == "showdown"][-1]


def book_damage(g, pos_before, player=1):
    return (g.state.players[player].pos - pos_before) // 2


def coins_of(g, source):
    return [e for e in g.events if e["type"] == "coin_flipped" and e.get("source") == source]


def test_batch_open():
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- 香草 / 資料驅動

@pytest.mark.parametrize("spell, mamodo", [
    ("S-192", BORUBORA), ("S-193", BORUBORA), ("S-200", ARUMU), ("S-209", VICTOREAM), ("S-215", GASH),
])
def test_vanilla_damage(spell, mamodo):
    g = setup((mamodo, spell))
    pos = g.state.players[1].pos
    attack(g, 2)
    assert resolve(g)["winner"] == "attacker" and book_damage(g, pos) == DB[spell].damage


@pytest.mark.parametrize("spell, mamodo", [("S-182", FEIN), ("S-186", MARS)])
def test_defense_win_negates(spell, mamodo):
    # 魔力勝負で勝ったとき、相手の攻撃を無効にする(4000 + 2000 < 自分 + 5000)
    g = setup(("M-001", "S-001"), (mamodo, spell))
    pos = g.state.players[1].pos
    attack(g, 2, defend_page=2)
    assert resolve(g)["winner"] == "defender" and book_damage(g, pos) == 0
    assert g.state.battle is None


# ---------------------------------------------------------------- 效果文與既有卡相同

def _protect_options(g):
    """對手場上有第 2 隻魔物時,停在保護詢問則回傳 True。"""
    pass_effects(g)
    return g.state.pending is not None and g.state.pending.kind == "protect"


@pytest.mark.parametrize("spell, mamodo", [("S-184", FEIN), ("S-217", GASH), ("S-205", GERYUOS)])
@pytest.mark.parametrize("heads", [True, False])
def test_coin_disables_protection(spell, mamodo, heads):
    # コインを投げてオモテなら、相手は、この術のダメージを「かばう」ことができない
    g = setup((mamodo, spell), coins=(HEADS if heads else TAILS,))
    add_slot(g, 1, "M-004")
    attack(g, 2)
    assert len(coins_of(g, spell)) == 1
    assert _protect_options(g) is (not heads)


@pytest.mark.parametrize("spell, mamodo", [("S-184", FEIN), ("S-217", GASH)])
def test_no_coin_on_defense(spell, mamodo):
    # 擲幣只影響傷害能否保護:用於防禦時不擲
    g = setup(("M-001", "S-001"), (mamodo, spell), coins=(HEADS,))
    attack(g, 2, defend_page=2)
    resolve(g)
    assert coins_of(g, spell) == []


@pytest.mark.parametrize("heads, damage", [(True, 2), (False, 1)])
def test_s194_coin_damage(heads, damage):
    g = setup((DOGUMOS, "S-194"), coins=(HEADS if heads else TAILS,))
    pos = g.state.players[1].pos
    attack(g, 2)
    resolve(g)
    assert book_damage(g, pos) == damage


@pytest.mark.parametrize("heads, total", [(True, 4500 + 5000), (False, 4500 + 3000)])
def test_s196_coin_power(heads, total):
    g = setup((ERUJO, "S-196"), coins=(HEADS if heads else TAILS,))
    attack(g, 2)
    assert resolve(g)["attacker_total"] == total


@pytest.mark.parametrize("heads", [True, False])
def test_s201_coin_undefendable(heads):
    # コインを投げてオモテなら、相手はこの術を防御できない
    g = setup((ARUMU, "S-201"), ("M-001", "S-001"), coins=(HEADS if heads else TAILS,))
    battle_in(g, 2)
    cmd = {"type": "declare_defense", "player": 1, "page": 2}
    if heads:
        assert code(g, cmd) == "defense.undefendable"
    else:
        submit(g, cmd)
        assert g.state.battle.defense_spell == "S-001"


def test_s202_no_partner_effects_after_damage():
    # 相手の魔本か魔物にダメージをあたえたとき、次の相手のターンのエンドフェイズまで、相手はパートナーの効果を使えない
    g = setup((ARUMU, "S-202"))
    attack(g, 2)
    resolve(g)
    assert restricted(g, 1, NO_PARTNER_EFFECTS)


# ---------------------------------------------------------------- 沿用節點換參數

def test_s180_counter_reduces_mp_by_3():
    # 【カウンター】魔力勝負で勝ったとき、相手のMPを3へらす(反擊傷害由 MP -3 取代)
    g = setup(("M-001", "S-001"), (KANCHOME, "S-180"))               # 4000 + 2000 對 3000 + 4000
    st = g.state
    pos0 = st.players[0].pos
    attack(g, 2, defend_page=2)
    mp = st.players[0].mp
    assert resolve(g)["winner"] == "defender"
    assert st.players[0].mp == mp - 3 and st.players[0].pos == pos0 and st.battle is None


@pytest.mark.parametrize("extra, mp_left, damage", [(0, 8, 1), (1, 7, 2), (2, 6, 3)])
def test_s183_extra_cost_damage(extra, mp_left, damage):
    # この術のコストを、追加で1ふやすごとに、この術のダメージを+1することができる(追加できるコストは2まで)
    g = setup((FEIN, "S-183"))
    st = g.state
    pos = st.players[1].pos
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})
    assert st.pending.kind == "spell_extra_cost" and [o["value"] for o in st.pending.options] == [0, 1, 2]
    choose(g, extra)
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    assert st.players[0].mp == mp_left
    assert resolve(g)["attacker_total"] == 4000 + 5000 and book_damage(g, pos) == damage


def test_s183_defense_not_asked():
    # 非反擊的防禦不詢問只增加傷害的追加費用
    g = setup(("M-001", "S-001"), (FEIN, "S-183"))
    st = g.state
    battle_in(g, 2)
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})
    assert st.pending is None or st.pending.kind != "spell_extra_cost"
    assert st.players[1].mp == 10 - 2 and st.battle.defense_spell == "S-183"


@pytest.mark.parametrize("coins, damage", [((HEADS, HEADS), 3), ((HEADS, TAILS), 2), ((TAILS, TAILS), 1)])
def test_s190_damage_per_heads(coins, damage):
    # コインを2回投げ、オモテの数×1、この術のダメージはふえる
    g = setup((NORITO, "S-190"), coins=coins)
    pos = g.state.players[1].pos
    attack(g, 2)
    resolve(g)
    assert book_damage(g, pos) == damage


@pytest.mark.parametrize("coins, damage", [((TAILS, TAILS, TAILS), 0), ((HEADS, TAILS, HEADS), 4),
                                           ((HEADS, HEADS, HEADS), 6)])
def test_s203_damage_is_heads_times_two(coins, damage):
    # この術のダメージは、コインを3回投げて、オモテの数×2になる
    g = setup((ARUMU, "S-203"), coins=coins)
    pos = g.state.players[1].pos
    attack(g, 2)
    assert resolve(g)["winner"] == "attacker"
    assert book_damage(g, pos) == damage


def test_s216_twice_per_turn():
    # この術は1ターンに2回まで使える
    g = setup((GASH, "S-216"))
    st = g.state
    for _ in range(2):
        attack(g, 2)
        resolve(g)
        assert st.battle is None
    assert st.players[0].spell_page_uses.get(2) == 2
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.used"


def test_s216_defense_twice_per_turn():
    g = setup(("M-001", "S-001", "S-001"), (GASH, "S-216"))
    st = g.state
    power_mod(g, 1, st.players[1].slots[0], 5000)                    # 防禦獲勝,魔書不翻、第 2 頁仍翻開
    for page in (2, 3):
        attack(g, page, defend_page=2)
        resolve(g)
    assert st.players[1].spell_page_uses.get(2) == 2


def test_s220_counter_no_more_attacks_this_turn():
    # 【カウンター】魔力勝負で勝ったとき、このターン中、相手は攻撃できない(【ステイ】)
    g = setup(("M-001", "S-001", "S-001"), (TIO, "S-220"))
    st = g.state
    pos0 = st.players[0].pos
    attack(g, 2, defend_page=2)
    assert resolve(g)["winner"] == "defender"
    assert st.battle is None and st.players[0].pos == pos0          # 沒有反擊傷害
    assert code(g, {"type": "declare_attack", "player": 0, "page": 3}) == "attack.restricted"
    beast = add_slot(g, 0, "M-027")                                  # 魔物效果的攻擊也不能
    assert code(g, {"type": "declare_attack", "player": 0, "mode": "mamodo",
                    "slot_uid": beast.uid}) == "attack.restricted"


def test_s220_no_restriction_when_lost():
    g = setup(("M-001", "S-029", "S-001"), (TIO, "S-220"))         # 4000 + 3000 + 5000 對 2000 + 8000
    st = g.state
    power_mod(g, 0, st.players[0].slots[0], 5000)
    attack(g, 2, defend_page=2)
    assert resolve(g)["winner"] == "attacker"
    battle_in(g, 3)                                                   # 仍可再攻擊
    assert st.battle is not None


def test_s199_discards_all_opponent_partners():
    # 相手の魔本か魔物にダメージをあたえたとき、相手のパートナーすべてを選び、捨て札にする
    g = setup((ERUJO, "S-199"))
    st = g.state
    first = st.players[1].slots[0]
    first.partner = "P-001"
    second = add_slot(g, 1, "M-001", partner="P-001")
    attack(g, 2)
    resolve(g)
    assert st.pending is None
    assert first.partner is None and second.partner is None
    assert st.players[1].discard.count("P-001") == 2


def test_s199_keeps_partner_guarded_by_m049():
    g = setup((ERUJO, "S-199"))
    st = g.state
    st.players[1].slots[0].partner = "P-001"
    kan = add_slot(g, 1, "M-049", partner="P-032")
    attack(g, 2)
    resolve(g)
    assert st.players[1].slots[0].partner is None and kan.partner == "P-032"


def test_s199_no_effect_without_damage():
    g = setup((ERUJO, "S-199"), ("M-001", "S-001"))
    st = g.state
    st.players[1].slots[0].partner = "P-001"
    power_mod(g, 1, st.players[1].slots[0], 10000)
    attack(g, 2, defend_page=2)
    assert resolve(g)["winner"] == "defender"
    assert st.players[1].slots[0].partner == "P-001"


def test_s206_discards_event_from_any_page():
    # 相手の魔本を見て、好きなページからイベントカード1枚を選び、捨て札にする
    deff = ["M-001"] + ["S-029"] * 20 + ["E-003"]
    g = setup((GERYUOS, "S-206"), tuple(deff))
    st = g.state
    attack(g, 2)
    pass_effects(g)
    finish_damage(g)
    assert revealed(g.events, 0)
    p = st.pending
    assert p.kind == "pick_opponent_book_card" and p.player == 0 and [o["value"] for o in p.options] == [22]
    choose(g, 22)
    assert st.pending is None and "E-003" in st.players[1].discard
    assert st.players[0].mp == 10 - DB["S-206"].cost                  # 不付棄掉的卡的費用


def test_s206_only_looks_without_event():
    g = setup((GERYUOS, "S-206"))
    st = g.state
    attack(g, 2)
    pass_effects(g)
    finish_damage(g)
    assert revealed(g.events, 0)
    end_review(g, 0)
    assert st.pending is None and st.players[1].discard == []


# ---------------------------------------------------------------- S-204

def test_s204_attack_heads_player_chooses_damage():
    # コインを投げてオモテなら、次の効果の1つを使う。●この術の魔力を+2000する。●この術のダメージを+1する。
    g = setup((GERYUOS, "S-204"), coins=(HEADS,))
    st = g.state
    pos = st.players[1].pos
    battle_in(g, 2)
    p = st.pending
    assert p.kind == "pick_effect" and p.player == 0
    assert [o["value"] for o in p.options] == ["power", "damage"]          # 沒有「不使用」
    with pytest.raises(IllegalCommand) as e:
        choose(g, None)
    assert e.value.code == "choose.invalid" and st.pending is p
    choose(g, "damage")
    submit(g, {"type": "no_defense", "player": 1})
    assert resolve(g)["attacker_total"] == 5000 + 2000 and book_damage(g, pos) == 3


def test_s204_attack_heads_power():
    g = setup((GERYUOS, "S-204"), coins=(HEADS,))
    st = g.state
    pos = st.players[1].pos
    battle_in(g, 2)
    choose(g, "power")
    submit(g, {"type": "no_defense", "player": 1})
    assert resolve(g)["attacker_total"] == 5000 + 4000 and book_damage(g, pos) == 2


def test_s204_tails_nothing():
    g = setup((GERYUOS, "S-204"), coins=(TAILS,))
    attack(g, 2)
    assert g.state.pending is None or g.state.pending.kind != "pick_effect"
    assert resolve(g)["attacker_total"] == 5000 + 2000


def test_s204_defense_heads_power_without_choice():
    # 非反擊的防禦:只剩「魔力 +2000」,不詢問
    g = setup(("M-001", "S-001"), (GERYUOS, "S-204"), coins=(HEADS,))
    attack(g, 2, defend_page=2)
    assert g.state.pending is None or g.state.pending.kind != "pick_effect"
    assert resolve(g)["defender_total"] == 5000 + 4000


# ---------------------------------------------------------------- S-221

def _injure(slot):
    slot.injured = True
    return slot


@pytest.mark.parametrize("first", ["heal", "mp"])
def test_s221_both_in_chosen_order(first):
    # 次の効果の両方を、好きな順で使う。●自分の「負傷状態」の魔物1体を選び、「健康状態」にする。●自分のMPを3ふやす。
    g = setup((TIO, "S-221"))
    st = g.state
    hurt = _injure(add_slot(g, 0, "M-004"))
    _injure(add_slot(g, 0, "M-008"))
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    mp = 10 - DB["S-221"].cost
    p = st.pending
    assert p.kind == "pick_effect" and p.player == 0
    assert {o["value"] for o in p.options} == {"heal", "mp"} and None not in [o["value"] for o in p.options]
    choose(g, first)
    if first == "mp":
        assert st.players[0].mp == mp + 3
    assert st.pending.kind == "pick_own_injured_mamodo" and st.pending.player == 0
    choose(g, hurt.uid)
    assert st.pending is None
    assert not hurt.injured and st.players[0].mp == mp + 3


def test_s221_without_injured_mamodo_only_mp():
    g = setup((TIO, "S-221"))
    st = g.state
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert st.pending is None and st.players[0].mp == 10 - DB["S-221"].cost + 3


# ---------------------------------------------------------------- 自我對戰

SELFPLAY_BOOKS = (
    (FEIN, "S-182", "S-183", "S-184", GASH, "S-215", "S-216", "S-217", TIO, "S-220", "S-221", KANCHOME,
     "S-180", BORUBORA, "S-192", "S-193", NORITO, "S-190", DOGUMOS, "S-194", "S-001", "S-216", "S-183", "S-184",
     "S-221", "S-002", "S-003", "S-215", "S-217", "S-220", "S-180", "S-005"),
    (ERUJO, "S-196", "S-199", ARUMU, "S-200", "S-201", "S-202", "S-203", GERYUOS, "S-204", "S-205", "S-206",
     VICTOREAM, "S-209", MARS, "S-186", GASH, "S-001", "S-196", "S-199", "S-201", "S-202", "S-203", "S-204",
     "S-205", "S-206", "S-209", "S-186", "S-002", "S-003", "S-004", "S-005"),
)


@pytest.mark.slow
@pytest.mark.parametrize("levels", [("normal", "normal"), ("normal", "dummy"), ("dummy", "normal")])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_npc_selfplay_with_batch_cards(levels, seed):
    run_selfplay(SELFPLAY_BOOKS, levels, seed)


def run_selfplay(selfplay_books, levels, seed):
    """兩本 32 頁的魔書由 NPC 對戰到結束(第 2 批也用)。"""
    import random

    from gash import npc
    from gash.engine.awaiting import awaited_player
    from gash.engine.engine import new_game
    from gash.engine.state import GAME_OVER
    books = [list(b) for b in selfplay_books]
    assert all(len(b) == 32 for b in books)
    g = new_game(books[0], seed=seed, decks=(books[0], books[1]))
    rngs = [random.Random(f"{seed}:{p}") for p in (0, 1)]
    for _ in range(3000):
        if g.state.phase == GAME_OVER:
            break
        p = awaited_player(g)
        assert npc.submit_ranked(g, p, npc.decide(g, p, levels[p], rngs[p])) is not None
    assert g.state.phase == GAME_OVER
