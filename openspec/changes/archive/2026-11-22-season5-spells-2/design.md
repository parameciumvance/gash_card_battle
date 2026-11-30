## Context

- 第 1 批(season5-spells-basic)留下 9 張需要新機制的戰術。2026-11-22 explore 逐張對照日文效果文、atwiki 卡頁解說與最相近的已實作卡,解讀由使用者確認(D3)。S-175 移到魔物批次,和 M-102 一起做。
- 既有對照:
  - S-113 `GrantFamilyFighting`:賦予家族「魔物の効果」《格闘》,`mamodo_attack_spec` 在沒有登記攻擊時採用,使用次數的鍵為 `fighting:<來源>:<魔物槽>`。
  - S-115:宣告時選定對手魔物並寫入 `battle.data["declared_targets"]`,獲勝時 `DamageOpponentBookAndAllMamodo` 依序造成魔書傷害與選定魔物的傷害。
  - S-125:宣告時擲幣、記下要棄掉的搭檔,獲勝時棄掉。
  - E-031 / M-042 `ProtectAnyway`:本回合在「かばうことができない」時仍可保護(`protect_anyway` modifier,`_eligible_protectors` 判斷)。
- 魔書與魔物受到的傷害本來都能保護(game-engine「保護(かばう)」)。

## Goals / Non-Goals

**Goals:** 8 張戰術開放(S-155、S-165、S-166、S-167、S-168、S-171、S-172、S-173),每張至少一個依效果文的行為測試。

**Non-Goals:** S-175(M-102 尚未開放);疊放規則的名稱範圍(stack-by-name,等待日本玩家回覆)。

## Decisions

### D1 登記

| 卡 | 登記 |
|---|---|
| S-173 | `damage_bonus=PartnerCardsInOpponentDiscard()`(印刷傷害為空,以 0 為底,同 S-174) |
| S-165 / S-171 | `spell_nonbattle(effect=GrantFamilyAttack(family, power=6000, damage=2 / 1, duration=DUR_UNTIL_END_OWN_NEXT_TURN))` |
| S-166 | `on_declare=` 逐隻選擇 + 擲幣(D2),`on_win=DamageOpponentBookAndAllMamodo()`(沒有印刷傷害,只有魔物傷害),`on_win_owns_damage=True`、`targets_opponent_mamodo=True` |
| S-168 | 同 S-166,但不設 `targets_opponent_mamodo`;`DamageOpponentBookAndAllMamodo(book_first=True)`:魔物傷害的項目 `step=1`,魔書傷害結算完才處理,受方只在魔物傷害之間決定順序 |
| S-167 | `on_declare=Coin(3, Always, 最多正面數張的逐張選擇)`,`on_win=` 棄掉記下且仍在場的卡,`no_book_damage=True` |
| S-172 | `on_declare=When(SideIs("attack"), ProtectionCostsMp(amount=3))`(比照 S-035 的 `DisableProtection`,`restricts=("protect",)`) |
| S-115(修正) | `on_win=DamageOpponentBookAndAllMamodo(book_first=True)` |
| S-155 | `on_effects_end=ProtectAnyway` 的限定版(D2) |

### D2 新節點與引擎

