"""卡池圖示篩選的瀏覽器測試(deck-builder「卡池圖示篩選列」「卡池篩選的選取方式」「卡池篩選的對應魔物」
「魔物篩選圖示與順序」「產品篩選分排」「篩選圖示缺圖退回文字」「卡池賽季篩選」「魔書的賽季標示」)。金手指共用同一套篩選,見 test_cheat_editor.py。
需要 playwright 與 Chromium。

Run: python -m pytest tests/test_pool_filters_ui.py -q
"""
import json

import pytest

from tests.conftest import fake_card_art

DESKTOP = {"width": 1280, "height": 900}
PHONE = {"width": 390, "height": 844}
FILTERS = "#pool-filters"


def open_builder(browser, server, viewport=DESKTOP, routes=(), locale="zh-TW", art=False):
    context = browser.new_context(viewport=viewport, reduced_motion="reduce", locale=locale)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    if art:
        fake_card_art(page)                                                   # 篩選圖示依卡圖裁切
    for pattern, handler in routes:
        page.route(pattern, handler)
    page.goto(server + "/?builder=1")
    page.wait_for_function("Object.keys(CARDS).length > 0 && document.querySelector('#pool-grid .card')")
    return context, page, errors


@pytest.fixture
def builder(browser, server):  # noqa: F811
    context, page, errors = open_builder(browser, server, art=True)
    yield page
    context.close()
    assert not errors


def type_badge(page, ty):
    return page.locator(f"{FILTERS} .filter-type[data-type={ty}]")


def menu(page, group):
    return page.locator(f"{FILTERS} .filter-menu[data-group={group}]")


def panel(page, group):
    return page.locator(f"{FILTERS} .filter-panel[data-group={group}]")


def tile(page, group, key):
    return panel(page, group).locator(f".filter-tile[data-key='{key}']")


def pick(page, group, key):
    """展開網格、點選項目(單選,點選後網格收起)。"""
    menu(page, group).click()
    tile(page, group, key).click()


def pool_numbers(page):
    return sorted(page.locator("#pool-grid .card .cnum").all_text_contents())


def cards_where(page, expr):
    # 構築器卡池列得出的卡:含尚未開放的卡(deck-builder「卡池的尚未開放卡片」)
    return page.evaluate(f"poolCards(true).filter((c) => {expr}).map((c) => c.number).sort()")


def tile_keys(page, group):
    return panel(page, group).locator(".filter-tile[data-key]").evaluate_all("(ts) => ts.map((t) => t.dataset.key)")


# ---------------------------------------------------------------- 類型多選、魔物與產品單選、跨組

def test_type_multi_select(builder):
    type_badge(builder, "spell").click()
    type_badge(builder, "partner").click()
    assert pool_numbers(builder) == cards_where(builder, "c.type === 'spell' || c.type === 'partner'")
    type_badge(builder, "partner").click()
    assert type_badge(builder, "partner").get_attribute("aria-pressed") == "false"
    assert pool_numbers(builder) == cards_where(builder, "c.type === 'spell'")


def test_mamodo_single_select_and_summary(builder):
    pick(builder, "mamodo", "ガッシュ・ベル")
    assert not panel(builder, "mamodo").is_visible()                         # 選了就收起
    pick(builder, "mamodo", "ティオ")                                         # 改選取代原本的選取
    assert pool_numbers(builder) == cards_where(builder, "(c.w_mamodo ? c.w_names : c.joint_mamodo || [c.related_mamodo]).includes('ティオ')")   # 含 W魔物與多魔物戰術
    summary = menu(builder, "mamodo").locator(".filter-summary")
    name = builder.evaluate("mamodoFilterItems().find((it) => it.key === 'ティオ').label")
    assert summary.locator(".filter-caption").inner_text() == name            # 圖示旁有名稱
    assert summary.locator(".mamodo-icon .filter-crop").count() == 1
    assert menu(builder, "mamodo").get_attribute("aria-label").endswith(name)
    menu(builder, "mamodo").click()
    assert tile(builder, "mamodo", "ティオ").get_attribute("aria-pressed") == "true"
    assert tile(builder, "mamodo", "ガッシュ・ベル").get_attribute("aria-pressed") == "false"
    panel(builder, "mamodo").locator(".filter-all").click()                   # 「全部」清除選取
    assert menu(builder, "mamodo").locator(".filter-summary").inner_text() == "全部"
    assert len(pool_numbers(builder)) == len(cards_where(builder, "true"))


