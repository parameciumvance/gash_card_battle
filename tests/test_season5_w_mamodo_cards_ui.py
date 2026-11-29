"""第 5 賽季 W 魔物卡的前端顯示(season5-w-mamodo-cards):M-105 的持續效果文字。
PR-015 的減費是費用明細的 cost_bonus 項目(共用的「費用加減『卡名』」),不需另外的文字。
需要 playwright 與 Chromium。
"""
from tests.test_choice_ui import start


def test_m105_effect_text(page):
    p = start(page)
    uid = page.evaluate("(p) => S.players[p].slots[0].uid", p)
    text = page.evaluate("""([p, uid]) => effectText({type: 'modifier', kind: 'ignore_spell_block', source: 'M-105',
        owner: p, target_player: p, target_slot: uid, duration: 'turn', created_turn: S.turn_no})""", [p, uid])
    assert text and "{" not in text and "effect." not in text
    assert page.evaluate("t('effect.modifier.ignore_spell_block', {target: ''})").strip() in text

