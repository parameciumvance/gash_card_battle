# Design

## Context

- 戰術的使用者判定 `_spell_usable_by` 以 `card.related_mamodo in families(slot)` 比對;多魔物戰術的 `related_mamodo` 是「ガッシュ・ベル/ティオ」,不會相符。「〇〇の術」的判定集中在 `primitives.spell_names`,但仍有幾處直接比對 `related_mamodo`(`acting_names`、M-037 的任意頁、PR-010、`NamedSpellPowerBonus` 等)。
- 次數:戰鬥戰術以 `spell_page_uses` 計、上限由 `spell_use_limit` 依場上卡(M-024)決定;非戰鬥戰術另以 `used_nonbattle_pages` 每頁每回合一次。
- 非戰鬥使用只接受 `effect_icon == "nonbattle"` 的戰術;PR-026 / 027 的圖示是攻擊。
- 「下一場戰鬥」的待命在 `BATTLE_START_STANDBYS` 中依攻擊內容套用;PR-006 的 `attack_spell_boost` 不限頁。

## Goals / Non-Goals

**Goals:** 多魔物戰術可用且所屬正確;PR-026 / 027 依效果文實作(解讀經使用者確認 2026-12-06)。

**Non-Goals:** S-210 / S-216(season6-spells,共用次數機制);E-146「使う魔物が異なる術2枚」與這兩張的交互(atwiki 裁定不明,實作 E-146 時再定);S-258ab(2 枚組)。

## Decisions

### 1. 所屬:`spell_names` 回傳 `joint_mamodo`

`CardDef.joint_mamodo`(tuple)。`spell_names` 對多魔物戰術回傳全部名稱;使用者判定改為 `spell_names(card) & families(slot)` 有交集。直接比對 `related_mamodo` 的戰術判定逐處改用 `spell_names`(搭檔、魔物的 `related_mamodo` 不受影響)。

### 2. 次數:卡片自身的上限併入 `spell_use_limit`

`registry.SPELL_SELF_USE_LIMIT[number] = fn(game, player) -> int`(`reg.spell_self_use_limit`)。`spell_use_limit` 取場上卡給的上限與自身上限的最大值。PR-026 / 027 的函式:自己場上的名稱集合(W 魔物兩個名稱)包含效果文的兩個名稱時為 2,否則 1。

「1ターンに2回まで使える」是卡片的規則文字(不是《》效果),不受「使えない」影響。

### 3. 兩用戰術

- `registry.DUAL_MODE`(`reg.spell_dual_mode(number, effect=...)`):登記非戰鬥用法的效果樹,同時放進 `SPELL_NONBATTLE`;`engine.nonbattle_usable(card)` = 非戰鬥圖示或登記為兩用,取代各處的 `effect_icon == "nonbattle"` 判斷(非戰鬥使用、NPC 候選、快照的條件)。
- 非戰鬥使用的次數:兩用戰術記在 `spell_page_uses`(與攻擊共用),判斷以 `spell_use_limit`;jammer 還原以 `spell_page` 減回。仍加進 `used_nonbattle_pages`,讓看「本回合用過的戰術」的效果照常(只作紀錄,不作為兩用戰術的可否)。
- 攻擊每回合 1 次:`registry.ATTACK_ONCE_PER_TURN`;`PlayerState.attacked_spell_pages`(本回合以攻擊宣告過的頁,回合結束清空),宣告攻擊時檢查(`spell.attack_used`)。
- 時機:卡片的 `ad` 為 A,沿用既有「A 的非戰鬥戰術只能在自己回合」的檢查。

### 4. 強化:限頁的下一場戰鬥待命

新的待命種類 `spell_page_boost`(`ScheduleSpellPageBoost(power, damage)`,`data.page`),`BATTLE_START_STANDBYS` 中只在戰術攻擊且 `attack_page == page` 時套用(魔力 +3000、傷害 +2,多個各自套用即疊加)。沿用「次のバトル」的既有規則:戰鬥開始時綁定這場,不適用的在戰鬥結束時移除。選頁用 `OwnBookSpellsNamed("バルドフォルス")`(魔書任一頁,卡名完全相符),決策種類沿用 `pick_card_in_own_book`;只有一頁時依 `Choose` 慣例自動選。

### 5. 快照、畫面與 NPC

- 翻開頁 `dual_mode: true`;玩家 `used_attack_pages`。
- 前端 `pageButtons`:兩用戰術同時出攻擊與「使用」;「使用」的可否看 `used_spell_pages`。
- NPC 候選:`nonbattle_usable` 的戰術加入 `use_book_card`;攻擊候選照舊。

## Risks / Trade-offs

- 改 `related_mamodo` 的比對處:以單元測試覆蓋 PR-026 在 P-001(「ガッシュ・ベル」の術)等效果下的判定;非多魔物戰術的 `spell_names` 結果不變。
- `used_nonbattle_pages` 對兩用戰術只作紀錄:前端與快照的可否改看 `used_spell_pages`,避免用過一次就顯示不能再用。
