"""第 5 賽季搭檔卡(card-effects「第 5 賽季的搭檔卡」「搭檔使魔物使用屬性戰術並減費」
「對手不能使用傷害魔書的場上卡效果」「對手下一張戰術費用增加」「對手不能改變擲幣結果」,season5-partners)。
依日文效果文;解讀由使用者確認(2026-11-22)。
"""
import pytest

from gash.api.views import snapshot
from gash.engine.cards import pending_cards
from gash.engine.effects.primitives import add_modifier
from gash.engine.engine import submit
from gash.engine.state import DUR_TURN, NO_PARTNER_EFFECTS, FieldCard
from tests.test_cards import book as cbook, give, slot0
from tests.test_effect_characterization import defend_with_s025, pending, strict_game
from tests.test_level2 import HEADS, TAILS, Rng, book, mk, to_battle
from tests.test_level3 import ability, add_slot, battle_in, choose, code, finish_damage, pass_effects

BATCH = ("P-051", "P-052", "P-053", "P-055", "P-056", "Ex-083", "Ex-084", "Ex-085")


def setup(b0=("M-001",), b1=("M-001",), mp=10, coins=()):
    """玩家 0 的魔書 b0、玩家 1 的魔書 b1(第 1 頁為場上魔物);雙方 MP mp,進入玩家 0 的戰鬥階段。"""
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    g.rng = Rng(*coins)
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def partner(g, player, number, slot=None):
    s = slot or g.state.players[player].slots[0]
    s.partner = number
    return s


def block_partners(g, player):
    add_modifier(g, [], kind="restriction", source="E-008", owner=1 - player, duration=DUR_TURN,
                 target_player=player, flag=NO_PARTNER_EFFECTS)


def act(g, cmd):
    """提交行動;之後輪到對手的回應機會時對手 pass,行動權回到行動者。"""
    submit(g, cmd)
    st = g.state
    if st.pending is None and st.battle is None and st.battle_in is None and st.action_player != cmd["player"]:
        submit(g, {"type": "pass", "player": 1 - cmd["player"]})


def spent(g, player, before):
    return before - g.state.players[player].mp


def test_batch_open():
    assert not set(BATCH) & pending_cards()


# ---------------------------------------------------------------- P-051

def _p051(opp_mp=10):
    g = setup()
    st = g.state
    st.players[1].mp = opp_mp
    a = partner(g, 0, "P-051")
    b = add_slot(g, 0, "M-002", partner="P-002")
    c = add_slot(g, 0, "M-004", partner="Ex-009")
    return g, a, b, c


def test_p051_reduces_opponent_mp_4():
    # 相手のＭＰを4へらす
    g, a, _, _ = _p051()
    act(g, ability(0, a, zone="partner"))
    assert g.state.players[1].mp == 6 and "P-051" in g.state.players[0].discard


def test_p051_not_usable_after_own_effect_reduced_mp():
    # このターン中すでに、自分の効果で相手のＭＰをへらしているときには使えない
    g, a, b, _ = _p051()
    act(g, ability(0, b, zone="partner"))                       # P-002:實際減少 3
    assert g.state.players[1].mp == 7
    assert code(g, ability(0, a, zone="partner")) == "ability.condition"


def test_p051_usable_when_earlier_effect_reduced_nothing():
    # 「へらしている」:要實際減少過;對手 MP 0 時用 Ex-009 不算
    g, a, _, c = _p051(opp_mp=0)
    act(g, ability(0, c, zone="partner"))
    assert g.state.players[1].mp == 0
    act(g, ability(0, a, zone="partner"))
    assert "P-051" in g.state.players[0].discard


# ---------------------------------------------------------------- P-052

def _p052(*pages, with_partner=True):
    """玩家 0 的スギナ(M-008)裝 P-052,魔書第 2 頁起為 pages。"""
    g = setup(("M-008",) + pages)
    if with_partner:
        partner(g, 0, "P-052")
    return g


def test_p052_sugina_uses_other_wood_spell_at_one_less():
    # 自分は、「スギナ」で、「木」属性の術すべてを、本来より1低いコストで使うことができる
    g = _p052("S-040")                                              # ポッケリオ「バルジュロン」木、費用 2
    mp = g.state.players[0].mp
    battle_in(g, 2)
    assert g.state.battle is not None and g.state.battle.attack_spell == "S-040"
    assert spent(g, 0, mp) == 1


def test_p052_needed_for_other_wood_spell():
    g = _p052("S-040", with_partner=False)
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.no_mamodo"


