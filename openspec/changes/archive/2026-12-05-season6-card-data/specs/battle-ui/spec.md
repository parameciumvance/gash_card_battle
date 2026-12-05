# Spec Delta

## MODIFIED Requirements

### Requirement: 規則頁的賽季段落
規則頁 SHALL 有「賽季」段落(段落 id `seasons`):說明文字取自內容檔,說明一張卡屬於最早包含它的賽季、魔書的賽季是其中最晚的卡的賽季、房間或牌桌選定賽季後雙方魔書都依此驗證。段落 SHALL 以表格列出每個可選的賽季(`selectable`;已定義但還不能選的賽季 MUST NOT 列出):各卡號前綴(M、S、P、E、PR、Ex)可用的編號範圍(該賽季沒有的前綴標示為無),以及這個賽季新增的產品(以目前語言的產品名稱,不列再收錄產品)。表格 MUST 由 `data/seasons.json` 與卡片資料產生,MUST NOT 寫死在內容檔。`special` 指定的卡 SHALL 都另外註明:屬於可選賽季的(如 Ex-100 屬第 3 賽季)註明所屬賽季;屬於不可選賽季的註明目前不能選(如 PR-020~022 屬第 7 賽季),不論那個賽季是否已有前綴的定義。

#### Scenario: 查閱賽季範圍
- **WHEN** 玩家開啟規則頁並跳到「賽季」段落
- **THEN** 表格的第 1 賽季列出 M-001〜015、S-001〜028、P-001〜009、E-001〜015、PR-001〜002,Ex 為無,新增產品為 LEVEL:1
- **THEN** 第 3 賽季列出 M 到 069、PR 到 010、Ex 到 048,新增產品含 LEVEL:3 與魔本拡張シート LEVEL:2
- **THEN** 第 4 賽季列出 M 到 085、PR 到 013,新增產品含 LEVEL:4
- **THEN** 第 5 賽季列出 M 到 107、PR 到 018、Ex 到 098,新增產品含 LEVEL:5、LIMITED EDITION Ⅱ 與魔本拡張シート LEVEL:4
- **THEN** 表格下方註明 Ex-100、Ex-101 屬第 3 賽季,Ex-000、Ex-099 屬第 4 賽季
- **THEN** 另註明 PR-020、PR-021、PR-022 屬第 7 賽季,目前不能選;表格沒有第 6、7 賽季(還不能選)

#### Scenario: 範圍跟著定義檔
- **WHEN** `data/seasons.json` 的第 3 賽季 M 上限改為 70
- **THEN** 規則頁的表格顯示 M 到 070,內容檔不需修改

#### Scenario: 開放新賽季
- **WHEN** `selectable` 加入 5
- **THEN** 表格出現第 5 賽季,內容檔不需修改

### Requirement: 身分行的寫法
身分行 SHALL 依目前語言組成,名字用該語言的卡名(對應的魔物 / 搭檔沒有卡片時,用搭檔名譯名表):

| 卡 | ja | zh-TW | en |
|---|---|---|---|
| 戰術 | ガッシュ・ベル第1の術 | 賈修・貝爾第1咒語 | Zatch Bell's 1st Spell |
| 戰術(編號 X) | ゼオン第Xの術 | 傑昂第X咒語 | Zeno's Xth Spell |
| 多魔物戰術 | ガッシュ・ベル/ティオの術 | 賈修・貝爾/蒂歐的咒語 | Spell of Zatch Bell / Tia |
| 指令戰術 | コマンド | 指令 | Command |
| 專用指令 | ビクトリーム専用コマンド | 勝利V老大專用指令 | Victoream-only Command |
| 魔物 | パートナー＝高嶺清麿 | 搭檔:高嶺清麿 | Partner: Kiyo Takamine |
| 搭檔 | 魔物＝ガッシュ・ベル | 魔物:賈修・貝爾 | Mamodo: Zatch Bell |

多魔物戰術(`joint_mamodo`,沒有術號)列出每一隻魔物,以「/」(en「 / 」)分隔。W魔物的兩個搭檔以該語言的分隔符號並列;沒有搭檔的魔物(PR-012)、事件、MJ12 MUST NOT 顯示身分行。

#### Scenario: 魔物與 W魔物
- **WHEN** 語言為日文,分別開啟 M-001 與 M-103 的放大檢視
- **THEN** M-001 顯示「パートナー＝高嶺清麿」;M-103 顯示兩個搭檔

#### Scenario: 多魔物戰術
- **WHEN** 分別以日文、繁中、英文開啟 PR-026 的放大檢視
- **THEN** 依序顯示「ガッシュ・ベル/ティオの術」「賈修・貝爾/蒂歐的咒語」「Spell of Zatch Bell / Tia」

#### Scenario: 專用指令
- **WHEN** 分別以日文、繁中、英文開啟 S-213 的放大檢視
- **THEN** 依序顯示「ビクトリーム専用コマンド」「勝利V老大專用指令」「Victoream-only Command」
