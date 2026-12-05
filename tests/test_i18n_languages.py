"""各語言的靜態一致性檢查(battle-ui「i18n 字典」「規則頁的內容範圍」「規則頁的內容檔與開啟」「更新內容」
「錯誤訊息依錯誤碼顯示」、
card-data「日文與英文卡片文字」)。只保證完整與一致,不檢查翻譯品質。"""

import json
import re
from pathlib import Path

import pytest

from tools.build_card_texts import build_ja, element_names, load_csv, load_tts_names

ROOT = Path(__file__).resolve().parents[1]
I18N = ROOT / "frontend/i18n"
DATA = ROOT / "data"
LANGS = ("zh-TW", "zh-CN", "en", "ja")
PARAM_RE = re.compile(r"\{(\w+)\}")
KANA_RE = re.compile(r"[぀-ヿ]")

# 規則書中有、但本遊戲(第一、二彈卡池)不存在的機制,依語言的稱呼
ABSENT = {
    "zh-TW": ("W魔物", "VS魔物", "S魔物", "H魔物", "MJ12", "巴爾肯", "飛行"),
    "zh-CN": ("W魔物", "VS魔物", "S魔物", "H魔物", "MJ12", "巴尔肯", "飞行"),
    "ja": ("W魔物", "VS魔物", "S魔物", "H魔物", "MJ12", "バルカン", "飛行"),
    "en": ("petrified", "w mamodo", "vs mamodo", "s mamodo", "h mamodo", "mj12", "vulcan", "flying"),
}
# 「攻(A)」「防(D)」的兩種意思:攻防用的戰術(攻擊 / 防禦時)與事件卡、非戰鬥戰術(回合玩家)
ICON_TERMS = {
    "zh-TW": ("攻(A)", "防(D)", "攻擊時", "防禦時", "回合玩家"),
    "zh-CN": ("攻(A)", "防(D)", "攻击时", "防御时", "回合玩家"),
    "ja": ("攻(A)", "防(D)", "攻撃するとき", "防御するとき", "ターンプレイヤー"),
    "en": ("A (Attack)", "D (Defense)", "when attacking", "when defending", "turn player"),
}


def load(name):
    return json.loads((I18N / name).read_text(encoding="utf-8"))


def cards_json():
    return {c["number"]: c for c in json.loads((DATA / "cards.json").read_text(encoding="utf-8"))}