def test_p052_reduces_sugina_own_wood_spell():
    g = _p052("S-014")                                              # スギナ「ジュロン」木、費用 2
    mp = g.state.players[0].mp
    battle_in(g, 2)
    assert spent(g, 0, mp) == 1


def test_p052_blocked_by_no_partner_effects():
    # 「このカードが場にある→」:「パートナーの効果を使えない」時沒有作用
    g = _p052("S-040", "S-014")
    block_partners(g, 0)
    assert code(g, {"type": "declare_attack", "player": 0, "page": 2}) == "spell.no_mamodo"
    mp = g.state.players[0].mp
    battle_in(g, 3)
    assert spent(g, 0, mp) == 2


def test_p052_not_for_other_mamodo():
    g = _p052("S-001")
    add_slot(g, 0, "M-001")
    mp = g.state.players[0].mp
    battle_in(g, 2)
    assert spent(g, 0, mp) == 1                                     # ザケル:原價


def test_p052_does_not_stack_with_m008():
    # 兩者都是「本来より1低いコスト」:同時時仍是本来 -1
    g = _p052("S-014")
    st = g.state
    act(g, ability(0, st.players[0].slots[0]))                   # M-008
    mp = st.players[0].mp
    submit(g, {"type": "declare_attack", "player": 0, "page": 2})
    if st.pending is not None and st.pending.kind == "spell_discount":
        choose(g, True)
    submit(g, {"type": "battle_in_response", "player": 1, "allow": True})
    assert st.battle is not None and spent(g, 0, mp) == 1


# ---------------------------------------------------------------- P-053

def _p053(b0, holder_blocked=False):
    """玩家 1 的場上魔物裝 P-053。"""
    g = setup(b0)
    partner(g, 1, "P-053")
    if holder_blocked:
        block_partners(g, 1)
    return g


def test_p053_blocks_mamodo_effect_attack():
    # 相手は、相手の場のカードの「相手の魔本にダメージをあたえる」効果(攻撃を含む)を使えない
    g = _p053(("M-039",))
    cmd = {"type": "declare_attack", "player": 0, "mode": "mamodo", "slot_uid": slot0(g, 0).uid}
    assert code(g, cmd) == "attack.book_damage_blocked"
    slots = snapshot(g, 0)["players"][0]["slots"]
    assert slots[0]["mamodo_attacks"][0]["used"] == "book_damage_blocked"


def test_p053_blocked_by_no_partner_effects_allows_attack():
    g = _p053(("M-039",), holder_blocked=True)
    submit(g, {"type": "declare_attack", "player": 0, "mode": "mamodo", "slot_uid": slot0(g, 0).uid})
    assert g.state.battle_in is not None


def test_p053_blocks_granted_attack():
    g = _p053(("Ex-032", "S-165"))
    act(g, {"type": "use_book_card", "player": 0, "page": 2})
    cmd = {"type": "declare_attack", "player": 0, "mode": "mamodo", "slot_uid": slot0(g, 0).uid}
    assert code(g, cmd) == "attack.book_damage_blocked"


def test_p053_blocks_field_card_attack_and_ability():
    g = _p053(("M-001",))
    st = g.state
    mj7 = FieldCard(uid=st.next_uid(), card="MJ-007")
    mj1 = FieldCard(uid=st.next_uid(), card="MJ-001")
    st.players[0].field_cards += [mj7, mj1]
    assert code(g, {"type": "declare_attack", "player": 0, "mode": "field", "field_uid": mj7.uid}) \
        == "attack.book_damage_blocked"
    assert code(g, {"type": "use_field_ability", "player": 0, "zone": "field", "field_uid": mj1.uid}) \
        == "ability.book_damage_blocked"
    views = {f["card"]: f for f in snapshot(g, 0)["players"][0]["field_cards"]}
    assert views["MJ-007"]["attack_block"] == "book_damage_blocked"
    assert views["MJ-001"]["ability_block"] == "book_damage_blocked"


def test_p053_does_not_block_own_holder():
    # 持有者自己的效果不受影響
    g = setup(("M-039",))
    partner(g, 0, "P-053")
    submit(g, {"type": "declare_attack", "player": 0, "mode": "mamodo", "slot_uid": slot0(g, 0).uid})
    assert g.state.battle_in is not None


def test_p053_does_not_block_mamodo_defense():
    # 魔物效果防禦(M-039《ガード》)不是傷害魔書的效果
    g = setup(("M-001", "S-001"), ("M-039",))
    partner(g, 0, "P-053")
    battle_in(g, 2)
    submit(g, {"type": "declare_defense", "player": 1, "mode": "mamodo", "slot_uid": slot0(g, 1).uid})
    assert g.state.battle.defense_slot == slot0(g, 1).uid