def test_product_single_select(builder):
    pick(builder, "product", "level-1")
    pick(builder, "product", "level-2")
    assert pool_numbers(builder) == cards_where(builder, "c.sets.includes('level-2')")
    summary = menu(builder, "product").locator(".filter-summary")
    assert summary.locator(".filter-caption").inner_text() == builder.evaluate("t('product.level-2')")


def test_groups_combine_with_and(builder):
    type_badge(builder, "spell").click()
    pick(builder, "mamodo", "ガッシュ・ベル")
    pick(builder, "product", "level-1")
    expected = cards_where(builder, "c.type === 'spell' && c.related_mamodo === 'ガッシュ・ベル' && c.sets.includes('level-1')")
    assert expected and pool_numbers(builder) == expected


def test_filters_do_not_touch_book(builder):
    builder.evaluate("B.deck.pages[0] = 'M-001'; builderMutated()")
    type_badge(builder, "event").click()
    pick(builder, "product", "level-2")
    assert builder.evaluate("B.deck.pages[0]") == "M-001"


def number_key(n):
    """卡號順序:原有前綴(M / P / S / E)、Ex-、PR-,同前綴依編號(deck-builder「卡池排序」)。"""
    prefix, num = n.split("-")
    return ({"Ex": 1, "PR": 2}.get(prefix, 0), prefix, int(num))


def test_pool_order_mamodo_partner_spell_event(builder):
    numbers = builder.locator("#pool-grid .card .cnum").all_text_contents()
    head = [n for n in numbers if not n.startswith(("Ex-", "PR-"))]
    types = builder.evaluate("(ns) => ns.map((n) => CARDS[n].type)", head)
    order = ["mamodo", "partner", "spell", "event", "mj12"]
    assert types == sorted(types, key=order.index)                         # 事件在四類之後,MJ12 最後
    assert numbers[0] == "M-001" and types[-1] == "mj12"
    for ty in order:
        group = [n for n, t in zip(head, types) if t == ty]
        assert group == sorted(group, key=number_key)                       # 同類型依卡號
    # Ex- 整批接在後面依編號(不分類型),最後 PR- 依編號
    ex = [n for n in numbers if n.startswith("Ex-")]
    pr = [n for n in numbers if n.startswith("PR-")]
    assert numbers == head + ex + pr
    assert ex == sorted(ex, key=number_key) and pr == sorted(pr, key=number_key)
    assert numbers[len(head)] == "Ex-000" and numbers[len(head) - 1] == "MJ-012"


# ---------------------------------------------------------------- 對應魔物「無」與事件

def test_mamodo_none_shows_command_spells(builder):
    pick(builder, "mamodo", "__none__")
    # 專用指令(S-213 / 214「ビクトリーム専用コマンド」)列在專用的魔物,不在「無」
    expected = cards_where(builder, "c.type === 'spell' && c.related_mamodo === 'コマンド' && !c.command_mamodo")
    assert expected and pool_numbers(builder) == expected


def test_mamodo_none_combines_with_product(builder):
    code = builder.evaluate("openCards().find((c) => c.related_mamodo === 'コマンド').sets[0]")
    pick(builder, "mamodo", "__none__")
    pick(builder, "product", code)
    expected = cards_where(builder, f"c.related_mamodo === 'コマンド' && c.sets.includes('{code}')")
    assert expected and pool_numbers(builder) == expected


def test_event_only_pauses_mamodo_filter(builder):
    pick(builder, "mamodo", "ガッシュ・ベル")
    type_badge(builder, "event").click()
    assert menu(builder, "mamodo").is_disabled()
    assert builder.evaluate("B.fmamodo") == "ガッシュ・ベル"                  # 保留原本的選取
    assert pool_numbers(builder) == cards_where(builder, "c.type === 'event'")
    type_badge(builder, "event").click()
    assert not menu(builder, "mamodo").is_disabled()
    assert pool_numbers(builder) == cards_where(builder, "filterFamilies(c).includes('ガッシュ・ベル')")


