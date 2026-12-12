## MODIFIED Requirements

### Requirement: 自家規則的卡片資料覆寫
本專案自行決定、與實體卡不同的卡片資料 SHALL 登記在自家規則覆寫清單(`build_cards_json.HOUSE_RULE_FIELDS`,附決定者與日期),由 `cards_ja.csv` 轉換為 `cards.json` 時套用;覆寫 `effect_ja` 時,日文卡片文字檔(`cards.ja.json`)的 `effect` SHALL 一併套用,中英譯文依覆寫後的日文翻譯。`cards_ja.csv` MUST 維持與 atwiki 一致。這份清單 MUST NOT 與記錄 atwiki 漏刊的已知缺漏清單混用。目前登記:
- MJ-007 的回合欄位 `ad` 為 `A`(バトル攻撃;實體卡與 atwiki 卡頁都沒有,使用者決定,2026-11-21)。
- S-181 的效果文在「そうしたなら」那段之前補上【カウンター】:防禦成功後對攻擊魔物的傷害比照反擊處理(實體卡沒有,使用者決定,2026-12-06)。

#### Scenario: MJ-007 的圖示
- **WHEN** 由 `cards_ja.csv` 產生 `cards.json`
- **THEN** MJ-007 的 `ad` 為 `A`;`cards_ja.csv` 中 MJ-007 的 ad 仍為空

#### Scenario: S-181 的【カウンター】
- **WHEN** 由 `cards_ja.csv` 產生 `cards.json` 與 `cards.ja.json`
- **THEN** 兩者 S-181 的效果文都是「…攻撃を無効にする。【カウンター】そうしたなら、…」;`cards_ja.csv` 中 S-181 的效果文仍是 atwiki 原文
