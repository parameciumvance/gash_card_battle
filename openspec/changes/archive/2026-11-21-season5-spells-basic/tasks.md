## 1. 測試(先寫並確認失敗)

- [x] 1.1 依效果文的行為測試:非香草的 18 張各至少一項,涵蓋擲幣正 / 反、S-164 防禦被無效、S-177 選不到時不能宣告與由攻擊方選擇、S-169 攻防兩種、Ex-086 這場與之後的攻擊、S-159 名稱完全相符;香草與 S-147 以參數化測試驗證傷害與防禦獲勝時無效。

## 2. 實作

- [x] 2.1 新節點與引擎(D2):`Recall`、`ZeroOpponentAttrSpellPowerInBattle`、`NegateOpponentAttacksUpTo`、`NamedSpellsCostZeroThisTurn`;S-174 的分段函式。
- [x] 2.2 登記 18 張(D1);i18n 魔力明細 / 費用明細的新項目。
  - 實作紀錄:作用中效果清單(`test_every_effect_kind_and_flag_has_i18n_text`)要求新的持續效果 `negate_attack_upto`、`spell_cost_zero_named` 有文字;S-159 與 PR-010 的戰術名稱在前端經 `localName` 換成該語言的卡名(PR-010 原本直接顯示日文原名,使用者同意一併修正;瀏覽器測試 `test_season5_spells_ui.py` 修正前失敗)。
- [x] 2.3 `pending_cards.json` 移除 28 張;`test_season5_cards` 的已實作集合。

## 3. 驗證與文件

- [x] 3.1 快速測試組、相關瀏覽器測試、新 slow 測試(這批卡的自我對戰);`openspec validate season5-spells-basic --strict`。(新測試 56 項,修正前 34 項失敗(另 2 項是測試寫錯,修正後暫時拿掉登記確認會失敗);快速組 2244 passed;相關瀏覽器測試 51 passed;自我對戰 9 局)
- [x] 3.2 reconciliation:`card-effects/design.md`「第 5 賽季第 1 批戰術的解讀」、capability map。
- [x] 3.3 使用者確認。(2026-11-21 使用者同意歸檔)
