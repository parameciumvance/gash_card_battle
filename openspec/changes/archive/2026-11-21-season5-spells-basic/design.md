## Context

- 比照第 4 賽季 season4-spells-basic:先做幾乎都能沿用既有機制的戰術。逐張對照效果文與最相近的已實作卡(2026-11-21 explore),解讀由使用者確認。
- 引擎現況:香草戰術與防禦獲勝時無效為資料驅動;戰術的附加效果以 `reg.spell_rider` 的 `on_declare` / `on_win` / `on_damage` / `on_counter` / `on_effects_end` 登記。
- 選不到對手魔物的攻擊戰術不能宣告(stone-tablet-state):`attack_target_condition_ok` 依 rider 的 `injure_instead` / `targets_opponent_mamodo` 判斷。

## Goals / Non-Goals

**Goals:** 28 張戰術開放,每張非香草卡至少一個依效果文的行為測試。

**Non-Goals:** 需要新機制的戰術(S-155、S-165〜S-168、S-171〜S-173、S-175)留給下一批;Ex-089〜Ex-092 的對應魔物留給魔物批次。

## Decisions

### D1 沿用的登記

| 卡 | 登記 |
|---|---|
| S-148 | `on_damage=RestrictOpponent(NO_SPELLS, DUR_UNTIL_END_NEXT_TURN)`(同 S-011) |
| S-152 | `extra_cost=(1, 3, 2000, 0)` |
| S-158 | 同 S-046(攻擊時擲幣,正面不能被防禦) |
| S-160 | `Coin(3, Always, AddSpellPowerPerHeads(3000) + IncreaseThisSpellDamagePerHeads(1))`;AD,攻防都擲(魔力在防禦也有意義) |
| S-162 | 同 S-104 |
| S-163 | 同 Ex-068 |
| S-170 | `RestrictInBattle(NO_PARTNER_EFFECTS / NO_EVENTS, who="opponent")`(S-131 的單方版) |
| S-176 | 同 S-062,`attr="火"` |
| S-150 | `Coin(2, HeadsAtLeast(1), AddSpellSelfBonus(2000) + When(HeadsAtLeast(2), IncreaseThisSpellDamage(1)))` |
| S-154 | `Coin(2, HeadsAtLeast(2), AddSpellSelfBonus(2000) + IncreaseThisSpellDamage(2))`;攻防都擲 |
| S-149 | `counter=True, on_counter=ReduceOpponentMp(2) + EndBattleWithoutCounter()` |
| S-164 | Ex-065 的寫法,`otherwise` 記下 2 次反面;`on_effects_end` 依記錄使攻擊無效或 `ReduceOwnMp(1)` |
| S-174 | `damage_bonus`:新的分段函式(印刷傷害為空,以 0 為底);在倍增之後加算,與 S-042 相同 |
| Ex-092 | 比照 S-069 的攻擊分支(沒有不能防禦),防禦時不擲幣 |
| S-177 | `on_declare` 選對手魔物並記下(同 S-179),`on_win` 取出記下的對象 `LockChosenOpponentMamodo(DUR_UNTIL_END_NEXT_TURN)`;`targets_opponent_mamodo=True` |

### D2 新節點與引擎

- `Recall(key, bind, then)`:把 `battle.data[key]` 綁到 ctx 再執行 `then`,沒有記錄時不執行。S-177 用;語意化、不限鎖定。
- S-169 `ZeroOpponentAttrSpellPowerInBattle(attr)`:寫入 `battle.data["attr_spell_power_zero"]`(`{"player", "attr", "source"}` 清單)。`side_breakdown` 在計算戰術魔力(含加成)後,若該方是對象、戰術屬性相符,加一項 `attr_zero` 把戰術魔力歸 0;魔物魔力與 `_static_total` / `_side_power` 之後的加成不受影響(「術の魔力」是戰術的部分)。
- Ex-086 `NegateOpponentAttacksUpTo(threshold, duration)`:建立持續效果 `negate_attack_upto`(owner、target_player = 對手)。`_resolve_showdown` 在算出攻擊合計後,攻擊方是對象且合計 ≤ threshold、尚未被無效時,將攻擊無效(`attack_negated_by` = 來源)再重算明細。
- S-159 `NamedSpellsCostZeroThisTurn(names)`:持續效果 `spell_cost_zero_named`(`data["names"]`,完全相符)。作用中效果的 `{name}` 由前端經 `localName` 換成該語言的卡名;PR-010 原本直接顯示日文原名,一併修正(使用者同意,2026-11-21)。`_spell_cost_items` 最後若有相符的持續效果,加一項 `cost_zero` 使費用為 0(「コストは0になる」是最終費用,依使用者確認 6;兩張戰術沒有追加費用)。

### D3 解讀(使用者確認,2026-11-21)

1. Ex-092 防禦時不擲幣。
2. S-164 的 MP -1 與無效一起在「効果の使用」最後解決,防禦被無效時不扣。
3. S-169 歸 0 的是戰術的魔力(含加在戰術上的加成),攻防都適用。
4. Ex-086 適用這場與本回合之後的攻擊(戰術與魔物效果),魔力勝負時判斷,防禦被無效時不生效。
5. S-150 正面 2 次時不累加。
6. S-159 為最終費用 0。
7. S-149 的 MP -2 算效果讓對手 MP 減少。

## Risks / Trade-offs

- [取捨] S-174 的分段傷害以 `damage_bonus` 實作,倍增(P-004)會在分段之前套用;グリサ 沒有倍增的來源,實際上沒有差別。
- [取捨] Ex-089〜Ex-092 開放但對應魔物還沒開放;第 5 賽季尚未開放選用,沒有實際影響。
