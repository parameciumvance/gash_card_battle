"""卡池的「其他」類型與標籤篩選(deck-builder「卡池圖示篩選列」「卡池篩選的選取方式」「卡池標籤篩選」)。
需要 playwright 與 Chromium。

Run: python -m pytest tests/test_pool_tags_ui.py -q
"""
from tests.test_cheat_editor import open_local
from tests.test_pool_filters_ui import builder, cards_where, menu, panel, pool_numbers, tile, type_badge  # noqa: F401

ATTRS = ["雷", "重力", "土", "風", "水", "氷", "木", "火"]


def test_other_type_shows_only_mj12(builder):  # noqa: F811
    type_badge(builder, "other").click()
    assert pool_numbers(builder) == [f"MJ-{n:03d}" for n in range(1, 13)]           # 構築器含尚未開放的 MJ-007~012
    assert builder.evaluate("t('builder.type.other')") in type_badge(builder, "other").inner_text()


def test_type_badge_shows_check_when_selected(builder):  # noqa: F811
    badge = type_badge(builder, "spell")
    assert not badge.locator(".filter-check").is_visible()
    badge.click()
    assert badge.locator(".filter-check").is_visible()                    # 多選:勾選的項目打勾


def test_tag_grid_lists_tags(builder):  # noqa: F811
    menu(builder, "tag").click()
    keys = panel(builder, "tag").locator(".filter-tile[data-key]").evaluate_all("(ts) => ts.map((t) => t.dataset.key)")
    assert keys == ["jammer", "stone_tablet", "w_mamodo", "ad:A", "ad:D", "ad:AD", "intermediate", "superior"] + [f"attr:{a}" for a in ATTRS]
    assert tile(builder, "tag", "attr:氷").inner_text().strip().endswith("冰")      # 屬性名依語言


def pressed(page, key):
    return tile(page, "tag", key).get_attribute("aria-pressed") == "true"


def test_tags_multi_select_with_check(builder):  # noqa: F811
    menu(builder, "tag").click()
    tile(builder, "tag", "superior").click()
    assert panel(builder, "tag").is_visible()                                # 多選:網格保持展開
    tile(builder, "tag", "attr:雷").click()
    expected = cards_where(builder, "c.class === 'superior' && c.attr_name === '雷'")   # 不同組同時符合
    assert len(expected) == 6 and pool_numbers(builder) == expected       # 含尚未開放的 S-217(第 6 賽季)
    for key in ("superior", "attr:雷"):
        assert pressed(builder, key) and tile(builder, "tag", key).locator(".filter-check").is_visible()
    assert not tile(builder, "tag", "intermediate").locator(".filter-check").is_visible()
    assert "2" in menu(builder, "tag").locator(".filter-summary").inner_text()
    tile(builder, "tag", "attr:雷").click()                                  # 再點一次取消該項
    assert pool_numbers(builder) == cards_where(builder, "c.class === 'superior'")
    assert menu(builder, "tag").locator(".filter-summary").inner_text().strip() == builder.evaluate("t('card.class.superior')")
    panel(builder, "tag").locator(".filter-all").click()                     # 「全部」清除
    assert menu(builder, "tag").locator(".filter-summary").inner_text().strip() == builder.evaluate("t('builder.filter.all')")


def test_tags_exclusive_within_group(builder):  # noqa: F811
    # 中級 / 上級、各屬性之間互斥;干擾與其他組可以同時勾
    menu(builder, "tag").click()
    tile(builder, "tag", "intermediate").click()
    tile(builder, "tag", "superior").click()
    assert pressed(builder, "superior") and not pressed(builder, "intermediate")
    tile(builder, "tag", "attr:雷").click()
    tile(builder, "tag", "attr:水").click()
    assert pressed(builder, "attr:水") and not pressed(builder, "attr:雷")
    tile(builder, "tag", "jammer").click()
    assert pressed(builder, "jammer") and pressed(builder, "superior") and pressed(builder, "attr:水")
    assert pool_numbers(builder) == []                                       # 沒有同時是干擾、上級、水屬性的卡


def test_stone_tablet_tag(builder):  # noqa: F811
    # 石版卡(資料的 stone_tablet);與干擾同一列、不互斥(stone-tag-filter,使用者決定)
    menu(builder, "tag").click()
    assert tile(builder, "tag", "stone_tablet").inner_text().strip().endswith("石版")
    tile(builder, "tag", "stone_tablet").click()
    assert pool_numbers(builder) == ["Ex-056", "Ex-057", "Ex-058", "Ex-078", "Ex-079", "Ex-080", "Ex-081", "Ex-082",
                                     "M-106", "M-107", "M-115", "M-116", "M-117", "M-118", "M-119", "M-120",
                                     "M-121", "M-125"]                     # 構築器含尚未開放的第 6 賽季石版魔物(M-125 是 W石版魔物)
    tile(builder, "tag", "jammer").click()
    assert pressed(builder, "jammer") and pressed(builder, "stone_tablet")
    assert pool_numbers(builder) == []                                       # 沒有同時是干擾與石版的卡


def test_w_mamodo_tag(builder):  # noqa: F811
    # W 魔物自成一組,與干擾、石版不互斥(pool-tags-w-ad)
    menu(builder, "tag").click()
    assert tile(builder, "tag", "w_mamodo").inner_text().strip().endswith("W 魔物")
    tile(builder, "tag", "w_mamodo").click()
    assert sorted(pool_numbers(builder)) == ["M-103", "M-104", "M-105", "M-123", "M-124", "M-125", "M-131",
                                             "PR-015"]                  # 含尚未開放的第 6 賽季 W魔物
    tile(builder, "tag", "jammer").click()
    assert pressed(builder, "jammer") and pressed(builder, "w_mamodo")
    assert pool_numbers(builder) == []


