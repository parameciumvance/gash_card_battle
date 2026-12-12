## Context

- 解讀在 2026-12-06 season6-spells explore 時由使用者確認(archive 2026-12-06-season6-spells-basic design「下一批」);實作方式在 season6-spells-advanced explore 決定。
- 引擎現況:
  - 戰鬥中的傷害結束時(`_finish_battle_damage`),原因為 `battle_attack` 且有造成傷害就觸發 `on_damage`、`on_defense_damaged`;保護者棄掉(PR-017 / P-012)、P-027、S-079 也只看 `battle_attack`。
  - 防禦方的 `on_effects_end` 同步執行,中途不能停下來等保護選擇。
  - 防禦方獲勝的分支只處理【カウンター】(`on_counter` 或預設的反擊傷害),沒有攻擊方的時機。
  - 待命在回合結束時清除,只有 `own_start` 與 `end_turn` 例外。

## Goals / Non-Goals

**Goals:** 14 張開放;每張至少一個依效果文寫的行為測試。

**Non-Goals:**
- 一般化的「同時誘發的順序」(todo):這次只做 S-185 與【カウンター】的順序詢問。
- S-211〜S-214(season6-victoream)。

## Decisions

### D1 戰鬥中的效果傷害(`battle_effect`)

- 新傷害原因 `battle_effect`:`_finish_damage` 與 `battle_counter` 同樣走 `_finish_battle_damage`,而那裡只對 `battle_attack` 觸發效果,所以處理完只結束戰鬥。
- 免疫的判斷(M-031 以合計魔力)只看 `battle_attack` / `battle_counter`,`battle_effect` 不適用:效果傷害不是攻擊。
- 用在 S-185(自己的フェイン)、S-191(自己的魔書)。S-181、S-219 是【カウンター】的反擊傷害,用 `battle_counter`。

### D2 勝負流程的兩個時機

- `on_lose`(攻擊戰術):防禦方獲勝、攻擊沒被無效時解決。
  - 防禦方的【カウンター】也解決時,兩者同時發生,依規則書第 47 頁由回合玩家選順序:決策 `effect_order`(選項標籤沿用 `end_phase_effect`「先解決「卡名」」)。使用者原本選「固定先處理反擊」(B),後改為 A(2026-12-06):先處理反擊沒有依據。
  - 後解決的一個記在 `battle.data["deferred_effect"]`(`"counter"` 或 `"lose"`),先解決的一個照常執行。`on_lose` 的效果傷害處理完(`_finish_battle_damage`)與【カウンター】的各種結束路徑(傷害為 0、反擊傷害處理完、攻擊用的魔物已離場、`EndBattleWithoutCounter`)最後都到 `_end_battle`,開頭取出記號解決另一個,兩者都解決完才結束戰鬥。記號只在防禦方獲勝後的處理中設定,所以只影響這段。
  - 經過:原本先 `on_lose` 時在 `finish_battle_effect` 接【カウンター】(`defense_win_pending`)、先【カウンター】時在 `_end_battle` 接 `on_lose`(`pending_lose`),使用者認為不一致,統一到 `_end_battle`(2026-12-09)。之後 `finish_battle_effect` 也併進 `_end_battle`:`_end_battle` 開頭在遊戲已結束或戰鬥已不在時什麼都不做(原本由呼叫端各自判斷),並取走 `lose_open`,戰鬥結束只有這一個入口。
  - 沒有【カウンター】時不詢問,直接先解決 `on_lose`。
  - 保險 `_run_on_lose`(使用者同意,2026-12-06):效果返回時沒有開始傷害、沒有等待決定、也沒走到出口(`lose_open` 還在)時,由引擎呼叫 `_end_battle`。S-185 的 `otherwise` 因此拿掉。選擇之後才沒走到出口的情況不在保險範圍內。測試 `test_on_lose_without_exit_still_finishes_battle` 修改前兩種順序都卡住。
- S-181 是【カウンター】:效果文以自家規則(`HOUSE_RULE_FIELDS`)在「そうしたなら」之前補【カウンター】,`counter=True`。「効果の使用」最後使攻擊無效時記下 `damage_attacker`,`on_counter` 以 `CounterDamageAttackingMamodo` 對攻擊用的魔物造成反擊傷害;攻擊不是魔物發動的、或沒記下時直接結束。經過:原本另設 `on_defense_win`,接著讓 `on_counter` 不限【カウンター】,使用者認為不該多一個概念、反擊指的是防禦成功後那段,改為補效果文(2026-12-06)。`cards_ja.csv` 維持 atwiki 原文。
- 解讀:S-181 的傷害在魔力勝負演出之後;攻擊已被無效,魔力勝負只是顯示。

### D3 各卡的登記

