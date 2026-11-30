"""第 5 賽季戰術第 1 批(card-effects「第 5 賽季的戰術(第 1 批)」「第 5 賽季第 1 批的擲幣戰術」
「第 5 賽季第 1 批的其他戰術」,season5-spells-basic)。依日文效果文;解讀由使用者確認(2026-11-21)。
"""
import pytest

from gash.engine.cards import pending_cards
from gash.engine.engine import spell_cost, submit
from tests.test_level2 import HEADS, TAILS, Rng, book, mk, to_battle
from tests.test_level3 import add_slot, attack, battle_in, choose, code, end_turn, finish_damage, pass_effects

BATCH = ("S-151", "S-156", "S-161", "S-178", "Ex-087", "Ex-088", "Ex-089", "Ex-090", "Ex-091", "S-147",
         "S-148", "S-152", "S-158", "S-160", "S-162", "S-163", "S-170", "S-176", "S-150", "S-154",
         "S-149", "S-164", "S-174", "Ex-092", "S-177", "S-169", "Ex-086", "S-159")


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

@pytest.mark.parametrize("spell, mamodo, damage", [
    ("S-151", "M-008", 2), ("S-156", "M-009", 3), ("S-161", "M-052", 2), ("S-178", "Ex-049", 2),
    ("Ex-087", "M-045", 2), ("Ex-088", "M-022", 2), ("Ex-089", "Ex-078", 2), ("Ex-090", "Ex-079", 2),
    ("Ex-091", "Ex-080", 2),
])
def test_vanilla_damage(spell, mamodo, damage):
    g = setup((mamodo, spell))
    pos = g.state.players[1].pos
    attack(g, 2)
    assert resolve(g)["winner"] == "attacker" and book_damage(g, pos) == damage


def test_s147_defense_win_negates():
    # 魔力勝負で勝ったとき、相手の攻撃を無効にする(3000 + 4000 > 4000 + 2000)
    g = setup(("M-001", "S-001"), ("M-004", "S-147"))
    pos = g.state.players[1].pos
    attack(g, 2, defend_page=2)
    assert resolve(g)["winner"] == "defender" and book_damage(g, pos) == 0


# ---------------------------------------------------------------- 比照既有卡

def test_s148_no_spells_until_end_of_next_turn():
    # 相手の魔本か魔物にダメージをあたえたとき、次のターンのエンドフェイズまで、相手は術を使えない
    g = setup(("M-004", "S-148"), ("M-001", "S-001"))
    attack(g, 2)
    resolve(g)
    end_turn(g)
    st = g.state
    assert st.turn_player == 1
    page = next(p for p in st.players[1].open_pages() if st.players[1].card_at(p) == "S-029")   # 香草填充卡
    assert code(g, {"type": "declare_attack", "player": 1, "page": page}) == "spell.restricted"


@pytest.mark.parametrize("extra, mp_left, power", [(0, 9, 2000), (2, 7, 6000), (3, 6, 8000)])
def test_s152_extra_cost(extra, mp_left, power):
    # この術のコストを、追加で1ふやすごとに、この術の魔力を+2000することができる(追加できるコストは3まで)
    g = setup(("M-008", "S-152"))
    st = g.state
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})
    assert st.pending.kind == "spell_extra_cost" and [o["value"] for o in st.pending.options] == [0, 1, 2, 3]
    choose(g, extra)
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    submit(g, {"type": "no_defense", "player": 1})
    assert st.players[0].mp == mp_left
    assert resolve(g)["attacker_total"] == 3500 + power


@pytest.mark.parametrize("heads", [True, False])
def test_s158_coin_undefendable(heads):
    # コインを投げてオモテなら、相手はこの術を防御できない
    g = setup(("M-009", "S-158"), ("M-001", "S-001"), coins=(HEADS if heads else TAILS,))
    battle_in(g, 2)
    cmd = {"type": "declare_defense", "player": 1, "page": 2}
    if heads:
        assert code(g, cmd) == "defense.undefendable"
    else:
        submit(g, cmd)
        assert g.state.battle.defense_spell == "S-001"


@pytest.mark.parametrize("heads, power, damage", [(0, 0, 0), (2, 6000, 2), (3, 9000, 3)])
def test_s160_power_and_damage_per_heads(heads, power, damage):
    # コインを3回投げる。この術の魔力はオモテの数×3000、ダメージはオモテの数×1となる
    coins = (HEADS,) * heads + (TAILS,) * (3 - heads)
    g = setup(("M-042", "S-160"), coins=coins)
    pos = g.state.players[1].pos
    attack(g, 2)
    assert len(coins_of(g, "S-160")) == 3
    show = resolve(g)
    assert show["attacker_total"] == 4000 + power and book_damage(g, pos) == damage