def test_event_only_ignores_mamodo_none(builder):
    pick(builder, "mamodo", "__none__")
    type_badge(builder, "event").click()
    assert pool_numbers(builder) == cards_where(builder, "c.type === 'event'")


def test_events_hidden_when_mamodo_picked_with_other_types(builder):
    pick(builder, "mamodo", "ガッシュ・ベル")
    type_badge(builder, "spell").click()
    type_badge(builder, "event").click()
    assert not menu(builder, "mamodo").is_disabled()
    assert pool_numbers(builder) == cards_where(builder, "c.type === 'spell' && (c.w_mamodo ? c.w_names : c.joint_mamodo || [c.related_mamodo]).includes('ガッシュ・ベル')")


@pytest.mark.parametrize("group,key", [("mamodo", "ブラゴ"), ("product", "level-2"), ("season", "1")])
def test_click_selected_again_cancels(builder, group, key):
    # 單選組再點一次已選取的項目:取消選擇(與點「全部」相同),網格收起
    everything = pool_numbers(builder)
    pick(builder, group, key)
    assert pool_numbers(builder) != everything
    pick(builder, group, key)
    assert pool_numbers(builder) == everything
    assert tile(builder, group, key).get_attribute("aria-pressed") == "false"
    assert panel(builder, group).locator(".filter-all").get_attribute("aria-pressed") == "true"
    assert panel(builder, group).is_hidden()


def test_all_button_is_large(builder):
    menu(builder, "product").click()
    box = panel(builder, "product").locator(".filter-all").bounding_box()
    assert box["height"] >= 40


# ---------------------------------------------------------------- 網格內容與順序

def test_product_rows_skip_reprints(builder):
    menu(builder, "product").click()
    rows = panel(builder, "product").locator(".filter-row").evaluate_all(
        "(rows) => rows.map((r) => [...r.querySelectorAll('.filter-tile')].map((t) => t.dataset.key))")
    listed = builder.evaluate("(rows) => rows.map((r) => r.filter((k) => poolCards(true).some((c) => productHas(c, k))))",
                              SEASON_ROWS)
    assert rows == [r for r in listed if r]                                    # 只列卡池列得出卡片的產品
    captions = panel(builder, "product").locator(".filter-caption").all_text_contents()
    assert captions[0] == builder.evaluate("t('product.promo')")                # 由新到舊,PR 最前


def all_open(route):
    """測試替身:清空尚未開放清單,讓所有產品都有開放卡片。"""
    route.fulfill(content_type="application/json", body=json.dumps({"cards": []}))


def product_rows(page):
    return panel(page, "product").locator(".filter-row").evaluate_all(
        "(rows) => rows.map((r) => [...r.querySelectorAll('.filter-tile')].map((t) => t.dataset.key))")


def open_products() -> set[str]:
    """篩選列的產品磚中,有已開放(不在尚未開放清單)卡片的代號,依資料計算;「ex」磚依卡號 Ex-。"""
    import json as _json

    from gash.engine.cards import DATA_DIR, pending_cards
    pend = pending_cards()
    cards = [c for c in _json.loads((DATA_DIR / "cards.json").read_text(encoding="utf-8")) if c["number"] not in pend]
    found = {s for c in cards for s in c["sets"]} | ({"ex"} if any(c["number"].startswith("Ex-") for c in cards) else set())
    return found & {p for row in SEASON_ROWS for p in row}


SEASON_ROWS = [                                                              # 由新到舊,PR 與 Ex 同排在最前
    ["promo", "ex"],
    ["level-6", "level-0"],
    ["level-5", "limited-2", "ex-sheet-4"],
    ["level-4", "ex-sheet-3", "festa-2004-spring"],
    ["level-3", "cardset-gash-nakama", "cardset-zeon", "limited-1", "special-box", "mahon-file-2", "ex-sheet-2",
     "dx-red-book"],
    ["level-2", "mahon-file", "ex-sheet-1"],
    ["level-1"],
]


