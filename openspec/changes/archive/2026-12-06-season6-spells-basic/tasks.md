## 1. 測試(先寫並確認失敗)

- [x] 1.1 依效果文的行為測試(`tests/test_season6_spells.py`):
  - 非香草的 17 張各至少一項。
  - 涵蓋:擲幣正面與反面;S-204 由使用者選擇,而且不能略過;S-183 攻擊追加 0 / 1 / 2、防禦不詢問;S-204 防禦正面時不詢問、魔力 +2000;S-216 第 3 次被拒絕;S-220 之後的攻擊被拒絕(含魔物效果攻擊);S-199 的 M-049 留下;S-206 沒有事件卡時只檢視;S-221 兩種順序與沒有負傷魔物的情況;S-184 / S-217 用於防禦時不擲幣。
  - 香草卡與 S-182 / S-186 以參數化測試驗證傷害與防禦獲勝時無效。
  - 錯誤碼精確比對。
  - 實作紀錄:新測試 50 項,修正前 32 項失敗(其餘是反面或沒有效果的情況);S-180 的測試原本因攻擊方魔物寫錯而失敗,修正後另以暫時拿掉登記的方式確認會因 MP 沒減少而失敗。
- [x] 1.2 瀏覽器測試:追加費用按鈕只列出非 0 的增加量(S-183、S-097),以及 S-204 的選項文字。(`tests/test_season6_spells_ui.py` 3 項,以修改前的 `app.js` 執行時都失敗)

## 2. 實作

- [x] 2.1 新節點 `DiscardAllOpponentPartners`(D2);S-216 的固定次數;D5 的 `DamageCounts()` 與追加費用在非反擊防禦時移除傷害。
- [x] 2.2 登記 17 張(D1)。
- [x] 2.3 前端 `choiceLabel` 的追加費用文字與 S-204 的選項標籤;四種語言的 i18n(zh-CN 用 `tools/build_zh_cn.py` 產生)。
- [x] 2.4 從 `pending_cards.json` 移除 24 張;更新 `test_season6_cards` 的已實作集合;加入這批卡的自我對戰(slow)。(9 局都正常結束)

## 3. 驗證與文件

- [x] 3.1 跑快速測試組、相關瀏覽器測試(用 grep 找出呼叫 `choiceLabel` 或斷言追加費用文字的測試檔)、這次新增的 slow 測試;`openspec validate season6-spells-basic --strict`。(快速組 2895 passed;相關瀏覽器測試 13 個檔案 75 passed;自我對戰 9 局通過;change 與全部規格 strict 驗證通過)
- [x] 3.2 Reconciliation:
  - `card-effects/design.md` 新增「第 6 賽季第 1 批戰術的解讀」。
  - `battle-ui/design.md` 記錄追加費用文字的修改。
  - 必要時更新 capability map。
- [x] 3.3 todo.md:在「released level 5/16」下列出第 6 賽季剩下的批次(advanced 的解讀細節記在本 change 的 design.md;season6-mamodo 含 PR-025、season6-partners-events 含 PR-019〜PR-022),隨歸檔一起提交。
- [x] 3.4 使用者確認。(2026-12-06 使用者指示歸檔合併;todo 依使用者要求精簡為第 6 賽季批次清單)
