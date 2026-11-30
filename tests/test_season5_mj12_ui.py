"""場上卡效果攻擊的操作與顯示(battle-ui「場上卡效果攻擊的操作與顯示」,season5-mj12)。需要 playwright 與 Chromium。

Run: python -m pytest tests/test_season5_mj12_ui.py -q
"""
from tests.test_choice_ui import start
from tests.test_level3_ui import debug_edit
from tests.test_timing_ui import send, start_as


def zoom_buttons(page):
    page.wait_for_function("!document.getElementById('zoom-overlay').classList.contains('hidden')")
    return page.locator("#zoom-actions button")


def attack_label(page):
    return page.evaluate("t('ui.field_attack', {power: 6000, dam: 1})")


def test_mj007_attack_button_declares_field_attack(page):
    tp, _ = start_as(page, "all")
    debug_edit(page, f"data.players[{tp}].book[1] = 'MJ-007'; data.players[{tp}].mp = 5;")
    send(page, tp, {"type": "flip_pages", "count": 0})
    page.wait_for_function(f"S.phase === 'battle' && S.players[{tp}].open_pages.some((e) => e.card === 'MJ-007')")
    send(page, tp, {"type": "play_card", "page": 2})
    page.wait_for_function(f"S.players[{tp}].field_cards.length === 1")
    send(page, 1 - tp, {"type": "pass"})
    page.wait_for_function(f"S.action_player === {tp}")
    uid = page.evaluate(f"S.players[{tp}].field_cards[0].uid")
    page.evaluate(f"zoom('MJ-007', {{kind: 'field', p: {tp}, uid: {uid}}})")
    btn = zoom_buttons(page).filter(has_text=attack_label(page))
    assert btn.count() == 1 and btn.is_enabled()
    btn.click()
    page.wait_for_function("S.battle_in && S.battle_in.field_attack")
    assert page.evaluate("cname('MJ-007')") in page.locator("#battle-stage").inner_text()
    assert page.locator('#battle-stage .stage-card[data-card="MJ-007"]').count() == 1


def test_mj007_attack_disabled_with_reason(page):
    p = start(page)
    page.evaluate("""(p) => {
        S = {...S, players: S.players.map((ps, i) => i !== p ? ps : {...ps, field_cards: [
            {uid: 991, card: 'MJ-007', ability: null, ability_used: false, ability_block: null,
             attack: {mp_cost: 1, power: 6000, damage: 1}, attack_block: 'used'}]})};
        render();
    }""", p)
    page.evaluate(f"zoom('MJ-007', {{kind: 'field', p: {p}, uid: 991}})")
    btn = zoom_buttons(page).filter(has_text=attack_label(page))
    assert btn.count() == 1 and not btn.is_enabled()
    assert page.evaluate("t('ui.ability.used_turn')") in page.locator("#zoom-actions").inner_text()


def test_stage_shows_field_card_as_attacker(page):
    p = start(page)
    page.evaluate("""(p) => {
        S = {...S, battle: {attacker: p, step: 'defense', attack_spell: null, attack_slot: null, attack_card: 'MJ-007',
            attack_negated: false, attack_undefendable: false, defense_spell: null, defense_slot: null,
            defense_negated: false, attacker_total: 6000, defender_total: 0,
            attacker_breakdown: [{kind: 'fixed', source: 'MJ-007', amount: 6000}], defender_breakdown: []}};
        render();
    }""", p)
    stage = page.locator("#battle-stage")
    assert page.evaluate("cname('MJ-007')") in stage.inner_text()
    assert page.locator('#battle-stage .stage-card[data-card="MJ-007"]').count() == 1


def test_log_lines(page):
    start(page)
    lines = page.evaluate("""[
        logLine({type: 'battle_in_check', attacker: 0, spell: null, card: 'MJ-007', field_uid: 1}),
        logLine({type: 'battle_started', attacker: 0, spell: null, mamodo: null, card: 'MJ-007'}),
        logLine({type: 'field_attack_declared', player: 0, card: 'MJ-007'}),
        logLine({type: 'field_attack_failed', player: 0, card: 'MJ-007'}),
    ]""")
    name = page.evaluate("cname('MJ-007')")
    assert all(line and name in line and "{" not in line for line in lines)
