"""每批事件演完時畫那批的盤面(battle-ui「依批次的盤面重繪」,anim-batch-state)。
對手很快做出決定(NPC 約 1 秒)時,下一批在上一批演出中就抵達;上一批演完 MUST NOT 先畫出下一批的結果,
否則下一批的保護者從已負傷(橫置)的樣子開始移動。需要 playwright 與 Chromium。

Run: python -m pytest tests/test_anim_batch_state_ui.py -q
"""
import pytest

from tests.test_showdown_ui import battle_to_showdown, faceoff_page  # noqa: F401
from tests.test_timing_ui import send

pytestmark = pytest.mark.slow   # 動畫等待

# 保護者的複製品出現時記下它是否已橫置
WATCH = """() => {
    window.__guardStart = null;
    new MutationObserver((muts, obs) => {
        for (const m of muts) for (const n of m.addedNodes) {
            if (n.classList && n.classList.contains('fx-guard-wrap')) {
                window.__guardStart = {injured: n.querySelector('.fx-guard').classList.contains('injured')};
                obs.disconnect();
            }
        }
    }).observe(document.getElementById('anim-overlay'), {childList: true});
}"""

# 正在演出的一批(擲硬幣約 800ms):用一個本地的假事件,之後把 seq 游標退回,不吃掉真的下一批
SLOW_BATCH = """(tp) => {
    const seq = animSeq;
    applyPayload({state: S, events: [{type: 'coin_flipped', player: tp, result: 'heads', source: 'S-001', seq}],
                  actor: tp});
    animSeq = seq;
}"""


def test_protector_starts_upright_when_batch_arrives_during_previous(faceoff_page):  # noqa: F811
    page = faceoff_page
    tp, _ = battle_to_showdown(page, defend=False)
    dp = 1 - tp
    page.wait_for_function("S.pending && S.pending.kind === 'protect'")
    protector = page.evaluate(f"S.players[{dp}].slots[0].uid")
    page.evaluate(WATCH)
    page.evaluate(SLOW_BATCH, tp)
    send(page, dp, {"type": "choose", "value": protector})                  # 演出中就送達下一批
    page.wait_for_function("S.players[%d].slots[0].injured" % dp)
    page.wait_for_function("window.__guardStart", timeout=5000)
    assert page.evaluate("window.__guardStart") == {"injured": False}       # 從直放開始移動,承受後才橫置
