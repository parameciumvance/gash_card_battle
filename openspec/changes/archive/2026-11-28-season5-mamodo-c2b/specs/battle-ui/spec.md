## ADDED Requirements

### Requirement: MP 增加被替代的紀錄
戰鬥紀錄 SHALL 顯示 `mp_gain_replaced`:哪張卡把誰的 MP 增加改給誰、增加多少。四種語言都有對應文字。

#### Scenario: M-089 替代
- **WHEN** 對手的 MP +2 被玩家的 M-089 替代
- **THEN** 戰鬥紀錄顯示「對手的 MP 增加 2 被「M-089」改成玩家增加」之類的文字
