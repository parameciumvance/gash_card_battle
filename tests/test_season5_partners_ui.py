"""第 5 賽季搭檔卡的前端顯示(season5-partners):P-053 擋下的魔物效果攻擊的停用原因、P-056 的待命文字。
需要 playwright 與 Chromium。
"""
from tests.test_choice_ui import start
from tests.test_season5_mj12_ui import zoom_buttons


def test_mamodo_attack_disabled_by_p053(page):
    p = start(page)
    page.evaluate("""(p) => {
        S = {...S, turn_player: p, action_player: p, phase: 'battle', battle: null, battle_in: null, pending: null,
             players: S.players.map((ps, i) => i !== p ? ps : {...ps, mp: 5, slots: ps.slots.map((s, j) => j !== 0 ? s : {
                 ...s, mamodo_attacks: [{ability: 'mamodo_attack:' + s.top, source: s.top, mp_cost: 1, power: 6500,
                 damage: 1, per_turn: 1, used: 'book_damage_blocked'}]})})};
        render();
    }""", p)
    uid = page.evaluate("(p) => S.players[p].slots[0].uid", p)
    top = page.evaluate("(p) => S.players[p].slots[0].top", p)
    page.evaluate(f"zoom('{top}', {{kind: 'slot', p: {p}, uid: {uid}}})")
    label = page.evaluate("t('ui.mamodo_attack', {power: 6500, dam: 1})")
    btn = zoom_buttons(page).filter(has_text=label)
    assert btn.count() == 1 and not btn.is_enabled()
    reason = page.evaluate("t('error.attack.book_damage_blocked')")
    assert reason in page.locator("#zoom-actions").inner_text()


def test_standby_text(page):
    start(page)
    text = page.evaluate("""effectText({type: 'standby', kind: 'opponent_spell_cost_up', source: 'P-056', owner: 0,
                                        amount: 3, created_turn: S.turn_no})""")
    assert text and "3" in text and "{" not in text and "effect." not in text
