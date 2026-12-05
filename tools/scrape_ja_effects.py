"""從 atwiki(金色のガッシュベル！！THE CARD BATTLE Wiki)抓日文卡片資料,產出 data/cards_ja.csv。

流程:
1. 讀「產品頁」(如 LEVEL:1/2 booster 頁)的「収録カード」清單區塊,依 魔物/術/パートナー/イベント
   四個分類取得每張卡的卡號、名稱與個別卡頁連結。
2. 逐一抓個別卡頁,取 <blockquote> 內兩段 <div>(以 <hr/> 分隔):
   - 第一段:卡號+名稱(捨棄,已知)/ 資料頭(1~2 行,見下)/ 效果文(可能多行)/ 若為術卡,
     最後一行常是「<對應魔物>第N の術」(從其中的連結取魔物名)。
   - 第二段:風味文(第一行)+ 收錄產品清單(其餘每行一個)。
3. 輸出 data/cards_ja.csv,供之後另寫腳本由此表格導出 cards.json(本次不做)。

資料頭解析規則(token 式,全形空白分隔,不依賴固定位置):
- 每個 token 都必須被歸類到下列其中一種,否則視為未知標籤,直接 raise(不靜默略過、不歸類為屬性):
  類型(魔物/術/パートナー/イベント,已知略過)/ 級別(中級/上級)/ 費用(MP+數字)/ 傷害(ダメージ+數字;ダメージ? 存為「?」,傷害依效果決定)/
  魔力 power(見下)/ 元素屬性(水/火/雷/氷/木/風/重力/土)/ 效果 icon(バトル/非バトル/ジャマー)/
  回合欄位 AD(バトル攻撃/バトル防御/自分のターン/相手のターン,四者皆換算為 A/D/AD)。
- power 保留原始標記以區分格式:"4000"(無加號,魔物基礎魔力)、"+4000"(有加號,術的魔力加值)、
  "特殊"(Special)、"2000x" 這種數字+x 後綴(擲幣倍率型,如 S-040)。
- 必填欄位依卡片類型而定:イベント/術 需要 ad;魔物/術 需要 power。資料頭預設只吃第 1 行;
  第 1 行結束後必填欄位仍不齊,才接著吃第 2 行;吃完 2 行後仍不齊,直接 raise(例如某張卡漏刊資料)。
  E-015 是「AD 資訊在第 1 行就出現」的例子:第 1 行「イベント　MP0　自分のターン」已滿足 event
  卡必填的 ad,第 2 行不會被當成資料頭的一部分,而是直接併入效果文。

此網站會擋掉沒有瀏覽器 User-Agent 的請求(開發沙箱環境即被擋 403),需在有正常網路出口的機器上執行。
支援本機已存的 .html 檔案(如手動另存的頁面)混用網址,方便先驗證解析邏輯再正式大量抓取。
已存在 data/cards_ja.csv 的卡號會跳過(可分批執行、中斷續抓);每抓一張卡即寫回檔案,不怕中途中斷。

用法:
  python tools/scrape_ja_effects.py https://w.atwiki.jp/zatchbell/pages/33.html
  python tools/scrape_ja_effects.py https://w.atwiki.jp/zatchbell/pages/33.html https://w.atwiki.jp/zatchbell/pages/34.html
  python tools/scrape_ja_effects.py ref/1345.html   # 先用本機另存的頁面驗證解析邏輯
  python tools/scrape_ja_effects.py --range M-032:M-034 https://w.atwiki.jp/zatchbell/pages/58.html
      # 只抓範圍內的卡(商品頁收錄後續彈的卡時)

第三彈(LEVEL:3 與同期商品):pages/35(LEVEL:3)、1189(ガッシュ・ベルと仲間達)、
1190(ゼオンと最凶魔物達)、58(魔本ファイル,限 M-032:M-034)。

第 3 賽季的其餘卡:pages/59(LIMITED EDITION Ⅰ)、58(魔本ファイル第2弾,限 M-059:M-061)、
56(スペシャルボックス)、52、53(魔本拡張シート LEVEL:1 / 2,Ex-001~048)、
61(特典カード,沒有分類:--untyped --range PR-001:PR-011,類型取自卡頁)。

第 4 賽季:pages/36(LEVEL:4)、54(魔本拡張シート LEVEL:3,Ex-051~074),以及 61 的
電撃フェスタ2004春の陣(Ex-000、049、050、099)、PR-012~013;第 3 賽季補收的 DX赤い魔本附錄
Ex-100~101 也在 61(--untyped --range Ex-000:Ex-000 --range Ex-049:Ex-050 --range Ex-099:Ex-101
--range PR-012:PR-013)。
第 5 賽季:pages/37(LEVEL:5)、55(魔本拡張シート LEVEL:4,Ex-075~098)、1176(LIMITED EDITION Ⅱ),
以及 61 的 PR-014~018(--untyped --range PR-014:PR-018)。
第 6 賽季:pages/38(LEVEL:6)、39(LEVEL:0),以及 61 的 PR-019~027(--untyped --range PR-019:PR-027;
PR-020~022 特別歸屬第 7 賽季)。
"""

