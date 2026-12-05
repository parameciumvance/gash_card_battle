## MODIFIED Requirements

### Requirement: 卡片資料轉換
`data/cards.json` SHALL 由 `data/cards_ja.csv`(日文權威來源的抓取結果)轉換產生,而非由 xlsx 抽取。轉換 MUST 涵蓋該檔全部列(含未存在於舊 xlsx 來源的卡號),欄位對應規則(`cards.json` 不含卡圖連結,卡圖來源見「卡圖資產與備援」;`sets` 見「收錄產品資料」;其餘欄位見「魔物家族識別鍵的推導」「power 欄位的解析」「戰術屬性與效果圖示的轉換」):

- `name_ja`/`effect_ja`(欄位命名反映實際內容為日文,對應 `CardDef.name_ja`/`effect_ja`)MUST 直接對應 `cards_ja.csv` 的 `name_ja`/`effect_ja`。
- `ad`/`class`/`cost`/`damage` MUST 直接對應同名或同語意欄位;`damage` 為「?」(傷害依效果決定)時 `damage` MUST 為 null 並另設 `damage_variable: true`。

#### Scenario: 變身形態魔物卡的家族識別鍵推導
- **WHEN** 轉換 M-007(`name_ja` 為「ゴフレ（変身後）」)
- **THEN** 該卡 `related_mamodo` 為「ゴフレ」,與 M-006(基礎形態,`related_mamodo` 亦為「ゴフレ」)及該家族戰術卡/搭檔卡(如 S-012、P-004,其 `related_mamodo_ja` 為「ゴフレ」)相等

#### Scenario: power 格式還原
- **WHEN** `cards_ja.csv` 某卡的 `power` 為「+4000」
- **THEN** 轉換後 `cards.json` 該卡的 `power` 為 `{"bonus": 4000}`

#### Scenario: 戰術卡以外不填屬性
- **WHEN** 轉換一張魔物卡或搭檔卡
- **THEN** 該卡 `attr_name` 為 null,不論其 `effect_ja` 開頭是否含《技能名》

#### Scenario: 非バトル術卡的 effect_icon 轉換
- **WHEN** 轉換一張 `effect_icon_ja` 為「非バトル」的戰術卡(如 S-041)
- **THEN** 該卡 `effect_icon` 為 `"nonbattle"`

#### Scenario: 轉換涵蓋來源全部卡號
- **WHEN** 轉換執行完成
- **THEN** `cards.json` 的卡號集合與 `cards_ja.csv` 完全一致(卡數相同,無遺漏、無多餘)

#### Scenario: 傷害依效果決定的戰術卡
- **WHEN** 轉換 `damage` 為「?」的 S-061
- **THEN** 該卡 `damage` 為 null,`damage_variable` 為 true

#### Scenario: cards.json 不含卡圖連結
- **WHEN** 轉換執行完成
- **THEN** 每張卡都沒有 `image_url` 欄位(卡圖來源見「卡圖資產與備援」)

### Requirement: 預組魔書資料
`data/decks/` 的每個預組 SHALL 以 32 個頁位依序對應卡號,並記錄來源(各預組的來源見「預組魔書的來源」)。載入時 MUST 驗證構築合法性(32 頁全滿、第 1 頁魔物、最後一頁戰術、中級 12 頁後、上級 22 頁後、同號 ≤4、魔物 ≤8、不含尚未開放的卡)且每個卡號存在於 cards.json。每個預組 SHALL 有 `name_key`,其名稱在四種語言的介面字典中都有翻譯。

#### Scenario: 預組魔書通過驗證
- **WHEN** 引擎載入 level1.json
- **THEN** 驗證通過:P01=M-001、P32=S-005(上級,位於 22 頁後)、S-001×3 未超限

#### Scenario: 非法魔書被拒
- **WHEN** 載入一份第 1 頁不是魔物卡的魔書資料
- **THEN** 載入失敗並回報違反的規則

#### Scenario: 第三系列預組依魔本頁頁序
- **WHEN** 載入 gash-nakama.json 與 zeon.json
- **THEN** 兩者通過驗證,gash-nakama 的 P01 為 M-048、P32 為 S-091,zeon 的 P01 為 M-051、P32 為 S-101,32 頁與 atwiki 魔本頁一致

