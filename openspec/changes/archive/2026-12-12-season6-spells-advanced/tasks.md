## 1. 測試(先寫並確認失敗)

- [x] 1.1 依效果文的行為測試(`tests/test_season6_spells2.py`):14 張各至少一項;涵蓋擲幣正 / 反、由正確的玩家選擇、選不到對象時不能宣告、S-185 與反擊的順序由回合玩家選、S-191 自己魔書的保護、S-181 傷害 1 不無效與非魔物攻擊、S-189 被防止棄掉時不棄キッド、S-218 健康的保護者也棄掉、PR-023 被完全保護不觸發與兩張各觸發一次、S-195 在對手開始階段生效、S-210 第 2 次費用 0;錯誤碼精確比對。

## 2. 實作

- [x] 2.1 引擎:`battle_effect`、`on_lose`、S-181 補【カウンター】(`HOUSE_RULE_FIELDS`)、PR-023 掛勾與整場待命、`protect_discard_battle`、S-210 的費用明細。
- [x] 2.2 新節點與登記 14 張(D3)。
- [x] 2.3 前端:新的費用明細或待命如需文字,補四種語言的 i18n。
- [x] 2.4 從 `pending_cards.json` 移除 14 張;更新 `test_season6_cards` 的已實作集合;這批卡的自我對戰(slow)。

## 3. 驗證與文件

- [x] 3.1 快速測試組、相關瀏覽器測試、新 slow 測試;`openspec validate season6-spells-advanced --strict`。
- [x] 3.2 Reconciliation:`card-effects/design.md`、`game-engine/design.md`、capability map。
- [x] 3.3 todo.md:移除 season6-spells-advanced。
- [x] 3.4 使用者確認(2026-12-12 歸檔合併;D5 的解讀未另行確認,維持 `Inferred`)。
