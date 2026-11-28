# Proposal

## Why

結束階段的處理期間,引擎的 `st.phase` 仍是 `battle`。最初的結束階段完全自動,不需要停下;後來加了會停下的決策(結束階段效果的排序、石版魔物回復、魔物消失處理的選頁、M-092),但沒有新增 phase。

結果是,所有以 `phase == BATTLE` 判斷「バトルフェイズ中」的規則,在結束階段也成立,和效果文及既有規格不符。例如 `card-effects` 的 P-020 需求寫明「開始階段與結束階段的 MP 變化不受影響」,實作卻在結束階段擋下 MP 增加。前端在這些決策中,也誤把時機顯示成「非戰鬥中」。

season5-mamodo-c2b 為 M-089 暫時加了 `in_end_phase` 標記。使用者 2026-11-28 決定改用實際的 phase 值:phase 就是實際的階段,不會誤解。

## What Changes

- **新增 phase `end`**:進入結束階段時 `st.phase = "end"`,到下一回合開始時才變成 `start`。移除 `GameState.in_end_phase`;`in_battle_phase` 只比較 `phase == "battle"`。
- **BREAKING(行為)**:下列「バトルフェイズ中」的效果不再在結束階段作用:
  - P-020:結束階段的 MP 增加(E-038 等)不再被擋下;
  - PR-012、P-049:結束階段的翻頁限制;
  - M-086:結束階段的回翻限制;
  - Ex-054:限制「このターンのバトルフェイズ中」;
  - Ex-101:結束階段的 MP 減少不再算進「バトルフェイズ中にへった」。
- **快照**:API 快照的 `phase` 在結束階段的決策中為 `"end"`。
- **前端**:時機指示在 `phase === "end"` 時顯示結束階段。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `game-engine`:
  - 「結束階段」補上結束階段的 phase;
  - 新增「戰鬥階段中的判斷不含結束階段」。
- `battle-ui`:時機指示在結束階段的決策中顯示結束階段。

## Impact

- 程式:
  - `src/gash/engine/state.py`:`END` 常數,移除 `in_end_phase`;
  - `src/gash/engine/engine.py`:`_end_phase`、回合開始、`in_battle_phase`;
  - `frontend/app.js`:`currentTiming`。
- API:快照的 `phase` 多一個值 `"end"`。前端以外沒有使用者。
- 測試:每張受影響的卡,依效果文寫結束階段的測試(修正前失敗);斷言結束階段 `phase == "battle"` 的既有測試依實際階段改寫。
