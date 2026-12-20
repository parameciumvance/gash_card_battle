# Tasks

## 1. 誘發條件移到登記處（D1，行為不變）

- [x] 1.1 `reg.trigger` 加上必填的 `when`；缺少時註冊失敗且不留下登記。以 `tests/test_effect_tree.py` 的新測試驗證。
- [x] 1.2 M-028、M-099、P-013、P-019、P-030、P-041 改用 `when`，節點只留動作；這 6 張卡的既有測試不修改斷言就通過。

## 2. 同時誘發的排序（D2〜D5）

- [x] 2.1 新增 `tests/test_simultaneous_trigger_order.py`，涵蓋 delta spec 的每個情境（兩種順序、巢狀、非法選擇、落敗時停止）；確認需要詢問的情境在修改前失敗，且失敗原因正確。
- [x] 2.2 `_dispatch_triggers` 拆成收集與解決，以 `effect_order` 詢問回合玩家；M-099 + P-041 的情境通過。
- [x] 2.3 `_discard_slot`、`_detach_top` 改為合併成一件事；M-027 / M-028、M-097、M-009、M-092 對 P-013 的情境通過。
- [x] 2.4 `_suspend_snapshot` 加入 D5 的條件；測試涵蓋只有 1 種時不存、2 種時存，以及登記表中的卡都算在內。
- [x] 2.5 測試 NPC 與逾時代打能回答順序決策、保護的後果預告遇到順序決策時不出錯、干擾無效時一起還原。
- [x] 2.6 `MAX_TRIGGER_DEPTH` 改為 20，超過時拋出 `RuntimeError`（D6）。以測試用的誘發效果驗證：第 5 層以上照常解決（修改前失敗）、超過 20 層時報錯。
- [x] 2.7 量測含這些卡的自我對戰在修改前後的時間，結果寫進 design；明顯變慢時處理（結果見 D8）。

## 3. 畫面

- [x] 3.1 瀏覽器測試：順序對話框顯示兩張卡，選擇後接續解決；M-027 分離的動畫與行動記錄正常。新測試與相關的既有瀏覽器測試通過。

- [x] 3.2 順序決策附上誘發的事件，每個效果解決前發出 `trigger_resolving`（D10）；新測試在修改前失敗。
- [x] 3.3 前端顯示誘發原因與卡號；每個誘發效果聚焦一次，接著播它的動畫。瀏覽器測試驗證聚焦、擲硬幣、翻頁的先後。

## 4. 驗證與文件

- [x] 4.1 跑快速測試組、相關瀏覽器測試，以及含 M-009、M-028、M-097、M-099、P-013、P-019、P-041 的自我對戰（標 `slow`）；`openspec validate simultaneous-trigger-order --strict` 通過。
- [x] 4.2 Reconciliation：同步 delta spec；更新 `game-engine/design.md`（改寫「同時誘發的順序」與確認狀態、快照條件、深度上限）、`effect-tree/design.md`（`when`）、glossary 的「競合」（加上 `effect_order`）；檢查 capability map 是否需要更新。以 `openspec validate --specs` 與人工比對確認。
- [x] 4.3 todo.md：移除「同時誘發的順序」，新增「M-071 等引擎流程中的常駐效果與勝負後處理的順序」。

## Workflow follow-up

- 使用者確認後歸檔，提交並以 `--no-ff` 合併回 `dev`。
