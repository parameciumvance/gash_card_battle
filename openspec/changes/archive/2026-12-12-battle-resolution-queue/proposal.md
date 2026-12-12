## Why

魔力勝負之後要結束戰鬥，目前要靠各處自己走到出口：引擎函式各自呼叫 `_end_battle`，三個掛鉤（`on_win` 帶 `on_win_owns_damage`、`on_counter`、`on_lose`）的效果樹則要在每條分支的最後放一個「出口節點」。漏寫出口時不會報錯，戰鬥會直接卡住；目前只有 `on_lose` 有保險，而且只涵蓋同步返回的情況（todo「戰鬥效果的出口保險」）。另外，「ダメージをあたえたとき」的效果（`on_damage`）如果會停下來等選擇或擲幣（S-004、S-014、S-037、S-039、S-078、S-206），戰鬥會在效果解決前就結束，`battle_ended` 和「バトル後」的效果都排在選擇之前。

2026-12-12 battle-resolution-queue explore 時，使用者決定：勝負後的處理改成佇列，效果樹完成時由引擎接手；出口節點加明確的標記；拿掉 `on_win_owns_damage` 旗標；`on_damage` 等的效果解決完才結束戰鬥。

## What Changes

- **勝負後處理的佇列**：魔力勝負之後要解決的效果與傷害依序排進佇列，一步完成才進行下一步，佇列空了才結束戰鬥。
  - 攻擊方獲勝：`on_win`，再來是攻擊傷害（`on_win` 自己處理傷害時沒有這一步）。
  - 防禦方獲勝：攻擊失敗時的效果（`on_lose`）與【カウンター】；兩者都有時仍由回合玩家選順序（改為調換佇列）。
  - 戰鬥傷害處理完，被保護時的效果（`on_protected`）、「ダメージをあたえたとき」（`on_damage`）、以戰術防禦仍受傷的效果（`on_defense_damaged`）排到佇列最前面。
- **行為改變**：「ダメージをあたえたとき」等效果會停下來等選擇或擲幣時，戰鬥在效果解決完才結束（`battle_ended`、「バトル後」的效果、`DUR_BATTLE` 的清除都在效果之後）。
- **效果樹的完成回呼**：`run_effect` 可指定根節點完成時要呼叫的回呼（存成資料，停下時隨續體保存）；戰鬥的掛鉤以它通知佇列「這一步完成」。效果樹不必再自己寫出口。
- **`BattleExit` 節點**：開始戰鬥傷害的節點（`AttackBookDamage`、`CounterBookDamage`、`CounterDamageAttackingMamodo` 等）改成繼承 `BattleExit`；開始傷害時回傳 `False`（交給傷害流程，效果樹不會再完成），沒有對象時回傳 `True`。註冊時檢查只能用在勝負後的掛鉤，而且後面不能再有節點。
- **移除**：
  - `on_win_owns_damage` 旗標（改由「`on_win` 的效果樹含 `BattleExit`」推導）。
  - `EndBattleWithoutCounter`、`FinishAttackWithoutDamage` 節點（不再需要）。
  - `_run_on_lose` 的保險與 `lose_open`、`deferred_effect`。

## Capabilities

### New Capabilities

（無）

### Modified Capabilities

- `game-engine`：修改「戰鬥中的效果傷害」「攻擊失敗時的效果」的結束方式；新增「勝負後處理的佇列」（含「ダメージをあたえたとき」等效果解決完才結束戰鬥）。
- `effect-tree`：新增「效果樹的完成回呼」「戰鬥出口節點」；修改「戰術卡附加效果的效果樹入口」（拿掉 `on_win_owns_damage`）。

`card-effects` 的卡片行為不變，只改登記方式（17 張 `on_win`、8 張 `on_counter` 的寫法），不需要 delta spec；在 design 記下登記方式的變更。

## Impact

- **引擎**：`engine.py` 的 `_resolve_showdown`、`_resolve_defense_win`、`_finish_battle_damage`、`_end_battle`、預設的戰鬥傷害函式、`_effect_order_resolver`。
- **效果樹**：`effects/tree.py` 的 `run_effect`、`_ascend`、出口節點、`validate_tree`；`effects/registry.py` 的 `SpellRider`。
- **卡片登記**：`effects/cards/spells.py`（拿掉旗標與兩種節點）。
- **測試**：補佇列與 `on_damage` 停下時的結束時機、`validate_tree` 的檢查；既有的事件順序斷言可能要更新。
- **todo.md**：移除「戰鬥效果的出口保險」。
