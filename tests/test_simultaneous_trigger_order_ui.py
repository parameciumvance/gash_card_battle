"""同時誘發的順序的前端(simultaneous-trigger-order):沿用 effect_order 的對話框;M-027 分離的事件順序改變後,
各效果解決前以來源卡聚焦一次,接著演出結果;對話框寫出誘發的原因。

Run: python -m pytest tests/test_simultaneous_trigger_order_ui.py -q
"""
import json

from tests.test_choice_ui import sent, set_pending, start
from tests.test_effect_visibility_ui import steps_of
from tests.test_level3 import choose
from tests.test_simultaneous_trigger_order import discard, discard_game

BUTTONS = "#action-bar .choice-prompt .choice-options button"


def detached():
    """引擎實際產生的兩批事件:M-027 入墓到詢問順序;選 M-028 之後。"""
    g, zeon, _ = discard_game("M-028", "M-027")
    first = discard(g, zeon)
    pending = {"options": g.state.pending.options, "info": g.state.pending.info}
    return json.loads(json.dumps([first, pending, choose(g, "M-028")]))


def test_order_dialog_shows_both_cards(page):
    p = start(page)
    _, pending, _ = detached()
    set_pending(page, {"kind": "effect_order", "player": p, "source": None, **pending})
    assert page.locator("#action-bar .choice-title").inner_text().endswith("選擇先解決哪一個效果")
    names = page.evaluate("[cname('P-013'), cname('M-028')]")
    assert page.locator(BUTTONS).all_text_contents() == [f"先解決「{names[0]}」(P-013)", f"先解決「{names[1]}」(M-028)"]
    cause = page.locator("#action-bar .choice-cause").inner_text()
    assert cause.startswith("誘發原因:") and page.evaluate("cname('M-027')") in cause and "進入棄牌區" in cause
    page.locator(BUTTONS).nth(1).click()
    assert sent(page) == [{"type": "choose", "player": p, "value": "M-028"}]


def test_effects_shown_in_chosen_order(page):
    first, _, rest = detached()
    assert [e["type"] for e in first if e["type"] in ("card_discarded", "stack_detached", "pages_turned")] == [
        "card_discarded", "stack_detached"]                        # 兩個事件都在詢問之前送出
    cards = [s["card"] for s in steps_of(page, 0, rest, 0) if s["kind"] == "card"]
    assert cards == ["M-028", "P-013"]


def test_turn_back_cause_text(page):
    p = start(page)
    cause = {"type": "pages_turned", "player": 1 - p, "count": -2, "pos": 2, "source": "M-097"}
    _, pending, _ = detached()
    set_pending(page, {"kind": "effect_order", "player": p, "source": None, "options": pending["options"],
                       "info": {"cause": cause}})
    text = page.locator("#action-bar .choice-cause").inner_text()
    assert "往回翻 2 張" in text and page.evaluate("cname('M-097')") in text


# 情境:不保護 → 傷害 → 巴蒂擲幣(正面再翻 3 張)→ 可可翻 1 張
RESOLVED = [
    {"type": "trigger_resolving", "player": 0, "card": "M-099"},
    {"type": "coin_flipped", "player": 0, "result": "heads", "source": "M-099"},
    {"type": "pages_turned", "player": 1, "count": 3, "pos": 10, "source": "M-099"},
    {"type": "trigger_resolving", "player": 0, "card": "P-013"},
    {"type": "pages_turned", "player": 1, "count": 1, "pos": 12, "source": "P-013"},
]


def test_each_trigger_focused_once_before_its_result(page):
    steps = steps_of(page, 0, RESOLVED, 0)                          # 自己的行動也聚焦
    assert [s["card"] for s in steps if s["kind"] == "card"] == ["M-099", "P-013"]
    assert steps[0]["lines"] == []                                  # 擲硬幣之前先聚焦
    assert steps[1]["kind"] == "text"                               # 硬幣之後不再聚焦同一張卡
    assert "翻動 1 張" in steps[2]["lines"][0]


def test_focus_then_animation_in_order(page):
    """每張卡聚焦之後,它的翻頁動畫就接著播,不等整批結束。"""
    start(page)
    page.evaluate("Anim.idle()")
    log = page.evaluate("""async (events) => {
      localStorage.setItem('gash-spotlight', 'fast');
      localStorage.setItem('gash-motion', 'on');
      const log = [];
      const spot = document.getElementById('spotlight');
      const a = new MutationObserver(() => {
        const name = spot.querySelector('.spot-name');
        if (name && !spot.classList.contains('hidden')) log.push(name.textContent);
      });
      a.observe(spot, {childList: true, attributes: true, attributeFilter: ['class']});
      const b = new MutationObserver((list) => {
        for (const m of list) for (const n of m.addedNodes) {
          if (n.classList.contains('fx-page-flap')) log.push('flip');
          if (n.classList.contains('fx-coin-wrap')) log.push('coin');
        }
      });
      b.observe(document.getElementById('anim-overlay'), {childList: true});
      await Anim.apply(events.map((ev, i) => ({seq: 90000 + i, ...ev})), S, () => log.push('render'), 0);
      await new Promise((r) => setTimeout(r, 800));
      return log.filter((x, i) => x !== log[i - 1]);
    }""", RESOLVED)
    names = page.evaluate("[cname('M-099'), cname('P-013')]")
    assert log == [names[0], "coin", "flip", names[1], "flip", "render"]


def test_trigger_log_line(page):
    start(page)
    line = page.evaluate("logLine({type: 'trigger_resolving', player: 0, card: 'P-013'})")
    assert page.evaluate("cname('P-013')") in line and "誘發" in line
