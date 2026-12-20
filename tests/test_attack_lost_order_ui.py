"""攻擊失敗時的效果的順序的前端(attack-lost-effect-order):對話框寫出魔力勝負的結果與附卡號的選項;
M-071 解決時只聚焦一次。以引擎實際產生的事件與決策驗證。

Run: python -m pytest tests/test_attack_lost_order_ui.py -q
"""
import json

from tests.test_attack_lost_order import GASH, lost_game, three_way
from tests.test_choice_ui import sent, set_pending, start
from tests.test_effect_visibility_ui import steps_of
from tests.test_level3 import choose, pass_effects

BUTTONS = "#action-bar .choice-prompt .choice-options button"


def plain(value):
    return json.loads(json.dumps(value))


def card_steps(page, events, me=0):
    return [s["card"] for s in steps_of(page, 0, events, me) if s["kind"] == "card"]


def test_order_dialog_shows_showdown_and_three_effects(page):
    p = start(page)
    g, _ = three_way()
    pending = g.state.pending
    set_pending(page, {"kind": "effect_order", "player": p, "source": None,
                       "options": plain(pending.options), "info": plain(pending.info)})
    names = page.evaluate("['M-071', 'S-185', 'S-180'].map((n) => cname(n))")
    assert page.locator(BUTTONS).all_text_contents() == [
        f"先解決「{n}」({c})" for n, c in zip(names, ("M-071", "S-185", "S-180"))]
    cause = page.locator("#action-bar .choice-cause").inner_text()
    assert cause.startswith("誘發原因:") and "魔力勝負" in cause and "防禦方獲勝" in cause
    page.locator(BUTTONS).nth(0).click()
    assert sent(page) == [{"type": "choose", "player": p, "value": "attack_lost_mp"}]


def test_chosen_effects_focused_once_in_order(page):
    g = lost_game(mp=5)
    pass_effects(g)
    n = len(g.events)
    choose(g, "counter")
    for me in (0, 1):
        assert card_steps(page, plain(g.events[n:]), me) == ["S-180", "M-071"]


def test_m071_alone_focused_once(page):
    g = lost_game((GASH, "S-001"))
    pass_effects(g)
    at = next(i for i, e in enumerate(g.events) if e["type"] == "showdown")
    assert card_steps(page, plain(g.events[at:])) == ["M-071"]
