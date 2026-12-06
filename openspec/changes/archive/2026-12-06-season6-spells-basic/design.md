## Context

- 2026-12-06 explore 時,把第 6 賽季的 38 張戰術逐字對照最相近的已實作卡。也讀了 atwiki 各卡頁:都沒有 FAQ 區,只有解說,解說裡的規則判斷已引用在下面。
- 依需要的機制分兩批。這批 24 張幾乎都能沿用既有機制;其餘 14 張(S-181、S-185、S-187〜S-189、S-191、S-195、S-197、S-198、S-210、S-218、S-219、PR-023 / PR-024)留給 season6-spells-advanced。
- 引擎現況:
  - 香草戰術與「防禦獲勝時無效」為資料驅動。
  - 附加效果以 `reg.spell_rider` 的 `on_declare` / `on_damage` / `on_counter` 等登記。
  - 戰術自身的每回合次數用 `reg.spell_self_use_limit`(PR-026 已建立,註解已預留 S-210 / S-216)。

## Goals / Non-Goals

**Goals:** 24 張戰術開放;每張非香草卡至少一個依效果文寫的行為測試。

**Non-Goals:**
- season6-spells-advanced 的 14 張:解讀已由使用者確認,記在 todo.md,下一批實作。
- S-211〜S-214 屬於 season6-victoream。

## Decisions

### D1 沿用的登記

| 卡 | 登記 |
|---|---|
| S-182、S-186 | 不登記(同 Ex-018 / S-147 的資料驅動) |
| S-184、S-217 | 同 S-060:`When(SideIs("attack"), Coin(1, HeadsAtLeast(1), DisableProtection()))`。兩張都是攻防兩用,只在攻擊時擲 |
| S-205 | 同 S-111(只有攻擊圖示) |
| S-194 | 同 S-082 |
| S-196 | 同 S-108(只有攻擊圖示) |
| S-201 | 同 S-046 |
| S-202 | 同 S-007 |
| S-180 | 同 S-149,`ReduceOpponentMp(amount=3)` |
| S-183 | `extra_cost=(1, 2, 0, 1)`;防禦時不詢問(D5) |
| S-190 | `When(SideIs("attack"), Coin(2, Always(), IncreaseThisSpellDamagePerHeads(1)))`;印刷傷害 1 再加正面數 |
| S-203 | 同 S-137,`Coin(3, …, per_head=2)`;印刷傷害為空,以 0 為底 |
| S-216 | `reg.spell_self_use_limit("S-216", value=FixedUses(uses=2))`(新的值類別,與 `UsesWhileOwnFieldHas` 並列);攻擊與防禦都算 |
| S-220 | `counter=True, on_counter=Sequence(RestrictOpponent(NO_ATTACK, DUR_TURN), EndBattleWithoutCounter())` |
| S-199 | `on_damage=DiscardAllOpponentPartners()`(D2) |
| S-206 | 比照 E-017:`RevealOpponentBook()` 後,有事件卡時 `Choose(OpponentBookCards("event"), auto_single=False, then=DiscardFromOpponentBook())`,沒有時 `AwaitBookReviewEnd()`;不付 MP |
| S-204 | `on_declare=Coin(1, HeadsAtLeast(1), Choose(EffectOptions(power / damage), bind="boost", prompt="pick_effect", then=by_choice(...)))`;攻防都擲;damage 選項的條件為 `DamageCounts()`(D5),防禦時只剩 power、自動使用 |
| S-221 | `Choose(EffectOptions((heal, OwnInjuredMamodo()), (mp, None)), bind="first")` 之後依選擇的順序執行兩個效果:先回復時,選負傷魔物後 MP +3;先加 MP 時,MP +3 後,有負傷魔物才選。只剩 MP 一個選項時自動 |

### D2 新節點

- `DiscardAllOpponentPartners`:依場上順序棄掉對手全部的搭檔卡;`partner_discard_guarded`(M-049 等)為真的不棄,改發 `discard_prevented`。這是 S-199,語意化命名。
- 不新增其他引擎機制。S-221 不用 `UseAllInChosenOrder`,因為它要求子效果同步完成,而 S-221 的回復要選對象。改用 E-060 的選擇結構,但沒有「不使用」:效果文是「両方を」。

### D3 前端:追加費用的文字

- `choiceLabel` 的 `extra_cost` 改成只列出非 0 的部分:
  - 兩者都有時沿用 `choice.extra_cost`。
  - 只有魔力時用新鍵 `choice.extra_cost_power`。
  - 只有傷害時用新鍵 `choice.extra_cost_damage`。
