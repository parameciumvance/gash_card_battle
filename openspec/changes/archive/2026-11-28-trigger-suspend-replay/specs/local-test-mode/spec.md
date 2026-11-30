## ADDED Requirements

### Requirement: 效果解決途中不能使用金手指
誘發效果停下等待決策期間(見 `game-engine`「誘發效果的中途決策」),`POST /api/rooms/{code}/debug-state` SHALL 以 409 拒絕(`debug_state.suspended`),不改動狀態、不發出 `cheat_applied`。回答之後會從指令開始前的快照重跑,這時的改動會被蓋掉,事件序號也會錯亂。

#### Scenario: 中止期間使用金手指
- **WHEN** 本機房中誘發效果正停下等玩家選擇,玩家送出金手指
- **THEN** 回應 409(`debug_state.suspended`),魔書與 MP 不變