def test_s160_coins_on_defense():
    # AD:防禦時也擲 3 次,魔力為正面數 ×3000
    g = setup(("M-001", "S-001"), ("M-042", "S-160"), coins=(HEADS, HEADS, TAILS))
    attack(g, 2, defend_page=2)
    assert resolve(g)["defender_total"] == 4000 + 6000


@pytest.mark.parametrize("opp_page, damage", [("S-001", 1), ("E-001", 3)])
def test_s162_damage_if_no_spell_on_current_page(opp_page, damage):
    # 相手の魔本の今のページを見て、そこに術カードがないとき、この術のダメージを+2する
    g = setup(("M-052", "S-162"), ("M-001", opp_page, opp_page))
    pos = g.state.players[1].pos
    attack(g, 2)
    resolve(g)
    assert book_damage(g, pos) == damage


@pytest.mark.parametrize("defend, total", [(False, 4000 + 3000), (True, 4000 + 3000 + 2000)])
def test_s163_defense_bonus(defend, total):
    # この術を防御で使ったとき、この術の魔力を+2000する
    if defend:
        g = setup(("M-001", "S-001"), ("M-078", "S-163"))
        attack(g, 2, defend_page=2)
        assert resolve(g)["defender_total"] == total
    else:
        g = setup(("M-078", "S-163"))
        attack(g, 2)
        assert resolve(g)["attacker_total"] == total


def test_s170_opponent_cannot_use_partner_or_event_in_battle():
    # このバトル中、相手はパートナーの効果やイベントカードの効果を使えない
    from tests.test_level3 import ability
    g = setup(("M-084", "S-170"), ("M-001", "E-053"))
    st = g.state
    st.players[1].slots[0].partner = "P-016"                                  # 《攻撃無効》(バトル)
    attack(g, 2)
    submit(g, {"type": "pass", "player": 0})
    assert code(g, {"type": "use_book_card", "player": 1, "page": 2}) == "event.restricted"
    assert code(g, ability(1, st.players[1].slots[0], zone="partner")) == "ability.partner_restricted"


def test_s170_battle_events_usable_without_it():
    # 對照:沒有 S-170 時,同樣的時機可以使用
    from tests.test_level3 import ability
    g = setup(("M-084", "S-169"), ("M-001", "E-053"))
    st = g.state
    st.players[1].slots[0].partner = "P-016"
    attack(g, 2)
    submit(g, {"type": "pass", "player": 0})
    submit(g, ability(1, st.players[1].slots[0], zone="partner"))
    assert st.battle.attack_negated


def test_s176_fire_power_after_battle():
    # 【ステイ】このバトル後、次の自分のターンのエンドフェイズまで、自分と相手が使う「火」属性の術の魔力を+2000する
    g = setup(("Ex-027", "S-176", "S-176"))
    st = g.state
    attack(g, 2)
    first = resolve(g)
    assert first["attacker_total"] == 1000 + 4000                              # このバトル後:這場還沒有
    attack(g, 3)
    assert resolve(g)["attacker_total"] == 1000 + 4000 + 2000


# ---------------------------------------------------------------- 擲幣

@pytest.mark.parametrize("coins, power, damage", [
    ((TAILS, TAILS), 3000, 2), ((HEADS, TAILS), 5000, 2), ((HEADS, HEADS), 5000, 3),
])
def test_s150_tiered_coins(coins, power, damage):
    # オモテが1回出れば魔力+2000。オモテが2回出れば魔力+2000、ダメージ+1(不累加)
    g = setup(("M-004", "S-150"), coins=coins)
    pos = g.state.players[1].pos
    attack(g, 2)
    show = resolve(g)
    assert show["attacker_total"] == 3000 + power and book_damage(g, pos) == damage


@pytest.mark.parametrize("coins, power, damage", [((HEADS, TAILS), 4000, 2), ((HEADS, HEADS), 6000, 4)])
def test_s154_two_heads(coins, power, damage):
    # コインを2回投げてオモテが2回出たら、この術の魔力を+2000、ダメージを+2する
    g = setup(("M-008", "S-154"), coins=coins)
    pos = g.state.players[1].pos
    attack(g, 2)
    show = resolve(g)
    assert show["attacker_total"] == 3500 + power and book_damage(g, pos) == damage


def test_s154_coins_on_defense():
    g = setup(("M-001", "S-001"), ("M-008", "S-154"), coins=(HEADS, HEADS))
    attack(g, 2, defend_page=2)
    assert resolve(g)["defender_total"] == 3500 + 6000


