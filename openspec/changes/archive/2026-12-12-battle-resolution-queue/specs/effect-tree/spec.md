## ADDED Requirements

### Requirement: 效果樹的完成回呼
`run_effect` SHALL 可指定效果樹完成時的回呼(`done`,`reg.CHOICE_RESOLVERS` 的鍵名)。回呼 SHALL 在根節點完成時恰好呼叫一次:同步完成時在 `run_effect` 返回前,非同步完成時在上溯越過根節點時;Standby 觸發的脫離式子樹完成時 MUST NOT 呼叫。回呼的名稱 SHALL 隨續體保存,停下後恢復也照常呼叫。效果樹在戰鬥出口節點交給傷害流程時不算完成,MUST NOT 呼叫回呼。

#### Scenario: 同步完成
- **WHEN** 以 `done` 執行 `Sequence(A, B)`,A、B 都同步完成
- **THEN** B 完成後呼叫回呼一次

#### Scenario: 停下後完成
- **WHEN** 以 `done` 執行 `Sequence(Choose(…, then=A), B)`,`Choose` 停下,玩家回應
- **THEN** 回應前不呼叫回呼;A、B 完成後呼叫一次

#### Scenario: 交給傷害流程
- **WHEN** 以 `done` 執行的效果樹走到 `AttackBookDamage` 並開始傷害
- **THEN** 不呼叫回呼;傷害處理完由傷害流程接著處理

### Requirement: 戰鬥出口節點
開始戰鬥傷害、把勝負後這一步的完成交給傷害流程的節點 SHALL 繼承 `BattleExit`:開始傷害時回傳 `False`(效果樹不再續行、不算完成),沒有對象或不造成傷害時回傳 `True`。註冊時 SHALL 檢查:`BattleExit` 只能用在 `on_win`、`on_counter`、`on_lose`;祖先 `Sequence` 中位於它之後 MUST NOT 有其他步驟。違反時註冊失敗。

#### Scenario: 出口之後還有節點
- **WHEN** 登記 `on_counter=Sequence(CounterBookDamage(), ReduceOpponentMp(amount=1))`
- **THEN** 註冊失敗

#### Scenario: 出口用在其他掛鉤
- **WHEN** 登記 `on_damage=AttackBookDamage()`
- **THEN** 註冊失敗

#### Scenario: 沒有出口的分支
- **WHEN** `on_counter=Coin(…, then=CounterBookDamage())` 擲出反面
- **THEN** 效果樹完成,勝負後的處理繼續進行(沒有其他效果時戰鬥結束)

## MODIFIED Requirements

### Requirement: 戰術卡附加效果的效果樹入口
系統 SHALL 提供下列戰術卡附加效果的效果樹註冊入口,並沿用既有引擎入口與檢查:`reg.spell_rider(number, on_damage=<樹>)`(`rider.on_damage`)、`reg.spell_rider(number, on_declare=<樹>)`(`rider.on_declare`,`ctx` 含 `side`)、`reg.spell_rider(number, on_win=<樹>)`(`rider.on_win`,攻方獲勝時)、`reg.spell_rider(number, on_defense_damaged=<樹>)`(`rider.on_defense_damaged`,`ctx["player"]` 為防禦方、`ctx` 含 `amount`)。重複註冊以 `(卡號, 掛鉤)` 判定。`on_win` 的效果樹含戰鬥出口節點(`BattleExit`)時,SHALL 視為由效果樹處理攻擊的傷害,引擎 MUST NOT 再造成預設的魔書傷害;不需另外登記旗標。

#### Scenario: 宣告時效果僅防禦方生效
- **WHEN** 以 `When(SideIs("defense"), Coin(…))` 註冊的 `on_declare` 效果,以 `side="attack"` 執行
- **THEN** 不擲幣、無任何效果;以 `side="defense"` 執行時才擲幣(S-021 / S-025 為防禦專用戰術卡,引擎只會以防禦側呼叫)

#### Scenario: 傷害後效果的擁有者
- **WHEN** S-004 以 `rider.on_damage` 註冊並造成傷害
- **THEN** 效果的 `ctx["player"]` 為造成傷害的一方,禁戰術對象為其對手

#### Scenario: 防禦方被造成傷害時取得傷害量
- **WHEN** 防禦方以 S-056 防禦,魔力勝負落敗且魔書受到 N 點傷害
- **THEN** `on_defense_damaged` 效果的 `ctx["player"]` 為防禦方、`ctx["amount"]` 為 N,防禦方 MP 增加 2×N

#### Scenario: 獲勝時的效果處理傷害
- **WHEN** S-070 的 `on_win` 依宣告時的選擇走到 `InjureOpponentMamodoInstead`
- **THEN** 只對選定的魔物造成傷害,不再對魔書造成預設的傷害