from __future__ import annotations

import csv
import html as htmllib
import re
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/cards_ja.csv"

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                     "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

FIELDNAMES = [
    "number", "type", "name_ja", "related_mamodo_ja", "related_partner_ja", "cost", "ad",
    "class", "attr_ja", "effect_icon_ja", "effect_ja", "power", "damage", "flavor_ja",
    "sets_ja", "url", "raw_header_lines", "stone_tablet", "w_mamodo", "spell_no",
]

CATEGORY_TO_TYPE = {
    "魔物": "mamodo", "術": "spell", "パートナー": "partner", "イベント": "event", "MJ12": "mj12",
}
# MJ12(マジョスティック12,LEVEL:4 起):產品頁分類寫作「MJ12」,卡頁資料頭寫作全形「ＭＪ１２」
MJ12_HEADER_TOKEN = "ＭＪ１２"
# 石版魔物(魔物圖示為石版樣式):規則上就是魔物,只有指定石版魔物的效果會區分。資料頭以「石版魔物」取代「魔物」,
# 類型照舊是魔物,另記 stone_tablet = "1"
STONE_TABLET_TOKEN = "石版魔物"
# W魔物(LEVEL:5 起):名字是兩隻魔物以「＆」相連,搭檔行寫兩個搭檔。資料頭以「W魔物」取代「魔物」,
# 類型照舊是魔物,另記 w_mamodo = "1";兩個名稱與搭檔由 build_cards_json 拆開
W_MAMODO_TOKEN = "W魔物"
# W石版魔物(LEVEL:6 起,M-125):同時是 W魔物與石版魔物,stone_tablet 與 w_mamodo 都記 "1"
W_STONE_TABLET_TOKEN = "W石版魔物"
CLASS_MAP = {"中級": "intermediate", "上級": "superior"}
ELEMENT_TOKENS = {"水", "火", "雷", "氷", "木", "風", "重力", "土"}
EFFECT_ICON_TOKENS = {"バトル", "非バトル", "ジャマー"}
AD_TOKENS = {"バトル攻撃": "A", "バトル防御": "D", "自分のターン": "A", "相手のターン": "D"}
REQUIRED_FIELDS = {
    "event": {"ad"}, "spell": {"ad", "power"}, "mamodo": {"power"}, "partner": set(), "mj12": set(),
}
# related_mamodo_ja/related_partner_ja 由效果文尾行(而非資料頭 token)解析而來,檢查時機與
# REQUIRED_FIELDS 不同,故另外獨立成集合,由 parse_card_page 在尾行解析後檢查。
REQUIRE_RELATED_MAMODO = {"spell", "partner"}
REQUIRE_RELATED_PARTNER = {"mamodo"}
# 卡片本身沒有搭檔的魔物(卡頁沒有「パートナー＝」行,不是漏刊):related_partner_ja 留空,不報錯。
# PR-012 黒騎士
KNOWN_NO_PARTNER = {"PR-012"}

# 已知 atwiki 卡頁本身漏刊必填欄位的卡(實體卡有、頁面沒寫):{卡號: {欄位: 值}}。人工核對過缺漏(對照英文資料確認)
# 才登記於此,不是用來繞過解析錯誤,而是記錄「這張卡的 wiki 頁面漏刊」這個事實。
KNOWN_DATA_GAPS: dict[str, dict] = {
    "S-021": {"power": "特殊"},  # 效果為「無視魔力」的特殊防禦術,頁面漏刊 power token
    "P-018": {"related_mamodo_ja": "ヨポポ"},  # 頁面尾行寫成「パートナー＝ヨポポ」而非「魔物＝X」
    "S-098": {"power": "特殊"},  # 非バトル術,頁面沒有 power token(TTS 卡表記為 Special)
}

# 已確認的效果文錯誤:卡號 → (頁面上的錯誤原文, 修正後的文字)。頁面上找不到原文時報錯(來源已修正或改寫,
# 人工確認後更新登記)。S-069:「防御に使ったとき」與「攻撃に使ったとき」兩段的標題寫反(依卡圖與 TTS 卡表確認);
# Ex-002:句號後多一個「,」(頁面打字錯誤)
KNOWN_TEXT_ERRORS: dict[str, tuple[str, str]] = {
    "Ex-002": ("(0より小さくはならない)。,", "(0より小さくはならない)。"),
    "S-069": (
        "●この術を防御に使ったとき相手は、この攻撃を防御できない。コインを投げてオモテなら、相手の魔本にダメージ。"
        "●この術を攻撃に使ったとき魔力勝負の勝敗にかかわらず、コインを投げてオモテなら、相手の攻撃を無効にする。",
        "●この術を攻撃に使ったとき相手は、この攻撃を防御できない。コインを投げてオモテなら、相手の魔本にダメージ。"
        "●この術を防御に使ったとき魔力勝負の勝敗にかかわらず、コインを投げてオモテなら、相手の攻撃を無効にする。",
    ),
}