def test_product_rows_by_season_when_all_open(browser, server):
    context, page, errors = open_builder(browser, server, routes=[("**/data/pending_cards.json", all_open)])
    menu(page, "product").click()
    assert product_rows(page) == SEASON_ROWS
    for code in ("limited-1", "special-box", "mahon-file-2", "ex-sheet-1", "ex-sheet-2", "dx-red-book",
                 "level-4", "ex-sheet-3", "festa-2004-spring", "level-5", "limited-2", "ex-sheet-4", "level-6", "level-0", "ex", "promo"):
        assert tile(page, "product", code).locator("img").count() == 1, code
        assert tile(page, "product", code).locator(".filter-caption").inner_text() == page.evaluate(f"t('product.{code}')")
    context.close()
    assert not errors


def test_new_products_hidden_while_pending(page):
    # 第 4 賽季的卡分批開放:金手指的產品網格只列有已開放卡片的產品(依資料計算;構築器照常列出全部,
    # 見 test_pending_preview_ui)
    from tests.test_cheat_editor import open_local
    open_local(page)
    filters = page.locator("#cheat-filters")
    filters.locator(".filter-menu[data-group=product]").click()
    assert filters.locator(".filter-panel[data-group=product] .filter-row").evaluate_all(
        "(rows) => rows.map((r) => [...r.querySelectorAll('.filter-tile')].map((t) => t.dataset.key))") == [
        row for row in ([p for p in r if p in open_products()] for r in SEASON_ROWS) if row]


def mahon_file_2_pending(route):
    """測試替身:魔書卡本第二彈的卡(M-059〜M-061)都尚未開放。"""
    route.fulfill(content_type="application/json", body=json.dumps({"cards": ["M-059", "M-060", "M-061"]}))


def test_product_without_open_cards_still_listed_in_builder(browser, server):
    # 構築器:產品的卡都尚未開放時照常列出,選了看得到尚未開放的卡(金手指不列,見 test_new_products_hidden_while_pending)
    context, page, errors = open_builder(browser, server, routes=[("**/data/pending_cards.json", mahon_file_2_pending)])
    menu(page, "product").click()
    rows = product_rows(page)
    assert "mahon-file-2" in sum(rows, []) and "special-box" in sum(rows, [])
    page.keyboard.press("Escape")
    pick(page, "product", "mahon-file-2")
    assert pool_numbers(page) == ["M-059", "M-060", "M-061"]
    assert page.locator("#pool-grid .card:not(.pending)").count() == 0
    context.close()
    assert not errors


def test_long_product_row_wraps_with_indent_on_phone(browser, server):
    context, page, errors = open_builder(browser, server, viewport=PHONE, routes=[("**/data/pending_cards.json", all_open)])
    menu(page, "product").click()
    boxes = panel(page, "product").locator(".filter-row:has([data-key=level-3])").locator(".filter-tile").evaluate_all(
        "(ts) => ts.map((t) => { const r = t.getBoundingClientRect(); return [r.left, r.top]; })")
    first_left, first_top = boxes[0]
    wrapped = [b for b in boxes if b[1] > first_top + 1]
    assert wrapped, "第三排在手機寬度應換行"
    assert min(b[0] for b in wrapped) > first_left + 8                    # 續行縮排
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    context.close()
    assert not errors


def test_pick_promo_shows_only_pr_cards(browser, server):
    context, page, errors = open_builder(browser, server, routes=[("**/data/pending_cards.json", all_open)])
    pick(page, "product", "promo")
    numbers = pool_numbers(page)
    assert numbers and all(n.startswith("PR-") for n in numbers)
    assert numbers == cards_where(page, "c.sets.includes('promo')")
    context.close()
    assert not errors


