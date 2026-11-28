# Tasks

## 1. 依效果文的新測試(先失敗)

- [x] 1.1 新增 `tests/test_trigger_suspend.py`,依 delta 情境寫測試:
  - P-041 在 E-005 回翻時當下詢問(詢問時 E-005 尚未結束,也還沒詢問干擾);
  - P-041 的選魔物、對手保護依序詢問,E-005 的硬幣只擲一次;
  - M-099 在 P-018 回翻時當下擲幣;
  - 回答後不重送事件、事件序號各出現一次;
  - 非法回答被拒絕且盤面與 pending 不變;
  - 用 M-032 無效 E-005 時 P-041 的傷害一起還原。

  驗證:在修改程式前執行,記錄哪些失敗;預期當下詢問、依序詢問、M-099 當下擲幣會失敗。

## 2. 快照重跑機制

- [x] 2.1 `state.py`:新增 `TriggerSuspended` 例外與 `Game.suspended`;`_dispatch_triggers` 在 handler 建立新的 pending 時,重跑中且有答案就以 `_handle_choose` 套用,否則拋出 `TriggerSuspended`。新增 `TapeRng`(錄製 / 回放 `random`、`randint`)。驗證:`tests/test_trigger_suspend.py` 中機制相關的單元測試(直接觸發一個會停下的誘發)。
- [x] 2.2 `registry.py`:登記 `reg.trigger` 時把效果樹 `may_suspend` 的卡收進 `SUSPENDING_TRIGGERS`。`engine.submit`:
  - 依 design 判斷是否存快照、換上錄製器;
  - 捕捉 `TriggerSuspended` 並記錄 `game.suspended`;
  - 對中止中的 pending 先驗證答案再重跑,回傳 `published` 之後的事件;
  - 重跑完成時清除 `suspended` 並記錄行動;
  - 沒有快照卻要中止、或答案沒用完時,拋出內部錯誤。

  驗證:1.1 的事件與序號測試、非法回答測試通過。

## 3. P-041、M-099 改成當下解決

- [x] 3.1 P-041、M-099 改以 `reg.trigger` 登記(條件:對手實際回翻對手自己的魔書);刪除 `reg.deferred`、`tree.register_deferred`、`DeferOnOpponentTurnBack` 與 `deferred` 待命;`_run_deferred_effects` 改為只處理 M-077 的 `_after_command`。驗證:1.1 全數通過。
- [x] 3.2 依新時點改寫既有測試:`tests/test_effect_resolution.py` 的 `test_p041_currently_deferred_until_action_resolved`,以及 `test_season3_effects_4.py`、`test_season3_effects_6.py`、`test_season5_partners.py`、`test_season5_mamodo_c1.py`、`test_season5_cards.py` 中依延後時點斷言的部分。每項改寫先確認是時點改變造成,不是其他行為改變。驗證:這些檔案全數通過。

## 4. NPC 與副本

- [x] 4.1 `determinize.build` 對 `suspended["snapshot"]` 套用對手魔書替換;`settle` 與 `engine._protect_outcome` 複製 `Game` 時一併複製 `suspended`。驗證:`tests/test_npc.py` 通過。
- [x] 4.2 新增 slow 測試:雙方魔書含 P-041、M-099 與回翻卡(E-005、P-018)的 NPC 自我對戰數局,斷言:
  - 有發生中止;
  - 每局正常結束;
  - 事件序號連續;
  - 沒有內部錯誤。

  驗證:`python -m pytest tests/test_trigger_suspend.py -m slow -q` 通過。

## 5. 文件

- [x] 5.1 更新文件:
  - `game-engine/design.md`:
    - 「效果處理模型」改寫待解決的效果與流程圖,新增快照重跑一節;
    - 行為決定「常駐效果的誘發當下解決」的相關規格改為「常駐效果的當下解決」,確認狀態移除「現行實作仍延後」;
    - 新增「干擾全部還原」的行為決定;
    - 第 226 行 M-077 的描述改為 `_after_command`。
  - `card-effects/design.md`:「延後到效果解決後的觸發(P-041)」改寫為當下解決,M-099 的解讀同步更新。
  - `effect-tree/design.md`:登記方式補上可停下的觸發器。
  - `npc-opponent/design.md`:determinize 段落補上中止的快照。
  - `openspec/glossary.md`:「待解決的效果」改為「中止中的誘發」,對應 `game.suspended`。

  驗證:`grep -rn "deferred\|常駐效果的誘發」" openspec/specs openspec/glossary.md` 沒有過時的描述。

## 6. 驗證

- [x] 6.1 執行下列測試,全數通過:
  - `python -m pytest tests -m "not slow and not browser" -q`;
  - 4.2 的 slow 測試;
  - 前端沒有改動,但 P-041 的選擇在新時點出現,跑 `grep -ln "P-041\|pick_effect" tests/*_ui.py` 找到的瀏覽器測試。

  再執行 `openspec validate trigger-suspend-replay`,通過。

## Workflow follow-up

- 歸檔前依規格指南 §13 reconciliation。
- 歸檔、提交、合併回 `dev` 等使用者指示。
