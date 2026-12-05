"""詳情的身分行與風味文(battle-ui「詳情的身分行與風味文」「身分行的寫法」)。需要 playwright 與 Chromium。

Run: python -m pytest tests/test_card_flavor_identity_ui.py -q
"""
import pytest

from tests.test_card_detail_panel_ui import PANEL, page_card, to_battle

DESKTOP = {"width": 1280, "height": 900}
ZOOM = "#zoom-card"


def open_builder(browser, server, locale):
    context = browser.new_context(viewport=DESKTOP, reduced_motion="reduce", locale=locale)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(server + "/?builder=1")
    page.wait_for_function("Object.keys(CARDS).length > 0 && document.querySelector('#pool-grid .card')")
    return context, page, errors


@pytest.fixture
def zh(browser, server):  # noqa: F811
    context, page, errors = open_builder(browser, server, "zh-TW")
    yield page
    context.close()
    assert not errors


@pytest.fixture
def ja(browser, server):  # noqa: F811
    context, page, errors = open_builder(browser, server, "ja")
    page.wait_for_function("document.documentElement.lang === 'ja'")
    yield page
    context.close()
    assert not errors


@pytest.fixture
def en(browser, server):  # noqa: F811
    context, page, errors = open_builder(browser, server, "en")
    page.wait_for_function("document.documentElement.lang === 'en'")
    yield page
    context.close()
    assert not errors


def zoom(page, num):
    page.evaluate("(n) => zoom(n, null)", num)
    page.wait_for_selector("#zoom-overlay:not(.hidden)")
    return page.locator(f"{ZOOM} > .card")


def identity(card):
    return card.locator(".cidentity").inner_text() if card.locator(".cidentity").count() else None


def flavor_lines(card):
    return card.locator(".cflavor-line").evaluate_all(
        "(ls) => ls.map((l) => [l.querySelector('.cflavor-src')?.textContent || null,"
        " l.querySelector('.cflavor-text').textContent])")


def order(card):
    """卡面子元素的 class 順序(只看效果文、身分行、風味文、卡號)。"""
    return card.locator(":scope > *").evaluate_all(
        "(es) => es.map((e) => e.className.split(' ')[0])"
        ".filter((c) => ['ceffect', 'cidentity', 'cflavor', 'cnum'].includes(c))")


def test_spell_identity_then_flavor_zh(zh):
    card = zoom(zh, "S-001")
    assert identity(card) == "賈修・貝爾第1咒語"
    expected = zh.evaluate("TEXT['S-001'].flavor.map((l) => l.text)")
    assert [t for _, t in flavor_lines(card)] == expected and expected[0]
    assert order(card) == ["ceffect", "cidentity", "cflavor", "cnum"]          # 先身分行再風味文,卡號最後


@pytest.mark.parametrize("num, text", [("S-001", "ガッシュ・ベル第1の術"), ("S-100", "ゼオン第Xの術"),
                                       ("S-145", "コマンド"), ("M-001", "パートナー＝高嶺清麿"),
                                       ("M-103", "パートナー＝高嶺清麿／パルコ・フォルゴレ"),
                                       ("P-001", "魔物＝ガッシュ・ベル"),
                                       ("PR-026", "ガッシュ・ベル/ティオの術"),
                                       ("PR-027", "ガッシュ・ベル/キャンチョメ/ウマゴンの術"),
                                       ("S-213", "ビクトリーム専用コマンド")])
def test_identity_ja(ja, num, text):
    assert identity(zoom(ja, num)) == text


@pytest.mark.parametrize("num, text", [("S-001", "Zatch Bell's 1st Spell"), ("S-100", "Zeno's Xth Spell"),
                                       ("S-003", "Zatch Bell's 2nd Spell"), ("S-004", "Zatch Bell's 3rd Spell"),
                                       ("S-113", "Zatch Bell's 6th Spell"), ("S-145", "Command"),
                                       ("M-001", "Partner: Kiyo Takamine"), ("P-001", "Mamodo: Zatch Bell"),
                                       ("PR-026", "Spell of Zatch Bell / Tia"),
                                       ("S-213", "Victoream-only Command")])
def test_identity_en(en, num, text):
    assert identity(zoom(en, num)) == text


def test_joint_spell_identity_zh(zh):
    # 多魔物戰術(PR-026「ガッシュ・ベル/ティオの術」):沒有術號,列出每一隻魔物
    assert identity(zoom(zh, "PR-026")) == "賈修・貝爾/蒂歐的咒語"


def test_dedicated_command_identity_zh(zh):
    # 專用指令(S-213「ビクトリーム専用コマンド」)
    assert identity(zoom(zh, "S-213")) == "勝利V老大專用指令"


def test_identity_uses_name_table_for_partner_without_card(zh):
    # PR-025 的搭檔コトハ沒有搭檔卡:名字取自文字檔的 _names
    # (原本的例子ヘンリカ・アボット在第 6 賽季有了搭檔卡 P-060,名字改取卡名)
    name = zh.evaluate("TEXT_NAMES['コトハ']")
    assert name and identity(zoom(zh, "PR-025")) == f"搭檔:{name}"
    assert identity(zoom(zh, "Ex-056")) == "搭檔:" + zh.evaluate("TEXT['P-060'].name")


@pytest.mark.parametrize("num", ["PR-012", "E-001", "MJ-001"])
def test_no_identity(zh, num):
    assert identity(zoom(zh, num)) is None                                    # 沒有搭檔的魔物、事件、MJ12


def test_versioned_flavor_zh(zh):
    lines = flavor_lines(zoom(zh, "Ex-077"))
    assert [src for src, _ in lines] == ["【THE BEST BOOSTER】", "【FILE:1】"]
    lines = flavor_lines(zoom(zh, "Ex-007"))
    assert [src for src, _ in lines] == ["【零食】", "【THE BEST BOOSTER】"]
    lines = flavor_lines(zoom(zh, "E-024"))
    assert [src for src, _ in lines] == [None, "【LEVEL:S】"]


def test_no_flavor_block_when_empty(zh):
    card = zoom(zh, "Ex-013")
    assert card.locator(".cflavor").count() == 0


def test_small_cards_hide_identity_and_flavor(zh):
    assert zh.locator("#pool-grid .card .cidentity, #pool-grid .card .cflavor").count() == 0


def test_detail_panel_shows_identity_and_flavor(page):
    tp, me = to_battle(page)
    page_card(page, me, 3).click()                                           # S-001
    page.wait_for_selector(f"{PANEL} .card .cidentity")
    assert page.locator(f"{PANEL} .card .cidentity").inner_text() == "賈修・貝爾第1咒語"
    assert page.locator(f"{PANEL} .card .cflavor-line").count() >= 1
    board = page_card(page, me, 3)
    assert board.locator(".cidentity, .cflavor").count() == 0                  # 盤面卡面不顯示
