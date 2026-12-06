## ADDED Requirements

### Requirement: 魔物效果攻擊清單
狀態快照的每個魔物槽 SHALL 以 `mamodo_attacks` 清單列出它目前的全部魔物效果攻擊(公開),每項含 `ability`(宣告時指定用的識別)、`source`(魔物本身的為魔物卡號,賦予的為來源卡號)、`mp_cost`、`power`、`damage`、`per_turn` 與 `used`(不能用的原因代碼,可用時為 false)。魔物槽 MUST NOT 再有單一的 `mamodo_attack` / `mamodo_attack_used`。`declare_attack`(`mode: "mamodo"`)SHALL 接受選填的 `ability`。以效果賦予的攻擊宣告時,`battle_in` 與 `battle_in_check` / `battle_started` 事件 SHALL 帶 `granted_by`(賦予的卡號),戰鬥的 `attack_granted_by` 同值,魔力明細的固定魔力來源為那張卡;魔物本身的攻擊沒有這些欄位(戰鬥為 null)。

#### Scenario: 兩個賦予的攻擊
- **WHEN** 玩家的ガンツ同時有 S-207 與 S-208 賦予的攻擊,以 S-207 的攻擊過
- **THEN** 該魔物槽的 `mamodo_attacks` 有兩項,`source` 分別為 S-207、S-208;S-207 那項的 `used` 為 `turn`,另一項為 false

#### Scenario: 賦予的攻擊帶來源卡
- **WHEN** 玩家以ガンツ用 S-207 賦予的攻擊宣告並進入戰鬥
- **THEN** `battle_in.granted_by` 與戰鬥的 `attack_granted_by` 為 S-207,攻方明細的固定魔力來源為 S-207