#### Scenario: 參考牌組
- **WHEN** 載入 ref-zeon-baltro-s2.json 與 ref-brago-s2.json
- **THEN** 兩者通過驗證,ref-zeon-baltro-s2 的 P01 為 M-029、P32 為 S-049,ref-brago-s2 的 P01 為 M-011、P32 為 S-036,賽季皆為第 2 賽季

#### Scenario: 魔界王決定戦的優勝魔本
- **WHEN** 載入 ref-makai-1-junior、ref-makai-1-middle、ref-makai-1-senior、ref-makai-2-junior、ref-makai-2-middle、ref-makai-2-senior
- **THEN** 六副都通過驗證,32 頁與 atwiki 魔本リスト一致(例:ref-makai-1-junior 的 P01 為 M-030、P32 為 S-021;ref-makai-2-junior 的 P01 為 M-053、P32 為 S-036);第 1 回(2003-11)三副為第 2 賽季,第 2 回(2004-03)三副為第 4 賽季

### Requirement: atwiki 戰術卡與搭檔卡的對應魔物
- 戰術卡:尾行符合「<魔物名>第N の術」格式(N 為數字或「X」)(魔物名可包在 `<a>` 連結中,或為純文字,兩者皆 MUST 支援)時,SHALL 取魔物名存入 related_mamodo_ja、取 N 存入 spell_no(數字照原文,「X」/「Ｘ」存為「X」),並排除於效果文之外;段落若為「コマンド」(指令戰術,不屬於特定魔物,對應英文 `related_mamodo: "Command: All"`),related_mamodo_ja MUST 存為「コマンド」、spell_no 為空,並排除於效果文之外。其他尾行見「多魔物戰術與專用指令的尾行」。
- 搭檔卡:尾行符合「魔物＝<名字>」格式(純文字,無連結)時,SHALL 取名字存入 related_mamodo_ja 並排除於效果文之外。
- 戰術卡與搭檔卡 MUST 有 related_mamodo_ja(必填);解析不出時,若卡號登記於已知資料缺漏清單 MUST 套用登記的覆寫值,否則 MUST raise。此檢查在尾行解析完成後進行,與資料頭 token(ad/power)的必填檢查各自獨立。

#### Scenario: 搭檔卡解析對應魔物
- **WHEN** 解析一張搭檔卡,資料區塊最後一行為「魔物＝ガッシュ・ベル」
- **THEN** related_mamodo_ja 為「ガッシュ・ベル」,該行不出現在 effect_ja 中

#### Scenario: 戰術卡的魔物名無連結時仍可解析
- **WHEN** 解析一張戰術卡,尾段為純文字「<魔物名>第N の術」,魔物名沒有包在 `<a>` 連結中
- **THEN** related_mamodo_ja 正確解析為該魔物名

#### Scenario: 指令戰術不屬於特定魔物
- **WHEN** 解析一張戰術卡,尾段為「コマンド」
- **THEN** related_mamodo_ja 存為「コマンド」,spell_no 為空,該段落不出現在 effect_ja 中

#### Scenario: 戰術卡/搭檔卡缺少對應魔物身分且未登記已知缺漏時報錯
- **WHEN** 一張戰術卡或搭檔卡讀完效果文仍解析不出 related_mamodo_ja,且卡號未登記於已知資料缺漏清單
- **THEN** raise ValueError,不產出該卡的殘缺資料列

#### Scenario: 已知資料缺漏套用登記的對應魔物覆寫值
- **WHEN** 一張登記於已知資料缺漏清單的搭檔卡(如 P-018,頁面尾行寫成「パートナー＝X」而非「魔物＝X」)解析不出 related_mamodo_ja
- **THEN** 套用清單中登記的覆寫值,不 raise

#### Scenario: 戰術編號
- **WHEN** 解析尾段為「ガッシュ・ベル第1の術」的 S-001 與「ゼオン第Xの術」的 S-100
- **THEN** spell_no 依序為「1」與「X」

#### Scenario: 多魔物戰術的尾行
- **WHEN** 解析尾段為「ガッシュ・ベル / ティオ の術」的 PR-026 與「ガッシュ・ベル/キャンチョメ/ウマゴンの術」的 PR-027
- **THEN** related_mamodo_ja 依序為「ガッシュ・ベル/ティオ」與「ガッシュ・ベル/キャンチョメ/ウマゴン」,spell_no 為空,該段落不出現在 effect_ja 中

#### Scenario: 專用指令的尾行
- **WHEN** 解析尾段為「ビクトリーム専用コマンド」的 S-213
- **THEN** related_mamodo_ja 為「ビクトリーム専用コマンド」,spell_no 為空,effect_ja 不含「ビクトリーム専用」

