# Tasks

## 1. 引擎

- [x] 1.1 新增 `tests/test_attack_lost_order.py`，涵蓋「攻擊失敗時的效果」的每個新情境與非法選擇（`choose.invalid`）；現有卡組不出來的情境（三個同時、M-071 配 S-100）直接設定戰鬥狀態；確認要詢問的情境在修改前失敗，且原因正確。
- [x] 1.2 「ダメージをあたえたとき」與 P-013 的既有順序補上測試（修改前就應通過）。
- [x] 1.3 依 D1 改為佇列中的「選下一個」步驟，M-071 改為步驟 `attack_lost_mp`；1.1 通過，S-185 與 M-071 的既有測試不改斷言就通過。
- [x] 1.4 決策附上 `showdown` 原因，依 D2 發出 `trigger_resolving`；測試驗證事件順序。
- [x] 1.5 測試 NPC 與逾時代打能回答含 M-071 的順序。

## 2. 畫面

- [x] 2.1 瀏覽器測試：對話框顯示原因與三個附卡號的選項；M-071 只聚焦一次。新測試與既有的順序、聚焦、戰鬥舞台測試通過。

## 3. 驗證與文件

- [x] 3.1 跑快速測試組與相關瀏覽器測試；`openspec validate attack-lost-effect-order --strict` 通過。
- [x] 3.2 Reconciliation（指南 §13）：同步 delta spec；更新 `game-engine/design.md`（M-071 的處理時點、`on_lose`、勝負後處理的佇列，並加入 D3 的行為決定），刪除「一般化的同時誘發的順序仍是 todo」；檢查 `card-effects/design.md` 的 M-071 與 capability map。以 `openspec validate --specs` 確認。
- [x] 3.3 todo.md 移除「引擎流程中的常駐效果也由回合玩家排序」。

## Workflow follow-up

- 使用者確認後歸檔，提交並以 `--no-ff` 合併回 `dev`。