# 已確認的多行風味文:卡號 → 第二行風味文。頁面最後一段的第二行是風味文而不是收錄產品,併入 flavor_ja
# (以換行分隔);頁面第二行不是登記的文字時報錯。E-024:LEVEL:S 再錄版與原版各一行風味文
KNOWN_EXTRA_FLAVOR: dict[str, str] = {
    "E-024": "これは私の趣味ではない...断じてだ!!",
}

# 已確認的風味文錯誤(使用者校對,2026-11-15):卡號 → (頁面上的錯誤原文, 修正後的文字),套用在合併後的風味文;
# 找不到原文時報錯。S-013:「足」應為「尾」;E-051:兩人的台詞分兩行(比照 P-052)
KNOWN_FLAVOR_ERRORS: dict[str, tuple[str, str]] = {
    "S-013": ("自らの足を", "自らの尾を"),
    "E-051": ("くれるかい?もちろんだ", "くれるかい?\nもちろんだ"),
}

# 已確認的風味文斷行錯誤:卡號 → 印在第一行行尾、實際屬於第二行行首的版本標記;頁面不是登記的樣子時報錯。
# E-024:「森の妖精･･････? (LEVEL:S)」換行「これは私の趣味ではない...」,(LEVEL:S) 是第二行(再錄版)的標記
KNOWN_FLAVOR_MARK_ON_WRONG_LINE: dict[str, str] = {
    "E-024": "(LEVEL:S)",
}

# 已確認的風味文位置錯誤:卡號 → 印在第一段最後(對應搭檔尾行之後)的風味文,移回 flavor_ja;
# 第一段最後一行不是登記的文字時報錯。Ex-005:風味文接在「パートナー＝大海恵」之後
KNOWN_MISPLACED_FLAVOR: dict[str, str] = {
    "Ex-005": "私もやさしい王様を目指してあげるわ。",
}

# 已確認的產品行被拆開:卡號 → (接在風味文行尾的產品名, 下一行的稀有度);合併回一個產品行。
# 頁面不是登記的樣子時報錯。M-106:「…様だ!!　LEVEL:5」換行「シク自販機」
KNOWN_SPLIT_PRODUCT: dict[str, tuple[str, str]] = {
    "M-106": ("LEVEL:5", "シク自販機"),
}

# 已確認的產品頁清單卡名錯誤:卡號 → (清單上的錯誤原文, 卡頁上的卡名);清單已不是錯誤原文時報錯。
# PR-015:特典卡頁的清單寫「ガッシュベル＆ブラゴ」,卡頁是「ガッシュ・ベル＆ブラゴ」
KNOWN_LIST_NAME_ERRORS: dict[str, tuple[str, str]] = {
    "PR-015": ("ガッシュベル＆ブラゴ", "ガッシュ・ベル＆ブラゴ"),
}


def fix_list_name(number: str, name: str) -> str:
    """產品頁清單的卡名,套用 KNOWN_LIST_NAME_ERRORS。"""
    if number not in KNOWN_LIST_NAME_ERRORS:
        return name
    wrong, fixed = KNOWN_LIST_NAME_ERRORS[number]
    if name != wrong:
        raise ValueError(f"{number}: 清單卡名不是登記的錯誤原文({name!r}),來源可能已修正,請確認後更新 KNOWN_LIST_NAME_ERRORS")
    return fixed


# 收錄產品行的產品名(全形空白前):與 build_cards_json.PRODUCTS 的日文名相同,另加 KNOWN_SET_ERRORS
# 修正前的「TBB」。最後一段中,第一個產品行之前的行是風味文,之後都是收錄產品
PRODUCT_NAMES = {
    "LEVEL:1", "LEVEL:2", "別売魔本", "LEVEL:3", "ガッシュ・ベルと仲間たち", "ゼオンと最凶魔物達",
    "LTD1", "SPBOX", "拡張1", "拡張2", "LEVEL:4", "拡張3", "限定拡張", "LEVEL:5", "LTD2", "拡張4", "LEVEL:6", "LEVEL:0", "プロモ", "LEVEL:S", "TBB1", "TBB2", "RE",
    "FILE:1", "TBB",
}

# 已確認的收錄產品錯誤:卡號 → (頁面上的錯誤原文, 修正後的文字),找不到原文時報錯。
# P-018:「TBB　N」實為 TBB2(該頁標籤為「THE BEST BOOSTER 2」)
KNOWN_SET_ERRORS: dict[str, tuple[str, str]] = {
    "P-018": ("TBB\u3000N", "TBB2\u3000N"),
}