#### Scenario: 單一魔物沒有術號
- **WHEN** 一張戰術卡的尾段為「ガッシュ・ベルの術」,卡號未登記於已知資料缺漏清單
- **THEN** raise ValueError(缺少對應魔物),不視為多魔物戰術

### Requirement: 日文與英文卡片文字
日文與英文的卡片文字 SHALL 各存於獨立檔 `data/cards.ja.json`、`data/cards.en.json`,與 `data/cards.zh-TW.json` 相同結構(以卡號為 key,含 `name`、`name_ja`、`attr`、`effect`),涵蓋 `cards.json` 的全部卡號。修改這兩個檔 MUST NOT 影響 `cards.json` 的數值與邏輯。

- `cards.ja.json` SHALL 由工具自 `data/cards_ja.csv` 產生,不手動編輯:`name` 與 `name_ja` 為 `name_ja`;`effect` 為 `effect_ja`;`attr` 對戰術卡為 `attr_ja`(元素),對魔物卡與搭檔卡為 `effect_ja` 中第一個《》括起的效果名,沒有時為 null。
- `cards.en.json` 各欄的來源見「英文卡片文字的來源」。

#### Scenario: 日文文字與權威來源一致
- **WHEN** 比對 `cards.ja.json` 與 `data/cards_ja.csv`
- **THEN** 每張卡的 `name` 與 `effect` 與該檔的 `name_ja`、`effect_ja` 完全相同

#### Scenario: 魔物的日文效果名
- **WHEN** 產生 M-001 的日文文字
- **THEN** `attr` 為「やさしい王様」(取自效果文開頭的《やさしい王様》)

#### Scenario: 英文涵蓋全部卡片
- **WHEN** 檢查 `cards.en.json`
- **THEN** `cards.json` 的每個卡號都有非空的英文 `name` 與 `effect`,M-001 的 `name` 為「Zatch Bell」

#### Scenario: 卡表缺漏的戰術元素
- **WHEN** 產生 S-091 的英文文字(卡表屬性欄為「-」,日文元素為「雷」)
- **THEN** `attr` 為「Thunder」(卡表中其他雷屬性戰術的英文)

#### Scenario: 日文沒有效果名的卡
- **WHEN** 產生 Ex-001(白板魔物,卡表的效果名為「Strong Resolve」)的英文文字
- **THEN** `attr` 為 null

### Requirement: 已知的收錄產品與風味文錯誤
抓取工具 SHALL 登記 atwiki 卡頁上已確認的風味文 / 收錄產品錯誤並在解析時修正;頁面上找不到登記的錯誤原文時 MUST 報錯,由人工確認後更新登記。目前登記(其餘見「其他已登記的來源錯誤」):

- E-024 的風味文有兩行(原版與 LEVEL:S 再錄版),第二行「これは私の趣味ではない...断じてだ!!」MUST 併入 `flavor_ja`(兩行以換行分隔),不當作收錄產品。頁面把版本標記「(LEVEL:S)」印在第一行行尾,實際屬於第二行(斷行錯誤,使用者確認 2026-11-15):`flavor_ja` MUST 為「森の妖精･･････?」換行「(LEVEL:S)これは私の趣味ではない...断じてだ!!」。
- P-018 的收錄產品「TBB　N」MUST 改為「TBB2　N」(該頁標籤為「THE BEST BOOSTER 2」)。
- Ex-005 的風味文「私もやさしい王様を目指してあげるわ。」印在第一段「パートナー＝大海恵」之後,MUST 移回 `flavor_ja`,不併入效果文。

#### Scenario: E-024 的第二行風味文不是產品
- **WHEN** 抓取並解析 E-024
- **THEN** `sets_ja` 不含「これは私の趣味ではない...断じてだ!!」,`flavor_ja` 為「森の妖精･･････?」換行「(LEVEL:S)これは私の趣味ではない...断じてだ!!」

#### Scenario: P-018 的 TBB 為 TBB2
- **WHEN** 抓取並解析 P-018
- **THEN** `sets_ja` 含「TBB2　N」,不含「TBB　N」

#### Scenario: 來源已修正時提醒
- **WHEN** 頁面上的 P-018 收錄產品已不含「TBB　N」
- **THEN** 工具報錯,不產出該卡

