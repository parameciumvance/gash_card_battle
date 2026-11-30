# Design

## Context

- 疊放有 4 條路徑:`_play_card`、`StackFromBookOnto`、`DeployMamodoFromBook`、`DeployMamodoFromDiscard`,各自 `slot.stack.append` 並發出 `card_played`。
- `flyCard` 把 `fx-arriving` 加在當下的目標元素上,480ms 後移除。`render()` 會重建元素,標記就消失;同一批更新經 HTTP 與 WS 各到一次,第二次沒有新事件也會重繪。

## Goals / Non-Goals

**Goals:** 修正上述兩個問題。

**Non-Goals:**

- 疊放後場上放出 W 魔物另一個名稱的魔物、之後又移除最上層的情況,沒有規則依據,不處理。
- S 魔物不能疊在 W 魔物上:尚未收錄 S 魔物。

## Decisions

### 1. 疊放共用 `primitives.stack_card`

疊上卡、發出 `card_played` 後,原本的最上層是 W 魔物,而且搭檔不對應新的 `families` 時,以 `discard_attached_partner(reason="w_stack")` 棄掉,再執行 `run_on_play`。這是規則處理,不檢查「不會被棄掉」的效果(同 W 魔物放出時棄掉不對應的搭檔)。

**理由:** FAQ 把棄掉搭檔寫成名稱改變的結果。只在原本的最上層是 W 魔物時判斷,其他疊放的名稱不會變,M-058 等以效果裝上的不對應搭檔不受影響。

**確認狀態:** `Confirmed`(atwiki pages/132「W魔物カード」Q4;使用者 2026-11-30 決定修正);不檢查「不會被棄掉」的效果:`Inferred`。

### 2. 飛入中的目標記在 `anim.js`

`arrivals` 記錄飛入中的目標(事件與 ghost),`render()` 結束時呼叫 `Anim.syncArrivals()`,對重建後的元素重新加上 `fx-arriving`;飛入結束時移除紀錄,並從當下的目標元素移除標記。

**理由:** 不阻塞盤面更新(既有規格),所以不延後重繪。

**確認狀態:** `Confirmed`(使用者 2026-11-30 回報)

## Risks / Trade-offs

- 同一目標連續飛入時,以紀錄是否還存在決定是否顯示,先結束的不會提前顯示後一張。
