"""tools/build_cards_json.py 的轉換規則(card-data「卡片資料轉換」)。"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from tools.build_cards_json import CSV_PATH, convert  # noqa: E402
from tools.scrape_ja_effects import FIELDNAMES  # noqa: E402


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDNAMES)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDNAMES})


SPELL = {"number": "S-061", "type": "spell", "name_ja": "ギガ・ラ・セウシル", "related_mamodo_ja": "ティオ",
         "cost": "4", "ad": "D", "class": "intermediate", "power": "+8000", "damage": "?", "effect_ja": "x"}
MAMODO = {"number": "M-048", "type": "mamodo", "name_ja": "ガッシュ・ベル", "related_partner_ja": "高嶺清麿",
          "class": "none", "power": "4000", "effect_ja": ""}


def test_variable_damage(tmp_path):
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [SPELL, MAMODO])
    cards = {c["number"]: c for c in convert(p, expected=None)}
    assert cards["S-061"]["damage"] is None and cards["S-061"]["damage_variable"] is True
    assert "damage_variable" not in cards["M-048"]
    assert all("image_url" not in c for c in cards.values())       # 卡圖來源是資料夾,不是卡表的連結


def test_sets_from_sets_ja(tmp_path):
    # 去掉稀有度與販售形式,轉為產品代號,去重並依對照表順序
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "sets_ja": "TBB2　N|LEVEL:2　Rパック・自販機|LEVEL:2　Nスターター|RE　R"}])
    assert convert(p, expected=None)[0]["sets"] == ["level-2", "tbb2", "re"]


def test_unknown_product_aborts(tmp_path):
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "sets_ja": "LEVEL:9　N"}])
    with pytest.raises(SystemExit, match="M-048.*LEVEL:9"):
        convert(p, expected=None)


def test_every_card_has_a_product():
    cards = convert(CSV_PATH)
    assert all(c["sets"] for c in cards)
    assert {c["number"]: c["sets"] for c in cards}["P-018"] == ["level-2", "tbb2", "re"]


@pytest.mark.parametrize("sets_ja, sets", [
    ("拡張2　R|TBB2　N", ["ex-sheet-2", "tbb2"]),
    ("拡張1　R", ["ex-sheet-1"]),
    ("SPBOX|TBB1|RE", ["special-box", "tbb1", "re"]),
    ("LTD1", ["limited-1"]),
    ("プロモ", ["promo"]),
])
def test_season3_products(tmp_path, sets_ja, sets):
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "sets_ja": sets_ja}])
    assert convert(p, expected=None)[0]["sets"] == sets


def test_mahon_file_volumes_by_number(tmp_path):
    # atwiki 第1、2弾都寫「別売魔本」:M-059–M-061 是第2弾
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "number": n, "sets_ja": "別売魔本"} for n in ("M-032", "M-059", "M-060", "M-061")])
    assert {c["number"]: c["sets"] for c in convert(p, expected=None)} == {
        "M-032": ["mahon-file"], "M-059": ["mahon-file-2"], "M-060": ["mahon-file-2"], "M-061": ["mahon-file-2"]}


@pytest.mark.parametrize("sets_ja, sets", [
    ("LEVEL:4|TBB1|RE", ["level-4", "tbb1", "re"]),
    ("拡張3　R|TBB1　N", ["ex-sheet-3", "tbb1"]),
])
def test_season4_products(tmp_path, sets_ja, sets):
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "sets_ja": sets_ja}])
    assert convert(p, expected=None)[0]["sets"] == sets


def test_limited_expansion_by_number(tmp_path):
    # atwiki 把 DX赤い魔本 與 電撃フェスタ2004春の陣 的附錄卡都寫作「限定拡張」:依卡號區分
    p = tmp_path / "cards_ja.csv"
    numbers = ("Ex-100", "Ex-101", "Ex-000", "Ex-049", "Ex-050", "Ex-099")
    write_csv(p, [{**MAMODO, "number": n, "sets_ja": "限定拡張　N|TBB2　R"} for n in numbers])
    assert {c["number"]: c["sets"] for c in convert(p, expected=None)} == {
        "Ex-100": ["dx-red-book", "tbb2"], "Ex-101": ["dx-red-book", "tbb2"],
        **{n: ["festa-2004-spring", "tbb2"] for n in ("Ex-000", "Ex-049", "Ex-050", "Ex-099")}}


def test_unregistered_limited_expansion_aborts(tmp_path):
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "number": "Ex-075", "sets_ja": "限定拡張　N"}])
    with pytest.raises(SystemExit, match="Ex-075.*限定拡張"):
        convert(p, expected=None)


def test_stone_tablet_flag(tmp_path):
    # 石版魔物:type 仍為 mamodo,另設 stone_tablet: true;一般魔物沒有這個欄位
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "number": "Ex-056", "stone_tablet": "1", "sets_ja": "拡張3"},
                  {**MAMODO, "number": "Ex-051", "sets_ja": "拡張3"}])
    cards = {c["number"]: c for c in convert(p, expected=None)}
    assert cards["Ex-056"]["type"] == "mamodo" and cards["Ex-056"]["stone_tablet"] is True
    assert "stone_tablet" not in cards["Ex-051"]


def test_power_multiplier_letter_x(tmp_path):
    # Ex-050:atwiki 把乘號寫成英文字母 x(「1000x」),與「×」同樣是倍率
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**SPELL, "number": "Ex-050", "power": "1000x", "damage": "?", "sets_ja": "TBB2"}])
    assert convert(p, expected=None)[0]["power"] == {"special": True, "per_heads": 1000}


def test_multiple_effect_icons(tmp_path):
    # M-080:兩個效果各有圖示(《乱入》ジャマー、《バトル乱入》バトル),依資料頭順序全部保留,不只取一個
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "number": "M-080", "effect_icon_ja": "ジャマー|バトル", "sets_ja": "LEVEL:4"},
                  {**MAMODO, "effect_icon_ja": "バトル", "sets_ja": "LEVEL:2"}])
    cards = {c["number"]: c for c in convert(p, expected=None)}
    assert cards["M-080"]["effect_icon"] is None and cards["M-080"]["effect_icons"] == ["jammer", "battle"]
    assert cards["M-048"]["effect_icon"] == "battle" and "effect_icons" not in cards["M-048"]


def test_mj12_card(tmp_path):
    # MJ12:新的卡片類型 mj12;沒有魔力、費用,排在 M 開頭的卡之後
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{"number": "MJ-001", "type": "mj12", "name_ja": "ツー・ライティング・アイ", "class": "none",
                   "effect_ja": "このカードを捨て札にする→相手の魔本に1ダメージ。", "sets_ja": "LEVEL:4　R|TBB2　N|RE　R"},
                  {**MAMODO, "number": "M-085", "sets_ja": "LEVEL:4"},
                  {**SPELL, "sets_ja": "LEVEL:2"}])
    cards = convert(p, expected=None)
    assert [c["number"] for c in cards] == ["M-085", "MJ-001", "S-061"]
    mj = cards[1]
    assert mj["type"] == "mj12" and mj["power"] == {} and mj["cost"] is None
    assert mj["sets"] == ["level-4", "tbb2", "re"]


def test_season5_products(tmp_path):
    # LEVEL:5 → level-5、LTD2 → limited-2、拡張4 → ex-sheet-4
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "number": "M-091", "sets_ja": "LEVEL:5|TBB2"},
                  {**MAMODO, "number": "M-086", "sets_ja": "LTD2"},
                  {**MAMODO, "number": "Ex-075", "sets_ja": "拡張4　R|RE　R"}])
    cards = {c["number"]: c["sets"] for c in convert(p, expected=None)}
    assert cards == {"M-091": ["level-5", "tbb2"], "M-086": ["limited-2"], "Ex-075": ["ex-sheet-4", "re"]}


def test_w_mamodo_fields(tmp_path):
    # W魔物:type 仍為 mamodo;w_names 由卡名的「＆」拆開,w_partners 由搭檔行的「／」拆開;一般魔物沒有這些欄位
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "number": "M-103", "name_ja": "ガッシュ・ベル＆キャンチョメ", "w_mamodo": "1",
                   "related_partner_ja": "高嶺清麿／パルコ・フォルゴレ", "sets_ja": "LEVEL:5"},
                  {**MAMODO, "number": "M-091", "sets_ja": "LEVEL:5"}])
    cards = {c["number"]: c for c in convert(p, expected=None)}
    w = cards["M-103"]
    assert w["type"] == "mamodo" and w["w_mamodo"] is True
    assert w["w_names"] == ["ガッシュ・ベル", "キャンチョメ"] and w["w_partners"] == ["高嶺清麿", "パルコ・フォルゴレ"]
    assert w["related_mamodo"] == "ガッシュ・ベル＆キャンチョメ"
    assert not {"w_mamodo", "w_names", "w_partners"} & set(cards["M-091"])


@pytest.mark.parametrize("name, partner", [("ガッシュ・ベル", "高嶺清麿／パルコ・フォルゴレ"),
                                           ("ガッシュ・ベル＆キャンチョメ", "高嶺清麿")])
def test_w_mamodo_needs_two_names(tmp_path, name, partner):
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "number": "M-103", "name_ja": name, "w_mamodo": "1",
                   "related_partner_ja": partner, "sets_ja": "LEVEL:5"}])
    with pytest.raises(SystemExit, match="M-103.*W魔物"):
        convert(p, expected=None)


def test_power_multiplier_prefix(tmp_path):
    # S-160:倍率記號在數字前面(「×3000」)
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**SPELL, "number": "S-160", "power": "×3000", "damage": "?", "sets_ja": "LEVEL:5"}])
    assert convert(p, expected=None)[0]["power"] == {"special": True, "per_heads": 3000}


def test_spell_number_and_partners(tmp_path):
    # 身分行資料(card-flavor-identity):戰術 spell_no(整數或 "X"、指令戰術沒有);魔物 partners
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**SPELL, "number": "S-001", "spell_no": "1", "sets_ja": "LEVEL:1"},
                  {**SPELL, "number": "S-100", "spell_no": "X", "sets_ja": "LEVEL:3"},
                  {**SPELL, "number": "S-145", "related_mamodo_ja": "コマンド", "sets_ja": "LEVEL:4"},
                  {**MAMODO, "number": "M-001", "sets_ja": "LEVEL:1"},
                  {**MAMODO, "number": "M-103", "name_ja": "ガッシュ・ベル＆キャンチョメ", "w_mamodo": "1",
                   "related_partner_ja": "高嶺清麿／パルコ・フォルゴレ", "sets_ja": "LEVEL:5"},
                  {**MAMODO, "number": "PR-012", "related_partner_ja": "", "sets_ja": "プロモ"},
                  {"number": "E-001", "type": "event", "name_ja": "守る心", "class": "none", "ad": "A",
                   "cost": "0", "effect_ja": "x", "sets_ja": "LEVEL:1"}])
    cards = {c["number"]: c for c in convert(p, expected=None)}
    assert cards["S-001"]["spell_no"] == 1 and cards["S-100"]["spell_no"] == "X"
    assert "spell_no" not in cards["S-145"] and "spell_no" not in cards["M-001"]
    assert cards["M-001"]["partners"] == ["高嶺清麿"]
    assert cards["M-103"]["partners"] == ["高嶺清麿", "パルコ・フォルゴレ"]
    assert cards["PR-012"]["partners"] == []
    assert not {"partners", "spell_no"} & set(cards["E-001"]) and "partners" not in cards["S-001"]


def test_season6_products(tmp_path):
    # LEVEL:6 → level-6、LEVEL:0 → level-0
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "number": "M-108", "sets_ja": "LEVEL:6　R|RE"},
                  {**MAMODO, "number": "M-126", "sets_ja": "LEVEL:0　SR"}])
    cards = {c["number"]: c["sets"] for c in convert(p, expected=None)}
    assert cards == {"M-108": ["level-6", "re"], "M-126": ["level-0"]}


def test_w_stone_tablet_fields(tmp_path):
    # M-125 W石版魔物:同時有石版與 W魔物的欄位
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**MAMODO, "number": "M-125", "name_ja": "レイラ＆ビクトリーム", "w_mamodo": "1", "stone_tablet": "1",
                   "power": "6000", "related_partner_ja": "アルベール／モヒカン・エース", "sets_ja": "LEVEL:6"}])
    c = convert(p, expected=None)[0]
    assert c["type"] == "mamodo" and c["stone_tablet"] is True and c["w_mamodo"] is True
    assert c["w_names"] == ["レイラ", "ビクトリーム"] and c["w_partners"] == ["アルベール", "モヒカン・エース"]


def test_joint_spell_fields(tmp_path):
    # 多魔物戰術:joint_mamodo 由 related_mamodo_ja 的「/」拆開;related_mamodo 照原文;沒有術號
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**SPELL, "number": "PR-026", "related_mamodo_ja": "ガッシュ・ベル/ティオ", "sets_ja": "プロモ"},
                  {**SPELL, "number": "PR-027", "related_mamodo_ja": "ガッシュ・ベル/キャンチョメ/ウマゴン", "sets_ja": "プロモ"},
                  {**SPELL, "number": "S-001", "spell_no": "1", "sets_ja": "LEVEL:1"}])
    cards = {c["number"]: c for c in convert(p, expected=None)}
    assert cards["PR-026"]["joint_mamodo"] == ["ガッシュ・ベル", "ティオ"]
    assert cards["PR-026"]["related_mamodo"] == "ガッシュ・ベル/ティオ" and "spell_no" not in cards["PR-026"]
    assert cards["PR-027"]["joint_mamodo"] == ["ガッシュ・ベル", "キャンチョメ", "ウマゴン"]
    assert "joint_mamodo" not in cards["S-001"]


@pytest.mark.parametrize("mamodo", ["ガッシュ・ベル/", "/ティオ"])
def test_joint_spell_needs_two_names(tmp_path, mamodo):
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**SPELL, "number": "PR-026", "related_mamodo_ja": mamodo, "sets_ja": "プロモ"}])
    with pytest.raises(SystemExit, match="PR-026.*多魔物"):
        convert(p, expected=None)


def test_dedicated_command_spell(tmp_path):
    # 專用指令(S-213「ビクトリーム専用コマンド」):related_mamodo 仍是コマンド,另記 command_mamodo
    p = tmp_path / "cards_ja.csv"
    write_csv(p, [{**SPELL, "number": "S-213", "related_mamodo_ja": "ビクトリーム専用コマンド", "sets_ja": "LEVEL:6"},
                  {**SPELL, "number": "S-145", "related_mamodo_ja": "コマンド", "sets_ja": "LEVEL:4"}])
    cards = {c["number"]: c for c in convert(p, expected=None)}
    assert cards["S-213"]["related_mamodo"] == "コマンド" and cards["S-213"]["command_mamodo"] == "ビクトリーム"
    assert "command_mamodo" not in cards["S-145"] and "joint_mamodo" not in cards["S-213"]


def test_real_data_conversion_examples():
    # card-data 拆出的子需求:魔物家族識別鍵、power、效果圖示(實際資料)
    import json
    cards = {c["number"]: c for c in json.load(open(CSV_PATH.parent / "cards.json", encoding="utf-8"))}
    assert cards["E-001"]["related_mamodo"] is None
    assert cards["S-040"]["power"] == {"special": True, "per_heads": 2000}
    assert cards["M-026"]["effect_icon"] == "jammer"
