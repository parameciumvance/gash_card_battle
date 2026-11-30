"""( ) つき名稱的魔物(card-effects「依家族疊放只看名字」、game-engine「場上卡片的放出與上限」,stack-by-name)。
依 atwiki よくある質問(pages/132)「変身する魔物」Q2、Q3、Q5 與わかりにくいルール(pages/2078)「同名のカード」;
使用者確認(2026-11-25)。
"""
import pytest

from gash.engine.engine import IllegalCommand, play_block, submit
from gash.engine.state import MamodoSlot
from tests.test_level2 import book, mk, to_battle


def setup(*cards, mp=10):
    g, _ = mk(book(*cards), book("M-001"))
    g.state.players[0].mp = g.state.players[1].mp = mp
    to_battle(g, 0)
    return g


def give(g, *stack):
    s = MamodoSlot(uid=g.state.next_uid(), stack=list(stack))
    g.state.players[0].slots.append(s)
    return s


def code(g, command):
    with pytest.raises(IllegalCommand) as e:
        submit(g, command)
    return e.value.code


def use(g, page=2):
    return submit(g, {"type": "use_book_card", "player": 0, "page": page})


def pick(g, value):
    submit(g, {"type": "choose", "player": g.state.pending.player, "value": value})


# ---------------------------------------------------------------- 疊放:( ) 內不同的型態可以疊,完全同名不能疊

def test_go_shudoruk_stacks_on_shudoruk_form():
    # 変身 Q2:「ウマゴン(シュドルク形態)」に「ウマゴン(ゴウ・シュドルク形態)」を重ねられる
    g = setup("M-045", "S-135", "S-029", "S-029", "S-029", "S-029", "S-029", "M-074")
    uma = g.state.players[0].slots[0]
    uma.stack.append("M-046")
    use(g)
    if g.state.pending is not None:
        pick(g, 8)
    assert uma.stack == ["M-045", "M-046", "M-074"]


def test_discarding_top_of_three_keeps_shudoruk_form():
    g = setup("M-045")
    uma = g.state.players[0].slots[0]
    uma.stack += ["M-046", "M-074"]
    submit(g, {"type": "use_action_effect", "player": 0, "zone": "mamodo", "slot_uid": uma.uid})
    assert uma.stack == ["M-045", "M-046"] and "M-074" in g.state.players[0].discard


def test_same_form_name_cannot_stack():
    # 変身 Q3:カード名がまったく同じな変身後の魔物は重ねられない(M-046 與 Ex-077 同名)
    g = setup("M-045", "S-086", "S-029", "S-029", "S-029", "S-029", "S-029", "Ex-077")
    g.state.players[0].slots[0].stack.append("M-046")
    assert code(g, {"type": "use_book_card", "player": 0, "page": 2}) == "spell.condition"


def test_m047_cannot_stack_on_m047():
    g = setup("M-001", "M-047")
    g.state.players[0].slots[0].stack.append("M-047")
    assert play_block(g, 0, "M-047") == "no_base"


# ---------------------------------------------------------------- 同名:( ) 內不同也算同名

def test_base_form_blocked_while_transformed_on_field():
    # 変身 Q5:変身後の魔物がいるときに、新たに変身前の魔物は出せない(同じ名前の魔物としてあつかう)
    g = setup("M-001", "M-006")
    give(g, "M-006", "M-007")
    assert play_block(g, 0, "M-006") == "same_name"


def test_zofis_lord_and_zofis_not_together():
    g = setup("M-001", "Ex-076")
    give(g, "M-022")
    assert play_block(g, 0, "Ex-076") == "same_name"


def test_robnos_two_clones_allowed():
    # M-024「ロブノス（分身体）」を場に2体までおくことができる
    g = setup("M-001", "M-024")
    give(g, "M-024")
    assert play_block(g, 0, "M-024") is None
    g.state.players[0].slots[0].stack = ["M-024"]                         # 第 1 頁的魔物換成分身体:場上 2 隻
    assert play_block(g, 0, "M-024") == "same_name"


@pytest.mark.parametrize("on_field, playing", [("M-025", "M-024"), ("M-024", "M-025")])
def test_robnos_clone_and_full_body_not_together(on_field, playing):
    # 分身体的例外只限「ロブノス（分身体）」;完全体與分身体 ( ) 內不同,照同名處理(使用者確認)
    g = setup("M-001", playing)
    give(g, on_field)
    assert play_block(g, 0, playing) == "same_name"


def test_ex046_pair_needs_different_name_ignoring_parentheses():
    # Ex-046 的 2 張要能同時放出:ゾフィス與ゾフィス（ロード）算同名,不能成對
    from gash.engine.effects.tree import DeployableMamodoInOwnBook
    g = setup("M-001", "M-022", "Ex-076")
    g.state.players[0].slots.clear()
    assert DeployableMamodoInOwnBook(pair=True).options(g, {"player": 0}) == []
