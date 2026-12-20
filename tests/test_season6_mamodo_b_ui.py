"""第 6 賽季魔物第 2 批的前端(season6-mamodo-b):M-115 / M-116 / M-117 擋下時的停用原因與作用中的效果文字。
需要 playwright 與 Chromium。"""
import pytest

from tests.test_choice_ui import start
from tests.test_season6_mamodo_a_ui import buttons

REASONS = {"reduce_mp": "對手的效果使你不能使用減少對手 MP 的效果",
           "turn_book": "對手的效果使你不能使用翻對手魔書的效果",
           "turn_back": "對手的效果使你不能使用回翻自己魔書的效果"}


def my_action(page, p):
    page.evaluate("(p) => { S = {...S, phase: 'battle', action_player: p, pending: null}; render(); }", p)


@pytest.mark.parametrize("category", REASONS)
def test_activated_ability_disabled_with_reason(page, category):
    p = start(page)
    my_action(page, p)
    ability = {"mode": "discard", "timing": "nonbattle"}
    result = page.evaluate("([p, ab, block]) => abilityUsableNow(p, ab, null, block)", [p, ability, f"{category}_locked"])
    assert result == {"ok": False, "reason": REASONS[category]}
    assert page.evaluate("([p, ab]) => abilityUsableNow(p, ab, null, null).reason", [p, ability]) != REASONS[category]


@pytest.mark.parametrize("category", REASONS)
def test_event_disabled_with_reason(page, category):
    p = start(page)
    my_action(page, p)
    entry = {"page": 2, "card": "E-018", "cost": 0, "condition_ok": True}
    [b] = buttons(page, p, {**entry, "effect_lock": category})
    assert b["disabled"] and b["reason"] == REASONS[category]
    [free] = buttons(page, p, entry)
    assert free["reason"] != REASONS[category]


def test_nonbattle_spell_disabled_with_reason(page):
    p = start(page)
    my_action(page, p)
    page.evaluate("(p) => { S.players[p].mp = 10; }", p)
    uid = page.evaluate("(p) => S.players[p].slots[0].uid", p)
    entry = {"page": 2, "card": "S-093", "cost": 1, "condition_ok": True, "users": [uid], "effect_lock": "reduce_mp"}
    result = buttons(page, p, entry)
    assert result and all(b["disabled"] for b in result) and REASONS["reduce_mp"] in [b["reason"] for b in result]


def test_active_effects_have_text(page):
    p = start(page)
    for source, kind in (("M-115", "reduce_mp_lock"), ("M-116", "turn_book_lock"), ("M-117", "turn_back_lock"),
                         ("M-119", "protect_anyway"), ("M-120", "deploy_from_book_lock")):
        text = page.evaluate("(e) => effectText(e)", {"type": "static", "kind": kind, "source": source, "owner": 1 - p,
                                                      "target_player": p, "target_slot": None})
        assert text and "{" not in text and kind not in text and "effect." not in text
