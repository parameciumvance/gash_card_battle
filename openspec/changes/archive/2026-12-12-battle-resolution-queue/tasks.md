## 1. 測試(先寫並確認失敗)

- [x] 1.1 `on_damage` 停下時的結束時機(D6):S-039 / S-078 / S-206 的選擇與 S-004 / S-014 / S-037 的擲幣在 `battle_ended` 之前;確認修改前失敗。
- [x] 1.2 效果樹的完成回呼(D2):同步完成、`Choose` 停下後完成、Standby 子樹不觸發、走到出口節點不觸發。
- [x] 1.3 `validate_tree`(D3):出口節點後面還有步驟、用在 `on_win` / `on_counter` / `on_lose` 以外的掛鉤,註冊失敗。
- [x] 1.4 佇列(D1):S-146 / S-179 / S-189 獲勝時沒有魔書傷害、S-109 反面時直接結束、`on_win` 不含出口的卡照常有預設傷害;推導的「`on_win` 處理傷害」與原本的 `on_win_owns_damage` 逐張一致(D4,先在旗標還在時寫)。

## 2. 實作

- [x] 2.1 效果樹:`run_effect` 的 `done`、`_ascend` 越過根節點時呼叫;rider 掛鉤的 handler 傳 `done`。
- [x] 2.2 `BattleExit` 基底類別與 7 個出口節點的回傳值;`validate_tree` 的兩項檢查。
- [x] 2.3 引擎:`battle.data["steps"]`、`_next_battle_step` / `_battle_step_done`;`_resolve_showdown`、`_resolve_defense_win`、`_effect_order_resolver`、`_finish_battle_damage`、預設戰鬥傷害函式改走佇列;`_end_battle` 拿掉 `deferred_effect` / `lose_open`;刪除 `_run_on_lose` 的保險、`_resolve_lose_first`。
- [x] 2.4 拿掉 `on_win_owns_damage`(registry 與 17 張登記),改由效果樹推導;S-146 / S-179 / S-189 改 `no_book_damage=True`。
- [x] 2.5 刪除 `EndBattleWithoutCounter`、`FinishAttackWithoutDamage`,更新 D5 列的卡片登記。

## 3. 驗證與文件

- [x] 3.1 快速測試組;相關瀏覽器測試(戰鬥中的選擇對話框、`effect_order`、S-039 等);第 1、5、6 賽季含這些卡的自我對戰;`openspec validate battle-resolution-queue --strict`。
- [x] 3.2 Reconciliation:`game-engine/design.md`(戰鬥流程、佇列、移除保險與 `deferred_effect` 的段落)、`effect-tree/design.md`(完成回呼、`BattleExit`)、`card-effects/design.md`(登記方式:旗標推導、沒有出口的分支);必要時更新 capability map。
- [x] 3.3 todo.md:移除「戰鬥效果的出口保險」。
- [x] 3.4 使用者確認(2026-12-12 歸檔合併)。