@pytest.mark.parametrize("coins, negated, mp_loss", [
    ((HEADS, TAILS), True, 0), ((TAILS, TAILS), False, 1),
])
def test_s164_coin_negate_or_mp(coins, negated, mp_loss):
    # オモテが1回以上出れば、相手の攻撃を無効にする。ウラが2回出たら、自分のMPを1へらす
    g = setup(("M-001", "S-001"), ("M-078", "S-164"), coins=coins)
    st = g.state
    pos = st.players[1].pos
    attack(g, 2, defend_page=2)
    mp = st.players[1].mp
    assert len(coins_of(g, "S-164")) == 2                                     # 宣告時擲幣
    show = resolve(g)
    assert show["attack_negated"] is negated
    assert st.players[1].mp == mp - mp_loss
    assert book_damage(g, pos) == (0 if negated else 1)


def test_s164_defense_negated_no_mp_loss():
    # 防禦被無效時不生效(M-032 類的防禦無效以 P-017 代表)
    from tests.test_level3 import add_slot as _add
    g = setup(("M-001", "S-001"), ("M-078", "S-164"), coins=(TAILS, TAILS))
    st = g.state
    st.players[0].slots[0].partner = "P-017"
    attack(g, 2, defend_page=2)
    mp = st.players[1].mp
    from tests.test_level3 import ability
    submit(g, ability(0, st.players[0].slots[0], zone="partner"))            # 《防御無効》
    resolve(g)
    assert st.battle is None and st.players[1].mp == mp


@pytest.mark.parametrize("heads, damage", [(True, 3), (False, 0)])
def test_ex092_coin_damage(heads, damage):
    # コインを投げてオモテなら、相手の魔本にダメージ(宣告時擲幣,獲勝時正面才造成傷害)
    g = setup(("M-106", "Ex-092"), coins=(HEADS if heads else TAILS,))
    pos = g.state.players[1].pos
    attack(g, 2)
    assert len(coins_of(g, "Ex-092")) == 1
    assert resolve(g)["winner"] == "attacker" and book_damage(g, pos) == damage


def test_ex092_no_coin_on_defense():
    g = setup(("M-001", "S-001"), ("M-106", "Ex-092"))
    attack(g, 2, defend_page=2)
    resolve(g)
    assert coins_of(g, "Ex-092") == []


# ---------------------------------------------------------------- 其他

def test_s149_counter_reduces_mp():
    # 【カウンター】魔力勝負で勝ったとき、相手のMPを2へらす(反擊傷害由 MP -2 取代)
    g = setup(("M-001", "S-001"), ("M-004", "S-149"))
    st = g.state
    pos0 = st.players[0].pos
    attack(g, 2, defend_page=2)
    mp = st.players[0].mp
    show = resolve(g)
    assert show["winner"] == "defender"
    assert st.players[0].mp == mp - 2 and st.players[0].pos == pos0 and st.battle is None


@pytest.mark.parametrize("extra, damage", [(0, 0), (1, 2), (2, 3), (3, 4)])
def test_s174_tiered_damage(extra, damage):
    # 自分の攻撃の合計魔力が6000未満0、6000以上8000未満2、8000以上10000未満3、10000以上4
    # グリサ 1000 + S-174 1000 = 2000;以 S-174 之前的 +2000 修正逐段提高
    from tests.test_level3 import power_mod
    g = setup(("Ex-027", "S-174"))
    st = g.state
    power_mod(g, 0, st.players[0].slots[0], [0, 4000, 6000, 8000][extra])
    pos = st.players[1].pos
    attack(g, 2)
    show = resolve(g)
    assert show["attacker_total"] == 2000 + [0, 4000, 6000, 8000][extra]
    assert book_damage(g, pos) == damage


def test_s177_locks_chosen_mamodo_on_win():
    # 【ステイ】相手の魔物1体を選ぶ。次のターンのエンドフェイズまで、相手はその魔物の「魔物の効果」や術を使えない
    g = setup(("Ex-049", "S-177"), ("M-001", "S-001"))
    st = g.state
    a = st.players[1].slots[0]
    b = add_slot(g, 1, "M-005")
    battle_in(g, 2)
    assert st.pending.kind == "pick_opponent_mamodo" and st.pending.player == 0   # 攻撃方が選ぶ
    choose(g, a.uid)
    submit(g, {"type": "no_defense", "player": 1})
    resolve(g)
    end_turn(g)
    assert st.turn_player == 1
    assert code(g, {"type": "declare_attack", "player": 1, "page": 2, "slot_uid": a.uid}) == "spell.mamodo_locked"


def test_s177_not_locked_when_lost():
    g = setup(("Ex-049", "S-177"), ("M-001", "S-005", "S-001"))
    st = g.state
    a = st.players[1].slots[0]
    add_slot(g, 1, "M-005")
    battle_in(g, 2)
    choose(g, a.uid)
    submit(g, {"type": "declare_defense", "player": 1, "page": 2})          # 4000 + 6000 > 6000 + 2000
    assert resolve(g)["winner"] == "defender"
    end_turn(g)
    submit(g, {"type": "declare_attack", "player": 1, "page": 3, "slot_uid": a.uid})
    assert st.battle_in is not None


