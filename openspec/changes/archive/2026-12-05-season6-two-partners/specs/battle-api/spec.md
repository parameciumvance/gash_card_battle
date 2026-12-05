## MODIFIED Requirements

### Requirement: 效果的使用可否快照
持有者本人視角的快照中,場上魔物槽 SHALL 附上 `ability_block`(頂層魔物的啟動效果)與 `partners` 每項的 `ability_block`,玩家 SHALL 附上 `borrowed_block`(本回合借用的搭檔效果):目前不能使用時為原因代碼,可以使用或沒有該效果時為 null。代碼依指令的檢查順序取第一個:`partner_restricted`(搭檔效果失效)、`mamodo_locked` / `mamodo_restricted`(魔物效果被封鎖)、`timing_battle`(只能戰鬥中)、`timing_nonbattle`(只能非戰鬥中)、`own_turn`(只能自己的回合)、`used`(本回合已使用)、`per_game`(一場限 1 次已使用)、`mp`(MP 不足)、`condition`(使用條件不成立)。判斷 MUST 與 `use_field_ability` / `use_borrowed_effect` 指令相同,不含行動權(是否輪到該玩家、是否在等決策)。對手與觀戰視角 MUST NOT 含這些欄位。

#### Scenario: 只能戰鬥中的效果
- **WHEN** 非戰鬥中,自己場上的魔物有只能在戰鬥中使用的效果
- **THEN** 自己視角該槽的 `ability_block` 為 `timing_battle`;對手視角沒有這個欄位

#### Scenario: 使用條件不成立
- **WHEN** 自己場上有 M-030,魔書沒有翻開到最後一頁
- **THEN** 該槽的 `ability_block` 為 `condition`

#### Scenario: 可以使用
- **WHEN** 效果的時機、次數、MP 與條件都符合
- **THEN** `ability_block` 為 null,即使現在輪到對手行動

## ADDED Requirements

### Requirement: 魔物槽的搭檔清單
狀態快照中每個魔物槽 SHALL 以 `partners` 清單列出裝著的搭檔,依裝上的順序;每項含 `card`、`owner`(借來的搭檔(M-058)的持有者,自己的為 null)與該張的效果資訊 `ability`、`ability_used`、`action_discard`(與頂層魔物的同名欄位相同,公開),持有者本人視角另含 `ability_block`。沒有搭檔時為空清單。魔物槽 MUST NOT 再有單一搭檔的欄位(`partner`、`partner_owner`、`partner_ability` 等)。

指定場上搭檔的指令(`use_field_ability` 的 `zone: "partner"` 等)SHALL 以 `card` 指出是哪一張;魔物槽只有 1 張搭檔時可省略。有 2 張而沒有指定、或指定的卡不在該魔物槽時 MUST 拒絕。

#### Scenario: 兩張搭檔的快照
- **WHEN** M-131 裝著 P-008 與 P-009,持有者查詢狀態
- **THEN** 該魔物槽的 `partners` 依序為 P-008、P-009,各自帶 `ability_block`;對手的視角有 `card`、`owner` 與 `ability_used`,沒有 `ability_block`

#### Scenario: 沒有指定是哪一張
- **WHEN** M-131 裝著兩張搭檔,玩家送出 `zone: "partner"` 的 `use_field_ability` 而沒有 `card`
- **THEN** 指令被拒絕,局面不變
