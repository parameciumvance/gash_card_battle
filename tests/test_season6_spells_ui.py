"""第 6 賽季戰術第 1 批的前端(battle-ui「追加費用與效果選擇的選項文字」,season6-spells-basic)。

Run: python -m pytest tests/test_season6_spells_ui.py -q
"""
from tests.test_choice_ui import sent, set_pending, start

BUTTONS = "#action-bar .choice-prompt .choice-options button"


def test_extra_cost_damage_only(page):
    # S-183:每追加 1 費用只增加傷害,不顯示「魔力 +0」
    p = start(page)
    opts = [{"value": v, "label": "extra_cost", "amount": v, "power": 0, "damage": v} for v in (0, 1, 2)]
    set_pending(page, {"kind": "spell_extra_cost", "player": p, "source": "S-183", "options": opts})
    assert page.locator(BUTTONS).all_text_contents() == ["不追加", "追加 1(傷害 +1)", "追加 2(傷害 +2)"]
    page.locator(BUTTONS).nth(1).click()
    assert sent(page) == [{"type": "choose", "player": p, "value": 1}]


def test_extra_cost_power_only(page):
    # S-097:追加只增加魔力,不顯示「傷害 +0」
    p = start(page)
    opts = [{"value": v, "label": "extra_cost", "amount": v, "power": v * 2000, "damage": 0} for v in (0, 2)]
    set_pending(page, {"kind": "spell_extra_cost", "player": p, "source": "S-097", "options": opts})
    assert page.locator(BUTTONS).all_text_contents() == ["不追加", "追加 2(魔力 +4000)"]


def test_s204_effect_choice_labels(page):
    p = start(page)
    set_pending(page, {"kind": "pick_effect", "player": p, "source": "S-204",
                       "options": [{"value": "power", "label": "power_plus_2000"},
                                   {"value": "damage", "label": "damage_plus_one"}]})
    assert page.locator("#action-bar .choice-options button").all_text_contents() == ["魔力 +2000", "傷害 +1"]


def test_effect_order_buttons(page):
    # S-185 與【カウンター】同時發生:回合玩家選先解決哪一個(season6-spells-advanced)
    p = start(page)
    opts = [{"value": "lose", "label": "end_phase_effect", "card": "S-185"},
            {"value": "counter", "label": "end_phase_effect", "card": "Ex-014"}]
    set_pending(page, {"kind": "effect_order", "player": p, "source": None, "options": opts})
    assert page.locator("#action-bar .choice-title").inner_text().endswith("選擇先解決哪一個效果")
    names = page.evaluate("[cname('S-185'), cname('Ex-014')]")
    assert page.locator(BUTTONS).all_text_contents() == [f"先解決「{names[0]}」(S-185)", f"先解決「{names[1]}」(Ex-014)"]
    page.locator(BUTTONS).nth(1).click()
    assert sent(page) == [{"type": "choose", "player": p, "value": "counter"}]