def test_ad_tags_exact_and_exclusive(builder):  # noqa: F811
    # A、D、AD 三選一,圖示完全相符(使用者 2026-11-30)
    menu(builder, "tag").click()
    for ad in ("A", "D", "AD"):
        tile(builder, "tag", f"ad:{ad}").click()
        assert [x for x in ("A", "D", "AD") if pressed(builder, f"ad:{x}")] == [ad]
        assert tile(builder, "tag", f"ad:{ad}").inner_text().split()[-1] == ad
        expected = cards_where(builder, f"c.ad === '{ad}'")
        assert expected and pool_numbers(builder) == expected
    tile(builder, "tag", "ad:AD").click()                                    # 再點一次取消
    assert not pressed(builder, "ad:AD")


def test_ad_tag_with_type(builder):  # noqa: F811
    type_badge(builder, "spell").click()
    menu(builder, "tag").click()
    tile(builder, "tag", "ad:D").click()
    expected = cards_where(builder, "c.type === 'spell' && c.ad === 'D'")
    assert expected and pool_numbers(builder) == expected


def test_attr_tag_with_type(builder):  # noqa: F811
    type_badge(builder, "spell").click()
    menu(builder, "tag").click()
    tile(builder, "tag", "attr:雷").click()
    expected = cards_where(builder, "c.type === 'spell' && c.attr_name === '雷'")
    assert expected and pool_numbers(builder) == expected


def test_cheat_pool_has_tag_filter(page):
    open_local(page)
    filters = page.locator("#cheat-filters")
    filters.locator(".filter-menu[data-group=tag]").click()
    filters.locator(".filter-panel[data-group=tag] .filter-tile[data-key=intermediate]").click()
    numbers = page.locator("#cheat-pool-grid .card .cnum").all_text_contents()
    assert numbers and all(page.evaluate(f"CARDS['{n}'].class") == "intermediate" for n in numbers)
    filters.locator(".filter-panel[data-group=tag] .filter-all").click()       # 清除後只勾石版
    filters.locator(".filter-panel[data-group=tag] .filter-tile[data-key=stone_tablet]").click()
    stones = page.locator("#cheat-pool-grid .card .cnum").all_text_contents()
    assert stones and all(page.evaluate(f"CARDS['{n}'].stone_tablet") for n in stones)
    filters.locator(".filter-panel[data-group=tag] .filter-all").click()       # 金手指也有圖示與 W 魔物
    assert filters.locator(".filter-panel[data-group=tag] .filter-tile[data-key=w_mamodo]").count() == 1
    filters.locator(".filter-panel[data-group=tag] .filter-tile[data-key='ad:D']").click()
    ds = page.locator("#cheat-pool-grid .card .cnum").all_text_contents()
    assert ds and all(page.evaluate(f"CARDS['{n}'].ad") == "D" for n in ds)


# ---------------------------------------------------------------- 網格收起、分列、重置、寬度

def test_click_outside_panel_closes_even_inside_filters(builder):  # noqa: F811
    menu(builder, "tag").click()
    assert panel(builder, "tag").is_visible()
    builder.locator("#pool-filters .pool-search").click()                   # 篩選區內、網格外
    assert not panel(builder, "tag").is_visible()
    menu(builder, "product").click()
    box = builder.locator("#pool-filters .filter-bar").bounding_box()
    builder.mouse.click(box["x"] + box["width"] - 2, box["y"] + 2)             # 篩選列的空白處
    assert not panel(builder, "product").is_visible()


def test_tag_grid_rows_by_group(builder):  # noqa: F811
    menu(builder, "tag").click()
    rows = panel(builder, "tag").locator(".filter-tag-row").evaluate_all(
        "(rs) => rs.map((r) => [...r.querySelectorAll('.filter-tile')].map((t) => t.dataset.key))")
    assert rows == [["jammer", "stone_tablet", "w_mamodo"], ["ad:A", "ad:D", "ad:AD"], ["intermediate", "superior"],
                    [f"attr:{a}" for a in ATTRS]]


def test_reset_clears_all_filters(builder):  # noqa: F811
    reset = builder.locator("#pool-filters .filter-reset")
    assert reset.is_disabled()                                               # 沒有篩選時停用
    total = len(pool_numbers(builder))
    type_badge(builder, "spell").click()
    menu(builder, "tag").click()
    tile(builder, "tag", "attr:雷").click()
    builder.keyboard.press("Escape")
    builder.locator("#pool-filters .pool-search").fill("ザケル")
    assert reset.is_enabled()
    reset.click()
    assert len(pool_numbers(builder)) == total
    assert builder.locator("#pool-filters .pool-search").input_value() == ""
    assert type_badge(builder, "spell").get_attribute("aria-pressed") == "false"
    assert menu(builder, "tag").locator(".filter-summary").inner_text().strip() == builder.evaluate("t('builder.filter.all')")
    assert reset.is_disabled()


def test_filter_bar_uses_full_width(builder):  # noqa: F811
    bar = builder.locator("#pool-filters .filter-bar")
    box = bar.bounding_box()
    last = builder.locator("#pool-filters .filter-bar > button").last.bounding_box()
    assert last["x"] + last["width"] >= box["x"] + box["width"] - 4          # 按鈕撐滿篩選列
    assert builder.evaluate("(() => { const b = document.querySelector('#pool-filters .filter-bar'); return b.scrollWidth <= b.clientWidth; })()")
