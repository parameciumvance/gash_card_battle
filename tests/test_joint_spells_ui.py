"""兩用戰術的按鈕(season6-joint-spells;battle-ui「兩用戰術的按鈕」)。
需要 playwright 與 Chromium。以本機測試模式操作,注入假的快照。

Run: python -m pytest tests/test_joint_spells_ui.py -q
"""
from tests.test_choice_ui import sent, start


def dual_page(page, p, used_attack=(), used=()):
    """自己翻開的頁換成 PR-026(兩用),第 1 隻魔物可以使用;非戰鬥、輪到自己。回傳 (頁碼, 魔物 uid)。"""
    return page.evaluate("""([p, usedAttack, used]) => {
        const ps = S.players[p], uid = ps.slots[0].uid, pg = ps.open_pages[0].page;
        const entry = {page: pg, card: 'PR-026', cost: 1, cost_breakdown: [], dual_mode: true, condition_ok: true,
                       users: [{slot_uid: uid, cost: 1}]};
        S = {...S, phase: 'battle', turn_player: p, action_player: p, battle: null, battle_in: null, pending: null,
             players: S.players.map((x, i) => i !== p ? x : {...x, mp: 10, open_pages: [entry],
               used_attack_pages: usedAttack, used_spell_pages: used, used_nonbattle_pages: []})};
        render();
        return [pg, uid];
    }""", [p, list(used_attack), list(used)])


def buttons(page, p, pg):
    return page.evaluate("""([p, pg]) => zoomActions({kind: 'page', p, page: pg}).buttons
        .map((b) => [b.label, !b.disabled, b.reason || null])""", [p, pg])


def test_dual_mode_page_has_attack_and_use(page):
    p = start(page)
    pg, uid = dual_page(page, p)
    assert [(label, ok) for label, ok, _ in buttons(page, p, pg)] == [("非戰鬥使用", True), ("攻擊", True)]
    page.evaluate("""([p, pg]) => zoomActions({kind: 'page', p, page: pg}).buttons[0].onclick()""", [p, pg])
    assert sent(page) == [{"type": "use_book_card", "player": p, "page": pg, "slot_uid": uid}]


def test_attack_used_disables_attack_only(page):
    p = start(page)
    pg, _ = dual_page(page, p)
    page.evaluate("([p]) => { S.players[p].used_attack_pages = [S.players[p].open_pages[0].page]; render(); }", [p])
    got = buttons(page, p, pg)
    assert got[0][:2] == ["非戰鬥使用", True]
    assert got[1] == ["攻擊", False, "這一頁的攻擊本回合已使用過(每回合 1 次)"]


def test_exhausted_disables_both(page):
    p = start(page)
    pg, _ = dual_page(page, p)
    page.evaluate("([p]) => { S.players[p].used_spell_pages = [S.players[p].open_pages[0].page]; render(); }", [p])
    assert [(label, ok) for label, ok, _ in buttons(page, p, pg)] == [("非戰鬥使用", False), ("攻擊", False)]
