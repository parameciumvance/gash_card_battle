## Context

- 方向在 2026-12-12 battle-resolution-queue explore 時由使用者決定：採「效果樹完成回呼」（explore 的方向 B），佇列一起做，出口節點加明確標記（`BattleExit`），拿掉 `on_win_owns_damage` 旗標，`on_damage` 等的效果解決完才結束戰鬥。
- 引擎現況（season6-spells-advanced 之後）：
  - `_end_battle` 已是結束戰鬥的唯一入口；開頭的 `deferred_effect` 處理「攻擊失敗時的效果」與【カウンター】的延後。
  - 結束戰鬥的責任分散：引擎預設的戰鬥傷害函式（`attack_book_damage`、`counter_book_damage` 等）各自呼叫 `_end_battle` 或開始戰鬥傷害；戰鬥傷害處理完由 `_finish_battle_damage` 結束戰鬥。
  - `on_win`（帶 `on_win_owns_damage`，17 張）、`on_counter`（8 張）、`on_lose`（1 張）的效果樹必須每條分支都以出口節點結尾。出口節點開始傷害後仍回傳 `True`，直譯器把它當成完成。
  - `_finish_battle_damage` 執行 `on_damage` 後不看有沒有等待中的決定就 `_end_battle`。會停下的 `on_damage`：S-004、S-014、S-037（擲幣）、S-039、S-078、S-206（選擇）。
  - 勝負後的六個掛鉤（`on_win`、`on_counter`、`on_lose`、`on_damage`、`on_protected`、`on_defense_damaged`）全部以效果樹登記，沒有舊式函式。
  - 效果樹沒有「根節點完成」的通知：同步完成時 `run` 回傳 `True`，非同步完成時 `_ascend` 上溯到頂端就結束。

## Goals / Non-Goals

**Goals:**
- 勝負後的處理以佇列驅動，佇列空了才結束戰鬥；效果樹不必自己寫出口，漏寫也不會卡住。
- 「ダメージをあたえたとき」等效果會停下時，戰鬥在效果解決完才結束。
- 既有卡片的行為不變（`on_damage` 停下時的結束時機除外）。

**Non-Goals:**
- 一般化的「同時誘發的順序」（todo）：佇列只處理勝負後這一段；這次不改常駐誘發的解決順序。
- 傷害後回到效果樹（explore 的方向 C）：出口節點交出傷害後，效果樹不再續行。
- 「無魔力戰術的合計魔力計算機制」（todo）。

## Decisions

### D1 勝負後處理的佇列

- 佇列存在 `battle.data["steps"]`，每一步是純資料的 dict（`{"step": "on_win"}`、`{"step": "on_defense_damaged", "amount": n}` 等），快照與重跑照常可用。
- 驅動：
  - `_next_battle_step`：佇列空了就 `_end_battle`；否則取出最前面一步執行。
  - `_battle_step_done`：一步完成時呼叫，接著 `_next_battle_step`。遊戲已結束或戰鬥已不在時不做事。
- 一步完成的訊號只有兩種：
  1. 效果樹完成（D2 的回呼）。
  2. 交出去的戰鬥傷害處理完（`_finish_battle_damage`）。
- 魔力勝負後（`_resolve_showdown`）排入的步驟：

  | 結果 | 佇列 |
  |---|---|
  | 攻擊方獲勝（含 S-100「勝敗にかかわらず」） | `on_win`（有登記時）、`attack_damage`（`on_win` 含 `BattleExit` 或 `no_book_damage` 時沒有） |
  | 防禦方獲勝、攻擊沒被無效 | `on_lose`（有時）、`counter`（有【カウンター】且防禦沒被無效時）；兩者都有時先詢問回合玩家（`effect_order`），依選擇排列 |
  | 攻擊被無效 | `counter`（有時） |

  - `attack_damage`：原本的預設分支（負傷代替、`attack_book_damage`）。
  - `counter`：`_defense_win_effect`（`on_counter` 或 `counter_book_damage`）。
  - 傷害量為 0、沒有對象等不造成傷害的情況，直接 `_battle_step_done`。
- 戰鬥傷害處理完（`_finish_battle_damage`）：保護者棄掉等引擎內的處理照舊同步執行；`on_protected`、`on_damage`、`on_defense_damaged` 依原本的順序與條件排到佇列最前面，再 `_battle_step_done`。三種傷害原因（`battle_attack` / `battle_counter` / `battle_effect`）都這樣結束，只有 `battle_attack` 會排入這些效果。
- `_end_battle` 回到只負責收尾：拿掉 `deferred_effect` 與 `lose_open` 的處理，保留「遊戲已結束或戰鬥已不在時不做事」的判斷。
- `effect_order` 的選擇改為決定佇列順序；不再需要 `_resolve_lose_first`、`deferred_effect`。

### D2 效果樹的完成回呼

