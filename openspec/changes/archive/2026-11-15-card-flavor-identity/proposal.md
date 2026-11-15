## Why

實體卡的效果文下方印有身分行(戰術「ガッシュ・ベル第1の術」、魔物「パートナー＝高嶺清麿」、搭檔「魔物＝ガッシュ・ベル」)與風味文,目前卡片詳情都沒有顯示。風味文已在 `cards_ja.csv`(493 張),但沒有進卡片文字檔、也沒有翻譯;戰術的編號(第 N の術)抓取時被丟掉了。使用者希望詳情比照實體卡呈現(2026-11-15)。

## What Changes

- **卡片詳情顯示身分行與風味文**:放大檢視與寬螢幕詳情面板的卡面,在效果文下方、卡號上方,依實體卡順序先顯示身分行、再顯示風味文。小卡面(卡池、魔書頁位、盤面)不顯示。
- **身分行**(使用者決定,2026-11-15):
  - 戰術:ja「ガッシュ・ベル第1の術」/ zh-TW「賈修・貝爾第1咒語」/ en「Zatch Bell's 1st Spell」;編號未公開的寫「第X」(S-100:ja「ゼオン第Xの術」/ zh-TW「傑昂第X咒語」/ en「Zeno's Xth Spell」)。
  - 指令戰術:ja「コマンド」/ zh-TW「指令」/ en「Command」。
  - 魔物卡:ja「パートナー＝高嶺清麿」/ zh-TW「搭檔:高嶺清麿」/ en「Partner: Kiyo Takamine」;W魔物列兩個搭檔;沒有搭檔的魔物(PR-012)不顯示。
  - 搭檔卡:ja「魔物＝ガッシュ・ベル」/ zh-TW「魔物:賈修・貝爾」/ en「Mamodo: Zatch Bell」。
  - 事件、MJ12 沒有身分行。
  - 名字依目前語言的卡名;只出現在魔物卡上、沒有對應搭檔卡的 10 個搭檔名字另立譯名表。
- **風味文**:
  - 四語都有;英文與繁中依日文直譯(AI 初譯,待使用者校對),簡中由繁中轉換。
  - 多個版本的風味文(拡張シート卡的スナック / グミカ / TBB / FILE:1 版、E-024 的 LEVEL:S 版、PR-014 的 PS2 / GC 版)全部顯示,每行前面標出版本(翻成各語言的商品名);沒有標記的行(原版、Ex-020 的空括號)不加標記。
  - 特典卡的配布說明(PR-010、PR-014、PR-016)照 atwiki 顯示。
  - 一段換了行的風味文(P-052)保留換行。
- **資料**:
  - `cards.json` 的戰術卡記錄編號 `spell_no`(數字或 `"X"`;指令戰術沒有);魔物卡記錄搭檔 `partners`(日文名清單)。
  - 重抓 211 張戰術卡頁取得編號。
  - 抓取工具還原 HTML 實體(E-029、PR-014 的 `&quot;`)。
  - E-024 的斷行錯誤(「(LEVEL:S)」印在第一行行尾,應屬第二行)登記為已知錯誤修正。
  - 卡片文字檔(`cards.<lang>.json`)加入 `flavor`。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-data`:日文與英文卡片文字(加入風味文)、已知的收錄產品與風味文錯誤(E-024 改為斷行修正)、atwiki 戰術卡的對應魔物(保留編號)、新增卡片的身分資料與風味文的版本標記。
- `battle-ui`:卡片放大檢視與詳情面板顯示身分行與風味文。

## Impact

- 工具:`tools/scrape_ja_effects.py`(戰術編號、HTML 實體、E-024)、`tools/build_cards_json.py`(`spell_no`、`partners`)、`tools/build_card_texts.py`(日文 `flavor`、英文保留既有翻譯)、`tools/build_zh_cn.py`(轉換新欄位)。
- 資料:`data/cards_ja.csv`(新欄位 `spell_no`)、`cards.json`、`cards.{ja,en,zh-TW,zh-CN}.json`、搭檔名譯名表。
- 前端:`frontend/app.js` 的 `cardEl`、四語介面字串(身分行樣板、版本標記商品名)、`style.css`。
- 測試:工具解析、卡片文字涵蓋、放大檢視的瀏覽器測試。
