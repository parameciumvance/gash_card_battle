# Tasks

## 1. 測試(先寫並確認失敗)

- [x] 1.1 `tests/test_season6_mamodo_b.py`:5 張依效果文的行為測試,涵蓋 delta spec 每個情境、條件不成立(石版魔物 2 隻、其中 1 隻石版状態、效果被擋下);錯誤碼精確比對;確認失敗原因正確。
- [x] 1.2 歸類測試:全部已登記的效果中,會減對手 MP / 翻對手魔書 / 回翻自己魔書的都被歸到對應類別。

## 2. 實作

- [x] 2.1 共同條件與三類效果的判斷;事件卡、啟動效果、借用、非戰鬥戰術的使用檢查。
- [x] 2.2 多選一的選項(E-049、Ex-033)、E-004 / Ex-048 的門檻。
- [x] 2.3 原語與觸發器的阻擋;待命的例外與排定時判斷。
- [x] 2.4 M-119 的保護;M-120 的放出選項。
- [x] 2.5 登記 5 張;前端的停用原因、作用中效果與記錄(四語言)。
- [x] 2.6 從 `pending_cards.json` 移除 5 張;更新 `test_season6_cards`;加入自我對戰(slow)。

## 3. 驗證與文件

- [x] 3.1 瀏覽器測試:停用原因與作用中效果。
- [x] 3.2 跑快速組、相關瀏覽器測試、新的 slow 測試;`openspec validate season6-mamodo-b --strict`。
- [x] 3.3 Reconciliation(指南 §13):同步 delta spec、`card-effects/design.md`、`game-engine/design.md`、capability map;以 `openspec validate --specs` 確認。
- [x] 3.4 todo.md 移除 b 批。

## Workflow follow-up

- 使用者確認後歸檔,提交並以 `--no-ff` 合併回 `dev`。
