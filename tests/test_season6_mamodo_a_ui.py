"""第 6 賽季魔物第 1 批的前端(season6-mamodo-a):M-118 逐張選擇與一張都沒選的確認、M-110 的停用原因、M-126 放出的停用
原因、第 1 頁的構築檢查。需要 playwright 與 Chromium。"""
from tests.test_choice_ui import PROMPT, pick_in_zoom, sent, set_pending, start, two_same_mamodo


def m118_pending(page, p, tail):
    uids = two_same_mamodo(page, p)
    page.evaluate("""([p]) => {
        S = {...S, players: S.players.map((ps, i) => i !== p ? ps : {...ps, slots: ps.slots.map((s) =>
          ({...s, partner: 'P-001', partners: [{card: 'P-001'}]}))})};
    }""", [p])
    options = [{"value": u, "card": "P-001", "zone": "slot", "player": p, "slot": u} for u in uids]
    set_pending(page, {"kind": "pick_partners_to_discard", "player": p, "source": "M-118", "options": options + [tail]})
    return uids


def test_pick_none_asks_before_sending(page):
    p = start(page)
    uids = m118_pending(page, p, {"value": None, "label": "pick_none"})
    button = page.locator(f"{PROMPT} .choice-options button", has_text="一張都不棄掉")
    button.click()
    overlay = page.locator("#dialog-overlay")
    assert overlay.is_visible() and "效果會沒有作用" in page.locator("#dialog-title").inner_text()
    assert sent(page) == []
    page.locator("#dialog-options button", has_text="繼續選").click()
    assert not overlay.is_visible() and sent(page) == []
    page.locator(f'[data-slot-uid="{uids[1]}"].pickable').first.click()              # 取消後仍可選
    pick_in_zoom(page)
    assert sent(page) == [{"type": "choose", "player": p, "value": uids[1]}]


def test_pick_none_confirmed(page):
    p = start(page)
    m118_pending(page, p, {"value": None, "label": "pick_none"})
    page.locator(f"{PROMPT} .choice-options button", has_text="一張都不棄掉").click()
    page.locator("#dialog-options button", has_text="不選,結束").click()
    assert sent(page) == [{"type": "choose", "player": p, "value": None}]


def test_pick_done_shows_count_without_asking(page):
    p = start(page)
    m118_pending(page, p, {"value": None, "label": "pick_done", "count": 2})
    page.locator(f"{PROMPT} .choice-options button", has_text="棄掉已選的 2 張").click()
    assert not page.locator("#dialog-overlay").is_visible()
    assert sent(page) == [{"type": "choose", "player": p, "value": None}]


def buttons(page, p, entry):
    return page.evaluate("([p, e]) => pageButtons(p, e).map((b) => ({disabled: b.disabled, reason: b.reason}))",
                         [p, entry])


def test_free_event_disabled_with_reason(page):
    p = start(page)
    page.evaluate("""(p) => { S = {...S, phase: 'battle', action_player: p, pending: null, effects: [
        {type: 'static', kind: 'free_event_lock', source: 'M-110', owner: 1 - p, target_player: p, target_slot: null}]};
        render(); }""", p)
    entry = {"page": 2, "card": "E-003", "cost": 0, "condition_ok": True}
    [free] = buttons(page, p, entry)
    assert free["disabled"] and free["reason"] == "對手的效果使你不能使用費用 0 的事件卡"
    [paid] = buttons(page, p, {**entry, "cost": 1})
    assert paid["reason"] != free["reason"]
    text = page.evaluate("effectText(S.effects[0])")
    assert text == page.evaluate("(p) => pname(p)", p) + " 不能使用費用 0 的事件卡"


def test_needs_mamodo_reason(page):
    p = start(page)
    page.evaluate("(p) => { S = {...S, phase: 'battle', action_player: p, pending: null}; render(); }", p)
    [b] = buttons(page, p, {"page": 2, "card": "M-126", "play_block": "needs_mamodo"})
    assert b["disabled"] and b["reason"] == "自己場上的魔物數量不足,不能放出這張卡"


def test_first_page_rule_in_builder(page):
    page.wait_for_function("META.first_page_blocked && Object.keys(CARDS).length")
    errors = page.evaluate("""['M-126', 'M-046', 'M-131', 'M-001'].map((n) =>
        validateDeckPages([n, ...Array(31).fill('S-001')]).filter((e) => e.key === 'deck.err.first_page_condition')
          .map((e) => t(e.key, e.params)))""")
    assert [len(e) for e in errors] == [1, 1, 1, 0] and "M-126" in errors[0][0] and "{" not in errors[0][0]
