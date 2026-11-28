# Proposal

## Why

規則書第 38 頁規定「このカードが場にある→」的效果「指定された状況がおきれば、すぐにその効果が解決されます」。但引擎的誘發在 `game.emit` 裡同步執行,外層還有好幾層 Python 呼叫在跑,不能停下來問玩家。所以需要決策或擲硬幣的 P-041、M-099 只能延後到行動解決之後(`reg.deferred`)。使用者 2026-11-27 確認這是偏差,應當下解決(effect-resolution-model)。之後的 M-089、M-092 也需要在效果途中停下。

## What Changes

- **新增「誘發效果的中途決策」機制(快照重跑)**:
  - 場上有可能在誘發時停下的卡時,指令開始前存快照,並錄下這個指令抽過的亂數。
  - 誘發效果需要玩家決策時,中止這個指令:保留執行到一半的盤面讓玩家看,建立決策。
  - 玩家回答後還原快照、帶著已收集的答案重跑同一個指令;重跑到同一點時直接套用答案,繼續往下。
  - 重跑產生的前段事件和已經送出的相同,不再送出。
- **BREAKING(行為)**:P-041、M-099 改成在對手回翻時當下解決,決策在觸發它的效果途中提出。之後才詢問干擾;用干擾無效時,途中誘發的效果一起還原(使用者 2026-11-28 決定)。
- 移除 `reg.deferred` 與 `deferred` 待命。M-077 的「結束戰鬥階段」原本就排在這個時點,保留。
- NPC 的 determinize 對重跑用的快照做同樣的對手魔書替換。

不在這個 change 裡:替代 MP 增加的對象(M-089)、`Standby.then` 可以停下(M-092)。兩者在 C2b 沿用這個機制。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `game-engine`:
  - 「常駐效果的誘發」改名為「常駐效果的當下解決」,移除 P-041、M-099 的例外;
  - 新增「誘發效果的中途決策」(停下、重跑、事件不重送、與干擾的關係)。
- `card-effects`:「對手回翻魔書時造成傷害(P-041)」與 M-099 的解決時點改為當下。
- `local-test-mode`:新增「效果解決途中不能使用金手指」(重跑會蓋掉改動)。

## Impact

- 程式:
  - `src/gash/engine/engine.py`:`submit`、`_run_deferred_effects`,以及快照與重跑;
  - `src/gash/engine/state.py`:`Game` 新增中止資料,`_dispatch_triggers` 新增中止點;
  - `src/gash/engine/effects/registry.py` / `tree.py`:移除 `deferred` / `DeferOnOpponentTurnBack`,P-041、M-099 改用 `reg.trigger`;
  - `src/gash/npc/determinize.py`、`src/gash/npc/settle.py`(複製 Game 時一併帶上中止資料)。
- API:不變。`game.events` 的序號與內容維持一致,斷線重連的 `since` 照常可用。
- 文件:`npc-opponent/design.md` 的 determinize 段落補上重跑用的快照(需求不變)。
- 測試:P-041、M-099 的既有測試要依新的時點改寫;新增重跑一致性與 NPC 自我對戰的測試。
