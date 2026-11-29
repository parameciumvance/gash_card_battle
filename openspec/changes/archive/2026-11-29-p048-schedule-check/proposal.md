# Proposal

## Why

P-048「相手は、相手自身の場の魔物を捨て札にできない(魔物がダメージを受けて捨て札になるのはよい)」目前的判斷時點不一致:

- Ex-021 / E-042 在 P-048 作用中仍可使用,到結束階段才跳過自己的魔物;
- M-047 的定時離場完全不擋;
- 石版魔物回復的捨棄不受 P-048 影響。

使用者 2026-11-29 定下標準:P-048 和「不能讓場上變成 0 體」都在**產生棄牌的動作**當下判斷,也就是擋下排定棄牌的那個動作,而不是讓已排定的棄牌不生效。

- P-048 在場時,不能放出 M-047,也不能使用 Ex-021。
- M-047 放出或 Ex-021 使用之後才出場的 P-048,不影響已排定的棄牌。

## What Changes

- **判斷時點**:P-048 對「排定之後才棄掉自己魔物」的效果,在使用或放出時判斷;已排定的棄牌到時照常執行,不再檢查 P-048。「不能讓場上變成 0 體」本來就是使用時判斷,維持不變。
- **Ex-021**:P-048 作用中不能使用(`event.condition`)。結束階段的棄牌不再檢查 P-048。
- **E-042**:會排定棄掉自己魔物時(自己場上有 2 體以上),P-048 作用中整張不能使用(`event.condition`);自己只有 1 體時照常可用(使用者 2026-11-29 選 A)。結束階段不再檢查 P-048。
- **M-047**:P-048 作用中不能放出(`play.own_discard_blocked`)。所有放出途徑都擋,包括 1 個行動的放出與效果從魔書疊放;放出後才出場的 P-048 不擋定時離場。
- **石版魔物回復**:P-048 作用中不能捨棄(選項 `can_discard` 為 false,指令被拒絕且保留決策);回復與不處理照常。
- **前端**:補上 `error.play.own_discard_blocked` 的文字。W 魔物放出被 P-048 擋下時已經回傳這個錯誤碼,但 i18n 一直缺這個鍵。
- 推翻既有的 `Inferred` 解讀「P-048 不擋卡片規則的強制離場」(card-effects/design.md)。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `game-engine`:「不能棄掉自己的魔物」加上判斷時點與石版回復;「結束階段的石版魔物回復」中「不被效果阻止」的範圍。
- `card-effects`:新增 P-048 作用中不能使用 / 放出的排定棄牌卡(Ex-021、E-042、M-047)。

## Impact

- 程式:
  - `src/gash/engine/engine.py`:`play_block`、`_resolve_end_phase_effect` 的 `end_phase_discard`、`_ask_stone_recovery` / `_stone_recovery_resolver`;
  - `src/gash/engine/effects/primitives.py`:`stack_base`;
  - `src/gash/engine/effects/tree.py`:新的條件節點;
  - `src/gash/engine/effects/registry.py`、`cards/events.py`、`cards/mamodo.py`:登記。
- 前端:i18n(四種語言,簡中由 `tools/build_zh_cn.py` 產生)。
- 測試:新增 `tests/test_p048_schedule_check.py`。
