# Spec Delta

## ADDED Requirements

### Requirement: 自家規則的卡片資料覆寫
本專案自行決定、與實體卡不同的卡片資料 SHALL 登記在自家規則覆寫清單(`build_cards_json.HOUSE_RULE_FIELDS`,附決定者與日期),由 `cards_ja.csv` 轉換為 `cards.json` 時套用;`cards_ja.csv` MUST 維持與 atwiki 一致。這份清單 MUST NOT 與記錄 atwiki 漏刊的已知缺漏清單混用。目前登記:MJ-007 的回合欄位 `ad` 為 `A`(バトル攻撃;實體卡與 atwiki 卡頁都沒有,使用者決定,2026-11-21)。

#### Scenario: MJ-007 的圖示
- **WHEN** 由 `cards_ja.csv` 產生 `cards.json`
- **THEN** MJ-007 的 `ad` 為 `A`;`cards_ja.csv` 中 MJ-007 的 ad 仍為空

## MODIFIED Requirements

### Requirement: atwiki 資料頭的行數與必填欄位
必填欄位 SHALL 依卡片類型而定:イベント/戰術 MUST 有回合欄位(ad);魔物/戰術 MUST 有 power。解析 MUST 先只讀資料頭第 1 行;第 1 行已滿足該卡類型的必填欄位時,MUST NOT 繼續讀第 2 行(第 2 行整行視為效果文);第 1 行未滿足時 MUST 接著讀第 2 行合併判斷;讀完 2 行仍未滿足時 MAY 再讀第 3 行,但只有第 3 行的每個 token 都能分類時才視為資料頭,否則 MUST 退回、該行視為效果文(如 S-093 的資料頭分三行)。讀完仍未滿足必填欄位時,若該卡號登記於已知資料缺漏清單(對照英文資料核對過的 atwiki 卡頁漏刊——實體卡有、頁面沒寫,非解析錯誤,如 S-098 的 power「特殊」)MUST 套用登記的欄位覆寫值,否則 MUST raise。

#### Scenario: 資料頭分三行
- **WHEN** 解析資料頭第 1、2 行仍缺必填欄位、第 3 行全為可分類 token 的戰術卡(如 S-093)
- **THEN** 第 3 行併入資料頭,不出現在 effect_ja 中
