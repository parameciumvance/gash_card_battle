## 1. 資料

- [x] 1.1 先寫測試並確認失敗:`cards.json` 的 MJ-007 `ad` 為 `A`、`cards_ja.csv` 仍為空。
- [x] 1.2 `HOUSE_RULE_FIELDS`(D1);`KNOWN_DATA_GAPS` 註解「官方頁面」更正為「atwiki 卡頁」;重新產生 `cards.json`。

## 2. 場上卡的效果攻擊(MJ-007)

- [x] 2.1 先寫測試並確認失敗:正面 / 反面、對手回合被拒、每回合 1 次、插入行動後重新宣告、Ex-054 鎖定、MJ-005 加成、Ex-075 / Ex-086 適用、S-157 與 M-026 不適用、反擊傷害打魔書、反面不消耗「下一場戰鬥」的待命。
- [x] 2.2 實作 D2;盤點 `attack_spell is None` / `attack_slot` 的使用處(結果記在這裡)。2.1 通過。
  - 盤點:`attack_spell is None` 的 13 處中,只有 `_attack_damage_amount` 對 M-005 類「依魔物的傷害加值」以它判斷魔物效果攻擊,改用 `is_mamodo_effect_attack`;其餘(合計魔力的固定值分支、攻擊戰術名稱、戰術無效、Ex-031 / M-057 的 `spell_only`、M-031 的合計魔力門檻)都是「是否戰術攻擊」,場上卡的攻擊照樣算非戰術。`attack_slot` 的 12 處在 None 時都因找不到魔物槽而略過(P-003 / P-004 的加成、M-043 類條件、P-012、攻擊者的家族)。
  - 測試紀錄:Ex-075「術以外による攻撃」尚未實作(第 5 賽季魔物批次),實作時補「MJ-007 被 Ex-075 無效」的測試;M-026 不詢問、Ex-086、MJ-005、反擊已涵蓋。

## 3. 其他卡

- [x] 3.1 先寫測試並確認失敗:MJ-008 / 010 / 011(攻防、魔物效果攻防不加、Ex-054)、MJ-009、MJ-012(任意頁、同名、本回合不能再用、沒有可選時不能使用)、P-054(自己回合 / 對手回合使用的到期回合、12 張與 11 張、禁止翻頁)。
- [x] 3.2 實作 D3〜D5;`pending_cards.json` 移除 7 張;`test_season5_cards` 的已實作集合。3.1 通過。

## 4. 前端與 NPC

- [x] 4.1 先寫瀏覽器測試並確認失敗:獨立卡區的「攻擊」按鈕與停用原因、對決舞台的攻方顯示。
- [x] 4.2 實作 D6(i18n 四語)。4.1 通過。

## 5. 驗證與文件

- [x] 5.1 快速測試組、相關瀏覽器測試、新的 slow 測試(MJ12 魔書的自我對戰);`openspec validate season5-mj12 --strict`。(新測試 37 項 + 瀏覽器 4 項;快速組 2273 passed;相關瀏覽器測試 58 passed;自我對戰 9 局,NPC 會用 MJ-007 攻擊、MJ-009、MJ-012、P-054)
- [x] 5.2 reconciliation:`game-engine/design.md`(場上卡攻擊、指定回合待命)、`card-effects/design.md`(第 5 賽季 MJ12 的解讀)、`card-data/design.md`(自家規則覆寫)、`battle-ui/design.md`、capability map。
- [x] 5.3 使用者確認。(2026-11-21 使用者同意歸檔)
