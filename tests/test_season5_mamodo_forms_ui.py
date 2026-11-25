"""第 5 賽季變身魔物的戰鬥紀錄文字(season5-mamodo-forms)。"""
from tests.test_choice_ui import start


def test_mp_gain_prevented_log_lines(page):
    # 依擋下的原因顯示:P-044 / M-076 / M-102 不沿用 P-020「戰鬥階段中不會因自己的效果增加」的文字
    start(page)
    name, m102, m076, p044 = page.evaluate("[pname(0), cname('M-102'), cname('M-076'), cname('P-044')]")

    def line(js):
        return page.evaluate(f"logLine({{type: 'mp_gain_prevented', player: 0, {js}}})")
    assert line("source: 'M-102', why: 'cap', cap: 5") == f"{name} 的 MP 因 {m102} 不會超過 5"
    assert line("source: 'M-076', why: 'start_cap', cap: 2") == f"{name} 的 MP 因 {m076},開始階段最多只能增加 2"
    assert line("source: 'P-044', why: 'no_gain'") == f"{name} 的 MP 因 {p044} 不能增加"
    assert "不會因自己的效果增加" in line("source: 'E-032'")