POWER_X_RE = re.compile(r"^(\d+[x×]|×\d+)$", re.I)  # 擲幣倍率型,如 S-040 的 "2000×"(乘號,非字母 x);S-160 寫在前面「×3000」
POWER_PLUS_RE = re.compile(r"^[＋+](\d+)$")  # 術的魔力加值,如 "＋4000"

TAG_RE = re.compile(r"<[^>]+>")
BR_RE = re.compile(r"<br\s*/?>", re.I)


def fetch(url_or_path: str) -> str:
    """網址走 HTTP 抓取;否則視為本機檔案路徑讀取。"""
    if url_or_path.startswith("http"):
        req = urllib.request.Request(url_or_path, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.read().decode("utf-8", errors="replace")
    return Path(url_or_path).read_text(encoding="utf-8", errors="replace")


def strip_tags(html: str) -> str:
    """去掉標籤並還原 HTML 實體(如 E-029 風味文的 &quot;)。"""
    return htmllib.unescape(TAG_RE.sub("", html)).strip()


# ---------------------------------------------------------------- 產品頁:収録カード 清單

SECTION_RE = re.compile(r">収録カード</h3>(.*?)(?:<div id=\"atwiki-page-tags\"|$)", re.S)
CATEGORY_RE = re.compile(r'<h4[^>]*>([^<]+)</h4>(.*?)(?=<h4|\Z)', re.S)
# 卡號前綴:M / S / P / E / PR / MJ,以及擴張卡的「Ex」(atwiki 的寫法)
CARD_NO = r"[A-Z][A-Za-z]*-\d+"
CARD_LI_RE = re.compile(rf'<li>\s*({CARD_NO})\s*<a href="([^"]+)"[^>]*>\s*([^<]*?)\s*</a>', re.S)


def parse_product_page(html: str, base_url: str) -> list[tuple[str, str, str, str]]:
    """回傳 [(卡號, 個別卡頁絕對網址, 名稱, 分類原文), ...]。

    只取 魔物/術/パートナー/イベント/MJ12 五個分類;拡張シート頁另有「シート1~12」分組重複列出同一批卡,略過。"""
    m = SECTION_RE.search(html)
    if not m:
        raise ValueError("找不到「収録カード」區塊,頁面格式可能不同")
    section = m.group(1)
    out, seen = [], set()
    for category, block in CATEGORY_RE.findall(section):
        if category.strip() not in CATEGORY_TO_TYPE:
            continue
        for number, href, name in CARD_LI_RE.findall(block):
            if number not in seen:
                seen.add(number)
                out.append((number, urljoin(base_url, href), name.strip(), category.strip()))
    return out


def parse_card_list(html: str, base_url: str) -> list[tuple[str, str, str, str]]:
    """沒有分類的卡號清單頁(特典卡頁):整頁的卡號清單,分類留空,由卡頁資料頭決定(card_page_category)。"""
    out, seen = [], set()
    for number, href, name in CARD_LI_RE.findall(html):
        if number not in seen:
            seen.add(number)
            out.append((number, urljoin(base_url, href), name.strip(), ""))
    return out


# ---------------------------------------------------------------- 個別卡頁:官方資料區塊

BLOCKQUOTE_RE = re.compile(r"<blockquote>(.*?)</blockquote>", re.S)
DIV_RE = re.compile(r"<div>(.*?)</div>", re.S)
# 部分魔物卡(變身/合體形態、術相容性等)在卡面上多印一段「框線規則」,wiki 因此多拆出一段
# <div>,結構變成 4 段(數值列/框線提示「以上、枠囲み」/框線內容/風味文)而非標準的 2 段
# (效果文/風味文)。一律取第一段當數值列來源、最後一段當風味文,中間不論幾段都併入效果文,
# 只濾掉純排版提示「以上、枠囲み」。
FRAME_NOTE = "以上、枠囲み"
# 對象魔物名不一定包在連結裡(比對前先 strip_tags),也不一定自成一行——可能跟前一句效果文
# 黏在同一行(無 <br/> 分隔)。用 [^。] 排除句號,確保只切出「最後一個句號之後」的魔物名,
# 不會把前面的敘述文字也吃進去;用 .search() 讓比對從最後一個句號之後的位置自然找到起點。
SPELL_TAIL_RE = re.compile(r'([^。]+?)の?第(\d+|[XＸ])の?術$')   # 「第Xの術」:術番號未公開(S-100);「Xの第N の術」(S-210)
# 多魔物戰術(PR-026「ガッシュ・ベル/ティオの術」):兩個以上魔物名以「/」相連,沒有「第N」。
# 魔物名是連結,斜線兩側常有換行或空白,比對前先去掉空白;整行都要符合,以免吃進效果文
JOINT_SPELL_TAIL_RE = re.compile(r'([^。、「」/\s]+(?:/[^。、「」/\s]+)+)の術')
COMMAND_SPELL_TAIL = "コマンド"  # 指令術(不屬於特定魔物,對應英文 related_mamodo="Command: All")
COMMAND_SPELL_TAIL_RE = re.compile(r'コマンド$')
# 專用指令(S-213「ビクトリーム専用コマンド」):related_mamodo_ja 照原文存整段,由 build_cards_json 拆出魔物
DEDICATED_COMMAND_TAIL_RE = re.compile(r'([^。]+?)専用コマンド$')
PARTNER_TAIL_RE = re.compile(r'^魔物＝(.+)$')
PARTNER_NAME_TAIL_RE = re.compile(r'^パートナー＝(.+)$')  # 魔物卡宣告綁定的搭檔(與上者鏡像對稱)


def classify_token(tok: str, header: dict, number: str) -> None:
    """就地更新 header dict。無法歸類的 token 直接 raise,不默默略過或誤歸類為屬性。"""
    if tok in CATEGORY_TO_TYPE or tok == MJ12_HEADER_TOKEN:
        return
    if tok == STONE_TABLET_TOKEN:
        header["stone_tablet"] = "1"
        return
    if tok == W_MAMODO_TOKEN:
        header["w_mamodo"] = "1"
        return
    if tok == W_STONE_TABLET_TOKEN:
        header["stone_tablet"] = header["w_mamodo"] = "1"
        return
    if tok in CLASS_MAP:
        header["class"] = CLASS_MAP[tok]
        return
    if tok.startswith("MP") and tok[2:].isdigit():
        header["cost"] = int(tok[2:])
        return
    if tok.startswith("ダメージ") and tok[4:].isdigit():
        header["damage"] = int(tok[4:])
        return
    if tok in ("ダメージ?", "ダメージ？"):      # 傷害依效果決定(如 S-061)
        header["damage"] = "?"
        return
    if tok in ELEMENT_TOKENS:
        header["attr_ja"] = tok
        return
    if tok in EFFECT_ICON_TOKENS:
        header["effect_icons"].append(tok)
        return
    if tok in AD_TOKENS:
        header["ad_hits"].add(AD_TOKENS[tok])
        return
    if tok == "特殊":
        header["power"] = tok
        return
    if POWER_X_RE.match(tok):
        header["power"] = tok
        return
    m = POWER_PLUS_RE.match(tok)
    if m:
        header["power"] = "+" + m.group(1)
        return
    if tok.isdigit():
        header["power"] = tok
        return
    raise ValueError(f"{number}: 無法辨識的標籤 {tok!r}(原始: {header.get('_line', '')!r})")


def parse_header(main_lines: list[str], type_: str, number: str) -> tuple[dict, int]:
    """回傳 (header 欄位 dict, 消耗掉的行數 1 或 2)。必填欄位(見 REQUIRED_FIELDS)第 1 行
    填不滿時接著吃第 2 行,吃完 2 行仍不滿則 raise。"""
    if not main_lines:
        raise ValueError(f"{number}: 沒有資料列")
    required = REQUIRED_FIELDS.get(type_, set())
    header = {"class": "none", "cost": None, "power": None, "damage": None,
              "attr_ja": None, "ad_hits": set(), "effect_icons": [], "stone_tablet": "", "w_mamodo": ""}

    def missing_fields() -> set[str]:
        m = set()
        if "ad" in required and not header["ad_hits"]:
            m.add("ad(回合欄位)")
        if "power" in required and header["power"] is None:
            m.add("power")
        return m

    def consume(line: str) -> None:
        header["_line"] = line
        for tok in line.split("　"):
            tok = tok.strip()
            if tok:
                classify_token(tok, header, number)

    consume(strip_tags(main_lines[0]))
    missing = missing_fields()
    consumed = 1
    if missing and len(main_lines) > 1:
        consume(strip_tags(main_lines[1]))
        consumed = 2
        missing = missing_fields()
    if missing and len(main_lines) > 2:
        # 資料頭跨 3 行(S-093):第 3 行必須全是可辨識的標記才讀入,否則視為效果文
        saved = {k: (set(v) if isinstance(v, set) else list(v) if isinstance(v, list) else v)
                 for k, v in header.items()}
        try:
            consume(strip_tags(main_lines[2]))
            consumed = 3
            missing = missing_fields()
        except ValueError:
            header.clear()
            header.update(saved)
    if missing and number in KNOWN_DATA_GAPS:
        header.update(KNOWN_DATA_GAPS[number])
        missing = missing_fields()
    if missing:
        raise ValueError(f"{number}: 缺少必填欄位 {missing}(已讀 {consumed} 行資料頭)")
    # 必填欄位已齊,但下一行只有效果 icon / 回合欄位的標記(S-086 的「非バトル」、M-039 魔物的
    # 「バトル攻撃　バトル防御」)時,仍屬資料頭
    while consumed < len(main_lines):
        toks = [t.strip() for t in strip_tags(main_lines[consumed]).split("　") if t.strip()]
        if not toks or not all(t in EFFECT_ICON_TOKENS or t in AD_TOKENS for t in toks):
            break
        consume(strip_tags(main_lines[consumed]))
        consumed += 1

    header.pop("_line", None)
    ad_hits = header.pop("ad_hits")
    header["ad"] = "AD" if len(ad_hits) == 2 else (next(iter(ad_hits)) if ad_hits else "")
    header["effect_icon_ja"] = "|".join(header.pop("effect_icons"))
    return header, consumed


def _is_product_line(line: str) -> bool:
    return line.split("\u3000")[0] in PRODUCT_NAMES


def _is_tail_line(line: str, type_: str) -> bool:
    """整行是否為對應魔物 / 搭檔的尾行(戰術「X第N の術」/「コマンド」、搭檔「魔物＝X」、魔物「パートナー＝X」)。"""
    if type_ == "spell":
        return bool(re.fullmatch(r"[^。]+?の?第(\d+|[XＸ])の?術", line) or line == COMMAND_SPELL_TAIL
                    or JOINT_SPELL_TAIL_RE.fullmatch(re.sub(r"\s", "", line)))
    if type_ == "partner":
        return bool(PARTNER_TAIL_RE.match(line))
    if type_ == "mamodo":
        return bool(PARTNER_NAME_TAIL_RE.match(line))
    return False


def card_page_category(html: str, number: str) -> str:
    """卡頁資料頭第一個 token 的類型(魔物/術/パートナー/イベント/MJ12);都不是時報錯。"""
    bq = BLOCKQUOTE_RE.search(html)
    divs = DIV_RE.findall(bq.group(1)) if bq else []
    lines = [strip_tags(x) for x in BR_RE.split(divs[0])] if divs else []
    lines = [x for x in lines if x]
    token = lines[1].split("\u3000")[0] if len(lines) > 1 else ""
    if token in (STONE_TABLET_TOKEN, W_MAMODO_TOKEN, W_STONE_TABLET_TOKEN):
        return "魔物"
    if token == MJ12_HEADER_TOKEN:
        return "MJ12"
    if token not in CATEGORY_TO_TYPE:
        raise ValueError(f"{number}: 卡頁資料頭的類型無法判定({token!r})")
    return token


def parse_card_page(html: str, category_ja: str, number: str) -> dict:
    bq = BLOCKQUOTE_RE.search(html)
    if not bq:
        raise ValueError("找不到卡片資料區塊(<blockquote>...</blockquote>)")
    divs = DIV_RE.findall(bq.group(1))
    if len(divs) < 2:
        raise ValueError(f"{number}: 資料區塊 <div> 數量不足(需至少 2 個,實際 {len(divs)} 個)")
    main_raw, flavor_raw = divs[0], divs[-1]
    extra_raws = divs[1:-1]  # 框線規則卡多出的中間段落(見 FRAME_NOTE 說明)
    type_ = CATEGORY_TO_TYPE.get(category_ja, category_ja)

    main_lines = [x for x in BR_RE.split(main_raw) if strip_tags(x)]
    main_lines = main_lines[1:]  # 第一行是「卡號　名稱」,略去
    last_lines = [strip_tags(x) for x in BR_RE.split(flavor_raw) if strip_tags(x)]
    # 拡張シート的卡把對應魔物 / 搭檔的尾行(「X第N の術」「魔物＝X」)印在最後一段開頭:移回效果文末。
    # 第一段已經有尾行時不移(S-182 的風味文「空気の壁をつくるフェイン第3の術」也長得像尾行)
    main_has_tail = bool(main_lines) and _is_tail_line(strip_tags(main_lines[-1]), type_)
    if last_lines and not main_has_tail and _is_tail_line(last_lines[0], type_):
        main_lines.append(last_lines.pop(0))
    misplaced = []
    if number in KNOWN_MISPLACED_FLAVOR:
        if not main_lines or strip_tags(main_lines[-1]) != KNOWN_MISPLACED_FLAVOR[number]:
            raise ValueError(f"{number}: 第一段最後一行不是登記的風味文,來源可能已修正,請確認後更新 KNOWN_MISPLACED_FLAVOR")
        misplaced = [strip_tags(main_lines.pop())]

    # 中間段落接在第一段之後一起交給資料頭解析:只有整行都是標記的行才會讀入資料頭
    # (M-039 的「バトル防御」在第二段開頭),其餘照舊併入效果文
    lines = list(main_lines)
    for extra in extra_raws:
        lines += [x for x in BR_RE.split(extra)
                  if strip_tags(x) and strip_tags(x) != FRAME_NOTE]
    header, consumed = parse_header(lines, type_, number)
    result: dict = {"related_mamodo_ja": "", "related_partner_ja": "", "effect_ja": "", "spell_no": "",
                     "raw_header_lines": "|".join(strip_tags(x) for x in lines[:consumed]),
                     **header}

    body_lines = lines[consumed:]
    if type_ == "spell" and body_lines:
        last = strip_tags(body_lines[-1])
        m = SPELL_TAIL_RE.search(last)
        cmd = COMMAND_SPELL_TAIL_RE.search(last) if not m else None
        joint = JOINT_SPELL_TAIL_RE.fullmatch(re.sub(r"\s", "", last)) if not (m or cmd) else None
        if joint:
            result["related_mamodo_ja"] = joint.group(1)    # 多魔物戰術:沒有術號,由 build_cards_json 拆開
            body_lines = body_lines[:-1]
        elif m:
            result["related_mamodo_ja"] = m.group(1)
            result["spell_no"] = "X" if m.group(2) in ("X", "Ｘ") else m.group(2)   # 「第Xの術」:編號未公開(S-100)
            remainder = last[:m.start()]  # 保留最後一個句號之前的敘述文字(可能與尾巴同一行)
            body_lines = body_lines[:-1] + ([remainder] if remainder else [])
        elif cmd and (ded := DEDICATED_COMMAND_TAIL_RE.search(last)):
            result["related_mamodo_ja"] = ded.group(1).strip() + "専用コマンド"   # 專用指令
            remainder = last[:ded.start()]
            body_lines = body_lines[:-1] + ([remainder] if remainder else [])
        elif cmd:
            result["related_mamodo_ja"] = COMMAND_SPELL_TAIL  # 指令術,不屬於特定魔物
            remainder = last[:cmd.start()]
            body_lines = body_lines[:-1] + ([remainder] if remainder else [])
    elif type_ == "partner" and body_lines:
        tail = PARTNER_TAIL_RE.match(strip_tags(body_lines[-1]))
        if tail:
            result["related_mamodo_ja"] = tail.group(1).strip()
            body_lines = body_lines[:-1]
    elif type_ == "mamodo" and body_lines:
        tail = PARTNER_NAME_TAIL_RE.match(strip_tags(body_lines[-1]))
        if tail:
            result["related_partner_ja"] = tail.group(1).strip()
            body_lines = body_lines[:-1]
    # 事件卡:不解析對應魔物/搭檔(見規格)

    def require_tail_field(field: str) -> None:
        if result[field]:
            return
        gap = KNOWN_DATA_GAPS.get(number, {}).get(field)
        if gap:
            result[field] = gap
        else:
            raise ValueError(f"{number}: 缺少必填欄位 {field}")

    if type_ in REQUIRE_RELATED_MAMODO:
        require_tail_field("related_mamodo_ja")
    if type_ in REQUIRE_RELATED_PARTNER and number not in KNOWN_NO_PARTNER:
        require_tail_field("related_partner_ja")

    result["effect_ja"] = "".join(strip_tags(x) for x in body_lines)
    if number in KNOWN_TEXT_ERRORS:
        wrong, fixed = KNOWN_TEXT_ERRORS[number]
        if wrong not in result["effect_ja"]:
            raise ValueError(f"{number}: 找不到登記的效果文錯誤原文,來源可能已修正,請確認後更新 KNOWN_TEXT_ERRORS")
        result["effect_ja"] = result["effect_ja"].replace(wrong, fixed)

    flavor_lines = misplaced + last_lines
    if number in KNOWN_SPLIT_PRODUCT:
        product, rarity = KNOWN_SPLIT_PRODUCT[number]
        tail = "\u3000" + product
        if len(flavor_lines) < 2 or not flavor_lines[0].endswith(tail) or flavor_lines[1] != rarity:
            raise ValueError(f"{number}: 產品行不是登記的拆開樣子,來源可能已修正,請確認後更新 KNOWN_SPLIT_PRODUCT")
        flavor_lines = [flavor_lines[0][:-len(tail)], f"{product}\u3000{rarity}", *flavor_lines[2:]]
    # 第一個產品行之前都是風味文(可能沒有,也可能有多行,如拡張シート的「(スナック)」「(TBB)」兩版)
    flavor_count = next((i for i, x in enumerate(flavor_lines) if _is_product_line(x)), len(flavor_lines))
    if number in KNOWN_EXTRA_FLAVOR:
        if flavor_lines[1:2] != [KNOWN_EXTRA_FLAVOR[number]]:
            raise ValueError(f"{number}: 第二行不是登記的風味文,來源可能已修正,請確認後更新 KNOWN_EXTRA_FLAVOR")
        flavor_count = 2
    if number in KNOWN_FLAVOR_MARK_ON_WRONG_LINE:
        mark = KNOWN_FLAVOR_MARK_ON_WRONG_LINE[number]
        if flavor_count < 2 or not flavor_lines[0].endswith(mark):
            raise ValueError(f"{number}: 第一行風味文的行尾不是登記的版本標記,來源可能已修正,"
                             "請確認後更新 KNOWN_FLAVOR_MARK_ON_WRONG_LINE")
        flavor_lines = [flavor_lines[0][:-len(mark)].rstrip(), mark + flavor_lines[1], *flavor_lines[2:]]
    result["flavor_ja"] = "\n".join(flavor_lines[:flavor_count])
    if number in KNOWN_FLAVOR_ERRORS:
        wrong, fixed = KNOWN_FLAVOR_ERRORS[number]
        if wrong not in result["flavor_ja"]:
            raise ValueError(f"{number}: 找不到登記的風味文錯誤原文,來源可能已修正,請確認後更新 KNOWN_FLAVOR_ERRORS")
        result["flavor_ja"] = result["flavor_ja"].replace(wrong, fixed)
    sets = flavor_lines[flavor_count:]
    if number in KNOWN_SET_ERRORS:
        wrong, fixed = KNOWN_SET_ERRORS[number]
        if wrong not in sets:
            raise ValueError(f"{number}: 找不到登記的收錄產品錯誤原文,來源可能已修正,請確認後更新 KNOWN_SET_ERRORS")
        sets = [fixed if x == wrong else x for x in sets]
    result["sets_ja"] = "|".join(sets)
    return result


def parse_range(text: str) -> tuple[str, int, int]:
    """「M-032:M-053」→ ("M", 32, 53)。只接受同一類別前綴。"""
    m = re.fullmatch(r"([A-Z][A-Za-z]*)-(\d+):([A-Z][A-Za-z]*)-(\d+)", text)
    if not m or m.group(1) != m.group(3):
        raise ValueError(f"卡號範圍格式錯誤: {text!r}(例: M-032:M-053)")
    return m.group(1), int(m.group(2)), int(m.group(4))


def in_ranges(number: str, ranges: list[tuple[str, int, int]]) -> bool:
    """卡號是否在任一範圍內;沒有指定範圍時一律 True。"""
    if not ranges:
        return True
    m = re.fullmatch(r"([A-Z][A-Za-z]*)-(\d+)", number)
    return bool(m) and any(m.group(1) == p and lo <= int(m.group(2)) <= hi for p, lo, hi in ranges)


def main() -> None:
    args = sys.argv[1:]
    ranges = []
    while "--range" in args:                 # --range M-032:M-053(可重複):只抓範圍內的卡號
        i = args.index("--range")
        ranges.append(parse_range(args[i + 1]))
        del args[i:i + 2]
    untyped = "--untyped" in args           # 沒有分類的卡號清單頁(特典卡頁):類型取自卡頁
    if untyped:
        args.remove("--untyped")
    sources = args
    if not sources:
        print(__doc__)
        raise SystemExit(1)

    rows: dict[str, dict] = {}
    if OUT.exists():
        with OUT.open(encoding="utf-8-sig", newline="") as f:
            rows = {row["number"]: row for row in csv.DictReader(f)}

    entries: dict[str, tuple[str, str, str]] = {}  # 卡號 → (url, name, category)
    for src in sources:
        html = fetch(src)
        listed = parse_card_list(html, src) if untyped else parse_product_page(html, src)
        for number, url, name, category in listed:
            if in_ranges(number, ranges):
                entries[number] = (url, fix_list_name(number, name), category)
    print(f"從 {len(sources)} 個產品頁取得 {len(entries)} 張卡(去重後)")

    def flush() -> None:
        with OUT.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDNAMES)
            w.writeheader()
            for number in sorted(rows):
                w.writerow(rows[number])

    ok = skip = fail = 0
    failures: list[str] = []
    for number, (url, name, category) in sorted(entries.items()):
        if number in rows:
            skip += 1
            continue
        try:
            html = fetch(url)
            category = category or card_page_category(html, number)
            parsed = parse_card_page(html, category, number)
            rows[number] = {
                "number": number, "type": CATEGORY_TO_TYPE.get(category, category),
                "name_ja": name, "url": url, **parsed,
            }
            flush()
            ok += 1
            print(f"✓ {number} {name}")
            if url.startswith("http"):
                time.sleep(0.5)  # 避免限流
        except Exception as exc:  # noqa: BLE001 — 記錄後繼續
            failures.append(f"{number}\t{url}\t{exc}")
            fail += 1
            print(f"✗ {number}: {exc}", file=sys.stderr)

    if failures:
        (ROOT / "data/cards_ja_failed.txt").write_text("\n".join(failures), encoding="utf-8")
    print(f"完成: 新抓 {ok}、已存在跳過 {skip}、失敗 {fail}"
          + ("(清單見 data/cards_ja_failed.txt)" if failures else ""))


if __name__ == "__main__":
    main()
