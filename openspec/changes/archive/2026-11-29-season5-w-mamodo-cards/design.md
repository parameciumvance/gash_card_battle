# Design

## Context

- 4 張卡的效果文與 atwiki 卡頁見 proposal。W 魔物的規則(放出、名稱、以哪一方行動)由 season5-w-mamodo-rules 完成:`primitives.names_of` / `families` / `shares_name` 已把 W 魔物當成兩個名稱。
- **擲幣重擲**:`reg.coin_reflip(number, coins="self" | "opponent")`。
  - `primitives._reflip_slots(game, player, coins)` 依模式找可用的魔物(E-024 / E-025、Ex-084、每回合次數、MP)。
  - 擲幣者的機會 `_flipper_options` 用 `"self"`,對手的機會 `_opponent_options` 用 `"opponent"`。
  - 重擲一律由 `_reflip_one` 以擲幣者(`data["flipper"]`)發出 `coin_flipped`,並計入擲幣者的 M-072。
  - M-012 與 M-019 都是キャンチョメ,不會和 M-103 同時在場上。
- **棄掉對手搭檔**:M-022 用 `Choose(OpponentPartneredMamodo(discard=True), then=DiscardChosenPartner())`,排除 M-049 等保護的搭檔。
- **保護與戰術限制的無視**:
  - M-042:`ProtectAnyway(target=Ref("self_slot"))` 加上 `protect_anyway` 修正(本回合)。
  - M-038:`reg.ignore_spell_block`,在 `engine.spell_block` 中以「場上的這張卡的家族 & 戰術名稱」提前放行(常駐)。
- **戰術費用**:`spell_cost` → `_spell_cost_items` 依序加總本来のコスト、待命的增減、P-052、下限 0、P-056、S-159。目前不知道是攻擊還是防禦時使用;呼叫端在宣告攻擊(`_prepare_spell_attack` 等)、防禦宣告、顯示(`api/views.py`)與 NPC(`npc/evaluate.py`)。

## Goals / Non-Goals

**Goals:**

- 4 張卡依效果文與 2026-11-28 的解讀實作。

**Non-Goals:**

- 石版魔物回復時的棄掉被 P-048 擋下:另開 change(使用者 2026-11-28)。

## Decisions

### 1. M-103:重擲的第三種模式

- `reg.coin_reflip("M-103", coins="either")`。`_reflip_slots(game, player, coins)` 改為:登記為 `coins` 或 `"either"` 的都算。
  - 擲幣者的機會(`"self"`)與對手的機會(`"opponent"`)各自列出 M-103。
  - 次數以同一個 `used_abilities` 的 `mamodo:M-103` 計,兩種用法合計每回合 1 次。
- **算誰擲的**:沿用 `_reflip_one`,重擲由擲幣者發出,計入擲幣者的 M-072。
  - 使用者 2026-11-28 決定比照 M-019:M-019「ふりなおさせる」的實作是擲幣者重擲,M-103 重擲對手的硬幣時也算對手擲的。
  - 替代方案:算 M-103 持有者「投げる」(效果文的動詞是「ふりなおす」,主體是持有者)。未採用:和 M-019 不一致,而且同一枚硬幣的擲幣者會在途中改變。
- 選項值:擲幣者的機會沿用免費重擲的整數值(`_parse_coin_value` 找第一個免費的 `"self"` 重擲魔物;M-012 不會同時在場),對手的機會沿用 `opp_reflip` 的整數值。

### 2. M-104:依名稱篩選對手的搭檔

- `OpponentPartneredMamodo` 加 `names: tuple = ()`,指定時只列出搭檔名稱完全相符的(`name_ja in names`)。
- 登記:

```text
reg.activated("M-104", mode="declare", timing="nonbattle",
              condition=HasOptions(OpponentPartneredMamodo(discard=True, names=NAMES)),
              effect=Choose(OpponentPartneredMamodo(discard=True, names=NAMES), bind="choice",
                            prompt="pick_opponent_partner", then=DiscardChosenPartner()))
```

- 使用時機同 M-022 / M-044 的宣告型魔物效果(非戰鬥中)。
- 只有 1 個對象時沿用 `Choose` 的既有行為。

### 3. M-105:本回合的戰術限制無視

- 新節點 `IgnoreSpellBlock(target=Ref("self_slot"), duration=DUR_TURN)`,加上 `ignore_spell_block` 修正(`target_player` = 持有者、`target_slot` = 這隻魔物)。
- `spell_block` 在 M-038 的判斷旁加上:有效的 `ignore_spell_block` 修正、其目標魔物仍在場上、且該魔物的家族 & 戰術名稱 → 放行。
  - 放行的範圍與 M-038 相同,包括 `NO_EFFECTS_AND_SPELLS`;M-058 的卡片規則(`NO_OWN_SPELLS`)在它之前判斷,不受影響。
  - 不需要在判斷時檢查「魔物の効果を使えない」:持續效果已在使用時成立(同 M-042 的 `protect_anyway`)。
