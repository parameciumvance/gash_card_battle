"""Ex-096 的前端顯示(ex096-field-discard-jammer):翻開頁的使用按鈕停用並顯示原因、干擾選項的文字、
留下卡的決策標題。需要 playwright 與 Chromium。
"""
from tests.test_choice_ui import PROMPT, set_pending, start
from tests.test_disabled_reasons_ui import actions, to_nonbattle, tweak, zoom_page


def test_open_page_button_disabled_with_reason(page):
    tp, me = to_nonbattle(page, "turn")
    tweak(page, f"S.players[{me}].open_pages[0] = {{...S.players[{me}].open_pages[0], card: 'Ex-096'}}")
    zoom_page(page, me, "Ex-096")
    assert actions(page) == [["使用", False, "只能在對手的行動之後當作干擾使用"]]


def test_jammer_option_text(page):
    p = start(page)
    set_pending(page, {"kind": "jammer_negate", "player": p, "source": "Ex-096", "info": {}, "options": [
        {"value": None, "label": "skip"},
        {"value": "Ex-096", "label": "jammer_use", "card": "M-087", "jammer": "Ex-096", "named": False,
         "cost": 0, "discard": False, "coin": False, "redo": None, "event": True}]})
    text = page.evaluate("choiceLabel(S.pending.options[1])")
    assert text.startswith("使用這張事件卡(費用 0),使") and "{" not in text


def test_keep_choice_title(page):
    p = start(page)
    uid = page.evaluate("(p) => S.players[p].slots[0].uid", p)
    card = page.evaluate("(p) => S.players[p].slots[0].top", p)
    set_pending(page, {"kind": "pick_field_card_to_keep", "player": p, "source": "Ex-096", "info": {}, "options": [
        {"value": f"{p}:mamodo:{uid}", "card": card, "zone": "slot", "player": p, "slot": uid}]})
    assert "選擇要留下的卡(其餘棄掉)" in page.locator(PROMPT).inner_text()
