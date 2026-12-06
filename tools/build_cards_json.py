"""從 data/cards_ja.csv(日文權威來源)轉換產出 data/cards.json。

- `power` 單一字串欄位解析回 {base/bonus/special/per_heads} 結構。
- `attr_name` 只在術卡填入 `attr_ja`,魔物/搭檔卡一律 None(僅 M-023 讀取,不承擔顯示職責)。
- `related_mamodo`:術/搭檔/事件卡直接取 `related_mamodo_ja`;魔物卡以 `name_ja` 去除
  括號後綴(如「（変身後）」)推導,使變身/形態卡與基礎家族名一致。
- `effect_icon`:バトル/非バトル/ジャマー 轉為 battle/nonbattle/jammer,空字串為 None。
- `sets`:`sets_ja` 每筆取全形空白前的產品名(去掉稀有度與販售形式),依 PRODUCTS 轉為產品代號,
  去重並依 PRODUCTS 順序;PRODUCTS 沒有的產品名中止轉換(新產品要先決定代號)。
  魔本ファイル第1、2弾在 atwiki 都寫「別売魔本」,MAHON_FILE_2 的卡轉為第2弾。
- 不含卡圖連結:卡圖來源是 `tools/download_images.py` 的資料夾。

用法: python tools/build_cards_json.py
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data/cards_ja.csv"
OUT = ROOT / "data/cards.json"

EXPECTED_COUNT = 633  # 第一彈+Level 2 共 135(含 S-042)+ 第三彈 102 + 第 3 賽季其餘 95 + 第 4 賽季 98 與 Ex-100、101 + 第 5 賽季 102 + 第 6 賽季 96 與 PR-020~022

FORM_SUFFIX_RE = re.compile(r"（[^）]*）")
POWER_X_RE = re.compile(r"^(?:(\d+)[×x]|[×x](\d+))$")   # Ex-050 的來源寫成英文字母 x;S-160 記號在前「×3000」
POWER_BONUS_RE = re.compile(r"^\+(\d+)$")
POWER_BASE_RE = re.compile(r"^(\d+)$")

# 自家規則的卡片資料覆寫(card-data「自家規則的卡片資料覆寫」):本專案決定、與實體卡不同的欄位,轉換時套用;
# cards_ja.csv 維持與 atwiki 一致。與 scrape_ja_effects.KNOWN_DATA_GAPS(實體卡有、atwiki 漏刊)分開。
# MJ-007:實體卡與 atwiki 卡頁都沒有「バトル攻撃」圖示,補上以比照有圖示的攻擊效果處理(使用者決定,2026-11-21)
# S-181:實體卡沒有【カウンター】,補在「そうしたなら」那段之前,防禦成功後對攻擊魔物的傷害比照反擊處理
# (使用者決定,2026-12-06);effect_ja 也套用到日文文字檔(build_card_texts.build_ja)
HOUSE_RULE_FIELDS: dict[str, dict] = {
    "MJ-007": {"ad": "A"},
    "S-181": {"effect_ja": "魔力勝負の勝敗にかかわらず、相手の2ダメージ以上の攻撃を無効にする。【カウンター】そうしたなら、相手が攻撃に使った魔物にダメージをあたえる。"},
}

EFFECT_ICON_MAP = {"バトル": "battle", "非バトル": "nonbattle", "ジャマー": "jammer"}

# 日文產品名 → 產品代號(前端篩選、產品圖檔名與介面字串的鍵);順序即 sets 的排列順序
PRODUCTS = {
    "LEVEL:1": "level-1",
    "LEVEL:2": "level-2",
    "別売魔本": "mahon-file",
    "LEVEL:3": "level-3",
    "ガッシュ・ベルと仲間たち": "cardset-gash-nakama",
    "ゼオンと最凶魔物達": "cardset-zeon",
    "LTD1": "limited-1",
    "SPBOX": "special-box",
    "別売魔本(第2弾)": "mahon-file-2",   # atwiki 不分第1、2弾,依卡號轉換(MAHON_FILE_2)
    "拡張1": "ex-sheet-1",
    "拡張2": "ex-sheet-2",
    "DX赤い魔本": "dx-red-book",            # atwiki 寫作「限定拡張」,依卡號轉換(LIMITED_EXPANSION)
    "LEVEL:4": "level-4",
    "拡張3": "ex-sheet-3",
    "電撃フェスタ2004春の陣": "festa-2004-spring",   # 同上
    "LEVEL:5": "level-5",
    "LTD2": "limited-2",
    "拡張4": "ex-sheet-4",
    "LEVEL:6": "level-6",
    "LEVEL:0": "level-0",
    "プロモ": "promo",
    "LEVEL:S": "level-s",
    "TBB1": "tbb1",
    "TBB2": "tbb2",
    "RE": "re",
    "FILE:1": "file-1",
}
PRODUCT_ORDER = list(PRODUCTS.values())
# 魔本ファイル第2弾的卡:atwiki 卡頁的收錄產品與第1弾同為「別売魔本」,只有商品頁分開列出
MAHON_FILE_2 = {"M-059", "M-060", "M-061"}
# 「限定拡張」的卡:atwiki 卡頁把 DX赤い魔本 スペシャルカードエディション的附錄卡與電撃フェスタ2004春の陣
# プロモーションシート都寫作「限定拡張」,只有卡頁之外的備註分得出來;依卡號轉換,未登記的卡號報錯
LIMITED_EXPANSION = {
    "Ex-100": "DX赤い魔本", "Ex-101": "DX赤い魔本",
    "Ex-000": "電撃フェスタ2004春の陣", "Ex-049": "電撃フェスタ2004春の陣",
    "Ex-050": "電撃フェスタ2004春の陣", "Ex-099": "電撃フェスタ2004春の陣",
}


def _none_if_blank(s: str) -> str | None:
    s = s.strip()
    return s or None


def _int_or_none(s: str) -> int | None:
    s = s.strip()
    return int(s) if s else None


def parse_power(value: str) -> dict:
    s = value.strip()
    if not s:
        return {}
    if s == "特殊":
        return {"special": True}
    m = POWER_X_RE.match(s)
    if m:
        return {"special": True, "per_heads": int(m.group(1) or m.group(2))}
    m = POWER_BONUS_RE.match(s)
    if m:
        return {"bonus": int(m.group(1))}
    m = POWER_BASE_RE.match(s)
    if m:
        return {"base": int(m.group(1))}
    raise ValueError(f"無法解析 power 格式: {value!r}")


DEDICATED_COMMAND = "専用コマンド"   # 專用指令(S-213「ビクトリーム専用コマンド」)


def derive_related_mamodo(row: dict) -> str | None:
    if row["related_mamodo_ja"].endswith(DEDICATED_COMMAND):
        return "コマンド"                   # 仍是指令戰術;專用的魔物記在 command_mamodo
    if row["type"] == "mamodo":
        base = FORM_SUFFIX_RE.sub("", row["name_ja"]).strip()
        return base or None
    return _none_if_blank(row["related_mamodo_ja"])


def derive_w_mamodo(row: dict) -> dict:
    """W魔物(card-data「W魔物的標記」):卡名以「＆」、搭檔行以「／」各拆成兩個名稱;拆不出兩個時報錯。"""
    names = [x.strip() for x in row["name_ja"].split("＆")]
    partners = [x.strip() for x in row["related_partner_ja"].split("／")]
    if len(names) != 2 or len(partners) != 2 or not all(names + partners):
        raise SystemExit(f"{row['number']}: W魔物的卡名或搭檔分不出兩個名稱"
                         f"(卡名 {row['name_ja']!r},搭檔 {row['related_partner_ja']!r})")
    return {"w_mamodo": True, "w_names": names, "w_partners": partners}


def derive_joint_mamodo(row: dict) -> dict:
    """多魔物戰術(card-data「多魔物戰術」):對應魔物以「/」拆成兩個以上名稱;有空名稱時報錯。"""
    names = [x.strip() for x in row["related_mamodo_ja"].split("/")]
    if len(names) < 2 or not all(names):
        raise SystemExit(f"{row['number']}: 多魔物戰術的對應魔物分不出兩個以上名稱({row['related_mamodo_ja']!r})")
    return {"joint_mamodo": names}


def derive_attr_name(row: dict) -> str | None:
    if row["type"] == "spell":
        return _none_if_blank(row["attr_ja"])
    return None


def derive_effect_icons(row: dict) -> list[str]:
    """資料頭的效果圖示,依出現順序(多個效果各有圖示時,如 M-080 的「ジャマー|バトル」)。"""
    return [EFFECT_ICON_MAP[x] for x in row["effect_icon_ja"].split("|") if x.strip()]


def derive_effect_icon(row: dict) -> str | None:
    """單一圖示;沒有或有多個時為 None(多個的完整清單另記在 effect_icons)。"""
    icons = derive_effect_icons(row)
    return icons[0] if len(icons) == 1 else None


def derive_sets(row: dict) -> list[str]:
    codes = set()
    for entry in filter(None, row["sets_ja"].split("|")):
        name = entry.split("\u3000")[0]
        if name == "別売魔本" and row["number"] in MAHON_FILE_2:
            name = "別売魔本(第2弾)"
        if name == "限定拡張":
            if row["number"] not in LIMITED_EXPANSION:
                raise SystemExit(f"{row['number']}: 「限定拡張」沒有登記是哪個產品,請先在 LIMITED_EXPANSION 登記")
            name = LIMITED_EXPANSION[row["number"]]
        if name not in PRODUCTS:
            raise SystemExit(f"{row['number']}: 產品對照表沒有「{name}」,請先在 PRODUCTS 登記代號")
        codes.add(PRODUCTS[name])
    return sorted(codes, key=PRODUCT_ORDER.index)


def convert(csv_path: Path, expected: int | None = EXPECTED_COUNT) -> list[dict]:
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    cards = []
    for row in rows:
        card = (
            {
                "number": row["number"],
                "type": row["type"],
                "name_ja": row["name_ja"],
                "related_mamodo": derive_related_mamodo(row),
                "cost": _int_or_none(row["cost"]),
                "ad": _none_if_blank(row["ad"]),
                "class": row["class"],
                "attr_name": derive_attr_name(row),
                "effect_ja": row["effect_ja"],
                "effect_icon": derive_effect_icon(row),
                "power": parse_power(row["power"]),
                "damage": None if row["damage"] == "?" else _int_or_none(row["damage"]),
                "sets": derive_sets(row),
            }
        )
        if row["damage"] == "?":                 # 傷害依效果決定(卡面「ダメージ?」)
            card["damage_variable"] = True
        if len(derive_effect_icons(row)) > 1:     # 多個效果各有圖示:全部保留,不只取一個
            card["effect_icons"] = derive_effect_icons(row)
        if row.get("stone_tablet"):               # 石版魔物:類型仍是魔物
            card["stone_tablet"] = True
        if row.get("w_mamodo"):                   # W魔物:類型仍是魔物,記下名字中的兩隻魔物與兩個搭檔
            card.update(derive_w_mamodo(row))
        if row["related_mamodo_ja"].endswith(DEDICATED_COMMAND):   # 專用指令:記下專用的魔物
            card["command_mamodo"] = row["related_mamodo_ja"][:-len(DEDICATED_COMMAND)]
        if row["type"] == "spell" and "/" in row["related_mamodo_ja"]:   # 多魔物戰術:記下每一隻魔物
            card.update(derive_joint_mamodo(row))
        if row.get("spell_no"):                   # 戰術編號(卡面「〇〇第N の術」;未公開為 X),只供顯示
            card["spell_no"] = "X" if row["spell_no"] == "X" else int(row["spell_no"])
        if row["type"] == "mamodo":               # 搭檔(卡面「パートナー＝〇〇」),只供顯示;沒有搭檔時為空清單
            card["partners"] = [x.strip() for x in row["related_partner_ja"].split("／") if x.strip()]
        card.update(HOUSE_RULE_FIELDS.get(row["number"], {}))
        cards.append(card)

    cards.sort(key=lambda c: (c["number"][0], c["number"]))
    if expected is not None and len(cards) != expected:
        raise SystemExit(f"轉換出 {len(cards)} 種,預期 {expected} 種")
    return cards


def main() -> None:
    cards = convert(CSV_PATH)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(cards, ensure_ascii=False, indent=1), encoding="utf-8")

    from collections import Counter

    counts = Counter(c["type"] for c in cards)
    print(f"已寫入 {OUT}: {len(cards)} 種 {dict(counts)}")


if __name__ == "__main__":
    main()