- 登記:`reg.activated("M-105", mode="mp", mp_cost=1, timing="nonbattle", effect=Sequence(ProtectAnyway(target=Ref("self_slot")), IgnoreSpellBlock(target=Ref("self_slot"))))`。使用時機同 M-042。
- 替代方案:沿用 `reg.ignore_spell_block` 的登記表、加上「本回合用過 M-105」的條件。未採用:那是場上卡的常駐判斷,不能表達【ステイ】,也不能被移除持續效果的效果(E-036 等)處理。
  - E-036 / P-034 是否移除這個修正,依 `RESTRICTION_CATEGORIES` 現有分類:`protect_anyway` 不是限制,不移除;`ignore_spell_block` 比照,不登記為限制。

### 4. PR-015:攻擊時使用的減費

- 登記 `reg.attack_spell_cost_down("PR-015", names=("ガッシュ・ベル", "ブラゴ"), amount=1, floor=2)`;場上卡以 `_field_cards` 找,未被「魔物の効果を使えない」擋下才適用。
- `spell_cost` / `spell_cost_breakdown` / `_spell_cost_items` 加關鍵字參數 `attack: bool = False`。
  - 宣告攻擊的費用計算傳 `attack=True`:`_prepare_spell_attack`,以及攻擊宣告時的減費、免費、追加費用詢問(`_ask_spell_discount` 等,依 `decl` 的 side)。
  - 防禦宣告不傳。
- 套用位置:在其他費用增減(含下限 0 與 P-056 的 +3)都算完之後,以合計 `cost` 計算 `amount = min(1, max(0, cost - floor))`,有減少時加一項 `cost_bonus`(來源 PR-015)。
  - 「1以下にはならない」照字面:減少後是 1 以下就不減,所以只有目前費用 ≥3 才減 1。
  - P-056「コストを3ふやす」和其他效果一樣是費用的增減,「1以下にはならない」限制的是全部增減後的結果,所以 PR-015 最後套用(使用者 2026-11-28)。例:費用 2 的戰術受 P-056 → 5,PR-015 → 4。
  - 其他效果已使費用降到 2 以下時不減;不會因此增加。
  - S-159「コストは0になる」是把最終費用定為 0、不是增減,仍在最後;它只對「ゴウ・レドルク」「ガル・レドルク」,不會和 PR-015 同時適用。
- 名稱判定用 `spell_names(game, card, slot)`(戰術屬於該名稱,或由該名稱的魔物使用),和其他「某魔物的戰術」的費用效果一致。
- **顯示與 NPC**:`views.py` 的使用者費用與 `evaluate.py`,在 `card.can_attack()` 且是自己的回合時傳 `attack=True`。攻擊只在自己的回合、防禦只在對手的回合,所以顯示的就是實際的費用(非戰鬥戰術 `can_attack()` 為 False)。

### 5. 解讀與確認狀態(寫進 `card-effects/design.md`「行為決定與理由」)

| 項目 | 決定 | 狀態 |
|---|---|---|
| M-103 重擲對手的硬幣算誰擲的 | 原擲幣者,比照 M-019 | `Project Decision`(使用者 2026-11-28) |
| M-103 兩種用法合計每回合 1 次 | atwiki 卡頁 | `Inferred` |
| M-104 名稱完全相符、M-049 保護的不是對象、沒有對象不能用 | 比照 M-022 與既有的名稱規則 | `Inferred` |
| M-105「この魔物の術」 | 兩個名稱的戰術,同 M-038 | `Inferred` |
| M-105 使用後的「使えない」不影響 | 同 M-042 | `Inferred` |
| PR-015 費用 2 以下不減 | atwiki 卡頁 | `Inferred` |
| PR-015 在全部增減(含 P-056)之後套用 | 「1以下にはならない」限制的是結果 | `Project Decision`(使用者 2026-11-28) |

## Risks / Trade-offs

- [新增 `attack` 參數漏傳] 攻擊宣告的某條路徑(例如從效果發動的攻擊)沒傳 `attack=True` → 測試涵蓋戰術攻擊的宣告與付費;以 grep 列出所有 `spell_cost(` 呼叫端逐一判斷。
- [NPC 不會用 M-103 / M-105] 自我對戰可能沒走到 → 單元測試涵蓋;自我對戰只斷言正常結束與至少放出 W 魔物、使用過一張 W 魔物卡的效果。

## Migration Plan

無(新卡開放;既有存檔沒有這 4 張卡的狀態)。
