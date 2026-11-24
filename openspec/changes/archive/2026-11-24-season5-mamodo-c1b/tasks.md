## 1. 測試(先寫並確認失敗)

- [x] 1.1 依效果文的行為測試(`tests/test_season5_mamodo_c1b.py`):M-087 的計數(疊放、石版状態、搭檔、MJ12)與 6 張門檻(錯誤碼精確比對)、選魔物整疊棄掉、石版魔物與受保護搭檔不能選;《見はり》3 張、之後放出的 -1000 但不受傷害、兩張疊加、不影響自己的魔物。(實作前 13 項全部失敗)

## 2. 實作

- [x] 2.1 引擎:`power_all` 持續效果與魔力明細。
- [x] 2.2 節點與選項規格;登記 4 張。
  - 實作紀錄:新節點起初與 S-033 既有的 `AddPowerToAllOpponentMamodo` 同名而蓋掉它(快速組抓到),改名為 `AddPowerToOpponentSide`。M-087 的選項加入石版守門測試的允許名單(石版魔物身上的搭檔可選)。
- [x] 2.3 前端:明細與作用中效果的文字(四語)。
- [x] 2.4 `pending_cards.json` 移除 4 張;`test_season5_cards` 的已實作集合。

## 3. 驗證與文件

- [x] 3.1 快速測試組、相關瀏覽器測試(grep 受影響的文字)、`openspec validate season5-mamodo-c1b --strict`。(快速組 2424 passed;相關瀏覽器測試 42 passed;自我對戰 9 局)
- [x] 3.2 reconciliation:`card-effects/design.md`(C1 段落補上 M-087 / 《見はり》與「すべて」的原則)、capability map。
- [x] 3.3 使用者確認。(2026-11-24 使用者同意歸檔;S-033 另開修正)