def test_p053_p041_only_mamodo_damage():
    # P-041「次の効果の１つを使う」:「魔書 1 傷害」不能選
    g, _ = mk(book("M-045"), book("M-001"))
    st = g.state
    st.players[0].slots[0].partner = "P-041"
    holder = st.players[1].slots[0]
    holder.partner = "P-018"
    add_slot(g, 1, "M-002", partner="P-053")
    to_battle(g, 0)
    st.players[1].pos = 6
    submit(g, {"type": "pass", "player": 0})
    act(g, ability(1, holder, zone="partner"))
    # 只剩「傷害魔物」:自動選定,直接選對手魔物
    assert st.pending.kind == "pick_opponent_mamodo" and st.pending.player == 0


# ---------------------------------------------------------------- P-055

def test_p055_opponent_cannot_use_mamodo_effects():
    # 【ステイ】このターン中、相手は、「魔物の効果」を使えない
    g = setup(b1=("M-008",))
    partner(g, 0, "P-055")
    submit(g, ability(0, slot0(g, 0), zone="partner"))              # 之後是玩家 1 的回應機會
    assert g.state.action_player == 1
    assert code(g, ability(1, slot0(g, 1))) == "ability.mamodo_restricted"


def test_p055_without_it_opponent_can_use():
    g = setup(b1=("M-008",))
    submit(g, {"type": "pass", "player": 0})
    act(g, ability(1, slot0(g, 1)))
    assert "mamodo:M-008" in g.state.players[1].used_abilities


# ---------------------------------------------------------------- P-056

def _p056(opp_mp=10):
    g = setup(("M-001", "S-001"), ("M-001", "S-001", "S-001"))
    partner(g, 0, "P-056")
    act(g, ability(0, slot0(g, 0), zone="partner"))
    g.state.players[1].mp = opp_mp
    return g


def test_p056_opponent_next_spell_costs_3_more():
    # 【スタンバイ】このターン中、次に相手が使う術カード1枚のコストを3ふやす
    g = _p056()
    st = g.state
    mp0 = st.players[0].mp
    battle_in(g, 2)
    assert spent(g, 0, mp0) == 1                                    # 自己的戰術不受影響
    mp1 = st.players[1].mp
    submit(g, {"type": "declare_defense", "player": 1, "page": 2, "slot_uid": slot0(g, 1).uid})
    assert spent(g, 1, mp1) == 4
    assert not [sb for sb in st.standby if sb.source == "P-056"]


def test_p056_only_next_one():
    g = _p056()
    st = g.state
    battle_in(g, 2)
    submit(g, {"type": "declare_defense", "player": 1, "page": 2, "slot_uid": slot0(g, 1).uid})
    pass_effects(g)
    finish_damage(g)
    from gash.engine.engine import spell_cost
    assert spell_cost(g, 1, 3, g.db["S-001"], slot=slot0(g, 1)) == 1


def test_p056_cannot_use_without_mp():
    g = _p056(opp_mp=3)
    battle_in(g, 2)
    cmd = {"type": "declare_defense", "player": 1, "page": 2, "slot_uid": slot0(g, 1).uid}
    assert code(g, cmd) == "spell.mp"
    assert g.state.pending is None and g.state.battle.defense_spell is None


def test_p056_applies_to_nonbattle_spell():
    # 非戰鬥戰術也是「術カード」
    g = setup(("M-001",), ("M-001", "S-094"))
    partner(g, 0, "P-056")
    st = g.state
    act(g, ability(0, slot0(g, 0), zone="partner"))
    from gash.engine.engine import spell_cost
    st.players[1].slots.append(st.players[1].slots[0].__class__(uid=st.next_uid(), stack=["M-012"]))
    assert spell_cost(g, 1, 2, g.db["S-094"]) == 4


# ---------------------------------------------------------------- Ex-083

def _ex083(pages):
    """玩家 0 的ウマゴン(M-045)裝 Ex-083;pages 為 {頁: 卡號}。"""
    b = list(book("M-045"))
    for page, number in pages.items():
        b[page - 1] = number
    g, _ = mk(b, book("M-001"))
    g.state.players[0].mp = g.state.players[1].mp = 10
    to_battle(g, 0)
    partner(g, 0, "Ex-083")
    act(g, ability(0, slot0(g, 0), zone="partner"))
    return g


@pytest.mark.parametrize("page, number", [(20, "S-087"), (32, "S-134")])
def test_ex083_any_page_shudoruk(page, number):
    # このターン中に１回、自分の魔本の好きなページにある術カード「シュドルク」または「ゴウ・シュドルク」１枚を使うことができる
    g = _ex083({page: number})
    battle_in(g, page)
    assert g.state.battle is not None and g.state.battle.attack_spell == number
    assert not [sb for sb in g.state.standby if sb.source == "Ex-083"]