- `RepeatWhile(cond, body)`:條件成立時重複執行 body。body 停下(Choose / Coin)後回來時,`_ascend` 遇到 `RepeatWhile` 會再判斷條件、繼續迴圈。迴圈的狀態放在 ctx(會隨停點保存)。
- S-166 / S-168 的 body:`Choose(UnhandledOpponentMamodo(), bind="slot", prompt="pick_opponent_mamodo")` → 記為已處理(`AddToBattleList(key="handled_targets")`)→ `Coin(1)`,正面時加進 `declared_targets`(`AddToBattleList`,附加,不覆蓋)。迴圈前先把 `declared_targets` 設為空清單,沒有正面時不傷害任何魔物。剩 1 隻時依 `Choose` 慣例自動選。可選的魔物用 `selectable_opponent_slots`(石版魔物、S-121 保護的魔物不列入)。
- S-167:`OpponentNonMamodoCards(exclude)` 列出對手魔物身上可被棄掉的搭檔(`OpponentPartneredMamodo(discard=True)`,值為魔物槽 uid)與獨立卡區的卡(值為該卡 uid;uid 全域唯一,不會重複)。用 `OrSkip` 包起來逐張選(`RepeatWhile(DiscardPicksRemain(), …)`),選「不使用」或已選滿正面數時結束,記在 `battle.data["discard_targets"]`。獲勝時棄掉仍在場的(搭檔用 `DiscardChosenPartner`,獨立卡區的卡用 `discard_field_card`)。決策種類新增 `pick_opponent_non_mamodo_card`。
- `GrantFamilyAttack`:新的 modifier 種類 `granted_attack`,和 S-113 的 `granted_fighting` 分開。`mamodo_attack_spec` 在登記的攻擊與 `granted_fighting` 之後採用,費用 0、每回合 1 次,使用次數的鍵為 `granted_attack:<來源>:<魔物槽>`;不提供防禦。
- 保護代價:`ProtectionCostsMp` 在攻擊宣告時寫入 `battle.data["protect_mp_cost"]`(防禦方與金額),用於這場戰鬥的攻擊傷害(ctx 的 `cause == "battle_attack"`)。受方 MP 不足時沒有保護選項;選擇保護時先 `pay_mp` 扣 MP(原因 `protect_cost:<來源>`),不算對手的效果讓 MP 減少(不受「MP 不會被減少」保護,不計入 `mp_reduced_by_opponent`)。保護決策的 `info.damage` 加 `protect_mp_cost`,前端在對話框顯示。Ex-047 的強制保護在 MP 不足時不發生。
- S-155:`ProtectAnyway(duration=DUR_BATTLE, scope="book_or_family", family="コルル")`。`_protect_anyway` 改為也看傷害項目:限定範圍的 modifier 只對自己魔書的傷害與自己コルル受到的傷害有效,保護者限コルル以外的自己魔物。M-051 等不能保護的魔物仍不能保護。

### D3 解讀(使用者確認,2026-11-22)

1. S-168「次の効果の両方を、この順で使う」:宣告時就逐隻選擇、擲幣並確定結果(攻擊效果在宣告時選對象、擲幣);獲勝時先結算魔書傷害(含保護),再結算魔物傷害(卡頁解說:不能先傷害魔物讓對手難以保護)。
2. S-166 / S-168 由攻擊方每次選 1 隻、擲 1 次,直到對手每隻可選的魔物都處理過。S-166 選不到對手魔物時不能宣告(比照 S-058);S-168 有魔書傷害,選不到照樣可以宣告。
3. S-167 擲幣後才選卡(卡頁解說),可以少選;受 M-049 / M-078 這類保護的搭檔選不到。
4. S-172 的 MP 3 是保護的代價,不算效果讓 MP 減少(卡頁:未有裁定)。整體是可付代價解除的「かばうことができない」限制(使用者 2026-11-22),標示限制種類 `protect`,是 E-045 等以限制效果為對象的效果的對象;「かばうことができない」ときにも保護できる魔物(E-031、M-042、S-155)不必付 MP(使用者選 a,2026-11-22)。保護決策的選項個別標 `mp_cost`,前端在「選擇」上方提示;每個保護者都要付時,`info.damage.protect_mp_cost` 也標在這份傷害上。
7. S-115 與效果文不一致的修正(既有實作,使用者 2026-11-22 同意一起修):「次の効果の両方を、この順で使う」原本由受方決定兩份傷害的順序,改為先結算魔書傷害、再處理魔物傷害(同 S-168)。測試 `test_s115_book_damage_before_mamodo_damage` 修正前停在受傷順序的決策而失敗。
5. S-155 只對這場戰鬥的傷害有效,在「効果の使用」的最後生效,防禦被無效時不生效;「他の魔物」為コルル以外的自己魔物;E-075 這類非魔物的保護不包含在內(卡頁解說)。
6. S-165 / S-171 比照 S-113:期間中才上場的キッド / パティ 也有;是「魔物の効果」(受「魔物の効果を使えない」限制、可被干擾);每回合 1 次、使用不付費;使用次數與該魔物本身的效果分開計算。

## Risks / Trade-offs

- [風險] `RepeatWhile` 改動 `_ascend` 的上溯,影響所有效果樹 → 只在父節點是 `RepeatWhile` 時才多做一步;既有的效果樹測試與自我對戰回歸。
- [取捨] S-172 的代價只用於這次攻擊的傷害;S-057 把魔書傷害改成魔物傷害時,那份傷害也一樣要付代價(「このダメージ」)。
