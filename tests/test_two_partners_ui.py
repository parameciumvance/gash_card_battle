"""兩張搭檔的顯示與操作(season6-two-partners;battle-ui「兩張搭檔的顯示」)。
需要 playwright 與 Chromium。以本機測試模式操作,注入假的快照。

Run: python -m pytest tests/test_two_partners_ui.py -q
"""
import pytest

from tests.test_choice_ui import pick_in_zoom, sent, set_pending, start

DISCARD = {"mode": "discard", "timing": "any", "mp_cost": 0}


def two_partners(page, p, cards=("P-008", "P-009")):
    """自己第 1 隻魔物改成 M-131,裝 cards;非戰鬥、輪到自己行動。回傳 uid。"""
    return page.evaluate("""([p, cards, ab]) => {
        const uid = S.players[p].slots[0].uid;
        S = {...S, phase: 'battle', turn_player: p, action_player: p, battle: null, battle_in: null, pending: null,
             players: S.players.map((x, i) => i !== p ? x : {...x, slots: x.slots.map((s, j) => j !== 0 ? s :
               {...s, stack: ['M-131'], top: 'M-131',
                partners: cards.map((c) => ({card: c, owner: null, ability: ab, ability_used: null,
                                             action_discard: false, ability_block: null}))})})};
        render();
        return uid;
    }""", [p, list(cards), DISCARD])


def partner_loc(page, uid, card):
    return page.locator(f'[data-zone-kind="partner"][data-slot-uid="{uid}"][data-card="{card}"]')


def layout(page, uid):
    """搭檔欄與兩張卡、卡名的位置。"""
    return page.evaluate("""(uid) => {
        const cards = [...document.querySelectorAll(`[data-zone-kind="partner"][data-slot-uid="${uid}"]`)];
        cards[0].scrollIntoView({block: 'center'});                         // 手機版:不被下方固定的面板蓋住
        const cell = cards[0].closest('.partner-cell').getBoundingClientRect();
        const box = (r) => ({x: r.left, y: r.top, w: r.width, h: r.height});
        // 卡名的中心點上最上層的元素是那張卡本身:卡名看得到
        const visible = cards.map((c) => {
            const r = c.querySelector('.cname').getBoundingClientRect();
            const hit = document.elementFromPoint(r.left + Math.min(r.width, 20) / 2 + 2, r.top + r.height / 2);
            return !!hit && c.contains(hit);
        });
        return {cell: box(cell), cards: cards.map((c) => box(c.getBoundingClientRect())), visible};
    }""", uid)


@pytest.mark.parametrize("viewport", [{"width": 1280, "height": 900}, {"width": 390, "height": 800}])
def test_two_partners_both_visible_cell_size_unchanged(page, viewport):
    page.set_viewport_size(viewport)
    p = start(page)
    uid = two_partners(page, p, cards=("P-008",))
    one = layout(page, uid)["cell"]
    uid = two_partners(page, p)
    two = layout(page, uid)
    cell = two["cell"]
    assert (cell["w"], cell["h"]) == (one["w"], one["h"])                   # 搭檔欄的尺寸不變
    assert len(two["cards"]) == 2 and all(two["visible"])                   # 兩張的卡名都看得到
    one = cell
    for c in two["cards"]:                                                  # 兩張都在欄內
        assert c["x"] >= one["x"] - 1 and c["y"] >= one["y"] - 1
        assert c["x"] + c["w"] <= one["x"] + one["w"] + 1 and c["y"] + c["h"] <= one["y"] + one["h"] + 1


def test_second_partner_menu_sends_card(page):
    # 點第 2 張開啟它的選單,使用效果送出 card
    p = start(page)
    uid = two_partners(page, p)
    partner_loc(page, uid, "P-009").click()
    page.locator("#card-menu button", has_text="棄掉此卡→效果").click()
    assert sent(page) == [{"type": "use_field_ability", "player": p, "zone": "partner", "slot_uid": uid,
                           "card": "P-009"}]


def test_pick_each_partner_glows(page):
    # 決策選擇對象時兩張各自發光,選第 1 張送出它的值
    p = start(page)
    uid = two_partners(page, p)
    set_pending(page, {"kind": "pick_own_partner", "player": p, "source": "PR-014", "options": [
        {"value": f"{uid}:P-008", "card": "P-008", "zone": "slot", "player": p, "slot": uid},
        {"value": f"{uid}:P-009", "card": "P-009", "zone": "slot", "player": p, "slot": uid}]})
    for card in ("P-008", "P-009"):
        assert "pickable" in partner_loc(page, uid, card).get_attribute("class")
    partner_loc(page, uid, "P-008").click(position={"x": 10, "y": 10})
    pick_in_zoom(page)
    assert sent(page) == [{"type": "choose", "player": p, "value": f"{uid}:P-008"}]


def test_w_keep_partner_options_on_board(page):
    # 放出 W 魔物時選留下的搭檔(zone partner + slot):在原位置發光
    p = start(page)
    uid = two_partners(page, p)
    set_pending(page, {"kind": "pick_partner_to_keep", "player": p, "source": "M-124", "options": [
        {"value": c, "card": c, "zone": "partner", "player": p, "slot": uid} for c in ("P-008", "P-009")]})
    partner_loc(page, uid, "P-009").click()
    pick_in_zoom(page)
    assert sent(page) == [{"type": "choose", "player": p, "value": "P-009"}]
