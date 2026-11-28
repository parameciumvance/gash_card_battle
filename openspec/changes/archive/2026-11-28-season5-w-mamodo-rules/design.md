# Design

## Context

**官方規則書第 36 頁「W魔物カード」**
- 場への出し方:
  - 名稱中一方的魔物在自己場上時,把它(石版状態也可以)棄掉放出 W 魔物;
  - 兩方都在場上時不能放出;
  - W 魔物在場上時,名稱中的魔物不能放出,名稱有一方重複的 W 魔物也不能同時放兩張以上;
  - 被棄掉的魔物所裝的搭檔與バルカン卡,由 W 魔物繼承;效果與狀態不繼承。
- W魔物カードのルール:
  - 視為兩隻魔物各自在場上,但 1 張算 1 體;
  - 兩方的戰術都能使用;
  - 可以裝其中一方的搭檔 1 張;
  - 搭檔的效果只作用於原本對應的魔物與它的戰術。
- 例:裝在「ガッシュ・ベル＆ブラゴ」上的高嶺清麿的「次のこのパートナーの魔物が使う術は防御されない」,不作用於ブラゴ的戰術。

**atwiki**
- pages/2078:W→W 替換時,搭檔不對應的棄掉(例:「ガッシュ・ベル＆ブラゴ」上的シェリー,換成「ガッシュ・ベル＆テッド」時棄掉);W 魔物不繼承效果。
- pages/2077:【ステイ】【スタンバイ】不繼承。

**資料**
- `cards.json` 的 W 魔物有 `w_mamodo`、`w_names`、`w_partners`;`related_mamodo` 是兩個名稱連在一起的字串。

**引擎現況**
- `primitives.family(game, slot)` 回傳單一名稱(`TREATED_AS` 或 `related_mamodo`),約 40 個呼叫處,用途分三類:
  - 判斷是不是某隻魔物(`family(...) == X`);
  - 記下「這隻魔物的名稱」供之後比對(`data["mamodo"] = family(...)`);
  - 搭檔對應(`family(...) == card.related_mamodo`)。
- 疊放(`reg.STACK_ON` / `stack_base`)是「疊在底上」;W 魔物是「棄掉底、放到新的槽」,不同。

**2026-11-28 explore 中使用者採納的解讀**
1. 「名稱中的魔物」依家族判斷,包括疊放後的型態、「としてあつかう」與 W 魔物本身。
2. 用效果放出時,比照疊放魔物需要底。
3. W→W 替換時,不對應的搭檔棄掉。
4. P-048 照字面,擋下放出時的棄掉。

## Goals / Non-Goals

**Goals:**

- W 魔物依規則書第 36 頁放出、繼承與「視為兩隻魔物」。
- 名稱判斷集中在一處:`families(game, slot)`。

**Non-Goals:**

- 4 張卡的效果與開放(`season5-w-mamodo-cards`)。
- VS 魔物(雙方場上的底)、バルカン卡(尚未收錄)。
- 石版魔物回復與 P-048(另開 change)。

## Decisions

### `families(game, slot) -> frozenset[str]`

- W 魔物(頂層卡有 `w_mamodo`)回傳 `w_names`,其他回傳 `{family(game, slot)}`。
- `family()` 保留給確定只有一個名稱的用途。所有呼叫處逐一分類,分類結果記在 tasks:
  - **判斷**:`family(s) == X` → `X in families(s)`;
  - **記錄名稱**:`data["mamodo"] = family(s)`,目前用於「この魔物の術」等的比對。改記 `families` 的清單,比對時看交集;
  - **搭檔對應**:`card.related_mamodo in families(s)`。
- 同名判斷(`same_name_copies`):候選卡的名稱集合(W 魔物為 `w_names`,其他為 `{related_mamodo}`)與場上每隻的 `families` 有交集就算同名。以 W 魔物為底放出另一張 W 魔物時,排除那個底。

### W 魔物的放出

- `w_base(game, player, number)`:自己場上 `families` 與 W 魔物的 `w_names` 有交集的魔物。
  - 0 隻時沒有底;
  - 兩個名稱分別由不同的魔物占用時(兩方都在場上),不能放出;
  - 依同名規則,符合的底最多 1 隻。
- `play_block`:W 魔物先檢查底(`no_base` / `same_name`),再檢查 P-048(`own_discard_blocked`)。底會被棄掉,所以不檢查場上已滿。
- `_place_w_mamodo(game, batch, player, number, base)`(放出共用):
  1. 記下底的搭檔;
  2. 以規則處理把底整疊棄掉(`_discard_slot(..., reason="w_mamodo")`,搭檔不隨之入墓);
  3. W 魔物放到新的槽(`place_slot`,沿用底的欄位);
  4. 搭檔的對應魔物在 `w_names` 內就裝上,否則棄掉;
  5. 執行出場時效果。

  底的 `ON_DISCARD` 照常執行(M-092 會因此誘發,atwiki M-092 卡頁)。
- 效果放出(`DeployableMamodoInOwnBook`、`MamodoDiscardedThisTurn`、`OwnDiscardMamodoNamed`、`DeployMamodoFromBook`、`DeployMamodoFromDiscard`):W 魔物比照 `STACK_ON`,要有底才列為選項,放出時走 `_place_w_mamodo`。

### 以哪一方行動

- 戰術攻擊與防禦已經以戰術的所屬判斷(`AttackStart.spell_of` / `by`),W 魔物自然成立。
- 以攻擊或防禦魔物的家族判斷的條件(Ex-036 的 `TotalPowerWhenBattlingWith`、P-003 的 `OwnAttackBy` 等),改為:
  - 攻擊或防禦的魔物是 W 魔物時,看戰術的所屬;
  - 魔物效果的攻擊或防禦,看 W 魔物的兩個名稱。

  實作時逐一列出這類條件。
- 規則書第 36 頁只寫搭檔效果的範圍,沒有直接說明「以哪一方行動」;這是從它的例子推得,使用者 2026-11-28 確認。

### NPC 與前端

- NPC 的放出候選(`candidates`)在搭檔對應時改用 `families`;W 魔物的放出走 `play_block`,不需另外處理。
- 前端的放出可否、戰術可否都來自快照(`play_block`、`_spell_usable_by`),不需另外改。卡名照卡片顯示。

## 行為決定

| 決定 | 確認狀態 |
|---|---|
| 放出、繼承、兩方的戰術、1 張算 1 體、搭檔 1 張 | `Confirmed`(規則書第 36 頁) |
| 依家族判斷名稱 | `Project Decision`(使用者 2026-11-28) |
| 用效果放出也需要底 | `Project Decision`(使用者 2026-11-28) |
| W→W 替換時不對應的搭檔棄掉 | `Confirmed`(atwiki pages/2078,使用者 2026-11-28 採納) |
| P-048 擋下放出時的棄掉 | `Project Decision`(使用者 2026-11-28,照字面) |
| 以哪一方行動 | `Project Decision`(使用者 2026-11-28 確認) |

## 待確認

- (無;以哪一方行動已於 2026-11-28 確認)

## Risks / Trade-offs

- **`family` 的呼叫處多**:逐一分類並記錄在 tasks,以 W 魔物的測試涵蓋每一類的代表(戰術使用、搭檔對應、名稱判斷的效果、同名)。
- **既有行為**:不是 W 魔物時,`families` 只有一個名稱,行為和現在相同。以全部的 slow 測試確認。
