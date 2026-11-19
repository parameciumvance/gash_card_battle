# Spec Delta

## ADDED Requirements

### Requirement: 棄掉自己魔物的效果與場上 0 體
依 `game-engine`「不能自己讓場上變成 0 體」:

- E-019「自分の場の魔物1体を選び、捨て札にする」、Ex-021「自分の魔物1体を選ぶ」:自己場上只有 1 體魔物時 MUST NOT 能選它;沒有可選的魔物時 MUST NOT 能使用(`event.condition`)。Ex-021 使用時有 2 體以上、結束階段選定的魔物成了唯一的魔物時,SHALL 照樣棄掉。
- 以「このカードを捨て札にする→」為代價的魔物效果(啟動效果 M-033、M-059、M-060、M-061、M-064、M-067、M-080《バトル乱入》;干擾 M-032、M-080《乱入》;擲幣改正面 M-034):該魔物是自己場上唯一的魔物、且棄掉後不會留下下層的卡時,MUST NOT 能使用(啟動效果 `ability.last_mamodo`,UI 停用並附原因;干擾與擲幣改正面不列為可用)。

#### Scenario: E-019 只剩 1 體
- **WHEN** 玩家場上只有 1 體魔物,使用 E-019
- **THEN** 被拒絕(`event.condition`)

#### Scenario: E-019 有 2 體
- **WHEN** 玩家場上有 2 體魔物,使用 E-019
- **THEN** 兩體都是候選,選定的魔物被棄掉

#### Scenario: 自棄的魔物效果
- **WHEN** 玩家場上只有 M-033,使用《嘲笑》
- **THEN** 被拒絕(`ability.last_mamodo`);場上有其他魔物時可以使用
