"""第 5 賽季戰術第 2 批的前端顯示(season5-spells-2):保護的 MP 代價(S-172)、賦予的魔物效果攻擊(S-165 / S-171)、
限定範圍的「不能保護時仍可保護」(S-155)。需要 playwright 與 Chromium。
"""
from tests.test_choice_ui import start


def test_protect_damage_text_shows_mp_cost(page):
    start(page)
    texts = page.evaluate("""[
        protectDamageText({kind: 'book', player: 1, amount: 3, slot: null, injured: false, lethal: false,
                           protect_mp_cost: 3}),
        protectDamageText({kind: 'book', player: 1, amount: 3, slot: null, injured: false, lethal: false}),
    ]""")
    cost = page.evaluate("t('choice.protect_damage.mp_cost', {n: 3})")
    assert texts[0].endswith(cost) and "3" in cost and cost not in texts[1]


def test_effect_texts(page):
    start(page)
    texts = page.evaluate("""(() => {
        const base = {type: 'modifier', owner: 0, target_player: 0, target_slot: null, duration: 'battle',
                      created_turn: S.turn_no};
        return [
          effectText({...base, kind: 'granted_attack', source: 'S-165', mamodo: 'キッド', power: 6000, damage: 2}),
          effectText({...base, kind: 'protect_anyway', source: 'S-155', mamodo: 'コルル'}),
          t('choice.title.pick_opponent_non_mamodo_card'),
        ];
    })()""")
    kid, korulu = page.evaluate("[mamodoName('キッド'), mamodoName('コルル')]")
    assert kid in texts[0] and korulu in texts[1] and texts[1].count(korulu) == 2
    assert all(t and "{" not in t and "effect." not in t and "choice." not in t for t in texts)


def test_protector_mp_cost_warning(page):
    # S-172:只有要付 MP 的保護者在「選擇」上方標示代價;免付的(E-031 / M-042)沒有
    from tests.test_choice_ui import set_pending, two_same_mamodo
    p = start(page)
    uids = two_same_mamodo(page, p)
    top = page.evaluate("(p) => S.players[p].slots[0].top", p)
    options = [{"value": None, "label": "no_protect"},
               {"value": uids[0], "card": top, "zone": "slot", "player": p, "slot": uids[0]},
               {"value": uids[1], "card": top, "zone": "slot", "player": p, "slot": uids[1], "mp_cost": 3}]
    set_pending(page, {"kind": "protect", "player": p, "source": "S-172", "options": options})
    cost = page.evaluate("t('ui.protect_mp_cost', {n: 3})")
    slot = page.locator(f'[data-zone-kind="mamodo"][data-slot-uid="{uids[1]}"]')
    slot.click()
    assert page.locator("#card-menu .card-menu-warning").text_content() == cost
    page.keyboard.press("Escape")
    page.locator(f'[data-zone-kind="mamodo"][data-slot-uid="{uids[0]}"]').click()
    assert page.locator("#card-menu .card-menu-warning").count() == 0