def test_promo_tile_uses_pr_icon(browser, server):
    # deck-builder「產品的圖示與名稱」:特典カード以「PR」字樣的圖示(products/promo.webp)表示
    context, page, errors = open_builder(browser, server, routes=[("**/data/pending_cards.json", all_open)])
    menu(page, "product").click()
    img = tile(page, "product", "promo").locator(".product-icon img")
    assert img.get_attribute("src").endswith("/products/promo.webp")
    page.wait_for_function("(e) => e.complete && e.naturalWidth > 0", arg=img.element_handle())
    context.close()
    assert not errors


def test_pick_ex_shows_all_ex_cards(browser, server):
    # Ex 卡:卡號 Ex- 開頭的所有卡(跨魔本拡張シート LEVEL:1 / LEVEL:2)
    context, page, errors = open_builder(browser, server, routes=[("**/data/pending_cards.json", all_open)])
    pick(page, "product", "ex")
    numbers = pool_numbers(page)
    assert numbers and numbers == cards_where(page, "c.number.startsWith('Ex-')")
    assert cards_where(page, "c.sets.includes('ex-sheet-1')")[0] in numbers
    assert cards_where(page, "c.sets.includes('ex-sheet-2')")[0] in numbers
    summary = menu(page, "product").locator(".filter-summary .filter-caption")
    assert summary.inner_text() == page.evaluate("t('product.ex')")
    context.close()
    assert not errors


def test_ex_and_promo_side_by_side(browser, server):
    context, page, errors = open_builder(browser, server, routes=[("**/data/pending_cards.json", all_open)])
    menu(page, "product").click()
    tops = [tile(page, "product", k).bounding_box()["y"] for k in ("promo", "ex")]
    assert tops[0] == tops[1]
    context.close()
    assert not errors


def test_product_names_follow_language(browser, server):
    context, page, errors = open_builder(browser, server, locale="en")
    page.wait_for_function("document.documentElement.lang === 'en'")
    menu(page, "product").click()
    en = json.loads(open("frontend/i18n/en.json", encoding="utf-8").read())
    assert panel(page, "product").locator(".filter-caption").first.inner_text() == en["product.promo"]   # PR 最前
    context.close()
    assert not errors


def test_mamodo_tiles_use_representative_art(builder):
    menu(builder, "mamodo").click()
    keys = tile_keys(builder, "mamodo")
    assert keys[0] == "__none__"
    families = builder.evaluate("[...new Set(poolCards(true).flatMap((c) => c.w_mamodo ? c.w_names : c.joint_mamodo || [c.related_mamodo]))]"
                                ".filter((m) => m && m !== 'コマンド' && m !== '金色のガッシュベル' && m !== 'ロード')")
    assert sorted(keys[1:]) == sorted(families)
    crop = tile(builder, "mamodo", "ブラゴ").locator(".filter-crop")
    crop.wait_for()
    assert "/M-005.webp" in crop.evaluate("(e) => e.style.backgroundImage")


def test_merged_family_and_plain_labels(builder):
    menu(builder, "mamodo").click()
    assert "金色のガッシュベル" not in tile_keys(builder, "mamodo")
    assert tile(builder, "mamodo", "ロブノス").inner_text() == "羅布諾斯"          # 去掉「(分身體)」
    assert tile(builder, "mamodo", "バルトロ").inner_text() == "巴爾多羅"          # 去掉「(鎧甲體)」
    tile(builder, "mamodo", "ガッシュ・ベル").click()
    numbers = pool_numbers(builder)
    assert "M-047" in numbers                                                # 金色のガッシュベル併入ガッシュ・ベル
    assert numbers == cards_where(builder, "(c.w_mamodo ? c.w_names : c.joint_mamodo || [c.related_mamodo]).some((m) => ['ガッシュ・ベル', '金色のガッシュベル'].includes(m))")


def test_lord_merged_into_zofis(builder):
    # M-081 ロード「場にあるとき『ゾフィス』としてあつかう」:與 M-047 一樣併入,不單獨列出(mamodo-merge-lord)
    menu(builder, "mamodo").click()
    assert "ロード" not in tile_keys(builder, "mamodo")
    tile(builder, "mamodo", "ゾフィス").click()
    numbers = pool_numbers(builder)
    assert "M-081" in numbers
    assert numbers == cards_where(builder, "['ゾフィス', 'ロード'].includes(c.related_mamodo)")


