## MODIFIED Requirements

### Requirement: W魔物的標記
atwiki 卡頁資料頭以「W魔物」取代「魔物」的卡(如 M-103「W魔物　4000」)SHALL 解析為魔物卡(`type` 為 `mamodo`),並在 `cards.json` 記:
- `w_mamodo: true`
- `w_names`:卡名以「＆」分開的兩隻魔物名稱,依卡名順序(如 M-103「ガッシュ・ベル＆キャンチョメ」→ `["ガッシュ・ベル", "キャンチョメ"]`)
- `w_partners`:搭檔行以「／」分開的兩個搭檔名稱,依卡面順序(如「高嶺清麿／パルコ・フォルゴレ」→ `["高嶺清麿", "パルコ・フォルゴレ"]`)

卡名或搭檔行分不出兩個名稱時 MUST 報錯。其他卡 MUST NOT 有這些欄位。特典卡頁(沒有分類的卡號清單)SHALL 也能依卡頁資料頭判斷 W魔物為魔物卡。

W魔物的對戰規則(放出、繼承、視為兩隻魔物、以哪一方行動、計數)見 `game-engine`「W魔物的放出」「W魔物不繼承效果與狀態」「W魔物視為兩隻魔物」「W魔物以哪一方行動」。

#### Scenario: W魔物
- **WHEN** 轉換 M-103、M-104、M-105、PR-015
- **THEN** 類型都是魔物,`w_mamodo` 為 true
- **THEN** M-103 的 `w_names` 為 `["ガッシュ・ベル", "キャンチョメ"]`,`w_partners` 為 `["高嶺清麿", "パルコ・フォルゴレ"]`
- **THEN** PR-015 的 `w_names` 為 `["ガッシュ・ベル", "ブラゴ"]`,`w_partners` 為 `["高嶺清麿", "シェリー"]`

#### Scenario: 一般魔物
- **WHEN** 轉換 M-091
- **THEN** 沒有 `w_mamodo`、`w_names`、`w_partners` 欄位
