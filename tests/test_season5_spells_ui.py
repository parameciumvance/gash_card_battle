"""第 5 賽季戰術第 1 批的前端顯示(battle-ui「個別卡片效果的記錄與作用中效果」,season5-spells-basic)。
作用中效果裡的戰術名稱(引擎以日文名稱比對)以該語言的卡名顯示。需要 playwright 與 Chromium。
"""
from tests.test_choice_ui import start


def test_named_spell_effects_show_localized_names(page):
    start(page)
    texts = page.evaluate("""(() => {
        const base = {owner: 0, target_player: 0, target_slot: null, duration: 'turn', created_turn: S.turn_no};
        return [
          effectText({...base, type: 'modifier', kind: 'spell_cost_zero_named', source: 'S-159',
                      names: ['ゴウ・レドルク', 'ガル・レドルク']}),
          effectText({...base, type: 'modifier', kind: 'spell_named', source: 'PR-010',
                      mamodo: 'ガッシュ・ベル', name: 'ザケル', cost: -1, power: 2000}),
          effectText({...base, type: 'modifier', kind: 'negate_attack_upto', source: 'Ex-086',
                      target_player: 1, value: 8000}),
        ];
    })()""")
    p0, p1 = page.evaluate("[pname(0), pname(1)]")
    assert texts[0] == f"{p0} 的戰術「高・雷多嚕克、加魯・雷多嚕克」費用為 0"
    assert "「薩喀爾」" in texts[1]
    assert texts[2] == f"{p1} 合計魔力 8000 以下的攻擊無效"
    assert not any(ch in "".join(texts) for ch in "ゴウガルザケ")                 # 沒有日文原名
