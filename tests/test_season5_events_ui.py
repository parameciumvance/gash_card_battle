"""第 5 賽季事件卡的前端顯示(season5-events):新選項、作用中效果的文字,Ex-054 / E-056 封鎖文字的時效。
需要 playwright 與 Chromium。
"""
from tests.test_choice_ui import start


def test_choice_labels(page):
    start(page)
    texts = page.evaluate("""[
        choiceLabel({value: 3, label: 'mp_amount', amount: 3}, []),
        choiceLabel({value: 'heal', label: 'heal_all_injured_both'}, []),
        t('choice.title.pick_mp_amount'), t('choice.title.pick_own_partner'),
    ]""")
    assert "3" in texts[0]
    assert all(t and "{" not in t and "choice." not in t for t in texts)


def test_effect_texts(page):
    start(page)
    texts = page.evaluate("""(() => {
        const base = {type: 'modifier', owner: 0, target_player: 1, target_slot: null, duration: 'turn',
                      created_turn: S.turn_no, kind: 'restriction'};
        return [
          effectText({...base, flag: 'partner_locked', source: 'E-056', card: 'P-001'}),
          effectText({...base, flag: 'partner_locked', source: 'Ex-054', card: 'P-001', phase: 'battle'}),
          effectText({...base, flag: 'no_partner_attach', source: 'E-055', duration: 'game'}),
          effectText({...base, kind: 'partner_guard', flag: null, source: 'PR-014', card: 'P-001', duration: 'game'}),
          effectText({type: 'standby', kind: 'end_phase_present', source: 'E-059', owner: 0, expires: 'end_turn',
                      created_turn: S.turn_no}),
        ];
    })()""")
    battle = page.evaluate("t('effect.restriction.partner_locked.battle', {target: '', card: ''})")
    assert texts[0] != texts[1] and texts[1].endswith(battle.split("」")[-1])
    assert all(t and "{" not in t and "effect." not in t for t in texts)
