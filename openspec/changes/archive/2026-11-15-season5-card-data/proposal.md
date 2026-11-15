## Why

第 4 賽季已在 v1.4.0 開放,接下來要做第 5 賽季。第 5 賽季的範圍由使用者決定(2026-11-14);目前卡片資料完全沒有這些卡,`seasons.json` 也只定義到第 4 賽季。這個 change 先補齊資料與賽季定義,效果之後分批實作(比照 `2026-11-07-season4-card-data`)。

## What Changes

- **新增 102 張卡的資料**(日文權威資料、`cards.json`、四語卡片文字、卡圖),全部列入 `pending_cards.json`,效果實作前不能用於構築:
  - LIMITED EDITION Ⅱ(atwiki pages/1176,2004-03-21 電撃祭2004春の陣):M-086~090,共 5 張。
  - LEVEL:5「白銀の螺閃光(後編)」(pages/37,2004-03-26):M-091~107、S-147~179、P-051~056、E-055~060、MJ-007~012,共 68 張。
  - 魔本拡張シート LEVEL:4(pages/55,2004-04 下旬):Ex-075~098,共 24 張。
  - 特典卡(pages/61):PR-014~018,共 5 張。
    - PR-016、PR-017(電撃フェスタ2004春の陣)照卡號範圍歸第 5 賽季,不特別指定。
    - PR-019 魔界のブックマーク(2004-07-16)以後不在範圍。
- **賽季定義**(`data/seasons.json`):
  - 新增第 5 賽季:M-107、S-179、P-056、E-060、PR-018、Ex-098、MJ-012。
  - `selectable` 維持 `[1, 2, 3, 4]`,等第 5 賽季的效果全部完成後才開放。
- **W魔物**(M-103~105、PR-015):
  - 資料頭寫作「W魔物」,名字是兩隻魔物以「＆」相連(如「ガッシュ・ベル＆キャンチョメ」),搭檔行寫兩個搭檔(「高嶺清麿／パルコ・フォルゴレ」)。
  - 資料型態(使用者採納,2026-11-14):`type` 仍為 `mamodo`,另記 `w_mamodo: true`;名字中的兩隻魔物與兩個搭檔分別記在新欄位。
  - W魔物的規則(出場、繼承、視為兩隻魔物、計數等)留給之後的 change。
- **atwiki 抓取的新格式**:
  - 資料頭「W魔物」(含特典卡頁依卡頁判斷類型)。
  - 魔力倍率寫在數字前面的「×3000」(S-160)。
  - 新的收錄產品行:`LEVEL:5`、`拡張4`、`LTD2`。
- **收錄產品代號**:LEVEL:5 → `level-5`、LTD2 → `limited-2`、拡張4 → `ex-sheet-4`。
- **產品篩選**:新增第 5 賽季一排:LEVEL:5、LIMITED EDITION Ⅱ、魔本拡張シート LEVEL:4。構築器照現行規則列出(卡片以尚未開放的樣式顯示),金手指在卡片開放前不列出。
- **魔物篩選**:W魔物不另成一個家族,選名字中任一隻魔物時都列出(構築器會列出尚未開放的卡,所以現在就看得到)。
- 中文與英文的效果文、中文卡名先由 AI 初譯,待使用者校對。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-data`:
  - 賽季定義(新增第 5 賽季)。
  - 新增第 5 賽季卡片資料與產品代號。
  - W魔物的標記。
  - 魔力倍率接受前置寫法。
  - 資料頭 token 分類加入「W魔物」。
- `deck-builder`:產品篩選分排加入第 5 賽季一排;魔物篩選對 W魔物的處理。

## Impact

- 工具:
  - `tools/scrape_ja_effects.py`:`PRODUCT_NAMES`、W魔物資料頭與兩個搭檔、前置倍率、說明文件的來源頁。
  - `tools/build_cards_json.py`:`PRODUCTS`、W魔物欄位、前置倍率、`EXPECTED_COUNT` 432 → 534。
- 資料:
  - `data/cards_ja.csv`(新增欄位 `w_mamodo`)、`cards.json`、`cards.{ja,en,zh-TW,zh-CN}.json`
  - `pending_cards.json`、`seasons.json`
  - `frontend/pool-filters.json`、`frontend/products/*.webp`(含 README)
- 前端:四語 `product.<代號>`;`frontend/app.js` 的魔物篩選(W魔物歸到兩個家族)。規則頁的賽季表只列可選賽季,不受影響。
- 測試:卡片總數、工具解析、賽季、產品分排。
- 正式站:新卡圖要上傳到卡圖 volume;卡片都還沒開放,可以等 v1.5 定版時再做。