@pytest.mark.parametrize("family", ["ガッシュ・ベル", "キャンチョメ"])
def test_w_mamodo_listed_under_both_families(builder, family):
    # W魔物(M-103 ガッシュ・ベル＆キャンチョメ)不自成家族,選名字中任一隻魔物都列出;也不當代表卡
    menu(builder, "mamodo").click()
    assert not [k for k in tile_keys(builder, "mamodo") if "＆" in k]
    assert "/M-001.webp" in tile(builder, "mamodo", "ガッシュ・ベル").locator(".filter-crop").evaluate(
        "(e) => e.style.backgroundImage")
    for fam in ("ガッシュ・ベル", "キャンチョメ"):                         # M-103 不是任何家族的代表卡
        assert "/M-103.webp" not in tile(builder, "mamodo", fam).locator(".filter-crop").evaluate(
            "(e) => e.style.backgroundImage")
    tile(builder, "mamodo", family).click()
    numbers = pool_numbers(builder)
    assert "M-103" in numbers
    assert numbers == cards_where(
        builder, f"(c.w_mamodo ? c.w_names : c.joint_mamodo || [c.related_mamodo]).map(filterFamily).includes('{family}')")


def test_mamodo_order_follows_config(browser, server):
    config = json.loads(open("frontend/pool-filters.json", encoding="utf-8").read())
    config["mamodo_groups"] = [{"group": "main", "families": ["ティオ", "ガッシュ・ベル"]},
                               {"group": "media", "families": ["グリサ"]},
                               {"group": "minor", "families": ["ゴフレ"]}]    # 沒列出的家族接在次要的最後

    def serve(route):
        route.fulfill(content_type="application/json", body=json.dumps(config))

    context, page, errors = open_builder(browser, server, routes=[("**/static/pool-filters.json", serve)])
    menu(page, "mamodo").click()
    keys = tile_keys(page, "mamodo")
    assert keys[:6] == ["__none__", "ティオ", "ガッシュ・ベル", "グリサ", "ゴフレ", "レイコム"]   # レイコム 為下一個代表卡卡號
    context.close()
    assert not errors


MAMODO_GROUPS = {
    "main": ["ガッシュ・ベル", "ブラゴ", "コルル", "キャンチョメ", "ティオ", "ゾフィス", "ゼオン", "ヨポポ", "ロップス",
             "ダニー", "パピプリオ", "ウォンレイ", "ウマゴン", "バリー", "パティ", "キッド", "ビョンコ", "ゴーレン",
             "ビクトリーム", "レイラ"],
    "media": ["ハイド", "ニャルラト", "ノリトー・ハッサミー", "グリサ", "黒騎士", "ワイズマン"],
}


def mamodo_sections(page):
    """魔物網格依組名分段:[(組名, [家族…]), …];組名之前的(「無」)組名為 None。"""
    return panel(page, "mamodo").evaluate("""(p) => {
        const out = [[null, []]];
        for (const el of p.querySelectorAll('.filter-group-title, .filter-tile[data-key]')) {
            if (el.classList.contains('filter-group-title')) out.push([el.textContent, []]);
            else out[out.length - 1][1].push(el.dataset.key);
        }
        return out;
    }""")


def test_mamodo_grouped_main_media_minor(builder):
    menu(builder, "mamodo").click()
    sections = mamodo_sections(builder)
    assert [name for name, _ in sections] == [None, "主要", "媒體原創", "次要"]
    assert sections[0][1] == ["__none__"]
    assert sections[1][1] == MAMODO_GROUPS["main"]
    assert sections[2][1] == MAMODO_GROUPS["media"]
    minor = sections[3][1]
    assert minor[:4] == ["レイコム", "ゴフレ", "スギナ", "フェイン"]
    assert not set(minor) & (set(MAMODO_GROUPS["main"]) | set(MAMODO_GROUPS["media"]))
    titles = panel(builder, "mamodo").locator(".filter-group-title").evaluate_all(
        "(ts) => ts.map((t) => getComputedStyle(t).gridColumnStart + '/' + getComputedStyle(t).gridColumnEnd)")
    assert titles == ["1/-1"] * 3                                              # 組名佔整列,各組另起一列


