# Tasks

## 1. 測試先行

- [x] 1.1 `tests/test_w_mamodo_rules.py`:4 條路徑疊在 W 魔物上時棄掉不對應的搭檔、發出事件;對應的搭檔留下;疊在非 W 魔物上不棄。驗證:修改前執行,記錄失敗的測試。
  結果:引擎 5 項失敗(4 條路徑都有);對應的搭檔留下、疊在非 W 魔物上的對照修改前就通過。
- [x] 1.2 `tests/test_fly_card_ui.py`:飛入途中重繪,目標維持隱藏、結束後顯示(W 魔物與一般放出)。驗證:同上。
  結果:兩項都失敗,重繪後目標的 opacity 為 1。

## 2. 實作

- [x] 2.1 `primitives.stack_card`,4 條路徑改用(design 1)。驗證:1.1 與既有疊放測試通過。
- [x] 2.2 `arrivals` / `syncArrivals`(design 2)。驗證:1.2 與既有飛卡、棄牌演出測試通過。

## 3. 驗證

- [x] 3.1 快速組與相關瀏覽器測試;`openspec validate --strict`。發布前的全套測試在合併後的 `dev` 執行。
  結果:快速組 2654 passed / 15 skipped;相關瀏覽器測試 17 個檔案 187 passed。

## 4. Reconciliation(docs/specification-guide.md §13)

- [x] 4.1 同步 delta spec(`game-engine`、`battle-ui`)。
- [x] 4.2 更新 `game-engine/design.md`、`card-effects/design.md`(W 魔物上的疊放)與 `battle-ui/design.md`(飛入中的目標)。
- [x] 4.3 檢查 `openspec/capability-map.md`(涵蓋範圍不變,不用改)。
