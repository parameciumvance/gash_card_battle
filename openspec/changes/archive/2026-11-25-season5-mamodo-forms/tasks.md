# Tasks

## 1. 測試(依效果文,修正前失敗)

- [x] 1.1 `tests/test_season5_mamodo_forms.py`:
  - M-097:疊放對象;留下下層與回翻;負傷狀態;被擋時整疊棄掉;回翻被擋;只棄上層也觸發;不能自己讓場上變 0 體。
  - M-010 依名稱疊放。
  - S-175 / M-102:出場、低 MP 不變、P-021、使用條件、不能直接放出;雙方上限;翻頁;退費;已超過 5;效果被擋時沒有上限。
  - 自我對戰(slow)。
- [x] 1.2 擋下 MP 增加的原因:引擎事件的 `why`(P-044、M-076、M-102),`tests/test_season5_mamodo_forms_ui.py` 的四種紀錄文字。

## 2. 實作

- [x] 2.1 registry:`keep_under_on_discard`、`mp_cap`。
- [x] 2.2 engine:`_discard_slot` / `_detach_top`、`mp_cap`、`refund_mp`、`_allowed_mp_gain`;primitives `empties_own_field`。
- [x] 2.3 tree:`SetBothMp(lower_only)`、`StackFromBookOnto` 呼叫 `run_on_play`、`RefundAttackCost` 改用 `refund_mp`。
- [x] 2.4 卡片登記:M-007、M-010、M-097、M-102、S-175;開放清單。
- [x] 2.5 `_allowed_mp_gain` 的事件加上 `why` / `cap`;前端依 `why` 選句子(zh-TW / en / ja,zh-CN 由工具產生)。

## 3. 驗證與文件

- [x] 3.1 快速組、相關瀏覽器測試(`test_level3_ui.py`、新 UI 測試)、新的 slow 測試。
- [x] 3.2 `card-effects/design.md`:實作備註與行為決定。
- [x] 3.3 使用者確認後歸檔。