def test_mamodo_group_names_follow_language(browser, server):
    context, page, errors = open_builder(browser, server, locale="en")
    menu(page, "mamodo").click()
    assert [name for name, _ in mamodo_sections(page)][1:] == page.evaluate(
        "['main', 'media', 'minor'].map((g) => t('builder.filter.mamodo_group.' + g))")
    context.close()
    assert not errors


# ---------------------------------------------------------------- 缺圖退回文字

def test_missing_art_falls_back_to_text(browser, server):
    context, page, errors = open_builder(
        browser, server, routes=[("**/static/assets/cards/*", lambda route: route.abort())])
    page.wait_for_timeout(300)
    marks = page.locator(f"{FILTERS} .filter-type .type-icon").all_text_contents()
    assert marks == ["魔", "使", "術", "鍵", "他"]
    menu(page, "mamodo").click()
    blago = tile(page, "mamodo", "ブラゴ")
    assert blago.locator(".filter-crop").count() == 0
    assert blago.inner_text() == page.evaluate("TEXT['M-005'].name")
    blago.click()
    assert pool_numbers(page) == cards_where(page, "(c.w_mamodo ? c.w_names : c.joint_mamodo || [c.related_mamodo]).includes('ブラゴ')")
    context.close()
    assert not errors


def test_missing_product_image_shows_name(browser, server):
    context, page, errors = open_builder(
        browser, server, routes=[("**/static/products/cardset-zeon.webp", lambda route: route.abort())])
    menu(page, "product").click()
    zeon = tile(page, "product", "cardset-zeon")
    page.wait_for_function("!document.querySelector(\"#pool-filters [data-key='cardset-zeon'] img\")")
    assert zeon.locator(".filter-caption").inner_text() == page.evaluate("t('product.cardset-zeon')")
    assert tile(page, "product", "level-1").locator("img").count() == 1          # 其他產品圖不受影響
    zeon.click()
    assert pool_numbers(page) == cards_where(page, "c.sets.includes('cardset-zeon')")
    context.close()
    assert not errors


# ---------------------------------------------------------------- 展開、收起與鍵盤

def test_only_one_panel_open(builder):
    menu(builder, "mamodo").click()
    assert panel(builder, "mamodo").is_visible()
    menu(builder, "product").click()
    assert panel(builder, "product").is_visible() and not panel(builder, "mamodo").is_visible()
    assert menu(builder, "mamodo").get_attribute("aria-expanded") == "false"


def test_click_outside_and_escape_close(builder):
    menu(builder, "mamodo").click()
    builder.locator("#book-hint").click()
    assert not panel(builder, "mamodo").is_visible()
    menu(builder, "product").click()
    builder.keyboard.press("Escape")
    assert not panel(builder, "product").is_visible()
    assert builder.evaluate("document.activeElement.dataset.group") == "product"


def test_icons_have_text_labels(builder):
    labels = builder.locator(f"{FILTERS} .filter-type .filter-label").all_text_contents()
    assert labels == ["魔物", "搭檔", "戰術", "事件", "其他"]
    menu(builder, "mamodo").click()
    blago = tile(builder, "mamodo", "ブラゴ")
    blago.locator(".filter-crop").wait_for()
    assert blago.locator(".filter-caption").inner_text() == builder.evaluate("TEXT['M-005'].name")
    menu(builder, "product").click()
    level1 = tile(builder, "product", "level-1")
    assert level1.locator("img").evaluate("(img) => img.complete && img.naturalWidth > 0")
    assert level1.locator(".filter-caption").inner_text() == builder.evaluate("t('product.level-1')")


def test_keyboard_toggles_type(builder):
    type_badge(builder, "spell").focus()
    builder.keyboard.press("Enter")
    assert type_badge(builder, "spell").get_attribute("aria-pressed") == "true"
    assert type_badge(builder, "spell").get_attribute("aria-label") == "戰術"
    assert pool_numbers(builder) == cards_where(builder, "c.type === 'spell'")


