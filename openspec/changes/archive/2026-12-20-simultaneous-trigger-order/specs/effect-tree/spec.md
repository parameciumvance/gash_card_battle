# Spec Delta

## MODIFIED Requirements

### Requirement: 魔物與搭檔卡的效果樹入口
魔物 / 搭檔卡 SHALL 有下列效果樹入口:`reg.activated(number, mode=…, mp_cost=…, timing=…, per_game=…, condition=…, effect=<樹>)`(費用、時機、次數限制與使用條件照舊由引擎檢查)、`reg.on_play` / `reg.on_discard` / `reg.start_phase(number, effect=<樹>)`、`reg.trigger(number, event_type, when=<條件>, effect=<樹>)`;這些入口的 `ctx` MUST 含該卡所在魔物的 UID `self_slot`,觸發器另含觸發事件 `event`。觸發器的 `when` MUST 提供,表示事件是否使該卡誘發;不成立時 MUST NOT 執行效果樹,也不列入同時誘發的排序。

#### Scenario: 啟動型效果以效果樹註冊
- **WHEN** M-001 以 `reg.activated("M-001", mode="mp", mp_cost=1, timing="battle", condition=OwnSideInBattle("attack"), effect=AddPower(…, target=Ref("self_slot")))` 註冊,玩家在攻擊的戰鬥中使用
- **THEN** 引擎照舊檢查時機、MP、使用條件並扣費,效果樹以 `self_slot` 找到 M-001 所在魔物並加魔力;在防守的戰鬥中使用時以 `ability.condition` 拒絕

#### Scenario: 啟動型效果註冊參數錯誤不留痕跡
- **WHEN** `reg.activated` 傳入不存在的參數名並附效果樹
- **THEN** 註冊時拋出錯誤,`ACTIVATED`、`TREE_HOOKS`、`EFFECTS` 皆不變

#### Scenario: 觸發器沒有誘發條件
- **WHEN** 以 `reg.trigger` 註冊效果樹但沒有提供 `when`
- **THEN** 註冊時拋出錯誤,`TRIGGERS`、`TREE_HOOKS`、`EFFECTS` 皆不變

#### Scenario: 誘發條件不成立
- **WHEN** P-013 在場,它的持有者自己的魔物卡入墓
- **THEN** P-013 的效果樹不執行
