"""不能自己讓場上變成 0 體(game-engine「不能自己讓場上變成 0 體」、card-effects「棄掉自己魔物的效果與場上 0 體」,
no-self-empty-field)。依官方規則書第 32 頁;適用範圍由使用者確認(2026-11-19)。
"""
import pytest

from gash.engine.effects.primitives import petrify_slot
from gash.engine.engine import submit
from tests.test_level2 import HEADS, TAILS, Rng, book, mk, to_battle
from tests.test_level3 import ability, add_slot, battle_in, choose, code, finish_damage, pass_effects


def setup(b0=("M-001",), b1=("M-001",), mp=10):
    g, _ = mk(book(*b0), book(*b1))
    st = g.state
    st.players[0].mp = st.players[1].mp = mp
    to_battle(g, 0)
    return g


def only(g, player, number):
    """把 player 的場上換成只有 number 這 1 體。"""
    g.state.players[player].slots.clear()
    return add_slot(g, player, number)


def use(g, page=2, player=0):
    return submit(g, {"type": "use_book_card", "player": player, "page": page})


def to_end(g):
    st = g.state
    turn = st.turn_no
    while st.turn_no == turn and st.pending is None and st.phase == "battle":
        submit(g, {"type": "pass", "player": st.action_player})


# ---------------------------------------------------------------- 以棄掉自己為代價的魔物效果

# 啟動效果(このカードを捨て札にする→):只剩自己時不能使用
SELF_DISCARD = ("M-033", "M-059", "M-060", "M-061", "M-064", "M-067")


@pytest.mark.parametrize("number", SELF_DISCARD)
def test_self_discard_ability_refused_when_last_mamodo(number):
    g = setup()
    st = g.state
    slot = only(g, 0, number)
    assert code(g, ability(0, slot)) == "ability.last_mamodo"
    assert st.players[0].slots == [slot]


@pytest.mark.parametrize("number", ("M-033", "M-060", "M-067"))
def test_self_discard_ability_usable_with_other_mamodo(number):
    g = setup()
    st = g.state
    slot = add_slot(g, 0, number)
    submit(g, ability(0, slot))
    assert slot not in st.players[0].slots and len(st.players[0].slots) == 1


def test_petrified_other_mamodo_counts_on_field():
    # 石版状態的魔物也算在場上:另一體是石版状態時可以棄掉自己
    g = setup()
    st = g.state
    petrify_slot(g, [], 0, st.players[0].slots[0], "S-179")
    slot = add_slot(g, 0, "M-033")
    submit(g, ability(0, slot))
    assert [s.petrified for s in st.players[0].slots] == [True]


def test_stack_keeping_under_card_not_limited():
    # M-027:棄掉時留下下層的「バルトロ(本体)」,不會讓場上變成 0 體 → 不受這條限制(M-027 不是自棄,只驗證判斷)
    from gash.engine.effects.primitives import empties_own_field
    g = setup()
    slot = only(g, 0, "M-028")
    slot.stack.append("M-027")
    assert not empties_own_field(g, 0, slot)
    assert empties_own_field(g, 0, only(g, 0, "M-033"))


def test_m080_battle_intrusion_refused_when_last_mamodo():
    # 《バトル乱入》このカードを捨て札にする→このバトルの、相手の攻撃1つを無効にする
    g = setup(("M-001", "S-001"), ("M-001",))
    st = g.state
    bj = only(g, 1, "M-080")
    battle_in(g, 2)
    submit(g, {"type": "no_defense", "player": 1})
    submit(g, {"type": "pass", "player": 0})
    assert code(g, ability(1, bj)) == "ability.last_mamodo"


def test_m032_jammer_not_offered_when_last_mamodo():
    # 《おでかけガッシュ》このカードを捨て札にする→相手が直前に使ったイベントカード1つを無効にする
    g = setup(("M-001", "E-018"), ("M-032",))
    st = g.state
    st.players[1].mp = 5
    use(g)
    assert st.pending is None or st.pending.kind != "jammer_negate"
    assert [s.top for s in st.players[1].slots] == ["M-032"]


def test_m032_jammer_offered_with_other_mamodo():
    g = setup(("M-001", "E-018"), ("M-032",))
    st = g.state
    st.players[1].mp = 5
    add_slot(g, 1, "M-001")
    use(g)
    assert st.pending.kind == "jammer_negate" and st.pending.player == 1


