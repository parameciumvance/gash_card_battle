# Tasks

## 1. 特性測試

- [x] 1.1 新增 `tests/test_effect_resolution.py`,依 `game-engine` delta 的 6 個情境各寫一個測試,驗證現行行為:對手決策中的指令被拒絕且 pending 保留、P-019 在 E-005 的批次中於回翻後緊接 MP −4、P-041 在 P-018 解決後才詢問、兩張 P-013 緊接入墓各翻 1 頁且不詢問、P-044 擋下時發 `mp_gain_prevented` 不發 `mp_changed`、M-107 下 S-090 的回合結束棄牌發 `partner_discard_prevented` 不發 `card_discarded`。驗證:`python -m pytest tests/test_effect_resolution.py -q` 全數通過;任何一個與規格不符時停下回報,不改程式也不改情境。

## 2. 文件

- [x] 2.1 `openspec/capability-map.md` 開頭加一行指向 `openspec/glossary.md`。驗證:檔案中可以找到該連結。
- [x] 2.2 `openspec/specs/game-engine/design.md` 新增「效果處理模型(effect-resolution-model)」一節:事件生命週期、各類效果在引擎中的落點(誘發、`deferred`、防止的查詢點、ジャマー快照),以及「行為決定與理由」中的同時誘發順序(`Pending Confirmation`)。驗證:檢視 diff。
- [x] 2.3 `openspec/specs/card-effects/design.md`:P-041(「延後到效果解決後的觸發」與確認狀態那段)與 M-099 的延後,改記使用者 2026-11-27 確認依第 38 頁應當下解決(`Confirmed`)、現行實作仍延後、由深層暫停的 change 修正。驗證:檢視 diff。

## 3. 驗證

- [x] 3.1 `openspec validate effect-resolution-model` 通過,`python -m pytest tests -m "not slow and not browser" -q` 全數通過(沒有改程式與前端,不需要瀏覽器測試)。

## Workflow follow-up

- 歸檔前依規格指南 §13 reconciliation:同步 delta spec 到 `game-engine/spec.md`。
- 歸檔、提交、合併回 `dev` 等使用者指示。
