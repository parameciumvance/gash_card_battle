# Tasks

## 1. 依效果文的測試(先失敗)

- [x] 1.1 新增 `tests/test_season5_mamodo_c2b.py`,依 delta 情境寫測試(這 3 張卡目前不能使用,測試在修改程式前失敗):
  - M-089:
    - 正面替代、反面照舊;
    - 自己的 E-049 使對手增加也誘發;
    - 結束階段的 E-038 不誘發;
    - M-012 在擲硬幣子階段重擲(會中止與重跑);
    - 雙方 M-089 來回;
    - 同一方 2 張依序;
    - P-020 擋下替代後的增加;
    - M-102 上限套用在新的接受者;
    - 受「魔物の効果を使えない」時不誘發;
    - 退費不誘發。
  - M-092:
    - 受傷入墓後復活並裝上フォルゴレ;
    - 都不選;
    - 沒有可裝的キャンチョメ時不列出フォルゴレ;
    - 可裝的魔物有多隻時由持有者選;
    - 結束階段中被棄掉也在同一個結束階段解決;
    - 受「使えない」時不排定;
    - 和其他結束階段效果由回合玩家排序。
  - S-153:
    - 反面時攻擊無效、對手翻 2 頁、費用不退;
    - 每次攻擊都擲;
    - 攻擊失敗時不排定;
    - 再下一個回合不適用;
    - 對手的 M-012 可以重擲(擲幣者是對手);
    - 魔物效果攻擊也適用。
  - E-011:可裝的魔物有多隻時詢問使用者(修正前會自動裝上,測試失敗)。

  驗證:修改程式前執行,記錄失敗的測試。

## 2. 引擎

- [x] 2.1 `state.py`:`_settle_trigger_choices` 改名為 `_settle_nested_choices`;`registry.py`:`SUSPENDING_TRIGGERS` 改名為 `SUSPENDING_CARDS`,並新增 `reg.mp_gain_replacement` 與 `MP_GAIN_REPLACEMENT`(登記時收入可停下的卡)。驗證:`tests/test_trigger_suspend.py` 通過。
- [x] 2.2 `engine.gain_mp` 加上 `_replace_mp_gain`(依 design 的流程與 100 輪安全上限),發出 `mp_gain_replaced`;新增 `ReplaceMpGainRecipient` 節點。驗證:1.1 的 M-089 測試通過。
- [x] 2.3 結束階段的效果樹待命:
  - `reg.end_phase_tree`;
  - `ScheduleEndPhaseTree` / `ContinueEndPhase` 節點;
  - `_end_phase_effects` 收集 `end_phase_tree`,`_resolve_end_phase_effect` 執行它;
  - `OwnDiscardMamodoNamed`、`PlayablePartnerNamedInDiscard` 選項規格;
  - `AttachPartnerFromDiscard` 可選的 `slot`。

  驗證:1.1 的 M-092 測試通過,`tests/test_effect_tree.py` 通過。
- [x] 2.4 對手攻擊時的待命:
  - `ScheduleOnOpponentAttack` 節點;
  - 待命時效 `until_end_next_turn`;
  - `_begin_battle` 啟用防禦方持有的 `on_attack` 待命,`repeat` 的每場攻擊執行一次、不移除。

  驗證:1.1 的 S-153 測試通過,M-055 / P-043 的既有測試通過。
- [x] 2.5 E-011 的效果樹在選擇搭檔後加上選擇裝備對象(`Choose(..., prompt="pick_mamodo_for_partner")`,只有 1 隻時自動)。驗證:1.1 的 E-011 測試通過,E-011 既有測試通過。
- [x] 2.6 登記 M-089、M-092、S-153(依卡號排序),自 `data/pending_cards.json` 移除,並更新 `tests/test_season5_cards.py` 的清單。驗證:`python -m pytest tests/test_season5_mamodo_c2b.py tests/test_season5_cards.py -q` 通過。

## 3. 前端

- [x] 3.1 `frontend/app.js`:`logLine` 的 `mp_gain_replaced`,`effectText` 的 `end_phase_tree` 與 S-153 的 `on_attack` 待命。在 `frontend/i18n` 的 zh-TW / en / ja 補上文字,zh-CN 執行 `tools/build_zh_cn.py` 產生。新增 `tests/test_season5_mamodo_c2b_ui.py` 檢查文字。驗證:這個 UI 測試,以及 `grep -ln "effectText\|logLine" tests/*_ui.py` 中與待命、MP 紀錄相關的測試通過。

## 4. 自我對戰

- [x] 4.1 在 `tests/test_season5_mamodo_c2b.py` 新增 slow 的 NPC 自我對戰,用含 M-089、M-092、S-153、MP 增加卡與フォルゴレ的魔書,斷言:
  - 每局正常結束;
  - 事件序號連續;
  - M-089 的替代、M-092 的復活、S-153 的擲幣至少各發生一次。

  實作結果:NPC 不會用沒有傷害的 S-153 攻擊(換掉其他スギナ戰術後也一樣),所以自我對戰在玩家 0 的每個回合直接排定 S-153 的待命,等同攻擊成功,驗證對手 NPC 在待命下的攻擊。S-153 從排定到攻擊成功的流程,由單元測試驗證。

  驗證:`python -m pytest tests/test_season5_mamodo_c2b.py -m slow -q` 通過。

## 5. 文件

- [x] 5.1 更新文件:
  - `card-effects/design.md`:「行為決定與理由」新增 C2b 的解讀(design 的 1–7 項),並記錄 E-011 裝備對象的修正;
  - `game-engine/design.md`:「效果處理模型」的「替代」改寫為 `gain_mp` 的替代掛鉤,中止點的名稱改為 `_settle_nested_choices` / `SUSPENDING_CARDS`;
  - `effect-tree/design.md`:待命時效表加上 `until_end_next_turn`,登記方式加上 `mp_gain_replacement` / `end_phase_tree`;
  - `openspec/capability-map.md`:card-effects 的範圍加上 C2b。

  驗證:檢視 diff。

## 6. 驗證

- [x] 6.1 執行下列測試與驗證,全數通過:
  - `python -m pytest tests -m "not slow and not browser" -q`;
  - 3.1 的瀏覽器測試;
  - 4.1 與 `tests/test_trigger_suspend.py` 的 slow 測試;
  - `openspec validate season5-mamodo-c2b`。

## Workflow follow-up

- 歸檔前依規格指南 §13 reconciliation。
- 歸檔、提交、合併回 `dev` 等使用者指示。
