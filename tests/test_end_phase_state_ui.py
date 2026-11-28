"""結束階段的時機指示(end-phase-state;battle-ui「結束階段的時機指示」)。"""
from tests.test_timing_ui import start_as


def test_timing_track_marks_end_phase(page):
    # 結束階段(phase "end")等待效果排序時,時機指示為結束階段,不是「非戰鬥中」
    start_as(page, "all")
    step = page.evaluate("""() => {
        S = {...S, phase: 'end', pending: {kind: 'end_phase_order', player: S.turn_player, source: null,
                                           options: [], info: {}}};
        render();
        return [currentTiming(), document.querySelector('#timing-track .current')?.dataset.step];
    }""")
    assert step == ["end", "end"]
