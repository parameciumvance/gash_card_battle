## Context

- S-033 原本對使用當時可被選的對手魔物各加一筆 `power` modifier。season5-mamodo-c1b 新增了對手玩家層級的 `power_all`(《見はり》)。

## Decisions

- 改用 `power_all`,`data["selects"]=True`:效果文寫了「選び」,`power_breakdown` 計算時排除當下石版状態或選不到(`unselectable_by`,以效果擁有者為選擇者)的魔物;選不到的狀態解除後就適用。《見はり》沒有「選ぶ」,不排除(同 S-121 的「沒寫選ぶ的效果不受影響」)。
- 減魔力不是 Ex-070 的「提升魔力」(`POWER_UP_MODIFIERS` 的 `power_all` 只算正值)。

## Risks / Trade-offs

- 原本的測試檢查每隻魔物各一筆 modifier(內部結構),改為檢查可觀察的魔力與一筆玩家層級的持續效果。