#### Scenario: Ex-005 的風味文移回
- **WHEN** 抓取並解析 Ex-005
- **THEN** `flavor_ja` 為「私もやさしい王様を目指してあげるわ。」,`effect_ja` 為空,`related_partner_ja` 為「大海恵」

#### Scenario: Ex-005 來源已修正時提醒
- **WHEN** 頁面上 Ex-005 第一段的最後一行已不是登記的風味文
- **THEN** 工具報錯,不產出該卡

#### Scenario: 風味文的誤植與分行
- **WHEN** 抓取並解析 S-013 與 E-051
- **THEN** S-013 的 `flavor_ja` 為「自らの尾を石化させ相手に連続発射する。」;E-051 的 `flavor_ja` 為兩行

#### Scenario: E-024 來源已修正時提醒
- **WHEN** 頁面上 E-024 第一行風味文的行尾已沒有「(LEVEL:S)」
- **THEN** 工具報錯,不產出該卡

### Requirement: 賽季定義
`data/seasons.json` SHALL 定義各賽季每種卡號前綴的最大編號,以及特別歸屬某賽季的卡號。目前的定義:
- 第 1 賽季:M-015、S-028、P-009、E-015、PR-002
- 第 2 賽季:M-034、S-058、P-019、E-027、PR-004、Ex-024
- 第 3 賽季:M-069、S-112、P-043、E-049、PR-010、Ex-048
- 第 4 賽季:M-085、S-146、P-050、E-054、PR-013、Ex-074、MJ-006
- 第 5 賽季:M-107、S-179、P-056、E-060、PR-018、Ex-098、MJ-012
- 第 6 賽季:M-131、S-221、P-070、E-070、PR-027、Ex-098、MJ-012
- 特別歸屬:Ex-100、Ex-101 屬第 3 賽季;Ex-000、Ex-099 屬第 4 賽季;PR-020、PR-021、PR-022 屬第 7 賽季

一張卡屬於哪個賽季依「卡片賽季的判定」。

#### Scenario: 卡片的賽季
- **WHEN** 查詢 M-015、M-016、S-106、M-053 的賽季
- **THEN** 依序為第 1、2、3、3 賽季

#### Scenario: 前綴在早期賽季沒有定義
- **WHEN** 查詢 Ex-010 的賽季
- **THEN** 為第 2 賽季(第 1 賽季沒有 Ex 前綴)

#### Scenario: 特別歸屬
- **WHEN** 查詢 Ex-000 的賽季
- **THEN** 為第 4 賽季,雖然它的編號在第 2 賽季的 Ex 範圍內

#### Scenario: 特別歸屬到較早的賽季
- **WHEN** 查詢 Ex-100、Ex-101、Ex-099 的賽季
- **THEN** 依序為第 3、3、4 賽季,雖然它們的編號不在任何賽季的 Ex 範圍內

#### Scenario: PR 卡的賽季
- **WHEN** 查詢 PR-004、PR-005、PR-010、PR-011、PR-013、PR-014、PR-018、PR-019 的賽季
- **THEN** PR-004 至 PR-018 依序為第 2、3、3、4、4、5、5 賽季;PR-019 為第 6 賽季

#### Scenario: 第 4 賽季的卡
- **WHEN** 查詢 M-085、S-146、Ex-074、MJ-006、M-086、MJ-007 的賽季
- **THEN** M-085、S-146、Ex-074、MJ-006 為第 4 賽季;M-086、MJ-007 為第 5 賽季

#### Scenario: 第 5 賽季的卡
- **WHEN** 查詢 M-107、S-179、P-056、E-060、Ex-098、MJ-012、M-108、Ex-102 的賽季
- **THEN** M-107、S-179、P-056、E-060、Ex-098、MJ-012 為第 5 賽季;M-108 為第 6 賽季;Ex-102 沒有賽季

#### Scenario: 第 6 賽季的卡
- **WHEN** 查詢 M-108、S-180、M-131、S-221、P-070、E-070、PR-019、PR-023、PR-027 的賽季
- **THEN** 都是第 6 賽季

#### Scenario: 特別歸屬到還沒定義的賽季
- **WHEN** 查詢 PR-020、PR-021、PR-022 的賽季
- **THEN** 都是第 7 賽季,雖然它們的編號在第 6 賽季的 PR 範圍內,且 `seasons` 還沒有第 7 賽季
- **THEN** 任何可選賽季的構築都不能使用這三張

