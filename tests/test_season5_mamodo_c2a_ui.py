"""第 5 賽季魔物 C2a 的選項標籤、效果列表與戰鬥紀錄文字(season5-mamodo-c2a)。"""
from tests.test_choice_ui import start


def test_m095_choice_labels(page):
    start(page)
    labels = page.evaluate("""['wood_damage_own', 'wood_damage_opponent', 'damage_plus_one', 'damage_minus_one']
        .map((label) => choiceLabel({value: label, label}, []))""")
    assert labels == ["自己使用的「木」屬性戰術", "對手使用的「木」屬性戰術", "傷害 +1", "傷害 −1"]


def test_effect_texts(page):
    # M-088 的防禦費用 0、M-091 的不能保護、M-095 的傷害增減、PR-017 的保護者入墓、M-107 的搭檔不被棄掉
    start(page)
    texts = page.evaluate("""[
        effectText({type: 'standby', kind: 'spell_free', source: 'M-088', owner: 0, mamodo: 'ウォンレイ',
                    side: 'defense', created_turn: S.turn_no}),
        effectText({type: 'standby', kind: 'no_protect_spell', source: 'M-091', owner: 0, mamodo: 'ガッシュ・ベル',
                    created_turn: S.turn_no}),
        effectText({type: 'modifier', kind: 'attr_damage_delta', source: 'M-095', owner: 0, target_player: 1,
                    target_slot: null, amount: -1, attr: '木', duration: 'battle', created_turn: S.turn_no}),
        effectText({type: 'modifier', kind: 'protect_discard_self', source: 'PR-017', owner: 0, target_player: 0,
                    target_slot: S.players[0].slots[0].uid, amount: 0, duration: 'turn', created_turn: S.turn_no}),
        effectText({type: 'modifier', kind: 'restriction', flag: 'partner_no_discard', source: 'M-107', owner: 0,
                    target_player: 1, target_slot: null, amount: 0, duration: 'turn', created_turn: S.turn_no}),
        pname(1), cname(S.players[0].slots[0].top), mamodoName('ウォンレイ')]""")
    free, no_protect, wood, protect, partner, opp, top, wong = texts
    assert free.startswith("本回合 1 次:以 ") and wong in free and "防禦" in free and "3 以下" not in free
    assert "對手不能保護攻擊的傷害" in no_protect
    assert wood == f"{opp} 這場戰鬥使用的木屬性戰術,傷害 -1"
    assert protect == f"保護 {top} 的攻擊傷害的魔物入墓(沒有受到傷害也一樣)"
    assert partner == f"{opp} 場上的搭檔不會被棄掉,{opp} 也不能棄掉搭檔"


def test_partner_discard_prevented_log(page):
    start(page)
    name, p012, m107 = page.evaluate("[pname(0), cname('P-012'), cname('M-107')]")
    line = page.evaluate("logLine({type: 'partner_discard_prevented', player: 0, card: 'P-012', source: 'M-107'})")
    assert line == f"{name} 的「{p012}」沒有被棄掉(「{m107}」)"