| 卡 | 登記 |
|---|---|
| S-181 | `on_effects_end=When(AttackNotNegated(), When(AttackDamageAtLeast(2), Sequence(NegateAttack(), RememberInBattle("damage_attacker"))))`(已被其他效果無效時不算「そうしたなら」);`counter=True`、`on_counter=CounterDamageAttackingMamodo()`(D2) |
| S-185 | `on_lose=Choose(OwnMamodo(named="フェイン"), then=DamageOwnSlotInBattle())`,沒有時結束戰鬥 |
| S-187 | `on_declare`:攻擊時 `DisableProtection` + 擲幣,反面記下並選對手魔物;`on_win`:正面 `AttackBookDamage`,反面 `DamageOpponentBookAndAllMamodo(book=False)` |
| S-188 | `on_declare`:攻擊時 `Choose(OpponentMamodo())` → `RememberDeclaredTarget`;`on_win=DamageOpponentBookAndAllMamodo()`;`targets_opponent_mamodo=True` |
| S-189 | 宣告時(攻防)選對手魔物記下;`declare_condition` 選得到才能宣告;`on_win` / `on_counter` 為 `DiscardRememberedMamodoThenUser(family="キッド")` 後結束 |
| S-191 | 攻擊宣告時擲 3 次並記下正面數;`on_win`:有正面 `AttackBookDamage`,沒有 `DamageOwnBookWithThisSpell()` |
| S-195 | `on_damage=Standby(NextStartPhase(), expires="next_start", restricts=("mamodo_effects",), then=RestrictOpponent(NO_MAMODO_EFFECTS, DUR_TURN))`(比照 S-074) |
| S-197 | 攻擊預設的魔書傷害;`on_effects_end=NegateOpponentAttacksUpTo(7500, DUR_BATTLE)`(`on_effects_end` 只在防禦時執行) |
| S-198 | 宣告時選對象並擲幣記下;`on_win`:正面傷害該魔物、反面 `DiscardPartnersOfRemembered` 後結束;`targets_opponent_mamodo=True` |
| S-210 | `spell_self_use_limit=FixedUses(2)`;`reg.second_use_free`:費用明細在同頁本回合已用 1 次時加 `cost_zero`(最終費用 0) |
| S-218 | 攻擊時擲幣,正面 `ProtectorsDiscardedThisBattle()`:modifier `protect_discard_battle`(DUR_BATTLE),`_maybe_discard_protector` 一律棄掉 |
| S-219 | `counter=True, on_counter=CounterDamageAttackingMamodo()`:傷害欄為空也造成傷害(魔物受傷與傷害量無關) |
| PR-023 / PR-024 | `on_win=ScheduleThunderBookFlip(leaves=2)`、`no_book_damage=True`;待命 `thunder_book_flip`,`expires="game"` |

### D4 PR-023 / PR-024 的掛勾

- 在 `_apply_damage_item` 的魔書分支實際翻頁之後:傷害來源 `ctx["source"]` 是戰術卡且屬性為「雷」時,對每個擁有者為受方對手的 `thunder_book_flip` 待命,移除並以 `turn_pages` 再翻 2 張(來源為該待命的卡)。
- 待命期限 `expires="game"`:回合結束時的清除跳過這種待命。仍可被移除【スタンバイ】的效果移除。

### D5 解讀(本次新增,`Inferred`)

- S-198「その魔物についているパートナー」:魔物有兩張搭檔時兩張都棄掉;不會被對手效果棄掉的(M-049)留下。效果文沒有寫「1枚」。
- S-189「この術を使うのに使った『キッド』」:以使用這張戰術的魔物(攻擊或防禦用的魔物)判斷家族是否為キッド;「實際棄掉」以對象已離場、或最上層的卡已棄掉(疊放的魔物只棄掉最上層時)判斷。

### D6 實作時確認的既有慣例

- 選不到對手魔物時不能宣告的錯誤碼沿用 `spell.condition`(第 5 賽季同類卡),不新增錯誤碼。
- S-057 改變的傷害:S-188「相手の魔本と、選んだ魔物にダメージ」與 S-036 / S-101 同結構,屬於已指定對象的戰術,不受 S-057 影響;S-181、S-198、S-219 也都指定對象。

### D7 對魔物的反擊傷害不看傷害量

- `counter_damage_attacking_mamodo`(S-157 起)原本沿用魔書反擊的計算,合計傷害為 0 就直接結束戰鬥。魔物受到傷害只看有沒有受到,與傷害量無關,這個判斷沒有意義,S-219(傷害欄為空)也會因此打不到。
- 改為:攻擊用的魔物在場就造成傷害,不看傷害欄與加值(與攻擊打魔物時一樣)。S-157 在現有卡片組合下合計不會是 0,行為不變。使用者確認(2026-12-06)。
- 測試:`test_s157_damage_to_mamodo_regardless_of_damage_amount` 把合計壓成 0,修改前失敗。

## Risks / Trade-offs

- [風險] 先解決【カウンター】時在 `_end_battle` 開頭執行 `on_lose`:要確保只執行一次(先清除記號),而且遊戲已結束時不執行。
- [取捨] S-185 的フェイン已離場時仍詢問順序:效果照字面仍然發生,只是沒有對象。
- [取捨] S-181 的傷害在魔力勝負演出之後,畫面上會先看到攻擊無效的對決,再看到攻擊魔物受傷。