#### Scenario: 第 6 賽季以後的卡
- **WHEN** 查詢 M-132、S-222、PR-028 的賽季
- **THEN** 都沒有賽季

### Requirement: 多魔物戰術
對應魔物為多魔物戰術的戰術卡(見「多魔物戰術與專用指令的尾行」)SHALL 在 `cards.json` 記 `joint_mamodo`:以「/」分開的魔物名稱,依卡面順序;`related_mamodo` 照「魔物家族識別鍵的推導」直接取 `related_mamodo_ja`。拆不出兩個以上非空名稱時 MUST 報錯。其他卡 MUST NOT 有 `joint_mamodo`。

多魔物戰術由誰使用、使用條件,不在本需求,留給實作這些卡片的 change,並在那時寫進 `game-engine` 或 `card-effects` 規格。

#### Scenario: 多魔物戰術
- **WHEN** 轉換 PR-026 與 PR-027
- **THEN** PR-026 的 `joint_mamodo` 為 `["ガッシュ・ベル", "ティオ"]`,`related_mamodo` 為「ガッシュ・ベル/ティオ」
- **THEN** PR-027 的 `joint_mamodo` 為 `["ガッシュ・ベル", "キャンチョメ", "ウマゴン"]`

#### Scenario: 一般戰術
- **WHEN** 轉換 S-001
- **THEN** 沒有 `joint_mamodo` 欄位

## ADDED Requirements

### Requirement: 魔物家族識別鍵的推導
`related_mamodo` 是魔物家族識別鍵:戰術卡/搭檔卡/事件卡與其對應魔物卡 SHALL 相等,供引擎比對陣營歸屬。戰術卡/搭檔卡/事件卡 MUST 直接對應 `related_mamodo_ja`(空字串視為 null);魔物卡 MUST 以「`name_ja` 去除括號後綴(如「（変身後）」)」推導,使變身/形態卡(如 M-007「ゴフレ（変身後）」)的 `related_mamodo` 與其基礎家族名(「ゴフレ」)一致,並與同家族戰術卡/搭檔卡的 `related_mamodo_ja` 相等。

#### Scenario: 沒有對應魔物的事件卡
- **WHEN** 轉換 `related_mamodo_ja` 為空字串的 E-001
- **THEN** 該卡 `related_mamodo` 為 null

### Requirement: power 欄位的解析
`cards_ja.csv` 的 `power`(單一字串欄位)MUST 解析回結構化格式:純數字(無加號)→ `{base: N}`;加號+數字 → `{bonus: N}`;「特殊」→ `{special: true}`;數字+倍率後綴(×)→ `{special: true, per_heads: N}`;空字串(搭檔/事件卡通常無 power)→ `{}`。

#### Scenario: 依擲幣結果的魔力
- **WHEN** 轉換 `power` 為「2000×」的 S-040
- **THEN** 該卡 `power` 為 `{"special": true, "per_heads": 2000}`

### Requirement: 戰術屬性與效果圖示的轉換
- `attr_name` MUST 僅在卡片類型為戰術時填入該卡的 `attr_ja`(元素);魔物卡與搭檔卡的 `attr_name` MUST 為 null——此欄位在引擎中僅用於戰術卡的屬性相容性判定,不承擔任何顯示職責(顯示由 `data/cards.zh-TW.json` 的 `attr` 欄位負責)。
- `effect_icon` MUST 對應 `cards_ja.csv` 的 `effect_icon_ja`,轉為英文枚舉值:「バトル」→ `"battle"`、「非バトル」→ `"nonbattle"`、「ジャマー」→ `"jammer"`、空字串 → `null`。

#### Scenario: 魔物卡的干擾圖示
- **WHEN** 轉換 `effect_icon_ja` 為「ジャマー」的 M-026
- **THEN** 該卡 `effect_icon` 為 `"jammer"`

### Requirement: 預組魔書的來源
各預組的頁序來源:`level1.json` 由 `ref/raw/deck/level1.txt` 轉換;`level2.json`、`gash-nakama.json`、`zeon.json` 依 atwiki 構築済み魔本頁(「黒き魔界よりの使者」pages/2054、「ガッシュ・ベルと仲間達」pages/2056、「ゼオンと最凶魔物達」pages/2057)的頁序;`ref-zeon-baltro-s2.json`、`ref-brago-s2.json` 為使用者提供的第 2 賽季參考牌組(牌組代碼 gash1,2026-11-01),依提供的頁序;`ref-makai-{1,2}-{junior,middle,senior}.json` 為魔界王決定戦第 1、2 回各組(ジュニア、ミドル、シニア)優勝的魔本,依 atwiki 各優勝魔本頁(魔界王決定戦 pages/1878 所列)「魔本リスト」的頁序。每個預組 SHALL 在 `source` 記錄其來源。