def test_m080_jammer_not_offered_when_last_mamodo():
    # 《乱入》相手のバトルフェイズに、相手が直前に使ったイベントカード1つを無効にする
    g = setup(("M-001", "E-018"), ("M-001",))
    st = g.state
    st.players[1].mp = 5
    only(g, 1, "M-080")
    use(g)
    assert st.pending is None or st.pending.kind != "jammer_negate"


def _coin_event(p0_field):
    """玩家 0 使用 E-005(擲 2 枚),兩枚都反面;p0_field 為玩家 0 場上的魔物。"""
    from tests.test_coin_subphase import POS
    from tests.test_cards import book as full_book, game
    g = game(book0=full_book(p10="E-005"))
    g.rng = Rng(TAILS, TAILS)
    st = g.state
    st.players[0].slots.clear()
    for number in p0_field:
        add_slot(g, 0, number)
    st.players[1].mp = 0
    submit(g, {"type": "flip_pages", "player": 0, "count": 0})
    st.players[0].pos = POS
    submit(g, {"type": "use_book_card", "player": 0, "page": POS})
    return g


def test_m034_coin_not_offered_when_last_mamodo():
    # 《サーカスの特訓》このカードを捨て札にする→自分が投げたコイン1個をオモテにする
    g = _coin_event(("M-034",))
    st = g.state
    assert st.pending is None or st.pending.kind != "coin_confirm"
    assert [s.top for s in st.players[0].slots] == ["M-034"]


def test_m034_coin_offered_with_other_mamodo():
    g = _coin_event(("M-001", "M-034"))
    assert g.state.pending is not None and g.state.pending.kind == "coin_confirm"


# ---------------------------------------------------------------- E-019 / Ex-021

@pytest.mark.parametrize("event", ("E-019", "Ex-021"))
def test_event_refused_when_last_mamodo(event):
    g = setup(("M-001", event))
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "event.condition"


@pytest.mark.parametrize("event", ("E-019", "Ex-021"))
def test_event_both_choosable_with_two_mamodo(event):
    g = setup(("M-001", event))
    st = g.state
    b = add_slot(g, 0, "M-005")
    use(g)
    assert st.pending.kind == "pick_own_mamodo"
    assert {o["value"] for o in st.pending.options} == {st.players[0].slots[0].uid, b.uid}


def test_e019_discards_chosen_with_two_mamodo():
    g = setup(("M-001", "E-019"))
    st = g.state
    a = st.players[0].slots[0]
    b = add_slot(g, 0, "M-005")
    use(g)
    choose(g, b.uid)
    assert st.players[0].slots == [a]


def test_ex021_standby_judged_at_use():
    # 使用時有 2 體:結束階段選定的魔物成了唯一的魔物時照樣棄掉,之後由魔物消失處理從魔書放出
    g = setup(("M-001", "Ex-021", "M-005"))
    st = g.state
    a = st.players[0].slots[0]
    b = add_slot(g, 0, "M-030")
    use(g)
    choose(g, a.uid)
    st.players[0].slots.remove(b)                                              # 另一體離場
    to_end(g)
    assert a not in st.players[0].slots
    assert any(e for e in st.players[0].slots)                                 # 魔物消失處理放出了魔物


def test_snapshot_condition_for_e019():
    from gash.api.views import snapshot
    g = setup(("M-001", "E-019"))
    page = next(e for e in snapshot(g, 0)["players"][0]["open_pages"] if e["card"] == "E-019")
    assert page["condition_ok"] is False


# ---------------------------------------------------------------- 維持原狀的規則

def test_protect_with_injured_last_mamodo():
    # 以負傷的唯一魔物保護可以(傷害來自對手的攻擊)
    g = setup(("M-001", "S-001"), ("M-001",))
    st = g.state
    guard = st.players[1].slots[0]
    guard.injured = True
    battle_in(g, 2)
    submit(g, {"type": "no_defense", "player": 1})
    pass_effects(g)
    assert st.pending.kind == "protect" and guard.uid in {o["value"] for o in st.pending.options}
    choose(g, guard.uid)
    finish_damage(g)
    assert not st.players[1].slots


# ---------------------------------------------------------------- 掃描(D4)