def test_phone_filter_bar_is_one_line(browser, server):
    context, page, errors = open_builder(browser, server, viewport=PHONE)
    tops = page.locator(f"{FILTERS} .filter-bar > button").evaluate_all(
        "(bs) => bs.map((b) => Math.round(b.getBoundingClientRect().top))")
    assert len(tops) == 10 and len(set(tops)) == 1                        # 5 顆類型徽章 + 4 個選單 + 重置
    menu(page, "mamodo").click()
    assert panel(page, "mamodo").is_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    context.close()
    assert not errors


# ---------------------------------------------------------------- 賽季

def test_season_filter_is_cumulative(builder):
    assert [t.strip() for t in panel(builder, "season").locator(".filter-tile").all_text_contents()] == \
        ["全部", "第 1 賽季", "第 2 賽季", "第 3 賽季", "第 4 賽季", "第 5 賽季"]
    pick(builder, "season", "2")
    assert not panel(builder, "season").is_visible()
    numbers = pool_numbers(builder)
    assert "M-001" in numbers and "M-030" in numbers and "M-040" not in numbers
    assert numbers == cards_where(builder, "cardSeason(c.number) <= 2")
    assert menu(builder, "season").locator(".filter-summary").inner_text() == "第2季"
    menu(builder, "season").click()
    panel(builder, "season").locator(".filter-all").click()
    assert pool_numbers(builder) == cards_where(builder, "true")


def test_season_filter_combines_with_type(builder):
    type_badge(builder, "mamodo").click()
    pick(builder, "season", "1")
    numbers = pool_numbers(builder)
    assert numbers and numbers == cards_where(builder, "c.type === 'mamodo' && cardSeason(c.number) === 1")


def test_season_panel_is_exclusive(builder):
    menu(builder, "mamodo").click()
    menu(builder, "season").click()
    assert panel(builder, "season").is_visible() and not panel(builder, "mamodo").is_visible()


def test_deck_season_tag(builder):
    tag = builder.locator("#builder-season")
    builder.evaluate("B.deck.pages = Array(32).fill(null); builderMutated()")
    assert tag.is_hidden()                                                       # 空魔書不顯示
    builder.evaluate("""async () => {
        B.deck.pages = await fetchPresetPages('level1'); B.selected = null; builderMutated();
    }""")
    assert tag.inner_text() == "第 1 賽季起可用"
    assert builder.locator("#builder-validation .ok").is_visible()
    builder.locator('#book-grid .page-slot[data-page="25"]').click()
    builder.locator("#pool-grid .card", has=builder.locator(".cnum", has_text="M-030")).first.click()
    builder.wait_for_function("B.deck.pages[25] === 'M-030'")
    assert tag.inner_text() == "第 2 賽季起可用"
    assert builder.locator("#builder-validation .ok").is_visible()               # 沒有新的違規
    assert builder.locator("#builder-validation .err").count() == 0


@pytest.mark.parametrize("family, cards", [("ガッシュ・ベル", ["PR-026", "PR-027"]), ("ティオ", ["PR-026"]),
                                           ("キャンチョメ", ["PR-027"]), ("ウマゴン", ["PR-027"])])
def test_joint_spell_listed_under_each_family(builder, family, cards):
    # 多魔物戰術(PR-026「ガッシュ・ベル/ティオの術」)不自成家族,選其中任一隻魔物都列出
    menu(builder, "mamodo").click()
    assert not [k for k in tile_keys(builder, "mamodo") if "/" in k]
    tile(builder, "mamodo", family).click()
    numbers = pool_numbers(builder)
    assert set(cards) <= set(numbers)


def test_dedicated_command_listed_under_its_mamodo(builder):
    # 專用指令(S-213 / 214「ビクトリーム専用コマンド」)列在ビクトリーム,不列在「無」
    pick(builder, "mamodo", "ビクトリーム")
    assert {"S-213", "S-214"} <= set(pool_numbers(builder))
    pick(builder, "mamodo", "__none__")
    assert not {"S-213", "S-214"} & set(pool_numbers(builder))
