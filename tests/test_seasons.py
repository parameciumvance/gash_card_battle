"""賽季定義(card-data「賽季定義」「魔書的賽季」「構築規則的賽季限制」)。"""

import json

import pytest

from gash.engine.cards import DATA_DIR, card_db
from gash.engine.deck import DeckError, validate_deck
from gash.engine.seasons import card_season, deck_season


def _preset(name):
    return json.loads((DATA_DIR / f"decks/{name}.json").read_text(encoding="utf-8"))["pages"]


@pytest.mark.parametrize("number, season", [
    ("M-015", 1), ("M-016", 2), ("S-106", 3), ("M-053", 3),
    ("PR-002", 1), ("PR-003", 2), ("Ex-010", 2), ("Ex-048", 3),
])
def test_card_season(number, season):
    assert card_season(number) == season


def test_special_assignment_overrides_range():
    assert card_season("Ex-000") == 4


@pytest.mark.parametrize("number", ["M-132", "Ex-102", "PR-028", "MJ-013", "S-222"])
def test_card_outside_every_season_has_none(number):
    assert card_season(number) is None                   # 第 7 賽季以後,尚未定義


@pytest.mark.parametrize("number, season", [("Ex-100", 3), ("Ex-101", 3), ("Ex-099", 4)])
def test_special_assignment_outside_ranges(number, season):
    # DX赤い魔本附錄(第 3 賽季)、電撃フェスタ(第 4 賽季):編號不在任何賽季的 Ex 範圍內
    assert card_season(number) == season


@pytest.mark.parametrize("number, season", [
    ("PR-004", 2), ("PR-005", 3), ("PR-007", 3), ("PR-010", 3), ("PR-011", 4), ("PR-013", 4)])
def test_pr_seasons(number, season):
    assert card_season(number) == season


@pytest.mark.parametrize("number", ["M-070", "M-085", "S-146", "P-050", "E-054", "Ex-049", "Ex-074", "MJ-001", "MJ-006"])
def test_season4_cards(number):
    assert card_season(number) == 4


@pytest.mark.parametrize("number", ["M-086", "M-090", "M-091", "M-107", "S-147", "S-179", "P-056", "E-060",
                                    "Ex-075", "Ex-098", "MJ-007", "MJ-012", "PR-014", "PR-016", "PR-018"])
def test_season5_cards(number):
    # LIMITED EDITION Ⅱ、LEVEL:5、魔本拡張シート LEVEL:4、PR-014~018(PR-016/017 照範圍,不特別歸屬)
    assert card_season(number) == 5


@pytest.mark.parametrize("number", ["M-108", "M-125", "S-180", "S-214", "P-057", "E-061",
                                    "M-126", "M-131", "S-221", "P-070", "E-070",
                                    "PR-019", "PR-023", "PR-024", "PR-025", "PR-026", "PR-027"])
def test_season6_cards(number):
    # LEVEL:6、LEVEL:0、PR-019 與 PR-023~027(season6-card-data D1)
    assert card_season(number) == 6


@pytest.mark.parametrize("number", ["PR-020", "PR-021", "PR-022"])
def test_special_assignment_to_undefined_season(number):
    # 電撃フェスタ2004 LEVEL:夏(2004-08-15):編號在第 6 賽季範圍內,特別歸屬還沒定義的第 7 賽季
    assert card_season(number) == 7


def test_season7_special_card_rejected_in_season6(monkeypatch):
    # 尚未開放的檢查在賽季之前:先排除,確認走到賽季的檢查
    monkeypatch.setattr("gash.engine.deck.pending_cards", lambda: set())
    pages = _level1_with("PR-020")
    validate_deck(pages, card_db())
    with pytest.raises(DeckError) as exc:
        validate_deck(pages, card_db(), season=6)
    assert exc.value.code == "deck.season" and "PR-020" in str(exc.value)


def test_preset_deck_seasons():
    assert [deck_season(_preset(n)) for n in ("level1", "level2", "gash-nakama", "zeon")] == [1, 2, 3, 3]


def test_deck_season_is_max_of_cards():
    pages = _preset("level1")
    assert deck_season(pages) == 1
    pages[20] = "M-030"
    assert deck_season(pages) == 2


def _level1_with(number, page=20):
    pages = _preset("level1")
    pages[page] = number
    return pages


def test_validate_rejects_card_beyond_season():
    pages = _level1_with("M-030")
    validate_deck(pages, card_db())                     # 本身是合法魔書
    with pytest.raises(DeckError) as exc:
        validate_deck(pages, card_db(), season=1)
    assert exc.value.code == "deck.season"


def test_validate_accepts_deck_within_season():
    validate_deck(_preset("level2"), card_db(), season=3)
    validate_deck(_preset("level2"), card_db(), season=2)


def test_validate_without_season_skips_check():
    validate_deck(_preset("zeon"), card_db())
