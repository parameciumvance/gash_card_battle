## 1. 測試(先寫並確認失敗)

- [x] 1.1 依效果文的行為測試(`tests/test_season5_events.py`):11 張各至少一項,涵蓋 E-055 各裝搭檔路徑與離場後解除、E-056 之後放出 / 疊上的卡不擋、E-057 搭檔留著與封鎖、E-058 正面次數分支與子階段、E-059 兩者都變化才設定待命與結束階段兩個分支、Ex-093 順序選擇、Ex-094 只列本回合進入的、Ex-095 使用條件(石版状態不算)、Ex-098 0 與上限、PR-014 對手棄不掉與離場解除、PR-016 放回的不能再放出與場上只有 1 隻的限制(錯誤碼精確比對)。(實作前全部失敗)

## 2. 實作

- [x] 2.1 引擎:NO_PARTNER_ATTACH 與裝搭檔的路徑;綁卡的魔物效果封鎖;PR-014 的搭檔保護;`end_phase_present` 結束階段待命。
  - 實作紀錄:獨立卡區的卡的啟動效果,指令與快照原本沒把那張卡傳給 `ability_block`,FIELD_LOCKED 沒有作用(Ex-054 也受影響);改傳那張卡,`test_ex054_also_blocks_mj12_ability` 在修正前失敗。
- [x] 2.2 新節點與選項規格;登記 11 張(D1);Ex-054 改用共用節點。
- [x] 2.3 前端:新決策種類、選項標籤、作用中效果文字(四語);搭檔 / 獨立卡區封鎖的文字依 `phase` 區分戰鬥階段(Ex-054)與整回合(E-056)(`tests/test_season5_events_ui.py`,修改前失敗)。
- [x] 2.4 `pending_cards.json` 移除 11 張;`test_season5_cards` 的已實作集合;守門測試的名單。

## 3. 驗證與文件

- [x] 3.1 快速測試組、相關瀏覽器測試、新 slow 測試(這批卡的自我對戰);`openspec validate season5-events --strict`。
- [x] 3.2 reconciliation:`card-effects/design.md`「第 5 賽季事件卡的解讀」、capability map。
- [x] 3.3 使用者確認。(2026-11-23:Ex-054 也擋 MJ12 啟動效果、Ex-054 改成與 E-056 一致;同意歸檔)
