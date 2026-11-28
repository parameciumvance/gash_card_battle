"""第 5 賽季魔物 C2b 的效果列表與戰鬥紀錄文字(season5-mamodo-c2b)。"""
from tests.test_choice_ui import start


def test_effect_texts(page):
    # M-092 的結束階段效果、S-153 的對手攻擊時擲幣與時效
    start(page)
    texts = page.evaluate("""[
        effectText({type: 'standby', kind: 'end_phase_tree', source: 'M-092', owner: 0, expires: 'turn',
                    created_turn: S.turn_no}),
        effectText({type: 'standby', kind: 'on_attack', source: 'S-153', owner: 0, expires: 'next_turn',
                    opponent_attack: true, created_turn: S.turn_no}),
        effectText({type: 'standby', kind: 'on_attack', source: 'M-055', owner: 0, expires: 'next_battle',
                    created_turn: S.turn_no}),
        effectWhen({type: 'standby', kind: 'on_attack', source: 'S-153', owner: 0, expires: 'next_turn',
                    created_turn: S.turn_no})]""")
    revive, s153, m055, when = texts
    assert revive == "本回合結束階段:解決效果"
    assert s153.startswith("對手的回合中:對手每次攻擊時擲硬幣")
    assert m055 == "下一場戰鬥:攻擊時解決效果"                         # M-055 的文字不變
    assert when == "至下一回合結束"


def test_mp_gain_replaced_log(page):
    start(page)
    p0, p1, m089 = page.evaluate("[pname(0), pname(1), cname('M-089')]")
    line = page.evaluate("logLine({type: 'mp_gain_replaced', from_player: 1, to_player: 0, amount: 5, source: 'M-089'})")
    assert line == f"{p1} 的 MP 增加 5 被「{m089}」改成 {p0} 增加"
