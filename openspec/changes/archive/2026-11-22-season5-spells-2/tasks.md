## 1. 測試(先寫並確認失敗)

- [x] 1.1 依效果文的行為測試(`tests/test_season5_spells2.py`):8 張各至少一項,涵蓋 S-166 / S-168 正反面與由攻擊方選擇、S-166 選不到時不能宣告(錯誤碼精確比對)、S-168 先魔書後魔物、S-167 少選與 M-049 保護的搭檔選不到、S-172 付 MP 保護與 MP 不足、代價不受「MP 不會被減少」影響、S-155 解除不能保護與防禦被無效、S-165 / S-171 每回合 1 次且不影響魔物本身效果的次數、S-173 張數。(實作前 23 項失敗)

## 2. 實作

- [x] 2.1 引擎:`RepeatWhile` 與 `_ascend`;`GrantFamilyAttack` 與 `mamodo_attack_spec`;rider 的 `protect_mp_cost` 與保護決策;限定範圍的 `ProtectAnyway`。
  - 實作紀錄:S-168 的「この順で」以傷害項目的 `step` 分段,受方只在同一段內決定順序(`damage_order`);`RepeatWhile` 的單元測試在 `tests/test_effect_tree.py`(拿掉 `_ascend` 的分支時失敗)。
- [x] 2.2 新節點:`UnhandledOpponentMamodo`、`AddToBattleList`、`OpponentNonMamodoCards`、`DiscardPicksRemain`、`DiscardRememberedOpponentCards`、`PartnerCardsInOpponentDiscard`;登記 8 張(D1)。
- [x] 2.3 前端:保護對話框顯示 MP 代價;`choice.title.pick_opponent_non_mamodo_card`;作用中效果(`granted_attack`、限定範圍的 `protect_anyway`)的文字(四語)。(`tests/test_season5_spells2_ui.py`,保護代價的測試在前端修改前失敗)
- [x] 2.4 `pending_cards.json` 移除 8 張;`test_season5_cards` 的已實作集合。
  - 守門測試的名單:S-166 加入「S-057 不改變的已指定對象戰術」;S-155 / S-172 加入限制種類的排除名單(解除限制 / 保護的代價);S-167 的選項可列石版魔物身上的搭檔(選搭檔卡來棄掉)。

## 3. 驗證與文件

- [x] 3.1 快速測試組、相關瀏覽器測試、新 slow 測試(這批卡的自我對戰);`openspec validate season5-spells-2 --strict`。
- [x] 3.2 reconciliation(含使用者確認後的 S-172 限制、S-115 修正):`card-effects/design.md`「第 5 賽季第 2 批戰術的解讀」、`effect-tree/design.md`(`RepeatWhile` 的上溯)、capability map。
- [x] 3.3 使用者確認。(2026-11-22 使用者同意歸檔)