def test_ex083_other_names_not_allowed():
    g = _ex083({20: "S-001"})
    add_slot(g, 0, "M-001")
    assert code(g, {"type": "declare_attack", "player": 0, "page": 20}) == "page.not_open"


# ---------------------------------------------------------------- Ex-084

def test_ex084_blocks_opponent_reflip():
    # 相手は、投げたコインをふりなおす効果…を使えない
    g = strict_game(TAILS, book1=cbook(p2="S-025"))
    give(g, 1, "M-012")
    slot0(g, 0).partner = "Ex-084"
    defend_with_s025(g)
    assert pending(g) is None


def test_ex084_blocks_opponent_set_heads():
    # 投げたコインをオモテにする効果
    g = strict_game(TAILS, book1=cbook(p2="S-025"))
    give(g, 1, "M-001", partner="P-039")
    slot0(g, 0).partner = "Ex-084"
    defend_with_s025(g)
    assert pending(g) is None


def test_ex084_blocks_opponent_m019():
    # M-019「ふりなおさせる」也是重擲的效果
    g, _ = mk(book("M-001", "S-094"), book("M-019"))
    st = g.state
    st.players[0].mp = 10
    st.players[0].slots[0].stack = ["M-012"]
    g.rng = Rng(TAILS)
    st.players[0].slots[0].partner = "Ex-084"
    to_battle(g, 0)
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert st.pending is not None and st.pending.kind == "coin_confirm"   # 持有者自己的 M-012 照常
    choose(g, None)
    assert st.pending is None or st.pending.kind != "opp_coin_redo"


def test_ex084_blocked_by_no_partner_effects():
    g = strict_game(TAILS, book1=cbook(p2="S-025"))
    give(g, 1, "M-012")
    slot0(g, 0).partner = "Ex-084"
    block_partners(g, 0)
    _, dp, _ = defend_with_s025(g)
    assert pending(g)[:2] == ("coin_confirm", dp)


def test_ex084_does_not_block_e011_rethrow():
    # E-011「コインを1回投げなおす」不是「投げたコインをふりなおす効果」
    g = strict_game(TAILS, book0=cbook(p2="E-011"))
    g.state.players[0].mp = 10
    g.state.players[0].discard.append("P-001")
    give(g, 1, "M-001", partner="Ex-084")
    submit(g, {"type": "flip_pages", "player": 0, "count": 0})
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    assert pending(g) == ("paid_reflip", 0, [True, False])


# ---------------------------------------------------------------- Ex-085

def test_ex085_turns_opponent_book_2():
    # このターン中に、自分の魔本が相手のダメージ以外の効果でめくられていれば使える。相手の魔本を２枚めくる
    g = setup(("M-001", "E-014"))
    st = g.state
    partner(g, 1, "Ex-085")
    submit(g, {"type": "use_book_card", "player": 0, "page": 2})
    if st.pending is not None:
        choose(g, st.pending.options[0]["value"])
    assert st.players[1].pages_turned_by_opponent == 1
    pos0 = st.players[0].pos
    act(g, ability(1, slot0(g, 1), zone="partner"))
    assert st.players[0].pos == pos0 + 4


def test_ex085_needs_opponent_effect_flip():
    g = setup()
    partner(g, 1, "Ex-085")
    submit(g, {"type": "pass", "player": 0})
    assert code(g, ability(1, slot0(g, 1), zone="partner")) == "ability.condition"


# ---------------------------------------------------------------- 自我對戰

SELFPLAY_BOOKS = (
    ("M-008", "P-052", "S-040", "S-014", "M-004", "P-051", "S-006", "M-009", "P-053", "S-016", "Ex-027",
     "P-056", "S-174", "S-015", "S-151", "S-152", "S-007", "S-017", "S-014", "S-040", "S-006", "S-016",
     "S-176", "S-151", "S-152", "S-007", "S-017", "S-014", "S-015", "S-006", "S-016", "P-002"),
    ("M-045", "Ex-083", "S-087", "M-022", "Ex-084", "S-039", "P-055", "M-012", "S-094", "S-134", "M-039",
     "E-014", "S-087", "S-134", "S-094", "P-039", "M-001", "S-001", "S-002", "S-003", "S-001", "S-002",
     "S-003", "S-004", "S-005", "S-001", "S-087", "S-134", "S-039", "S-002", "S-003", "Ex-085"),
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
