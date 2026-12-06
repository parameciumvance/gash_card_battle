"""多個魔物效果攻擊的按鈕(season6-granted-abilities;battle-ui「多個魔物效果攻擊的按鈕」)。
需要 playwright 與 Chromium。以本機測試模式操作,注入假的快照。

Run: python -m pytest tests/test_granted_abilities_ui.py -q
"""
import json
from pathlib import Path

from tests.test_choice_ui import sent, start

DATA = Path(__file__).resolve().parent.parent / "data"


def ganz(page, p, used207=False):
    """自己第 1 隻魔物換成ガンツ(Ex-080),有 S-207 / S-208 賦予的攻擊;回傳魔物 uid。"""
    return page.evaluate("""([p, used207]) => {
        const atk = (src, dam, used) => ({ability: `granted_attack:${src}:1`, source: src, mp_cost: 0,
                                          power: 6000, damage: dam, per_turn: 1, used});
        S = {...S, phase: 'battle', turn_player: p, action_player: p, battle: null, battle_in: null, pending: null,
             players: S.players.map((x, i) => i !== p ? x : {...x, mp: 10, slots: x.slots.map((s, j) => j !== 0 ? s :
               {...s, stack: ['Ex-080'], top: 'Ex-080', partners: [], ability: null, mamodo_defense: null,
                action_discard: false,
                mamodo_attacks: [atk('S-207', 2, used207 ? 'turn' : false), atk('S-208', 3, false)]})})};
        render();
        return S.players[p].slots[0].uid;
    }""", [p, used207])


def attack_buttons(page, p, uid):
    return page.evaluate("""([p, uid]) => zoomActions({kind: 'slot', p, uid}).buttons
        .filter((b) => b.primary).map((b) => [b.label, !b.disabled])""", [p, uid])


def test_one_button_per_granted_attack(page):
    p = start(page)
    uid = ganz(page, p)
    names = page.evaluate("[cname('S-207'), cname('S-208')]")
    got = attack_buttons(page, p, uid)
    assert len(got) == 2 and all(ok for _, ok in got)
    assert names[0] in got[0][0] and names[1] in got[1][0]
    assert got[0][0].startswith("《巨大手臂》") and got[1][0].startswith("《超巨大手臂》")   # 賦予的效果名稱
    page.evaluate("""([p, uid]) => zoomActions({kind: 'slot', p, uid}).buttons
        .filter((b) => b.primary)[1].onclick()""", [p, uid])
    assert sent(page) == [{"type": "declare_attack", "player": p, "mode": "mamodo", "slot_uid": uid,
                           "ability": "granted_attack:S-208:1"}]


def test_used_attack_disabled_separately(page):
    p = start(page)
    uid = ganz(page, p, used207=True)
    assert [ok for _, ok in attack_buttons(page, p, uid)] == [False, True]


def test_every_granting_card_has_ability_name(page):
    # 效果文「以下の『魔物の効果』を持つ」的卡,四種語言都取得到賦予的效果名稱
    start(page)
    granting = [c["number"] for c in json.loads((DATA / "cards.json").read_text(encoding="utf-8"))
                if "「魔物の効果」を持つ" in (c.get("effect_ja") or "")]
    assert {"S-113", "S-165", "S-171", "S-207", "S-208", "M-114"} <= set(granting)
    for lang in ("zh-TW", "zh-CN", "en", "ja"):
        texts = json.loads((DATA / f"cards.{lang}.json").read_text(encoding="utf-8"))
        names = page.evaluate("(effects) => effects.map(abilityNameIn)", [texts[n]["effect"] for n in granting])
        assert all(names), (lang, dict(zip(granting, names)))
