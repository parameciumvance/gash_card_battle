# Tasks

## 1. 依規格的測試(先失敗)

- [x] 1.1 新增 `tests/test_p048_schedule_check.py`,依 delta 情境寫測試:
  - Ex-021:P-048 作用中被拒絕(精確比對 `event.condition`);沒有 P-048 時可用(對照);使用後才有 P-048,結束階段照樣棄掉。
  - E-042:P-048 作用中、自己 2 體時被拒絕(`event.condition`);自己 1 體時可用,結束階段對手只留 1 體、自己的魔物留著;使用後才有 P-048,自己的另 1 體照樣棄掉。
  - M-047:P-048 作用中從當前頁放出被拒絕(`play.own_discard_blocked`),快照的 `play_block` 也是;效果從魔書疊放時不是候選;放出後才有 P-048,定時離場照樣棄掉、留下下層。
  - 石版回復:P-048 作用中選項的 `can_discard` 為 false;送出捨棄被拒絕(`choose.invalid`)且決策保留;回復、不處理照常;沒有 P-048 時可以捨棄(對照)。

  驗證:修改程式前執行,記錄失敗的測試(對照組與「之後才有 P-048 的 M-047」預期修改前就通過)。
  結果:13 個中 7 個失敗(Ex-021 被拒絕、Ex-021 / E-042 使用後才有 P-048、E-042 兩體被拒絕、M-047 放出被拒絕、M-047 不是 E-012 候選、石版捨棄被擋);通過的 6 個是對照組、E-042 一體可用、M-047 放出後才有 P-048、石版不處理。

## 2. 引擎

- [x] 2.1 `reg.SCHEDULES_OWN_DISCARD` / `reg.schedules_own_discard`,登記 M-047;`engine.schedule_own_discard_blocked`;`play_block` 回傳 `own_discard_blocked`、`stack_base` 回傳 None(design 1、2)。驗證:1.1 的 M-047 測試,以及 M-047 與疊放的既有測試通過。
- [x] 2.2 條件節點 `OwnDiscardAllowed(min_own)`,Ex-021 / E-042 的 `when`(design 3)。驗證:1.1 的 Ex-021 / E-042 測試,以及既有的 Ex-021 / E-042 測試通過。
- [x] 2.3 `end_phase_discard` 移除 P-048 的跳過(design 4)。驗證:1.1 的「之後才有 P-048」測試通過。
- [x] 2.4 石版回復的 `can_discard` 與 resolver 的拒絕(design 5)。驗證:1.1 的石版測試,以及既有的石版回復測試通過。

## 3. 前端

- [x] 3.1 補 `error.play.own_discard_blocked`(zh-TW / ja / en,執行 `tools/build_zh_cn.py` 產生簡中)。驗證:i18n 鍵一致性的測試通過;grep 斷言 `error.play` 文字的瀏覽器測試並執行。

## 4. 驗證

- [x] 4.1 `python -m pytest tests -m "not slow and not browser" -q` 全部通過;執行 grep 找到的相關瀏覽器測試(石版回復 UI、放出提示)。
  結果:快速組 2612 passed / 15 skipped;瀏覽器 `test_stone_tablet_state_ui.py`、`test_spell_user_ui.py`、`test_board_side_zones_ui.py`、`test_auto_open_pick_ui.py` 72 passed。

## 5. Reconciliation(docs/specification-guide.md §13)

- [x] 5.1 同步 delta spec 回主 spec(`game-engine`、`card-effects`)。
- [x] 5.2 更新 `openspec/specs/game-engine/design.md`:P-048 的檢查點清單(移除 `end_phase_discard`、加上石版回復、M-047 放出、Ex-021 / E-042 的使用條件)與判斷時點的理由。
- [x] 5.3 更新 `openspec/specs/card-effects/design.md`:P-048 項改寫為「擋產生排定的動作、不擋已排定的棄牌」,石版捨棄受擋;確認狀態 `Confirmed`(使用者 2026-11-29),移除 `Inferred` 的「P-048 不擋卡片規則的強制離場」。E-042 / Ex-021 / M-047 相關敘述一併更新。
- [x] 5.4 檢查 `openspec/capability-map.md` 是否需要更新(涵蓋範圍不變,不用改)。

## Workflow follow-up

- 歸檔:`openspec archive p048-schedule-check -y`,提交(不含 todo.md),等使用者指示合併回 `dev`。
