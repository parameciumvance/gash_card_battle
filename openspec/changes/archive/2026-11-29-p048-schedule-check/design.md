# Design

## Context

- `engine.own_mamodo_discard_blocked(game, player)` 判斷 P-048 是否作用(對手場上有未被擋下的 P-048)。現有檢查點見 game-engine/design.md(啟動效果的費用、干擾 `discard_self`、擲幣改正面、1 個行動、`DiscardChosenMamodo`、`DiscardOwnMamodoByNumber`、`end_phase_discard`、W 魔物放出)。
- 排定之後才棄牌的效果:
  - **Ex-021**:`Choose(OwnMamodo(keep_field=True)) → ScheduleEndPhaseDiscardSlot`;
  - **E-042**:`ScheduleEndPhaseDiscardExceptKept`;
  - 兩者都建立 `end_phase_discard` 待命,`_resolve_end_phase_effect` 在解決時以 P-048 跳過自己的魔物。
  - **M-047**:`reg.rule_on_play(ScheduleDetachSelf())` 建立 `scheduled_detach` 修正,解決時不檢查 P-048。
- 「不能讓場上變成 0 體」已在使用時判斷(`OwnMamodo(keep_field=True)`),待命解決時不再判斷,本來就符合這次的標準。
- **M-047 的放出途徑**:只能疊放(`reg.stack_on(family="ガッシュ・ベル")`)。1 個行動走 `play_block` → `stack_base`;效果從魔書疊放的各節點(`DeployableMamodoInOwnBook` 等)都以 `stack_base` 找底。
- **石版回復**:`_ask_stone_recovery` 以 `can_discard=len(slots) >= 2` 建選項,前端依 `can_discard` 停用捨棄;`_stone_recovery_resolver` 驗證 0 體時以 `choose.invalid` 拒絕。

## Goals / Non-Goals

**Goals:**

- P-048 對排定棄牌的判斷移到使用 / 放出時;石版回復的捨棄受 P-048 限制。

**Non-Goals:**

- 「不能讓場上變成 0 體」的判斷時點不變(已經是使用時)。
- 不改 M-047 定時離場對「使えない」與「捨て札にならない」的既有處理。

## Decisions

### 1. 排定棄牌的卡以登記表標示

- 新增 `reg.SCHEDULES_OWN_DISCARD: set[str]` 與 `reg.schedules_own_discard(number)`,登記 M-047(放出時排定棄掉自己)。
- 新的 helper `engine.schedule_own_discard_blocked(game, player, number)` = `number in reg.SCHEDULES_OWN_DISCARD and own_mamodo_discard_blocked(game, player)`。
- **替代方案**:以 `number in reg.RULE_ON_PLAY` 判斷。未採用:放出時的規則不一定是棄牌,用明確的登記比較不會誤判之後的新卡。

### 2. M-047:在 `stack_base` 擋下,`play_block` 給專用錯誤碼

- `play_block`:疊放型魔物在找底之前先檢查 `schedule_own_discard_blocked`,回傳 `own_discard_blocked`。和 W 魔物放出被 P-048 擋下用同一個錯誤碼。
- `stack_base`:`schedule_own_discard_blocked` 時回傳 None。效果從魔書疊放的所有途徑都經過它,不用逐一修改節點,M-047 自然不是候選。
- **替代方案**:逐一修改各個放出節點。未採用:途徑多(tree.py 有 6 處以上用到 `stack_base`),容易漏掉,之後新增的途徑也要記得加。

### 3. Ex-021 / E-042:使用條件節點

- 新條件節點 `OwnDiscardAllowed(min_own: int = 1)`:P-048 沒有作用,或自己場上魔物少於 `min_own` 體時成立。
  - Ex-021:`when=All(OwnDiscardAllowed(), HasOptions(OwnMamodo(keep_field=True)))`。
  - E-042:`when=OwnDiscardAllowed(min_own=2)`。自己只有 1 體時不會選到自己的魔物,可以使用。
  - 條件不成立時沿用事件卡的 `event.condition`,和 E-019 在 P-048 作用中的錯誤碼一致。
- **替代方案**:Ex-021 改用 `OwnMamodo(discard=True)`。未採用:`discard=True` 會把石版状態的魔物加進候選,改變了 Ex-021 的選擇範圍。
- E-042 數的是自己場上全部的魔物,和 `ScheduleEndPhaseDiscardExceptKept` 排定的範圍一致。

### 4. 結束階段不再檢查 P-048

- `end_phase_discard` 移除 `player == obj.owner and own_mamodo_discard_blocked(...)` 的跳過。
- 這樣 E-042 / Ex-021 使用後才出場的 P-048 不擋。至於使用時 P-048 已經作用的情況,已由決定 3 擋在使用時,所以這個跳過條件不會再有作用。

### 5. 石版回復

- `_ask_stone_recovery`:`can_discard = len(slots) >= 2 and not own_mamodo_discard_blocked(game, player)`。前端已依 `can_discard` 停用捨棄,不用改。
- `_stone_recovery_resolver`:有捨棄且 P-048 作用時,以 `choose.invalid` 拒絕(訊息「對手的效果使你不能棄掉自己場上的魔物」)並保留決策。
  - 沿用 `choose.invalid`,和同一個 resolver 的 0 體、MP 不足一致:決策的拒絕都用這個碼,前端也不會送出被停用的選項。
- 判斷時點是解決石版回復的當下。結束階段效果由回合玩家排序,P-048 若在那之前離場,就可以捨棄。
- NPC 的 `_stone_recovery_choices` 不選捨棄,不用改。

### 6. 前端

- 補 `error.play.own_discard_blocked`(四種語言;簡中由 `tools/build_zh_cn.py` 產生)。手牌 / 魔書的放出提示以 `error.play.${play_block}` 顯示原因,W 魔物與 M-047 都會用到。

## Risks / Trade-offs

- [P-048 在 M-047 放出的同一個效果中出場的順序問題] → 判斷在放出的當下,依當時場面;沒有同時放出兩張卡的效果,不另外處理。
- [`stack_base` 被用於非放出的判斷(如 M-047 之外的疊放候選)] → 只影響登記在 `SCHEDULES_OWN_DISCARD` 的卡,目前只有 M-047。
- [既有 Inferred 解讀被推翻] → card-effects/design.md 的 P-048 項改寫,標 `Confirmed`(使用者 2026-11-29)。
