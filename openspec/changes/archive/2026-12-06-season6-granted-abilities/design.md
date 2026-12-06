# Design

## Context

- `engine.mamodo_attack_spec(slot)` 只回傳一個規格,優先順序為卡號登記的(`reg.MAMODO_ATTACK`)> S-113 的《格闘》(`granted_fighting`)> 第一筆 `granted_attack`(S-165 / S-171)。使用次數鍵:登記的 `mamodo_attack:{卡號}`、賦予的 `granted_attack:{來源卡號}:{slot uid}`。
- 賦予的攻擊費用固定 0,對象以家族(`data["mamodo"]`)比對。
- 宣告指令 `declare_attack`(`mode: "mamodo"`)只帶 `slot_uid`;`battle_in` / `interrupted_attack` 只記 slot。
- 快照的魔物槽有 `mamodo_attack`(規格)與 `mamodo_attack_used`(不能用的原因)。

## Goals / Non-Goals

**Goals:** M-114 / S-207 / S-208 依效果文與 atwiki FAQ;一隻魔物多個魔物效果攻擊。

**Non-Goals:** 賦予的防禦效果維持單一(目前只有 S-113);atwiki 提到的カンフーキック、石版魔物四天王、ガンズ・エルド不在卡池。

## Decisions

### 1. 多個魔物效果攻擊

`mamodo_attack_specs(game, player, slot) -> list[dict]`,依序:卡號登記的、S-113《格闘》、各張卡賦予的攻擊。賦予的以來源卡號區分,同一來源只取一筆(同一張卡重複使用、場上兩張同卡皆然,M-114 FAQ Q2;S-113 既有「多張不疊加」同一判斷)。每個規格帶 `ability`(使用次數鍵,也是指令用的識別)與 `source`(登記的為魔物卡號,賦予的為來源卡號)。

`mamodo_attack_spec(game, player, slot, ability=None)` 保留:指定 `ability` 時取那一個,否則取第一個(防禦、顯示等只需要一個的地方照舊)。

**理由:** M-114 FAQ Q3「違う効果として扱うのでそれぞれの効果を使うことができます」;S-207 / S-208 卡頁「別々の『魔物の効果』として扱われるため、同時に使えば連続で攻撃」。以來源卡號為「同一效果」的判斷,與既有鍵一致。

### 2. 宣告指定效果

`declare_attack` 加選填 `ability`。省略時:只有一個就用它;兩個以上拒絕(`attack.ability_required`)。指定的不在清單中:`attack.no_mamodo_attack`。`battle_in`、`interrupted_attack` 記下 `ability`,戰鬥準備(`_prepare_mamodo_attack`)與 NPC 的重新宣告用同一個。Ex-061 的「費用 0 再用 1 次」仍以魔物計,適用於所選的效果。

### 3. 賦予的費用與石版魔物對象

`granted_attack` modifier 的 data 加 `mp_cost`(預設 0)與 `stone_tablet`(真時以「石版魔物」比對,取代家族)。石版魔物以最上層的卡判斷(`is_stone_tablet`),「石版状態」不算。新節點 `GrantStoneTabletsAttack(power, damage, mp_cost, duration)`。

**「自分の石版魔物すべてを選ぶ。このターン中、その魔物は…」**:比照 Ex-069(同句型,使用者先前決定之後放出的也算),之後放出的石版魔物也擁有;比照 Ex-069 沒有使用條件。期間 `DUR_TURN`。【ステイ】:M-114 離場後效果仍在,會被取除【ステイ】的效果取除。(使用者確認 2026-12-06)

### 4. M-114 的《地獄の天使》

`reg.activated("M-114", mode="declare", timing="nonbattle", effect=GrantStoneTabletsAttack(power=6000, damage=2, mp_cost=1, duration=DUR_TURN))`,與其他無圖示的「使用を宣言する」魔物效果相同。パティ不是石版魔物,不會得到(FAQ Q1,自然成立)。

### 5. S-207 / S-208

`GrantFamilyAttack(family="ガンツ", power=6000, damage=2 / 3, duration=DUR_UNTIL_END_OWN_NEXT_TURN)`,與 S-165 / S-171 同。

### 6. 快照、畫面與 NPC

- 魔物槽的 `mamodo_attack` / `mamodo_attack_used` 改為 `mamodo_attacks: [{ability, source, mp_cost, power, damage, per_turn, used}]`(`used` 即原 `mamodo_attack_used` 的原因代碼或 false)。不另留舊欄位,避免兩處不一致。
- 畫面每個效果一個按鈕,送出帶 `ability`;來源不是這隻魔物本身(賦予的)時,標籤顯示賦予的效果名稱(從來源卡在顯示語言的效果文取「●《〇〇》」)並附來源卡名(`ui.mamodo_attack_named`;取不到名稱時 `ui.mamodo_attack_from`)。使用者回饋(2026-12-06):賦予的效果有名稱,應該顯示。
- NPC 候選逐一列出;重新宣告帶 `ability`。
- 舞台與記錄(使用者回饋 2026-12-06):賦予的攻擊在 `battle_in`、`battle_in_check` / `battle_started` 事件與戰鬥資料帶 `granted_by` / `attack_granted_by`(只在賦予時),固定魔力的明細來源為賦予的卡;舞台的戰術格放「魔物效果攻擊」、效果名稱與來源卡小圖示,標籤與提示維持原文字(使用者回饋:來源卡不放進對決卡面、寫在標籤太長),記錄附效果名稱。

## Risks / Trade-offs

- 快照欄位改名:前端與測試都要改;沒有外部使用者,一次改完。
