import pytest

from gash.engine.cards import DATA_DIR, card_db
from gash.engine.deck import DeckError, load_deck, validate_deck


def test_card_db_has_633_cards():
    db = card_db()
    assert len(db) == 633  # Level 1 67 + Level 2 67 + S-042 + 第三彈 102 + 第 3 賽季其餘 95 + 第 4 賽季 98 與 Ex-100、101 + 第 5 賽季 102
    #                        + 第 6 賽季 96 與 PR-020~022
    assert db["S-061"].damage is None and db["S-061"].damage_variable    # 「ダメージ?」:傷害依效果決定
    assert not db["S-001"].damage_variable
    assert db["M-001"].power_base == 4000
    assert db["S-001"].power_bonus == 2000 and db["S-001"].damage == 1
    assert db["S-005"].klass == "superior" and db["S-005"].cost == 6
    # S-025 為擲 1 次硬幣版本(非「2回」)
    assert "コイン" in db["S-025"].effect_ja
    assert "2回" not in db["S-025"].effect_ja
    # E-018 含連續回合限制條款
    assert "直前のターン" in db["E-018"].effect_ja
    # E-022 限本回合入墓
    assert "このターン中" in db["E-022"].effect_ja


def test_level1_deck_is_valid():
    db = card_db()
    deck = load_deck(DATA_DIR / "decks/level1.json", db)
    assert len(deck.pages) == 32
    assert deck.pages[0] == "M-001"
    assert deck.pages[31] == "S-005"


def test_invalid_first_page_rejected():
    db = card_db()
    pages = ["S-001"] + ["M-001"] + ["S-001"] * 29 + ["S-002"]
    with pytest.raises(DeckError) as exc:
        validate_deck(pages, db)
    assert exc.value.code in ("deck.first_page", "deck.max_copies")


def test_max_copies_rejected():
    db = card_db()
    deck = load_deck(DATA_DIR / "decks/level1.json", db)
    pages = list(deck.pages)
    # 把 5 個非 S-001 的頁換成 S-001(原本已有 3 張 → 超過 4)
    replaced = 0
    for i in range(1, 31):
        if pages[i] != "S-001" and replaced < 2:
            pages[i] = "S-001"
            replaced += 1
    with pytest.raises(DeckError) as exc:
        validate_deck(pages, db)
    assert exc.value.code == "deck.max_copies"


def test_superior_page_restriction():
    db = card_db()
    deck = load_deck(DATA_DIR / "decks/level1.json", db)
    pages = list(deck.pages)
    pages[2], pages[31] = pages[31], pages[2]  # 把 S-005 移到第 3 頁
    with pytest.raises(DeckError) as exc:
        validate_deck(pages, db)
    assert exc.value.code in ("deck.superior_page", "deck.last_page")


def test_pending_cards_rejected(monkeypatch):
    from gash.engine import deck as deck_mod
    from gash.engine.cards import pending_cards
    db = card_db()
    assert "E-029" not in pending_cards()                           # 第三彈已全部開放
    monkeypatch.setattr(deck_mod, "pending_cards", lambda: frozenset({"E-029"}))   # 模擬尚未開放的卡
    pages = list(load_deck(DATA_DIR / "decks/level1.json", db).pages)
    pages[5] = "E-029"
    with pytest.raises(DeckError) as e:
        validate_deck(pages, db)
    assert e.value.code == "deck.card_pending"


def test_preset_deck_records_source():
    # card-data「預組魔書的來源」
    import json
    data = json.load(open(DATA_DIR / "decks" / "level2.json", encoding="utf-8"))
    assert data["source"] == "https://w.atwiki.jp/zatchbell/pages/2054.html"
