# Tasks

## 1. 狀態與限制(引擎)

- [x] 1.1 先寫測試並確認失敗(game-engine「石版状態」各情境):不能用戰術、常駐效果與魔物效果失效、搭檔效果失效、不能裝搭檔、不能保護、負傷變石版後互斥。
- [x] 1.2 `MamodoSlot.petrified`、進入 / 回到健康的共用函式與事件、快照欄位;D2 的各限制。1.1 通過。

## 2. 選擇、回復與計數

- [x] 2.1 先寫測試並確認失敗:一般選擇排除、棄掉可選、一般回復不影響、效果計數不算、場上上限與魔物消失處理照算;掃描所有選魔物的效果節點。
- [x] 2.2 修改 `unselectable_by` 與選擇函式(D3)、回復函式;逐一分類 `len(...slots)`(D4),分類結果記在本檔。2.1 通過。
  - 實作紀錄:2.1 的測試在實作後才寫;之後暫時拿掉過濾,確認選擇、計數與掃描 3 項會失敗(其餘是維持原狀的規則)。
  - 選擇:`selectable_opponent_slots` / `selectable_own_slots` 加 `discard`;棄掉用的來源:E-019(`OwnMamodo(discard=True)`)、M-062(`OwnMamodoToDiscardKeepingField`)、E-054(`OpponentMamodoWithDiscardCostEffect`)。`OpponentPartneredMamodo(discard=True)` 選的是搭檔卡,石版魔物上的搭檔可被棄掉;E-010 借用(`usable_only`)排除石版魔物上的搭檔。M-? 的攻擊魔力來源(`attack_power_from`)與搭檔的裝備對象(`_partner_slots`、`partner_targets`)排除石版。
  - 計數分類:
    - 效果的計數(石版不算,`active_slots`):`has_two_or_more_mamodo`(E-021、E-040)、`OwnMamodoAndPartnerCount`(E-046)、E-048 的每隻魔物加魔力、戰術使用次數依同名魔物數(tree.py 依 `copies` 的規則)。
    - 場上判斷(石版算):`MAX_FIELD_MAMODO` 上限(engine.py、primitives.py、tree.py 的放出 / 分裂)、欄位計算、魔物消失處理(`not ps.slots`)、M-062 棄掉後場上要有魔物、E-042 結束階段棄掉。
    - 未改:ロブノス 合體 / 分裂(M-024 / M-025)依卡號數場上的卡,與選擇無關的結構判斷。

## 3. 結束階段

- [x] 3.1 先寫測試並確認失敗(game-engine「結束階段的石版魔物回復」「結束階段效果的解決順序」):回復、MP 不足、捨棄不能變 0 體、非回合玩家沒有、與 E-042 排序、回復的 MP 減少不觸發「效果讓 MP 減少」的條件。
- [x] 3.2 實作 `stone_recovery`(D5)與 NPC 決策。3.1 通過。
  - 實作紀錄:逾時代打為全部不處理;NPC 候選為「依魔力由高到低回復付得起的數量」與「全部不處理」。自我對戰樣本(6 場)石化 5 次、回復提示 20 次,NPC 都選不處理(模擬評估傾向保留 MP),流程沒有卡住。

## 4. 卡片

- [x] 4.1 確認 S-179 的生效時機(D7):戰鬥戰術效果預設在魔力勝負勝出後生效(使用者確認,2026-11-17)。
- [x] 4.2 先寫 S-179、Ex-097、E-060 依效果文的測試並確認失敗(含不能使用的情況、E-060 兩項的選擇與順序)。
- [x] 4.3 實作三張卡,移出尚未開放清單。4.2 通過。
- [x] 4.4 選不到對手魔物的攻擊戰術不能宣告(使用者回報 S-058 在對手只有石版魔物時仍可用;使用者決定改為不能宣告,S-057 待命比照,2026-11-17):先寫測試(S-058 / S-064 / S-179、S-121 的バランシャ、S-057 待命、快照 `condition_ok`、「攻擊」停用)並確認修正前失敗,再實作 `attack_target_condition_ok`(宣告驗證與快照共用)與 rider 的 `targets_opponent_mamodo`(S-179)。card-effects「攻防效果的宣告時確定」改為 MODIFIED。

## 5. 畫面

- [x] 5.1 先寫瀏覽器測試並確認失敗(battle-ui「石版状態的魔物呈現」「結束階段的石版魔物回復對話框」)。
- [x] 5.2 場上卡面、放大檢視標示、回復對話框、四語字串、規則頁的石版状態說明(規則頁目前寫明不說明石版機制,改為說明)。5.1 通過。
  - 實作紀錄:規則頁在「傷害、負傷與保護」段落加一條;i18n 的「不存在的機制」測試移除石版状態,改為檢查該段落有說明;battle-ui「規則頁的內容範圍」同步修改。

## 6. 驗證與文件

- [x] 6.1 快速測試組、相關瀏覽器測試、新的 slow 測試;`openspec validate stone-tablet-state --strict`。(快速組 2154 passed;非 slow 瀏覽器測試全部通過;新的 slow 自我對戰 9 項通過;validate 通過)
- [x] 6.2 更新 `game-engine/design.md`、`card-effects/design.md`(含撤銷「石版状態不實作」的記錄)、`battle-ui/design.md`、capability map。
- [x] 6.3 使用者確認:本機實際操作(石化、回復、捨棄、E-060)。(使用者確認,2026-11-17)