- 受影響的既有卡:S-097 不再顯示「傷害 +0」,S-152 不再顯示「傷害 +0」。
- S-204 的選項標籤:沿用既有的 `damage_plus_one`「傷害 +1」,新增 `power_plus_2000`「魔力 +2000」,四種語言。

### D4 解讀(`Inferred`;理由在 explore 時已向使用者說明)

1. **S-204 攻防都擲幣**:魔力在防禦也有意義(同 S-154)。攻擊時擲出正面,選擇是必須的,效果文是「使う」,不是「使える」;防禦時依 D5。
2. **S-221**:
   - 沒有負傷魔物時仍可使用,只得到 MP +3(比照 Ex-093:選項規格選不到時省略該效果)。
   - 兩個效果都可用時,讓玩家選順序,因為效果文是「好きな順」。
3. **S-220**:限制的是本回合的對手(也就是回合玩家)再攻擊,戰術與魔物效果的攻擊都算(同 E-039 的 NO_ATTACK)。atwiki 解說寫到格鬥效果與連續攻擊對策,與此一致。
4. **S-206**:對手魔書沒有事件卡時,仍檢視魔書(效果文先寫「魔本を見て」),同 E-017。
5. **S-199**:「すべてを選び」不讓玩家挑。不會被對手效果棄掉的搭檔留下(同 S-039 的 M-049 處理)。
6. **S-183**:防禦時不詢問追加費用(D5)。

### D5 非反擊防禦不提供增加傷害的選項(使用者決定,2026-12-06)

- 使用者比較既有防禦戰術的擲幣與追加費用寫法後決定:戰術用於防禦、沒有【カウンター】時,自動移除「只增加這張戰術傷害」的選項。
- **追加費用**:`_ask_extra_cost` 在防禦、rider 沒有 `counter` 時,每份追加的傷害視為 0;魔力也是 0 時不詢問(S-183)。同時有魔力的只列出魔力。既有卡中 S-067 只能攻擊、S-097 / S-152 沒有傷害,不受影響。
- **效果選項**:新條件 `DamageCounts()`(攻擊,或防禦且 rider 為 `counter`)作為 `EffectOptions` 的 requires;S-204 的「傷害 +1」用它。只剩一個選項時 `Choose` 自動使用,不建立決策。
- 不改既有的擲幣卡:S-154 / S-160 的擲幣沒有選擇,防禦時照擲、傷害部分沒有作用。

## 下一批(season6-spells-advanced)已確認的解讀

使用者 2026-12-06 確認照 explore 的建議:

- S-185「自分の『フェイン』」照名字判定(不一定是使用者;atwiki:ザバス使用時フェイン不受傷),多隻時自己選 1 隻,沒有就沒有效果;這份傷害可用自己其他魔物保護
- S-191 0 次正面:只在攻擊獲勝時,自己魔書受這張戰術的傷害(含加成),可用自己魔物保護
- S-189 宣告時由使用者選對手 1 隻(反擊版由防禦方於宣告時選);對手沒有魔物時不能宣告;只有實際棄掉對手魔物、而且使用者是キッド時才棄キッド
- S-188 只在攻擊時於宣告時選 1 隻,防禦時不選;對手沒有魔物時不能用來攻擊
- S-187 宣告時擲幣,反面再選;反面但對手沒有魔物時沒有傷害,宣告仍合法
- S-181 在「効果の使用」最後依當下傷害(含加成)判斷 ≥2(比照 Ex-063);對攻擊魔物的傷害可保護;不是魔物發動的攻擊只無效
- S-197 防禦:不論勝敗,魔力勝負時以最後的合計魔力判斷 ≤7500(比照 Ex-086),只限這場戰鬥
- S-195 開始階段的スタンバイ,對手下一回合開始階段生效、那回合不能用「魔物の効果」,可被移除スタンバイ的效果移除
- S-210 同一張第 2 次使用時最終費用 0(比照 S-159)
- S-218 只在攻擊宣告時擲幣;正面時這場戰鬥保護這張戰術傷害的魔物棄掉,健康的也一樣(比照 PR-017)
- S-219 / S-181 傷害欄為空,對魔物以 1 份傷害處理
- PR-023 / PR-024 攻擊獲勝時排定;對手魔書之後第一次實際受到「雷」屬性戰術傷害時(完全被保護不算;不分誰使用,反擊也算)再翻 2 張;兩張各觸發 1 次後消失;追加翻頁不是傷害

## Risks / Trade-offs

- [取捨] 追加費用文字的修改會改到 S-097 / S-152 的既有按鈕文字;用 grep 找出斷言這些文字的瀏覽器測試一起跑。
- [風險] S-216 / S-210 是同名不同卡;S-216 的次數以「頁」計(`spell_page_uses`),與 PR-026 相同。