- `run_effect(game, batch, effect_id, ctx, done=None)`：`done` 是 `reg.CHOICE_RESOLVERS` 的鍵名（與傷害流程的 `after` 同一張表、同一個介面），存進 `ctx["done"]`，停下時隨續體保存。
- 觸發時機：根節點完成時呼叫一次。
  - 同步：`run_effect` 裡根節點 `run` 回傳 `True`。
  - 非同步：`_ascend` 上溯到頂端（`floor == 0` 且已越過根節點）。
  - Standby 觸發的脫離式子樹（`floor > 0`）不觸發。
- 回呼在 `_in_use` 結束、外層的效果編號還原之後才呼叫。
- 勝負後的六個掛鉤以 `done="battle_step_done"` 執行；rider 掛鉤的 handler 增加 `done` 參數傳給 `run_effect`。
- 理由：效果樹不必知道自己在戰鬥流程的哪個位置；「選完後才沒走到出口」的漏洞也一併補上，所以 `_run_on_lose` 的保險與 `lose_open` 可以拿掉。

### D3 `BattleExit` 節點

- 新基底類別 `BattleExit(Effect)`：開始戰鬥傷害、把這一步的完成交給傷害流程的節點。
- 繼承它的節點：`AttackBookDamage`、`CounterBookDamage`、`CounterDamageAttackingMamodo`、`DamageOpponentBookAndAllMamodo`、`DamageOwnBookWithThisSpell`、`DamageOwnSlotInBattle`、`InjureOpponentMamodoInstead`。
  - 盤點時以「呼叫的引擎函式或傷害原因」判斷：`DamageChosenOpponentMamodo`、`DamageOpponentBook`、`DamageOpponentMamodoWithPowerZero`、`DamageOpponentBookOutsideBattle` 的原因是 `effect`，不結束戰鬥，不是出口。
- 約定：開始傷害時回傳 `False`（效果樹不會再完成，`done` 不會觸發）；沒有對象、不造成傷害時回傳 `True`（由 `done` 接手）。
- `validate_tree` 檢查：
  - 只能出現在 `on_win`、`on_counter`、`on_lose`。
  - 後面不能再有兄弟節點（祖先 `Sequence` 中位於它之後的步驟），因為回傳 `False` 之後的節點會被略過。
- 刪除 `EndBattleWithoutCounter`、`FinishAttackWithoutDamage`：沒有傷害的分支改為 `Nothing` 或省略。

### D4 拿掉 `on_win_owns_damage`

- 改由「`on_win` 的效果樹含 `BattleExit`」推導（`reg.spell_rider` 登記時算好，存成 rider 的屬性或在引擎查詢）。
- 盤點（2026-12-12）：17 張帶旗標的卡中，14 張的效果樹含出口節點，推導結果一致。另外 3 張（S-146、S-179、S-189）只用 `FinishAttackWithoutDamage`，表示獲勝時沒有魔書傷害，改為 `no_book_damage=True`；它們的印刷傷害欄為空，與 S-019 等既有的 `no_book_damage` 卡寫法相同。
- 實作時以測試逐張比對推導結果與現在的旗標。

### D5 卡片登記的變更（card-effects，行為不變）

- `on_counter`：S-109 的 `otherwise`、S-157 / S-181 的 `otherwise` 拿掉；S-149、S-180、S-189、S-220 的 `Sequence` 拿掉最後的 `EndBattleWithoutCounter`。
- `on_win`：Ex-092、S-069、S-118、S-198 的 `FinishAttackWithoutDamage` 分支改為省略；S-146、S-179、S-189 見 D4。
- 拿掉所有 `on_win_owns_damage=True`。

### D6 行為改變：`on_damage` 等停下時的結束時機

- 原本：S-039、S-078、S-206 的選擇與 S-004、S-014、S-037 的擲幣在 `battle_ended` 之後才進行，「バトル後」的效果、`DUR_BATTLE` 的清除也在那之前。
- 改為：效果解決完才結束戰鬥（規則書第 47 頁：效果解決完才進入下一步）。使用者同意（2026-12-12）。
- 這幾張的效果都延續到戰鬥之後，最終結果不變；改變的是事件順序與選擇時的戰鬥狀態（例如選擇時 `battle` 還在，畫面仍是戰鬥中）。

## Risks / Trade-offs

- **出口節點的回傳值是隱含約定**：忘了在開始傷害時回傳 `False`，`done` 會在傷害還沒處理完時觸發，造成重複推進。以 `BattleExit` 基底類別集中處理，並在測試中對每個出口節點檢查「開始傷害時效果樹沒有完成」。
- **事件順序改變**：既有測試若斷言 `battle_ended` 在 `on_damage` 的選擇之前，要依 D6 更新；前端在戰鬥中顯示選擇對話框要確認正常（相關瀏覽器測試）。
- **NPC**：NPC 在戰鬥中遇到 `on_damage` 的選擇，原本是戰鬥結束後才選；要確認候選指令與模擬（`clone` + `try_submit`）照常運作，跑相關的自我對戰。
- **快照重跑**：佇列與 `ctx["done"]` 都是純資料；`copy.deepcopy` 照常可用。