def test_s177_needs_selectable_target():
    from gash.engine.effects.primitives import petrify_slot
    g = setup(("Ex-049", "S-177"))
    petrify_slot(g, [], 1, g.state.players[1].slots[0], "S-179")
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.condition"


@pytest.mark.parametrize("side", ["attack", "defense"])
def test_s169_opponent_thunder_spell_power_zero(side):
    # このバトル中、相手が使う「雷」属性の術の魔力は0になる(魔物の魔力は残る)
    if side == "attack":
        g = setup(("M-084", "S-169"), ("M-001", "S-001"))
        attack(g, 2, defend_page=2)
        show = resolve(g)
        assert show["defender_total"] == 4000 and show["attacker_total"] == 4500 + 3000
    else:
        g = setup(("M-001", "S-001"), ("M-084", "S-169"))
        attack(g, 2, defend_page=2)
        assert resolve(g)["attacker_total"] == 4000


def test_s169_other_attribute_unaffected():
    g = setup(("M-084", "S-169"), ("M-004", "S-147"))                       # S-147 は氷
    attack(g, 2, defend_page=2)
    assert resolve(g)["defender_total"] == 3000 + 4000


def test_ex086_negates_low_attacks_this_turn():
    # 魔力勝負の勝敗にかかわらず、このターン中、相手の合計魔力8000以下の攻撃は無効になる(【ステイ】)
    g = setup(("M-001", "S-001", "S-005"), ("M-001", "Ex-086"), mp=20)
    st = g.state
    pos = st.players[1].pos
    attack(g, 2, defend_page=2)                                              # 4000 + 2000 = 6000 ≤ 8000
    show = resolve(g)
    assert show["attack_negated"] is True and book_damage(g, pos) == 0
    attack(g, 3)                                                             # 4000 + 6000 = 10000 > 8000
    show = resolve(g)
    assert show["attack_negated"] is False and book_damage(g, pos) == 3


def test_ex086_later_attack_at_threshold_negated():
    g = setup(("M-001", "S-001", "S-001"), ("M-001", "Ex-086", "S-001"), mp=20)
    st = g.state
    from tests.test_level3 import power_mod
    attack(g, 2, defend_page=2)
    resolve(g)
    power_mod(g, 0, st.players[0].slots[0], 2000)                            # 6000 + 2000 = 8000(以下)
    pos = st.players[1].pos
    attack(g, 3)
    assert resolve(g)["attack_negated"] is True and book_damage(g, pos) == 0


def test_s159_named_spells_cost_zero():
    # ダメージをあたえたとき、このターン中、自分の「ゴウ・レドルク」「ガル・レドルク」のコストは0になる
    g = setup(("M-042", "S-159", "S-131"), mp=10)
    st = g.state
    assert spell_cost(g, 0, 3, g.db["S-131"]) == 4
    attack(g, 2)
    resolve(g)
    assert spell_cost(g, 0, 3, g.db["S-131"]) == 0
    mp = st.players[0].mp
    attack(g, 3)
    assert st.players[0].mp == mp


def test_s159_other_spells_unaffected():
    g = setup(("M-042", "S-159", "S-160"))
    attack(g, 2)
    resolve(g)
    assert spell_cost(g, 0, 3, g.db["S-160"]) == g.db["S-160"].cost


def test_s159_no_effect_without_damage():
    g = setup(("M-042", "S-159", "S-131"), ("M-001", "S-005"))
    attack(g, 2, defend_page=2)
    assert resolve(g)["winner"] == "defender"
    assert spell_cost(g, 0, 3, g.db["S-131"]) == 4


# ---------------------------------------------------------------- NPC 自我對戰

SELFPLAY_BOOKS = (
    ("M-004", "S-147", "S-149", "S-150", "M-008", "S-151", "S-152", "S-154", "M-042", "S-159", "S-131",
     "S-160", "M-078", "S-163", "S-164", "M-106", "Ex-092", "S-001", "M-001", "Ex-086", "S-148", "S-176",
     "Ex-027", "S-174", "S-176", "M-009", "S-156", "S-158", "S-001", "S-002", "S-003", "S-005"),
    ("M-084", "S-169", "S-170", "Ex-049", "S-177", "S-178", "M-052", "S-161", "S-162", "M-045", "Ex-087",
     "M-022", "Ex-088", "Ex-078", "Ex-089", "S-001", "M-001", "S-169", "S-177", "S-162", "S-170", "S-002",
     "Ex-079", "Ex-090", "Ex-080", "Ex-091", "S-001", "S-003", "S-178", "S-161", "S-004", "S-005"),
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
