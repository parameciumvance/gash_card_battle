"""第 6 賽季卡片資料(card-data「第 6 賽季卡片資料」「第 6 賽季產品的代號」「W石版魔物的標記」「多魔物戰術」)。"""

import json

import pytest
from fastapi.testclient import TestClient

from gash.api.app import app
from gash.engine.cards import DATA_DIR, card_db, pending_cards
from gash.engine.deck import load_deck

RANGES = {"M": (108, 131), "S": (180, 221), "P": (57, 70), "E": (61, 70), "PR": (19, 27)}
NEW = [f"{p}-{i:03d}" for p, (lo, hi) in RANGES.items() for i in range(lo, hi + 1)]
IMPLEMENTED = {"M-131", "PR-026", "PR-027", "M-114", "S-207", "S-208",
               # season6-spells-basic
               "S-180", "S-182", "S-183", "S-184", "S-186", "S-190", "S-192", "S-193", "S-194", "S-196", "S-199",
               "S-200", "S-201", "S-202", "S-203", "S-204", "S-205", "S-206", "S-209", "S-215", "S-216", "S-217",
               "S-220", "S-221",
               # season6-spells-advanced
               "S-181", "S-185", "S-187", "S-188", "S-189", "S-191", "S-195", "S-197", "S-198", "S-210", "S-218",
               "S-219", "PR-023", "PR-024",
               # season6-mamodo-a
               "M-110", "M-111", "M-112", "M-113", "M-118", "M-122", "M-126", "M-127", "M-130",
               # season6-mamodo-b
               "M-115", "M-116", "M-117", "M-119", "M-120"}   # 實作完成的 change 移出尚未開放清單(金手指可試用)


def _raw():
    return {c["number"]: c for c in json.loads((DATA_DIR / "cards.json").read_text(encoding="utf-8"))}


def test_numbers_complete():
    db = card_db()
    assert len(NEW) == 99 and all(n in db for n in NEW)
    assert len(db) == 633
    for lang in ("ja", "en", "zh-TW", "zh-CN"):
        texts = json.loads((DATA_DIR / f"cards.{lang}.json").read_text(encoding="utf-8"))
        assert all(n in texts for n in NEW), lang


def test_new_cards_pending():
    assert set(NEW) - IMPLEMENTED <= pending_cards()
    assert not IMPLEMENTED & pending_cards()


@pytest.mark.parametrize("number", ["M-108", "M-129", "M-125", "PR-025"])
def test_room_with_new_card_rejected(number):
    pages = list(load_deck(DATA_DIR / "decks/level1.json", card_db()).pages)
    pages[20] = number
    res = TestClient(app).post("/api/rooms", json={"mode": "online", "deck": {"pages": pages}})
    assert res.status_code == 422 and res.json()["detail"]["code"] == "deck.card_pending"


@pytest.mark.parametrize("number", sorted(IMPLEMENTED))
def test_implemented_card_still_needs_open_season(number):
    # 移出尚未開放清單後,第 6 賽季尚未開放:對局構築仍以賽季拒絕(只能用金手指試用)
    pages = list(load_deck(DATA_DIR / "decks/level1.json", card_db()).pages)
    pages[20] = number
    res = TestClient(app).post("/api/rooms", json={"mode": "online", "deck": {"pages": pages}})
    assert res.status_code == 422 and res.json()["detail"]["code"] == "deck.season"


def test_products():
    raw = _raw()
    assert raw["M-108"]["sets"][0] == "level-6"
    assert raw["M-126"]["sets"][0] == "level-0"
    assert all(raw[n]["sets"][0] in ("level-6", "level-0") for n in NEW if not n.startswith("PR"))
    assert all(raw[n]["sets"] == ["promo"] for n in NEW if n.startswith("PR"))


def test_w_mamodo():
    raw = _raw()
    expected = {
        "M-123": (["ガッシュ・ベル", "ティオ"], ["高嶺清麿", "大海恵"]),
        "M-124": (["キャンチョメ", "ティオ"], ["パルコ・フォルゴレ", "大海恵"]),
        "M-125": (["レイラ", "ビクトリーム"], ["アルベール", "モヒカン・エース"]),
        "M-131": (["キャンチョメ", "ティオ"], ["パルコ・フォルゴレ", "大海恵"]),
    }
    for number, (names, partners) in expected.items():
        c = raw[number]
        assert c["type"] == "mamodo" and c["w_mamodo"] is True, number
        assert c["w_names"] == names and c["w_partners"] == partners, number
    assert [n for n in NEW if raw[n].get("w_mamodo")] == list(expected)


def test_w_stone_tablet():
    raw = _raw()
    assert raw["M-125"]["stone_tablet"] is True and raw["M-125"]["w_mamodo"] is True
    assert raw["M-125"]["power"] == {"base": 6000}


def test_joint_spells():
    raw = _raw()
    assert raw["PR-026"]["joint_mamodo"] == ["ガッシュ・ベル", "ティオ"]
    assert raw["PR-027"]["joint_mamodo"] == ["ガッシュ・ベル", "キャンチョメ", "ウマゴン"]
    assert raw["PR-026"]["related_mamodo"] == "ガッシュ・ベル/ティオ" and "spell_no" not in raw["PR-026"]
    assert [n for n, c in raw.items() if "joint_mamodo" in c] == ["PR-026", "PR-027"]


def test_source_variants():
    raw = _raw()
    # S-182:風味文長得像尾行,對應魔物取第一段的尾行;S-210:尾行「ビクトリームの第2の術」
    assert raw["S-182"]["related_mamodo"] == "フェイン" and raw["S-182"]["spell_no"] == 3
    assert raw["S-210"]["related_mamodo"] == "ビクトリーム" and raw["S-210"]["spell_no"] == 2


def test_dedicated_command_spells():
    # S-213 / 214「ビクトリーム専用コマンド」:效果文不含「専用」
    raw = _raw()
    for n in ("S-213", "S-214"):
        assert raw[n]["related_mamodo"] == "コマンド" and raw[n]["command_mamodo"] == "ビクトリーム", n
        assert not raw[n]["effect_ja"].endswith("専用"), n
    assert [n for n, c in raw.items() if "command_mamodo" in c] == ["S-213", "S-214"]
