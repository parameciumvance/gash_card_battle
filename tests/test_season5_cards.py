"""第 5 賽季卡片資料(card-data「第 5 賽季卡片資料」「第 5 賽季產品的代號」「W魔物的標記」)。"""

import json

import pytest
from fastapi.testclient import TestClient

from gash.api.app import app
from gash.engine.cards import DATA_DIR, card_db, pending_cards
from gash.engine.deck import load_deck

RANGES = {"M": (86, 107), "S": (147, 179), "P": (51, 56), "E": (55, 60), "Ex": (75, 98), "MJ": (7, 12), "PR": (14, 18)}
NEW = [f"{p}-{i:03d}" for p, (lo, hi) in RANGES.items() for i in range(lo, hi + 1)]
IMPLEMENTED: set[str] = {"S-179", "Ex-097", "E-060",                 # stone-tablet-state
                        "S-151", "S-156", "S-161", "S-178", "Ex-087", "Ex-088", "Ex-089", "Ex-090", "Ex-091",
                        "S-147", "S-148", "S-152", "S-158", "S-160", "S-162", "S-163", "S-170", "S-176",
                        "S-150", "S-154", "S-149", "S-164", "S-174", "Ex-092", "S-177", "S-169", "Ex-086",
                        "S-159",                                     # season5-spells-basic
                        "S-155", "S-165", "S-166", "S-167", "S-168", "S-171", "S-172", "S-173",   # season5-spells-2
                        "MJ-007", "MJ-008", "MJ-009", "MJ-010", "MJ-011", "MJ-012", "P-054",   # season5-mj12
                        "P-051", "P-052", "P-053", "P-055", "P-056", "Ex-083", "Ex-084", "Ex-085",   # season5-partners
                        "E-055", "E-056", "E-057", "E-058", "E-059", "Ex-093", "Ex-094", "Ex-095", "Ex-098", "PR-014",
                        "PR-016",                                    # season5-events
                        "M-086", "M-090", "PR-018", "M-093", "M-094", "M-096", "M-098", "M-099", "M-100", "M-101",
                        "M-106", "Ex-075", "Ex-076", "Ex-081",       # season5-mamodo-c1
                        "M-087", "Ex-078", "Ex-079", "Ex-080",       # season5-mamodo-c1b
                        "M-097", "M-102", "S-175",                   # season5-mamodo-forms
                        "M-088", "M-091", "M-095", "M-107", "Ex-082", "PR-017", "S-157",   # season5-mamodo-c2a
                        "M-089", "M-092", "S-153",                   # season5-mamodo-c2b
                        "M-103", "M-104", "M-105", "PR-015",        # season5-w-mamodo-cards
                        "Ex-077"}                                    # ex077-umagon-jammer


def _raw():
    return {c["number"]: c for c in json.loads((DATA_DIR / "cards.json").read_text(encoding="utf-8"))}


def test_numbers_complete():
    db = card_db()
    assert len(NEW) == 102 and all(n in db for n in NEW)
    assert len(db) == 534
    for lang in ("ja", "en", "zh-TW", "zh-CN"):
        texts = json.loads((DATA_DIR / f"cards.{lang}.json").read_text(encoding="utf-8"))
        assert all(n in texts for n in NEW), lang


def test_new_cards_pending():
    assert set(NEW) - IMPLEMENTED <= pending_cards()
    assert not IMPLEMENTED & pending_cards()


@pytest.mark.parametrize("number", ["Ex-096"])
def test_room_with_new_card_rejected(number):
    pages = list(load_deck(DATA_DIR / "decks/level1.json", card_db()).pages)
    pages[20] = number
    res = TestClient(app).post("/api/rooms", json={"mode": "online", "deck": {"pages": pages}})
    assert res.status_code == 422 and res.json()["detail"]["code"] == "deck.card_pending"


def test_products():
    raw = _raw()
    assert raw["M-091"]["sets"][0] == "level-5"
    assert raw["M-086"]["sets"] == ["limited-2"]
    assert raw["Ex-075"]["sets"][0] == "ex-sheet-4"
    assert raw["PR-014"]["sets"] == ["promo"]
    assert raw["M-106"]["sets"] == ["level-5"]                 # 產品行在頁面上被拆開(KNOWN_SPLIT_PRODUCT)


def test_w_mamodo():
    raw = _raw()
    expected = {
        "M-103": (["ガッシュ・ベル", "キャンチョメ"], ["高嶺清麿", "パルコ・フォルゴレ"]),
        "M-104": (["ガッシュ・ベル", "ウマゴン"], ["高嶺清麿", "カフカ・サンビーム"]),
        "M-105": (["ガッシュ・ベル", "ウォンレイ"], ["高嶺清麿", "リィエン"]),
        "PR-015": (["ガッシュ・ベル", "ブラゴ"], ["高嶺清麿", "シェリー"]),
    }
    for number, (names, partners) in expected.items():
        c = raw[number]
        assert c["type"] == "mamodo" and c["w_mamodo"] is True, number
        assert c["w_names"] == names and c["w_partners"] == partners, number
    assert [n for n, c in raw.items() if c.get("w_mamodo")] == sorted(expected, key=lambda n: (n[0], n))
    assert raw["PR-015"]["name_ja"] == "ガッシュ・ベル＆ブラゴ"   # 特典卡頁清單的卡名錯誤已修正


def test_prefix_multiplier():
    assert _raw()["S-160"]["power"] == {"special": True, "per_heads": 3000}
