"""飛入途中重繪時,目標卡到飛入結束才顯示(battle-ui「事件動畫」,fix-w-mamodo-stack-anim)。
需要 playwright 與 Chromium。
"""
import pytest

from tests.test_auto_open_pick_ui import motion_page
from tests.test_level3_ui import debug_edit
from tests.test_timing_ui import send, start_as


@pytest.mark.parametrize("card", ["M-104", "M-005"])
def test_target_hidden_until_flight_ends_despite_render(browser, server, card):  # noqa: F811
    context, page, errors = motion_page(browser, server)
    tp, _ = start_as(page, "all")
    debug_edit(page, f"data.players[{tp}].book[1] = '{card}'; data.players[{tp}].mp = 5;")
    send(page, tp, {"type": "flip_pages", "count": 0})
    page.wait_for_function(f"S.phase === 'battle' && S.players[{tp}].open_pages.some((e) => e.card === '{card}')")
    page.evaluate("Anim.idle()")
    page.wait_for_function("!document.querySelector('#anim-overlay .fx-fly-card')")
    res = page.evaluate("""async ([tp, card]) => {
        const frame = () => new Promise((r) => requestAnimationFrame(r));
        const ghost = () => document.querySelector('#anim-overlay .fx-fly-card');
        const opacity = () => {
            const slot = S.players[tp].slots.find((s) => s.top === card);
            const el = document.querySelector(`.player-zone[data-player="${tp}"] `
                + `[data-slot-uid="${slot.uid}"][data-zone-kind="mamodo"]`);
            return getComputedStyle(el).opacity;
        };
        const limit = performance.now() + 5000;
        send({type: 'play_card', page: 2, player: tp});
        while (!ghost() && performance.now() < limit) await frame();
        const seen = !!ghost();
        const during = [];
        render();
        during.push(opacity());
        await frame();
        render();
        during.push(opacity());
        const flying = !!ghost();
        while (ghost() && performance.now() < limit) await frame();
        await frame();
        const after = opacity();
        render();
        return {seen, during, flying, after, rerendered: opacity()};
    }""", [tp, card])
    assert res == {"seen": True, "during": ["0", "0"], "flying": True, "after": "1", "rerendered": "1"}
    context.close()
    assert not errors
