## 1. 依效果文的測試(先寫,確認實作前失敗)

- [x] 1.1 M-114:宣告後石版魔物支付 MP 1 以《格闘》攻擊(6000、傷害 2);之後放出的也有;下一回合消失;パティ本身與非石版魔物沒有(`attack.no_mamodo_attack`);場上第 2 張 M-114 同回合被拒絕(`ability.used`,同一效果),重複賦予只有 1 個(目前卡池沒有能再用《地獄の天使》的卡,以重複的 modifier 模擬);沒有石版魔物也能宣告;MP 不足被拒絕。
- [x] 1.2 S-207 / S-208:ガンツ擁有攻擊(傷害 2 / 3);兩張同時作用時各自可用、各 1 次(`attack.used`);沒指定時被拒絕(`attack.ability_required`);期間到下一個自己回合結束。
- [x] 1.3 既有魔物效果攻擊(M-027、S-113、S-165)只有一個時省略 `ability` 照舊。

## 2. 引擎

- [x] 2.1 `mamodo_attack_specs` 與 `mamodo_attack_spec(ability=)`;賦予的以來源卡號區分、同來源一筆。
- [x] 2.2 `declare_attack` 的 `ability`、`battle_in` / `interrupted_attack` / 戰鬥準備帶 `ability`;錯誤碼 `attack.ability_required`。
- [x] 2.3 `granted_attack` 的 `mp_cost` 與 `stone_tablet`;節點 `GrantStoneTabletsAttack`。
- [x] 2.4 登記 M-114、S-207、S-208;自尚未開放清單移除,更新 `tests/test_season6_cards.py` 的 `IMPLEMENTED`。

## 3. API / UI / NPC

- [x] 3.1 快照 `mamodo_attacks`(取代 `mamodo_attack` / `mamodo_attack_used`),更新既有測試。
- [x] 3.2 前端每項一個按鈕、送出 `ability`、賦予的附來源卡名;i18n `ui.mamodo_attack_from`、`error.attack.ability_required`(四語)。
- [x] 3.3 NPC 候選逐項列出;重新宣告帶 `ability`。
- [x] 3.4 瀏覽器測試:兩個按鈕與送出內容。

## 4. 驗證與規格

- [x] 4.1 快速組、相關瀏覽器測試(grep `mamodo_attack` 的 UI 測試)全數通過。
- [x] 4.2 reconciliation:主規格同步、`card-effects` / `game-engine` 的 design.md 記錄解讀與理由、capability map。

## 記錄

- 快速組 2819 個、非瀏覽器全部 3102 個(含自我對戰,NPC 候選改了)通過;相關瀏覽器測試(`mamodo_attack` 相關的 4 檔與新增的 `test_granted_abilities_ui.py`)37 個通過。
- 規格:`魔物效果攻擊` 加上多個效果的段落會超過 500 字,改為新增獨立需求「一隻魔物的多個魔物效果攻擊」。
- 「兩張 M-114 都使用」在規則上不可能(同一效果每回合 1 次),Q2 的不疊加以重複的賦予驗證。
- 使用者回饋:賦予的效果名稱(《巨大な腕》等)沒有顯示。按鈕改為顯示名稱(從來源卡效果文取出,依顯示語言),並測試所有賦予卡在四種語言都取得到。
- 使用者回饋:戰鬥舞台也要顯示效果名稱。引擎帶出賦予的卡(`granted_by` / `attack_granted_by`,只在賦予時加,既有戰鬥的 golden 不變),舞台列出魔物與賦予的卡、標籤 / 提示 / 記錄附效果名稱;新增引擎與舞台測試。
- 使用者回饋:來源卡放進對決卡面不對。改為卡面只放魔物,標籤寫「魔物效果攻擊《效果名》」並附來源卡小圖示(進入戰鬥確認的提示也是),舞台測試改為檢查卡面與小圖示。
- 使用者回饋:標籤太長,要的是戰術格放文字加小圖示。標籤與提示恢復原文字,戰術格改放「魔物效果攻擊」、效果名稱與來源卡小圖示;舞台測試改為檢查戰術格。