def _clone(g):
    import copy
    from gash.engine.engine import Game
    return Game(state=copy.deepcopy(g.state), rng=copy.deepcopy(g.rng), db=g.db, jammer=copy.deepcopy(g.jammer))


def _empties(g, player=0):
    """場上 0 體,或排定了在結束階段棄掉唯一魔物的待命(待命依使用時判斷)。"""
    st = g.state
    slots = st.players[player].slots
    if not slots:
        return True
    only_uid = slots[0].uid if len(slots) == 1 else None
    return any(sb.kind == "end_phase_discard" and sb.owner == player and [player, only_uid] in sb.data["slots"]
               for sb in st.standby)


def _explore(g, command, depth=6):
    """在複本上送出 command,走過玩家 0 每個決策的所有選項(對手的決策取「不使用」或第一個),
    回傳會讓玩家 0 場上變成 0 體的選擇路徑;command 不合法時回傳 None。"""
    from gash.engine.engine import IllegalCommand
    g = _clone(g)
    try:
        submit(g, command)
    except IllegalCommand:
        return None
    bad = []

    def walk(g, path, depth):
        pd = g.state.pending
        if pd is None or depth == 0:
            if _empties(g):
                bad.append(path)
            return
        values = [o["value"] for o in pd.options] if pd.options else [None]
        if pd.player != 0:
            values = [None] if None in values else values[:1]
        for v in values[:4]:
            h = _clone(g)
            try:
                submit(h, {"type": "choose", "player": pd.player, "value": v})
            except IllegalCommand:
                continue
            walk(h, path + [v], depth - 1)

    walk(g, [], depth)
    return bad


def test_scan_no_effect_empties_own_field():
    """場上只有 1 體時,自己的事件卡、非戰鬥戰術與魔物的啟動效果,解決後都不會讓場上變成 0 體
    (含排定結束階段棄掉唯一魔物的待命)。解決途中暫時 0 體後放出的(M-062、S-043)解決後有魔物,不列入。"""
    from gash.engine.cards import pending_cards
    from gash.engine.effects import registry as reg
    pending = pending_cards()
    leaks = []
    numbers = sorted(set(reg.EVENT) | set(reg.SPELL_NONBATTLE))
    for number in numbers:
        if number in pending:
            continue
        g = setup(("M-001", number), mp=20)
        g.state.players[0].pos = 2
        bad = _explore(g, {"type": "use_book_card", "player": 0, "page": 2})
        if bad:
            leaks.append((number, bad[0]))
    for number, spec in reg.ACTIVATED.items():
        if number in pending or g.db[number].type != "mamodo":
            continue
        g = setup(mp=20)
        slot = only(g, 0, number)
        bad = _explore(g, ability(0, slot))
        if bad:
            leaks.append((number, bad[0]))
    assert leaks == [], "\n".join(map(str, leaks))


def test_scan_self_discard_jammers_and_coin_sources():
    """干擾(discard_self)與擲幣改正面的魔物:場上只有牠時不列為可用(時機條件另外滿足)。"""
    from gash.engine.effects import registry as reg
    from gash.engine.effects.primitives import _set_heads_sources
    from gash.engine.engine import _jammer_holders
    from gash.engine.cards import pending_cards
    pending = pending_cards()
    leaks = []
    for number, spec in reg.JAMMER.items():
        g = setup(mp=20)
        if number in pending or not spec.get("discard_self") or g.db[number].type != "mamodo":
            continue                                                           # 搭檔 / 卡區的卡不影響場上魔物
        st = g.state
        only(g, 1, number)                                                     # 對手回合的戰鬥階段
        st.action_player = 1
        for on in ("mamodo_effect", "event", "partner_effect", "spell"):
            if any(n == number and s.get("zone") == "mamodo" for n, _, s in _jammer_holders(g, 1, on)):
                leaks.append((number, on))
        add_slot(g, 1, "M-001")
        assert any(n == number for on in ("mamodo_effect", "event") for n, _, _ in _jammer_holders(g, 1, on)), number
    for number in reg.COIN_SET_HEADS:
        if number in pending or setup().db[number].type != "mamodo":
            continue
        g = setup()
        only(g, 0, number)
        if _set_heads_sources(g, 0):
            leaks.append((number, "coin"))
        add_slot(g, 0, "M-001")
        assert _set_heads_sources(g, 0), number
    assert leaks == [], "\n".join(map(str, leaks))
