# Design

## Context

- `state.py` 的階段常數只有 `setup` / `start` / `battle` / `game_over`,註解寫「結束階段為自動處理,不對外暴露成可停留的階段」。
- `_end_phase` 只發出 `phase_changed(phase="end")`,不改 `st.phase`。回合開始時(`_start_next_turn`)才設成 `start`。
- 結束階段後來加了會停下的決策:
  - `end_phase_order`(level3-effects-5);
  - 石版魔物回復;
  - 魔物消失處理的 `deploy_page`;
  - M-092 的效果樹(season5-mamodo-c2b)。
- 以 `phase == BATTLE` 做規則判斷的地方(會在結束階段誤成立):

| 位置 | 卡 |
|---|---|
| `primitives.battle_phase_mp_lock` | P-020 |
| `primitives._page_lock` | PR-012、P-049 |
| `engine.turn_back_effects_blocked` | M-086 |
| `engine` 限制的 `data["phase"] == "battle"` | Ex-054 |
| `Game.emit` 的 `battle_phase_mp_lost` | Ex-101 |
| `engine.in_battle_phase`(暫用 `in_end_phase`) | M-089 |

- 以 phase 做流程判斷的地方:`_submit`、`awaiting`、`views._auto_pass`、`npc.settle.npc_free`、`npc.candidates`、`_end_battle_phase_by_effect`、前端的 `currentTiming` / `canActNow` / `waitReason`。結束階段只會在有 pending 時停下,這些地方都先檢查 pending,或是在非 `battle` 時拒絕行動,和結束階段應有的行為相同。
- `card-effects` 的 P-020 需求寫明「開始階段與結束階段的 MP 變化不受影響」,實作與規格不符。

## Goals / Non-Goals

**Goals:**

- `st.phase` 是實際的階段,結束階段為 `end`。
- 「バトルフェイズ中」的規則判斷在結束階段不成立。

**Non-Goals:**

- 不改結束階段的處理順序與決策。
- 效果文寫「自分のバトルフェイズに」的啟動效果(M-018、M-056、M-106 等)只能在戰鬥階段的行動中使用,本來就不會在結束階段使用,不改。

## Decisions

- **`END = "end"`**:`_end_phase` 一開始設 `st.phase = END`,再發 `phase_changed`;`_start_next_turn` 設 `START`。遊戲在結束階段結束時照舊設 `GAME_OVER`。
- **移除 `GameState.in_end_phase`**:`in_battle_phase(game)` 改為 `game.state.phase == BATTLE`。上述規則判斷原本就比較 `BATTLE`,phase 變成 `END` 後自動不成立,程式不用另外改。
- **前端**:`currentTiming` 在 `S.phase === "end"` 時回傳 `"end"`,取代只認 `deploy_page` 的判斷。`canActNow` 等判斷本來就要求 `phase === "battle"`,不用改。
- **既有測試**:斷言結束階段 `phase == "battle"` 的,依實際階段改成 `"end"`;每項改寫都要確認只是 phase 值改變。

## 行為決定

- **「バトルフェイズ中」不含結束階段**:規則書把回合分成スタートフェイズ、バトルフェイズ、エンドフェイズ;atwiki M-089 卡頁也寫 E-038 等結束階段的增加「すり抜けてしまう」。
  - P-020 的 `card-effects` 規格本來就是這樣寫的,這次是讓實作符合規格。
  - 確認狀態:`Confirmed`(使用者 2026-11-28 選定 A 方案,並同意各卡在結束階段不適用)。

## 實作備註

- M-086、P-049、Ex-054 沒有在結束階段回翻或使用效果的卡,測試在實際的結束階段狀態下檢查判斷函式(`tests/test_end_phase_state.py`)。

## Risks / Trade-offs

- **快照的 phase 多一個值**:前端以外沒有使用者。NPC 與房間層只在 pending 時處理結束階段,不受影響。
- **既有測試**:可能有測試在結束階段的決策中斷言 `phase == "battle"`,快速組會找出來,逐項確認後改寫。
