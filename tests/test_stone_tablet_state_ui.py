"""石版状態的畫面(battle-ui「石版状態的魔物呈現」「結束階段的石版魔物回復對話框」,stone-tablet-state)。
需要 playwright 與 Chromium。

Run: python -m pytest tests/test_stone_tablet_state_ui.py -q
"""
from tests.test_injured_ui import start_local


def petrify_top(page):
    """前端直接把上方玩家的第一隻魔物設為石版状態(只測呈現)。"""
    return page.evaluate("""() => {
        const p = topPlayerIndex();
        S.players[p].slots[0].petrified = true;
        render();
        return p;
    }""")


def top_card(page):
    return page.locator('#zone-top [data-zone-kind="mamodo"]').first


def test_petrified_mamodo_shows_back_with_avatar(page):
    start_local(page)
    petrify_top(page)
    card = top_card(page)
    cover = card.locator(".stone-cover")
    assert cover.count() == 1 and cover.is_visible()
    assert cover.locator(".stone-label").inner_text() == "石版狀態"
    assert cover.locator(".stone-avatar").count() == 1                         # 魔物頭像(卡圖裁切或名稱)
    assert "injured" not in card.get_attribute("class").split()                # 不橫放


def test_zoom_shows_face_and_petrified_tag(page):
    start_local(page)
    p = petrify_top(page)
    page.evaluate("(p) => { const s = S.players[p].slots[0]; zoom(s.top, {kind: 'slot', p, uid: s.uid}); }", p)
    page.wait_for_selector("#zoom-overlay:not(.hidden)")
    zc = page.locator("#zoom-card > .card")
    assert zc.locator(".stone-cover").count() == 0                             # 放大檢視顯示正面
    assert zc.locator(".cmeta .ctag-petrified").inner_text() == "石版狀態"


SETUP_RECOVERY = """([mp, slots]) => {
    const me = S.turn_player;
    SESSION = {...SESSION, viewer: me};
    const ps = S.players[me];
    while (ps.slots.length < slots) ps.slots.push({...ps.slots[0], uid: 900 + ps.slots.length, column: ps.slots.length});
    ps.slots.forEach((s) => { s.petrified = true; });
    ps.mp = mp;
    S.pending = {kind: 'stone_recovery', player: me, source: null, info: {mp, cost: 2},
                 options: ps.slots.map((s) => ({value: s.uid, slot: s.uid, card: s.top, zone: 'slot', player: me,
                                                can_recover: mp >= 2, can_discard: ps.slots.length >= 2}))};
    window.__sent = [];
    send = (c) => window.__sent.push(c);
    render();
    return [me, ps.slots.map((s) => s.uid)];
}"""


def row(page, uid):
    return page.locator(f".stone-recovery-row[data-slot='{uid}']")


def test_recovery_dialog_sends_plan(page):
    start_local(page)
    me, uids = page.evaluate(SETUP_RECOVERY, [5, 2])
    assert page.locator(".stone-recovery-row").count() == 2
    assert row(page, uids[0]).locator(".stone-avatar").count() == 1
    row(page, uids[0]).locator("button[data-action=recover]").click()
    row(page, uids[1]).locator("button[data-action=discard]").click()
    page.locator(".stone-recovery-done").click()
    sent = page.evaluate("window.__sent")
    assert sent == [{"type": "choose", "player": me, "value": {str(uids[0]): "recover", str(uids[1]): "discard"}}]


def test_recovery_limits_disabled_with_reason(page):
    start_local(page)
    me, uids = page.evaluate(SETUP_RECOVERY, [1, 1])
    recover = row(page, uids[0]).locator("button[data-action=recover]")
    discard = row(page, uids[0]).locator("button[data-action=discard]")
    assert recover.is_disabled() and discard.is_disabled()
    assert "MP 不足" in row(page, uids[0]).inner_text()
    assert "場上至少要留 1 體魔物" in row(page, uids[0]).inner_text()
    page.locator(".stone-recovery-done").click()
    assert page.evaluate("window.__sent") == [{"type": "choose", "player": me, "value": {}}]


def test_recovery_mp_budget(page):
    # MP 3:只能回復 1 體,選了一體後另一體的「回復」停用
    start_local(page)
    me, uids = page.evaluate(SETUP_RECOVERY, [3, 2])
    row(page, uids[0]).locator("button[data-action=recover]").click()
    assert row(page, uids[1]).locator("button[data-action=recover]").is_disabled()


def test_attack_without_target_disabled(page):
    # 快照標記攻擊時選不到對手魔物(condition_ok false):「攻擊」停用並附原因
    from tests.test_spell_user_ui import open_page_zoom, send, set_book, start_local as start
    tp = start(page)
    pos = page.evaluate(f"S.players[{tp}].pos")
    set_book(page, tp, {pos: "S-001"})
    send(page, {"type": "flip_pages", "player": tp, "count": 0})
    page.wait_for_function(f"S.players[{tp}].open_pages.some((e) => e.card === 'S-001')")
    open_page_zoom(page, tp, pos)
    assert page.locator("#zoom-actions button", has_text="攻擊").is_enabled()
    page.evaluate(f"""S = {{...S, players: S.players.map((ps, i) => i !== {tp} ? ps : {{...ps,
      open_pages: ps.open_pages.map((e) => e.page === {pos} ? {{...e, condition_ok: false}} : e)}})}}; render()""")
    open_page_zoom(page, tp, pos)
    assert page.locator("#zoom-actions button", has_text="攻擊").is_disabled()
    assert "不符合使用條件" in page.locator("#zoom-actions").inner_text()
