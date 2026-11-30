# Tasks

## 1. 依效果文的測試(先失敗)

- [x] 1.1 新增 `tests/test_end_phase_state.py`,寫以下測試:
  - 結束階段的決策中 `phase == "end"`(E-041 + E-042 排序時),回合開始時為 `"start"`;
  - P-020:持有者在結束階段以 E-038 增加 MP;
  - PR-012:結束階段 E-041 的翻頁照常;
  - Ex-101:結束階段的 MP 減少不算(E-059 在結束階段減少 MP 時);
  - Ex-054:被鎖的卡在結束階段的效果照常(找可行的結束階段效果卡,例如 PR-011);
  - M-086 / P-049:若沒有結束階段的回翻效果可以測,在 design 註明並以基本操作的判斷測試。

  實作結果:M-086、P-049、Ex-054 沒有在結束階段回翻或使用效果的卡可以實測,改在實際的結束階段狀態(停在效果排序)下檢查 `turn_back_effects_blocked`、`_page_lock`、`restriction_live`,並以戰鬥階段中的對照確認走到目標路徑。一回合只能用 1 張事件卡,結束階段的排序改以 E-041 + PR-011 構成。

  驗證:修改程式前執行,記錄失敗的測試(預期除了不能實測的項目外都失敗)。

## 2. 引擎與前端

- [x] 2.1 `state.py` 新增 `END`、移除 `in_end_phase`;`engine._end_phase` 設 `END`、回合開始設 `START`;`in_battle_phase` 改為比較 `BATTLE`。驗證:1.1 全數通過,`tests/test_season5_mamodo_c2b.py` 的 M-089 結束階段測試通過。
- [x] 2.2 `frontend/app.js` 的 `currentTiming`:`S.phase === "end"` 時回傳 `"end"`,並更新註解。在 `tests/test_end_phase_state_ui.py` 檢查時機指示。驗證:這個 UI 測試,以及 `grep -ln "currentTiming\|timing-\|ui.timing" tests/*_ui.py` 找到的瀏覽器測試通過。
- [x] 2.3 依實際階段改寫既有測試中斷言結束階段 phase 的部分。每項改寫都要確認只是 phase 值改變。驗證:`python -m pytest tests -m "not slow and not browser" -q` 通過。

  實作結果:沒有既有測試斷言結束階段的 phase,快速組不需改寫即全數通過;`test_ex054_not_in_end_phase` 原本就以手動設 `phase = "end"` 測試。

## 3. 文件

- [x] 3.1 更新文件:
  - `game-engine/design.md`:「結束階段的效果、事件卡上限與不能攻擊」補上 phase `end`,「效果處理模型」的「替代」與 `in_battle_phase` 的描述改寫;
  - `card-effects/design.md`:C2b 的 M-089 條目把 `in_end_phase` 改為 phase `end`;
  - `state.py` 階段常數的註解。

  驗證:`grep -rn "in_end_phase" src openspec/specs` 沒有結果。

## 4. 驗證

- [x] 4.1 執行下列測試與驗證,全數通過:
  - 快速組;
  - 2.2 的瀏覽器測試;
  - 所有 slow 測試(`python -m pytest tests -m "slow and not browser" -q`,因為改了每回合都會經過的結束階段);
  - `openspec validate end-phase-state`。

## Workflow follow-up

- 歸檔前依規格指南 §13 reconciliation。
- 歸檔、提交、合併回 `dev` 等使用者指示。
