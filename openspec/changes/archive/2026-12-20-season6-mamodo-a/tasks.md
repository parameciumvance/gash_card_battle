# Tasks

## 1. 測試(先寫並確認失敗)

- [x] 1.1 `tests/test_season6_mamodo_a.py`:9 張依效果文的行為測試,涵蓋 delta spec 的每個情境、擲幣正反、非法選擇(`choose.invalid`)、使用條件不成立;錯誤碼精確比對;確認失敗原因正確。
- [x] 1.2 M-126 的放出條件:一般放出、以效果從魔書與棄牌區放出、先棄後放、Ex-046 連續放出、結束階段強制放出、石版状態不算,各至少一項;第 1 頁構築驗證涵蓋 M-126、疊放、W 魔物與一般魔物。

## 2. 實作

- [x] 2.1 M-110 與 M-111:事件卡的限制與費用。
- [x] 2.2 M-126:放出條件的共用函式、構築驗證、攻防登記。
- [x] 2.3 M-118 的選擇節點;M-113 的名稱條件;M-127 的場上名稱條件。
- [x] 2.4 登記 M-112、M-113、M-118、M-122、M-127、M-130。
- [x] 2.5 前端:構築檢查;M-118 一張都沒選時的確認;新錯誤碼、選項提示與停用原因的四語言文字;作用中效果列出 M-110 的限制(比照 P-038)。
- [x] 2.6 從 `pending_cards.json` 移除 9 張;更新 `test_season6_cards` 的已實作集合;加入這批卡的自我對戰(slow)。

## 3. 驗證與文件

- [x] 3.1 瀏覽器測試:M-110 使事件卡停用並顯示原因;M-118 的逐張選擇與一張都沒選的確認(取消後仍可選);M-126 在魔物不足時的停用原因。
- [x] 3.2 跑快速組、相關瀏覽器測試、新的 slow 測試;`openspec validate season6-mamodo-a --strict`。
- [x] 3.3 Reconciliation(指南 §13):同步 delta spec;`card-effects/design.md` 加入 D4 的解讀與確認狀態;`game-engine/design.md` 記錄放出條件與事件卡限制;檢查 capability map。以 `openspec validate --specs` 確認。
- [x] 3.4 todo.md:`season6-mamodo` 改列剩下的 b〜e 批。

## Workflow follow-up

- 使用者確認後歸檔,提交並以 `--no-ff` 合併回 `dev`。