def card_texts(lang):
    """卡片文字檔的卡片項目(略過 `_comment`、`_names` 等底線開頭的保留鍵)。"""
    data = json.loads((DATA / f"cards.{lang}.json").read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def card_text_file(lang):
    return json.loads((DATA / f"cards.{lang}.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 語言清單與字典

def test_language_list():
    langs = load("languages.json")
    assert [x["code"] for x in langs] == ["zh-TW", "zh-CN", "en", "ja"]
    assert [x["name"] for x in langs] == ["繁體中文", "简体中文", "English", "日本語"]


@pytest.mark.parametrize("lang", ["zh-CN", "en", "ja"])
def test_dictionaries_have_same_keys_and_params(lang):
    base, other = load("zh-TW.json"), load(f"{lang}.json")
    assert sorted(set(base) - set(other)) == []
    assert sorted(set(other) - set(base)) == []
    mismatched = {k: (base[k], other[k]) for k in base
                  if set(PARAM_RE.findall(base[k])) != set(PARAM_RE.findall(other[k]))}
    assert mismatched == {}


@pytest.mark.parametrize("lang", ["en", "ja"])
def test_dictionary_values_are_translated(lang):
    """日、英字典不應殘留中文(只用於中文的漢字詞)——以常見中文介面字檢查漏翻。"""
    d = load(f"{lang}.json")
    zh_only = re.compile(r"[們這嗎沒對擲幣牌區夥]")
    leftovers = {k: v for k, v in d.items() if zh_only.search(v)}
    assert leftovers == {}
    if lang == "en":
        assert {k: v for k, v in d.items() if re.search(r"[぀-ヿ一-鿿]", v)
                and k != "app.title"} == {}


def test_card_name_format_by_language():
    assert load("zh-TW.json")["ui.card_with_attr"] == "{name}《{attr}》"
    assert load("zh-CN.json")["ui.card_with_attr"] == "{name}《{attr}》"
    assert load("ja.json")["ui.card_with_attr"] == "{name}《{attr}》"
    assert load("en.json")["ui.card_with_attr"] == "{name} ({attr})"


@pytest.mark.parametrize("lang", LANGS)
def test_hints_name_card_icons_as_printed(lang):
    d = load(f"{lang}.json")
    a, dd = ICON_TERMS[lang][:2]
    assert a in d["hint.own_turn_cards"] and dd in d["hint.opp_turn_cards"]


# ---------------------------------------------------------------- 規則頁

@pytest.mark.parametrize("lang", ["zh-CN", "en", "ja"])
def test_rules_have_same_sections(lang):
    base, other = load("rules.zh-TW.json"), load(f"rules.{lang}.json")
    assert [s["id"] for s in other["sections"]] == [s["id"] for s in base["sections"]]
    for bs, os_ in zip(base["sections"], other["sections"]):
        assert [list(b) for b in os_["blocks"]] == [list(b) for b in bs["blocks"]], bs["id"]
    assert set(other["figure"]["marks"]) == set(base["figure"]["marks"])
    assert set(other) == set(base) and set(other["figure"]) == set(base["figure"])
    assert set(other["seasons"]) == set(base["seasons"])                 # 賽季表的標籤


@pytest.mark.parametrize("lang", LANGS)
def test_rules_no_absent_mechanics(lang):
    text = (I18N / f"rules.{lang}.json").read_text(encoding="utf-8")
    if lang == "en":   # 英文以整個詞比對(避免「its MAMODO」誤判為「S Mamodo」)
        assert [w for w in ABSENT[lang] if re.search(rf"\b{w}\b", text, re.I)] == []
    else:
        assert [w for w in ABSENT[lang] if w in text] == []


# 石版魔物(battle-ui「規則頁的內容範圍」;season4-stone-tablets):卡片種類段落說明;
# 石版狀態在「傷害、負傷與保護」段落說明(stone-tablet-state)
STONE_STATE = {"zh-TW": "石版狀態", "zh-CN": "石版状态", "ja": "石版状態", "en": "Stone Tablet state"}


@pytest.mark.parametrize("lang", LANGS)
def test_rules_damage_section_explains_stone_state(lang):
    rules = load(f"rules.{lang}.json")
    damage = json.dumps(next(s for s in rules["sections"] if s["id"] == "damage"), ensure_ascii=False)
    assert STONE_STATE[lang] in damage


STONE_TABLET = {"zh-TW": "石版魔物", "zh-CN": "石版魔物", "ja": "石版魔物", "en": "Stone Tablet MAMODO"}


@pytest.mark.parametrize("lang", LANGS)
def test_rules_cards_section_explains_stone_tablet(lang):
    cards = next(s for s in load(f"rules.{lang}.json")["sections"] if s["id"] == "cards")
    assert STONE_TABLET[lang] in json.dumps(cards, ensure_ascii=False)


@pytest.mark.parametrize("lang", LANGS)
def test_rules_icons_section_explains_both_meanings(lang):
    icons = next(s for s in load(f"rules.{lang}.json")["sections"] if s["id"] == "icons")
    text = json.dumps(icons, ensure_ascii=False)
    assert [w for w in ICON_TERMS[lang] if w not in text] == []


# ---------------------------------------------------------------- 更新內容

VERSION_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
RELEASE_KINDS = {"new", "fix", "change"}


def release_shape(data):
    """不需翻譯的部分:版本、日期、標題有無、各條目分類、圖片檔。"""
    return [(r["version"], r["date"], "title" in r, [i["kind"] for i in r["items"]],
             [img["src"] for img in r.get("images", [])]) for r in data["releases"]]


@pytest.mark.parametrize("lang", LANGS)
def test_releases_are_well_formed(lang):
    data = load(f"releases.{lang}.json")
    assert set(data) == {"releases"} and data["releases"]
    versions = []
    for r in data["releases"]:
        assert set(r) <= {"version", "date", "title", "items", "images"}, r
        for img in r.get("images", []):                                  # 圖片:前端靜態檔,說明依語言
            assert set(img) == {"src", "alt"} and img["alt"].strip(), img
            assert img["src"].startswith("/static/") and (I18N.parent / img["src"][len("/static/"):]).is_file(), img
        m = VERSION_RE.match(r["version"])
        assert m, r["version"]
        versions.append(tuple(int(x) for x in m.groups()))
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", r["date"]), r
        if "title" in r:
            assert isinstance(r["title"], str) and r["title"].strip(), r
        for item in r["items"]:
            assert set(item) == {"kind", "text"} and item["kind"] in RELEASE_KINDS, item
            assert item["text"].strip(), item
    assert versions == sorted(set(versions), reverse=True)              # 由新到舊、不重複


@pytest.mark.parametrize("lang", ["zh-CN", "en", "ja"])
def test_releases_match_across_languages(lang):
    assert release_shape(load(f"releases.{lang}.json")) == release_shape(load("releases.zh-TW.json"))


@pytest.mark.parametrize("lang", LANGS)
def test_release_kind_labels(lang):
    d = load(f"{lang}.json")
    assert [k for k in sorted(RELEASE_KINDS) if not d.get(f"release.kind.{k}")] == []


@pytest.mark.parametrize("lang", ["en"])
def test_releases_are_translated(lang):
    text = (I18N / f"releases.{lang}.json").read_text(encoding="utf-8")
    assert not re.search(r"[぀-ヿ一-鿿]", text)


# ---------------------------------------------------------------- 卡片文字檔

@pytest.mark.parametrize("lang", LANGS)
def test_card_texts_cover_all_cards(lang):
    texts = card_texts(lang)
    cards = cards_json()
    # 沒有效果文的卡(白板魔物,如 Ex-001)效果文為空字串
    missing = [n for n, c in cards.items() if not (texts.get(n) or {}).get("name")
               or bool(texts[n].get("effect")) != bool(c["effect_ja"])]
    assert missing == []


@pytest.mark.parametrize("lang", LANGS)
def test_card_text_name_ja_matches_csv(lang):
    texts = card_texts(lang)
    rows = {r["number"]: r for r in load_csv()}
    assert {n: texts[n]["name_ja"] for n in rows if texts[n]["name_ja"] != rows[n]["name_ja"]} == {}


def test_ja_card_texts_are_generated():
    assert card_text_file("ja") == build_ja(load_csv())


# ---------------------------------------------------------------- 風味文與身分行的名字(card-flavor-identity)

def test_ja_flavor_examples():
    ja = card_texts("ja")
    assert ja["M-001"]["flavor"] == [{"text": "イギリスの森の中で倒れているところを、清麿の父に助けられた。"}]
    assert [line.get("src") for line in ja["Ex-077"]["flavor"]] == ["tbb", "file-1"]
    assert not ja["Ex-077"]["flavor"][0]["text"].startswith("(")
    assert ja["Ex-020"]["flavor"][1] == {"text": "ちっとも反省しねぇ!!! もう許さねぇ!!!"}      # 空括號去掉
    assert [line.get("src") for line in ja["E-024"]["flavor"]] == [None, "level-s"]
    assert [line.get("src") for line in ja["P-052"]["flavor"]] == [None, None]
    assert [line.get("src") for line in ja["PR-014"]["flavor"]] == ["ps2", "gc"]
    assert ja["E-029"]["flavor"][0]["text"].startswith('"オレの友達"')
    assert ja["Ex-013"]["flavor"] == []                                          # 沒有風味文


def test_flavor_unknown_mark_raises():
    from tools.build_card_texts import parse_flavor
    with pytest.raises(ValueError, match="X-001"):
        parse_flavor({"number": "X-001", "flavor_ja": "(ポスター)テスト"})


@pytest.mark.parametrize("lang", ("en", "zh-TW", "zh-CN"))
def test_flavor_lines_match_ja(lang):
    ja, texts = card_texts("ja"), card_texts(lang)
    shape = lambda t: [line.get("src") for line in t.get("flavor", [])]   # noqa: E731
    assert [n for n in ja if shape(texts[n]) != shape(ja[n])] == []
    assert [n for n in ja if any(not line.get("text") for line in texts[n].get("flavor", []))] == []
    if lang == "en":                                                           # 英文已翻譯,沒有假名
        assert [n for n in ja if any(KANA_RE.search(line["text"]) for line in texts[n]["flavor"])] == []


@pytest.mark.parametrize("lang", ("en", "zh-TW", "zh-CN"))
def test_identity_names_translated(lang):
    # 身分行的名字:有同名卡就用卡名,沒有的(只出現在魔物卡上的搭檔)要在 _names
    texts, names = card_texts(lang), card_text_file(lang).get("_names", {})
    strip = lambda n: re.sub(r"\s*[（(][^（()）]*[）)]\s*$", "", n)   # noqa: E731  家族名:去掉括號註記
    by_ja = {t["name_ja"] for t in texts.values()} | {strip(t["name_ja"]) for t in texts.values()}
    needed = {p for c in cards_json().values() for p in c.get("partners", [])}
    needed |= {m for c in cards_json().values() if c["type"] in ("spell", "partner")
               and c["related_mamodo"] != "コマンド"
               for m in c.get("joint_mamodo", [c["related_mamodo"]])}    # 多魔物戰術:每一隻魔物
    assert sorted(n for n in needed if n not in by_ja and n not in names) == []
    assert sorted(set(names) & by_ja) == []                                    # 有卡的名字不重複登記


# ---------------------------------------------------------------- 簡體中文(由繁中產生)

def test_zh_cn_files_are_generated_from_zh_tw():
    """繁中改了而沒有重跑 tools/build_zh_cn.py 時失敗。"""
    build_zh_cn = pytest.importorskip("tools.build_zh_cn")
    stale = [str(path.relative_to(ROOT)) for path, data in build_zh_cn.build().items()
             if json.loads(path.read_text(encoding="utf-8")) != data]
    assert stale == []


def test_zh_cn_converts_script_and_keeps_names():
    zh_tw, zh_cn = card_texts("zh-TW"), card_texts("zh-CN")
    assert zh_cn["M-001"]["name"] == "贾修・贝尔"                     # 譯名只轉字形
    assert {n: t["name_ja"] for n, t in zh_cn.items()} == {n: t["name_ja"] for n, t in zh_tw.items()}   # 日文原名不轉換
    assert load("zh-CN.json")["app.title"] == load("zh-TW.json")["app.title"]
    assert load("zh-CN.json")["ui.landing.npc"] == "NPC 对战"


def test_zh_cn_terms():
    effects = "".join(t["effect"] for t in card_texts("zh-CN").values())
    assert "【宣告使用→】" in effects and "声明" not in effects        # 遊戲術語保留
    rules = (I18N / "rules.zh-CN.json").read_text(encoding="utf-8")
    assert "进阶规则" in rules and "高端" not in rules
    d = load("zh-CN.json")
    assert d["ui.name.placeholder"] == "留白用默认"
    assert "复制" in d["ui.feedback.copy"]


def test_ja_card_text_examples():
    ja = card_texts("ja")
    assert ja["M-001"]["attr"] == "やさしい王様"
    assert ja["M-001"]["effect"] == cards_json()["M-001"]["effect_ja"]
    assert ja["S-001"]["attr"] == cards_json()["S-001"]["attr_name"]
    assert ja["E-001"]["attr"] is None


def test_en_names_match_tts_sheet():
    # 卡表有值的照卡表;卡表屬性缺漏的戰術,依卡表中同元素的英文補上;日文沒有 attr 時為空
    # (card-data「日文與英文卡片文字」)
    en, tts, cards, ja = card_texts("en"), load_tts_names(), cards_json(), card_texts("ja")
    names = element_names(load_csv(), tts)

    def expected(n):
        if ja[n]["attr"] is None:
            return tts[n]["name"], None
        attr = tts[n]["attr"]
        if attr is None and cards[n]["type"] == "spell" and cards[n]["attr_name"]:
            attr = names.get(cards[n]["attr_name"])
        return tts[n]["name"], attr

    assert {n: (en[n]["name"], en[n]["attr"]) for n in en if (en[n]["name"], en[n]["attr"]) != expected(n)} == {}
    assert en["M-001"]["name"] == "Zatch Bell"


def test_en_attr_empty_when_ja_has_none():
    # 白板魔物:卡表有英文效果名,但日文效果文沒有《》效果名
    en = card_texts("en")
    assert load_tts_names()["Ex-001"]["attr"] == "Strong Resolve"
    assert en["Ex-001"]["attr"] is None


def test_zh_attr_without_brackets():
    # 《》由 ui.card_with_attr 加上,資料本身不帶,與日文一致
    for lang in ("zh-TW", "zh-CN"):
        bad = {n: t["attr"] for n, t in card_texts(lang).items()
               if isinstance(t, dict) and t.get("attr") and ("《" in t["attr"] or "》" in t["attr"])}
        assert bad == {}, lang


def test_zh_attr_present_iff_ja_attr():
    # 繁中效果名 / 元素與日文對齊:日文有 attr 的卡繁中也要有,日文沒有的繁中也不留
    ja, zh = card_texts("ja"), card_texts("zh-TW")
    assert {n for n in ja if bool(ja[n]["attr"]) != bool(zh[n].get("attr"))} == set()
    assert zh["P-002"]["attr"] == "強盜"


def test_en_attr_fills_tts_gap():
    en = card_texts("en")
    assert load_tts_names()["S-091"]["attr"] is None                    # 卡表本身缺漏
    assert (en["S-091"]["attr"], en["S-092"]["attr"]) == ("Thunder", "Thunder")


def test_element_names_reject_conflicting_sheet():
    rows = [{"number": "S-1", "type": "spell", "attr_ja": "雷", "effect_ja": ""},
            {"number": "S-2", "type": "spell", "attr_ja": "雷", "effect_ja": ""}]
    with pytest.raises(ValueError):
        element_names(rows, {"S-1": {"attr": "Thunder"}, "S-2": {"attr": "Lightning"}})


@pytest.mark.parametrize("lang", ["zh-TW", "en"])
def test_spell_attr_translations_consistent(lang):
    # 同一個日文元素只有一種譯名,有元素的戰術屬性不為空(card-data「戰術屬性譯名一致」)
    texts, seen = card_texts(lang), {}
    for n, c in cards_json().items():
        if c["type"] == "spell" and c["attr_name"]:
            seen.setdefault(c["attr_name"], {}).setdefault(texts[n]["attr"], []).append(n)
    assert {e: v for e, v in seen.items() if len(v) != 1 or None in v} == {}
    assert list(seen["雷"]) == (["雷"] if lang == "zh-TW" else ["Thunder"])
    # 日文沒有元素的戰術(如 S-058)沒有屬性,以日文權威資料為準
    assert [n for n, c in cards_json().items()
            if c["type"] == "spell" and not c["attr_name"] and texts[n]["attr"]] == []


def test_en_effects_are_translated():
    en = card_texts("en")
    assert [n for n, c in en.items() if KANA_RE.search(c["effect"])] == []


# ---------------------------------------------------------------- 錯誤碼

ERROR_RE = re.compile(
    r"""(?:IllegalCommand|DeckError|_npc_http_error)\(\s*f?["']([\w.]+)["']"""
    r"""|RoomError\(\s*\d+\s*,\s*["']([\w.]+)["']"""
    r"""|["']code["']:\s*["']([\w.]+)["']""")


def server_error_codes():
    codes = set()
    for path in (ROOT / "src").rglob("*.py"):
        for m in ERROR_RE.finditer(path.read_text(encoding="utf-8")):
            codes.add(next(g for g in m.groups() if g))
    return codes


def test_error_code_scan_finds_known_codes():
    codes = server_error_codes()
    assert {"room.not_found", "deck.first_page", "ability.condition", "npc.bad_level",
            "room.code_exhausted", "debug_state.bad_book"} <= codes
    assert len(codes) > 80


@pytest.mark.parametrize("lang", LANGS)
def test_every_error_code_is_translated(lang):
    d = load(f"{lang}.json")
    assert sorted(c for c in server_error_codes() if f"error.{c}" not in d) == []


def test_tts_ex_numbers_map_to_atwiki_spelling():
    # 卡表寫 EX-001,卡號依 atwiki 為 Ex-001(card-data「外部來源的擴張卡號寫法」)
    tts = load_tts_names()
    assert tts["Ex-001"]["name"] and "EX-001" not in tts
    assert tts["M-001"]["name"] == "Zatch Bell"


@pytest.mark.parametrize("lang", LANGS)
def test_feedback_button_matches_dialog_title(lang):
    # 頂欄的回報按鈕與對話框標題、首頁入口用同一個詞(按鈕是簡稱時要包含在標題裡)
    d = load(f"{lang}.json")
    assert d["ui.feedback.toggle"] in d["ui.feedback.title"]
    assert d["ui.landing.feedback"] == d["ui.feedback.title"]


# ---------------------------------------------------------------- 卡名的括號(battle-ui「卡名的括號」,card-name-quotes)

CARD_PARAMS = ("card", "spell", "source")


@pytest.mark.parametrize("lang", LANGS)
def test_card_names_not_in_double_angle_brackets(lang):
    # 魔物卡名帶效果名(「{name}《{attr}》」),再以《》括住會變成《…《…》》:卡名一律用「」(en 用 “ ”)
    bad = {k: v for k, v in load(f"{lang}.json").items()
           if isinstance(v, str) and any(f"《{{{p}}}》" in v for p in CARD_PARAMS)}
    assert bad == {}


def test_app_js_does_not_wrap_card_names():
    app = (ROOT / "frontend/app.js").read_text(encoding="utf-8")
    assert "《${" not in app


@pytest.mark.parametrize("lang, quoted", [("zh-TW", "「X」"), ("zh-CN", "「X」"), ("ja", "「X」"), ("en", "“X”")])
def test_quoted_card_template(lang, quoted):
    assert load(f"{lang}.json")["ui.quoted_card"].replace("{card}", "X") == quoted


def test_en_card_name_from_tts_list():
    # card-data「英文卡片文字的來源」:英文卡名取自 TTS 卡表
    en = json.load(open(ROOT / "data" / "cards.en.json", encoding="utf-8"))
    assert en["S-001"]["name"] == "Zaker"