#### Scenario: 預組記錄來源
- **WHEN** 讀取 level2.json
- **THEN** `source` 為 atwiki「黒き魔界よりの使者」頁(pages/2054)

### Requirement: 多魔物戰術與專用指令的尾行
- 戰術卡的尾行段落若為以「/」分開的兩個以上魔物名加「の術」(多魔物戰術,如 PR-026「ガッシュ・ベル/ティオの術」,魔物名可包在連結中、斜線兩側可有空白),related_mamodo_ja SHALL 存為去掉空白的「名稱/名稱」、spell_no 為空,並排除於效果文之外;只有一個魔物名而沒有「第N」的尾行 MUST NOT 視為多魔物戰術。
- 段落若為「<魔物名>専用コマンド」(專用指令,如 S-213「ビクトリーム専用コマンド」),related_mamodo_ja SHALL 存整段「ビクトリーム専用コマンド」、spell_no 為空,並排除於效果文之外(「ビクトリーム専用」MUST NOT 留在效果文)。

#### Scenario: 多魔物戰術的魔物名包在連結中
- **WHEN** 解析一張戰術卡,尾段的每個魔物名各自包在 `<a>` 連結中,以「/」分開並接「の術」
- **THEN** related_mamodo_ja 與純文字的寫法相同,為去掉空白的「名稱/名稱」

### Requirement: 英文卡片文字的來源
`cards.en.json` 的 `name` 與 `attr` SHALL 取自 `card-data` 的 TTS 卡表(`Zatch Bell CCG List for TTS.xlsx`)的英文卡名與 Attribute / Effect Name;卡表的屬性欄為「-」而該戰術卡在日文資料有元素時,`attr` SHALL 為卡表中同一元素其他戰術的英文,卡表沒有該元素的英文時為 null;`cards.ja.json` 的 `attr` 為 null(例如沒有效果名的白板魔物)時,英文 `attr` MUST 為 null,不留卡表的英文效果名。`effect` SHALL 依 `effect_ja` 翻譯,MUST NOT 以卡表或卡圖上的英文效果文為依據(兩者與日文效果文有出入)。`name_ja` MUST 與 `data/cards_ja.csv` 一致。

#### Scenario: 英文卡名取自卡表
- **WHEN** 產生 S-001 的英文文字
- **THEN** `name` 為卡表的英文卡名「Zaker」

### Requirement: 其他已登記的來源錯誤
抓取工具 SHALL 以與「已知的收錄產品與風味文錯誤」相同的方式(找不到登記的錯誤原文時 MUST 報錯)登記並修正下列 atwiki 卡頁錯誤:

- M-106 的收錄產品行「LEVEL:5　シク自販機」在頁面上被拆成風味文行尾的「　LEVEL:5」與下一行「シク自販機」,MUST 合併回一個收錄產品行。
- PR-015 在特典卡頁清單的卡名「ガッシュベル＆ブラゴ」MUST 改為卡頁上的「ガッシュ・ベル＆ブラゴ」。
- S-013 的風味文「自らの足を石化させ…」MUST 改為「自らの尾を石化させ…」(原文誤植,使用者確認 2026-11-15)。
- E-051 的風味文是兩人的台詞,MUST 分為「フォルゴレ、一緒に戦ってくれるかい?」與「もちろんだ、キャンチョメ!」兩行(使用者決定,比照 P-052)。

#### Scenario: M-106 的收錄產品行合併
- **WHEN** 抓取並解析 M-106
- **THEN** `sets_ja` 含「LEVEL:5　シク自販機」,`flavor_ja` 不以「LEVEL:5」結尾

### Requirement: 卡片賽季的判定
一張卡的賽季 SHALL 為特別歸屬的賽季(特別歸屬的賽季可以還沒有定義前綴的最大編號);沒有特別歸屬時,為該前綴最大編號不小於其編號的最早賽季。沒有任何賽季包含的卡沒有賽季。

#### Scenario: MJ 卡的賽季
- **WHEN** 查詢 MJ-001 的賽季
- **THEN** 為第 4 賽季(第 1 至 3 賽季沒有 MJ 前綴)
