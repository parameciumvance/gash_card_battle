# Spec Delta

## MODIFIED Requirements

### Requirement: 已知的收錄產品與風味文錯誤
抓取工具 SHALL 登記 atwiki 卡頁上已確認的風味文 / 收錄產品錯誤並在解析時修正;頁面上找不到登記的錯誤原文時 MUST 報錯,由人工確認後更新登記。目前登記:

- E-024 的風味文有兩行(原版與 LEVEL:S 再錄版),第二行「これは私の趣味ではない...断じてだ!!」MUST 併入 `flavor_ja`(兩行以換行分隔),不當作收錄產品。頁面把版本標記「(LEVEL:S)」印在第一行行尾,實際屬於第二行(斷行錯誤,使用者確認 2026-11-15):`flavor_ja` MUST 為「森の妖精･･････?」換行「(LEVEL:S)これは私の趣味ではない...断じてだ!!」。
- P-018 的收錄產品「TBB　N」MUST 改為「TBB2　N」(該頁標籤為「THE BEST BOOSTER 2」)。
- Ex-005 的風味文「私もやさしい王様を目指してあげるわ。」印在第一段「パートナー＝大海恵」之後,MUST 移回 `flavor_ja`,不併入效果文。
- M-106 的收錄產品行「LEVEL:5　シク自販機」在頁面上被拆成風味文行尾的「　LEVEL:5」與下一行「シク自販機」,MUST 合併回一個收錄產品行。
- PR-015 在特典卡頁清單的卡名「ガッシュベル＆ブラゴ」MUST 改為卡頁上的「ガッシュ・ベル＆ブラゴ」。
- S-013 的風味文「自らの足を石化させ…」MUST 改為「自らの尾を石化させ…」(原文誤植,使用者確認 2026-11-15)。
- E-051 的風味文是兩人的台詞,MUST 分為「フォルゴレ、一緒に戦ってくれるかい?」與「もちろんだ、キャンチョメ!」兩行(使用者決定,比照 P-052)。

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

### Requirement: atwiki 戰術卡與搭檔卡的對應魔物
- 戰術卡:尾行段落符合「<魔物名>第N の術」格式(N 為數字或「X」,如 S-100「ゼオン第Xの術」)(魔物名可包在 `<a>` 連結中,亦可為純文字,兩者皆 MUST 支援)時,SHALL 取魔物名存入 related_mamodo_ja、取 N 存入 spell_no(數字照原文,「X」/「Ｘ」存為「X」),並排除於效果文之外;段落若為「コマンド」(指令戰術,不屬於特定魔物,對應英文 `related_mamodo: "Command: All"`),related_mamodo_ja MUST 存為「コマンド」、spell_no 為空,並同樣排除於效果文之外。
- 搭檔卡:尾行段落符合「魔物＝<名字>」格式(純文字,無連結)時,SHALL 取名字存入 related_mamodo_ja 並排除於效果文之外。
- 戰術卡與搭檔卡 MUST 有 related_mamodo_ja(必填);解析不出時,若卡號登記於已知資料缺漏清單 MUST 套用登記的覆寫值,否則 MUST raise。此檢查於尾行解析完成後進行,與資料頭 token 的必填檢查(ad/power)為各自獨立的檢查時機。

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

## ADDED Requirements

### Requirement: 卡片的身分資料
`cards.json` SHALL 記錄實體卡身分行所需的資料:
- 戰術卡(指令戰術除外)SHALL 有 `spell_no`:數字編號為整數,未公開的為字串 `"X"`;指令戰術與其他類型的卡 MUST NOT 有這個欄位。
- 魔物卡 SHALL 有 `partners`:搭檔的日文名清單(一般魔物 1 個;W魔物 2 個,與 `w_partners` 相同);沒有搭檔的魔物(PR-012)為空清單。其他類型的卡 MUST NOT 有這個欄位。

這些欄位只供顯示,MUST NOT 影響遊戲邏輯。

#### Scenario: 戰術編號
- **WHEN** 載入 S-001、S-100、S-145
- **THEN** S-001 的 `spell_no` 為 1,S-100 為 `"X"`,S-145(指令戰術)沒有 `spell_no`

#### Scenario: 魔物的搭檔
- **WHEN** 載入 M-001、M-103、PR-012
- **THEN** `partners` 依序為 `["高嶺清麿"]`、`["高嶺清麿", "パルコ・フォルゴレ"]`、`[]`

### Requirement: 卡片風味文
卡片文字檔 `cards.<lang>.json` SHALL 以 `flavor` 記錄每張卡的風味文:一個清單,每項一行,為 `{"text": …}` 或帶版本標記的 `{"src": <版本代號>, "text": …}`;沒有風味文的卡為空清單。

- `cards.ja.json` 的 `flavor` SHALL 由工具自 `flavor_ja` 產生,不手動編輯(版本標記見「風味文的版本標記」)。
- `cards.en.json`、`cards.zh-TW.json` 的 `flavor` SHALL 與日文的行數與 `src` 相同,`text` 依日文翻譯;`cards.zh-CN.json` 由繁中轉換。
- 特典卡的配布說明(如 PR-010「…封入特典」)照 atwiki 視為風味文。

#### Scenario: 一般風味文
- **WHEN** 產生 M-001 的日文文字
- **THEN** `flavor` 為 `[{"text": "イギリスの森の中で倒れているところを、清麿の父に助けられた。"}]`

#### Scenario: 各語言行數一致
- **WHEN** 比對四種語言的卡片文字檔
- **THEN** 每張卡的 `flavor` 行數與每行的 `src` 都相同,`text` 都不為空

#### Scenario: 一段換行的風味文
- **WHEN** 產生 P-052 的日文文字
- **THEN** `flavor` 為兩行,都沒有 `src`

### Requirement: 風味文的版本標記
產生 `cards.ja.json` 的 `flavor` 時,每行開頭的版本標記(括號內為スナック、グミカ、TBB、FILE:1、LEVEL:S、PS2、GC)SHALL 轉為 `src`(依序為 `snack`、`gummy`、`tbb`、`file-1`、`level-s`、`ps2`、`gc`),標記本身不留在 `text`;空括號「( )」SHALL 去掉,不設 `src`;沒有標記的行照原文。其他括號標記 MUST 報錯。

#### Scenario: 多個版本
- **WHEN** 產生 Ex-077 的日文文字(`flavor_ja` 為「(TBB)さあ、いけ、ウマゴン!シュドルク!」換行「(FILE:1)シュドルク形態になり、たてがみは鋭くとがる。」)
- **THEN** `flavor` 為兩行,`src` 依序為 `tbb`、`file-1`,`text` 不含括號標記

#### Scenario: 空括號
- **WHEN** 產生 Ex-020 的日文文字
- **THEN** 第二行沒有 `src`,`text` 為「ちっとも反省しねぇ!!! もう許さねぇ!!!」

### Requirement: atwiki 文字的 HTML 實體
抓取工具 SHALL 把卡頁文字中的 HTML 實體(如 `&quot;`、`&amp;`)還原為對應字元後再存入 `cards_ja.csv`。

#### Scenario: 引號實體
- **WHEN** 解析風味文含 `&quot;オレの友達&quot;` 的 E-029
- **THEN** `flavor_ja` 為「"オレの友達"との遊ぶ約束なんだ･･･。」
