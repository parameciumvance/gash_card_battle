# Tasks

## 1. 測試先行

- [x] 1.1 `tests/test_w_mamodo_rules.py`:Ex-094 有底時可放出 M-103(底進棄牌區、繼承對應的搭檔);沒有底時不能使用(`event.condition`);場上已滿、有底時可以放出。執行並記錄修正前的失敗。

## 2. 實作

- [x] 2.1 `MamodoDiscardedThisTurn._targets`:W 魔物以 `w_place_block` 判斷,場上已滿改為逐卡判斷(design 1)。驗證:1.1。

## 3. 驗證

- [x] 3.1 快速組;Ex-094 / W 魔物相關的瀏覽器測試檔(grep `Ex-094`、`M-103` 的 `_ui.py`)。

## 4. Reconciliation(docs/specification-guide.md §13)

- [x] 4.1 同步 delta spec(`card-effects`)。
- [x] 4.2 檢查 `game-engine/design.md`「W 魔物」(Ex-094 的描述與實作一致)與 `card-effects/design.md`;沒有新的解讀,不需新增「行為決定與理由」。
- [x] 4.3 檢查 `openspec/capability-map.md`(不需改)。

## 記錄

- 1.1 修正前 3 個測試都失敗:有底與場上已滿時 `event.condition`(W 魔物被同名 / 已滿擋下),沒有底時選了之後 `ValueError`。修正後全過。
- 3.1 快速組 2761 個通過;`test_pool_filters_ui.py`、`test_pool_tags_ui.py`、`test_card_flavor_identity_ui.py` 與 `test_season5_events.py`、`test_season5_cards.py`(含 slow)139 個通過。
- 4.2 game-engine design「W 魔物」補上 Ex-094 的選項規格;card-effects design 沒有新解讀,不改。4.3 capability map 不需改。
