## Why

第 5 賽季的 MJ12(MJ-007〜MJ-012)與搭檔 P-054 尚未開放。MJ-007 是「合計魔力6000で攻撃する」的 MJ12,實體卡沒有「バトル攻撃」圖示,atwiki 卡頁也指出能否在對手回合攻擊、要不要經過進入戰鬥確認都不明;使用者決定在卡片資料補上「バトル攻撃」圖示,比照有圖示的攻擊效果處理(2026-11-21 explore)。

## What Changes

- **card-data**:新增「自家規則的卡片資料覆寫」清單(`build_cards_json.HOUSE_RULE_FIELDS`),MJ-007 補 `ad: "A"`;與記錄 atwiki 漏刊的已知缺漏清單分開。已知缺漏清單的說明由「官方頁面漏刊」更正為「atwiki 卡頁漏刊」。
- **game-engine**:新增「場上卡的效果攻擊」:獨立卡區的卡以效果攻擊(沒有攻擊的魔物),比照魔物效果攻擊的流程(自己的回合、進入戰鬥確認、每回合 1 次);新增「指定回合的結束階段待命」。
- **card-effects**:
  - MJ-007:付 MP 1、擲幣,正面時以合計魔力 6000(傷害 1)攻擊。
  - MJ-008 / MJ-010 / MJ-011:自己的火 / 氷 / 土屬性戰術魔力 +2000(常駐)。
  - MJ-009:棄掉自己,雙方場上的 MJ12 全部棄掉。
  - MJ-012:棄掉自己,從自己魔書任意頁放出 1 張 MJ12。
  - P-054:棄掉自己,待命到使用時起算的下一個對手回合的結束階段,屆時自己場上有 12 張以上 MJ12 就讓對手魔書翻 12 頁。
- **battle-ui**:獨立卡區的卡可以「攻擊」;對決舞台、行動記錄以該卡代替攻擊魔物。
- 資料:7 張從尚未開放清單移除。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-data`:自家規則的資料覆寫;已知缺漏清單的說明更正。
- `game-engine`:場上卡的效果攻擊;指定回合的結束階段待命。
- `card-effects`:第 5 賽季的 MJ12 與 P-054。
- `battle-ui`:場上卡效果攻擊的操作與顯示。

## Impact

- 工具與資料:`tools/build_cards_json.py`、`tools/scrape_ja_effects.py`(註解)、`data/cards.json`、`data/pending_cards.json`。
- 引擎:`engine.py`(攻擊宣告、戰鬥開始、沒有攻擊魔物的戰鬥、結束階段)、`effects/registry.py`、`effects/tree.py`、`effects/cards/mj12.py`、`effects/cards/partners.py`、NPC 候選。
- 前端:`frontend/app.js`(獨立卡區的攻擊按鈕、對決舞台與記錄)、i18n。
