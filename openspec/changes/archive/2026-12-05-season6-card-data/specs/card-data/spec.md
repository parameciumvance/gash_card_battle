# Spec Delta

## MODIFIED Requirements

### Requirement: 賽季定義
`data/seasons.json` SHALL 定義各賽季每種卡號前綴的最大編號,以及特別歸屬某賽季的卡號。目前的定義:
- 第 1 賽季:M-015、S-028、P-009、E-015、PR-002
- 第 2 賽季:M-034、S-058、P-019、E-027、PR-004、Ex-024
- 第 3 賽季:M-069、S-112、P-043、E-049、PR-010、Ex-048
- 第 4 賽季:M-085、S-146、P-050、E-054、PR-013、Ex-074、MJ-006
- 第 5 賽季:M-107、S-179、P-056、E-060、PR-018、Ex-098、MJ-012
- 第 6 賽季:M-131、S-221、P-070、E-070、PR-027、Ex-098、MJ-012
- 特別歸屬:Ex-100、Ex-101 屬第 3 賽季;Ex-000、Ex-099 屬第 4 賽季;PR-020、PR-021、PR-022 屬第 7 賽季

一張卡的賽季 SHALL 為特別歸屬的賽季(特別歸屬的賽季可以還沒有定義前綴的最大編號);沒有特別歸屬時,為該前綴最大編號不小於其編號的最早賽季。沒有任何賽季包含的卡沒有賽季。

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

### Requirement: atwiki 資料頭的 token 分類
第一段(捨棄第一行卡號+名稱後)的資料頭 SHALL 逐 token(全形空白分隔)封閉分類,每個 token MUST 落在下列其中一類,否則視為未知標籤 MUST raise(不得歸類為屬性等開放欄位,不得靜默略過):類型(魔物/戰術/パートナー/イベント/ＭＪ１２,已知略過;石版魔物見「石版魔物的標記」;W魔物見「W魔物的標記」;W石版魔物見「W石版魔物的標記」)/級別(中級→intermediate、上級→superior)/費用(「MP」前綴+數字)/傷害(「ダメージ」前綴+數字;「ダメージ?」表示傷害依效果決定,存為「?」)/power(見「atwiki 資料頭的 power 格式」)/元素屬性(水/火/雷/氷/木/風/重力/土)/效果 icon(バトル/非バトル/ジャマー)/回合欄位(「バトル攻撃」/「バトル防御」/「自分のターン」/「相手のターン」,四者換算為 A/D/AD)。

#### Scenario: 土元素
- **WHEN** 解析資料頭為「術　MP2　＋4000　ダメージ1　土」的戰術卡(如 S-065)
- **THEN** 元素為「土」,不視為未知標籤

#### Scenario: 傷害依效果決定
- **WHEN** 解析資料頭含「ダメージ?」的戰術卡(如 S-061)
- **THEN** 傷害存為「?」,不視為未知標籤

#### Scenario: MJ12 的資料頭
- **WHEN** 解析資料頭只有全形「ＭＪ１２」的卡(如 MJ-004)
- **THEN** 不視為未知標籤;沒有必填欄位,下一行起為效果文

#### Scenario: W魔物的資料頭
- **WHEN** 解析資料頭為「W魔物　4000」的卡(如 M-103)
- **THEN** 不視為未知標籤;類型為魔物,魔力為 4000

#### Scenario: W石版魔物的資料頭
- **WHEN** 解析資料頭為「W石版魔物　6000」的卡(M-125)
- **THEN** 不視為未知標籤;類型為魔物,魔力為 6000

### Requirement: atwiki 戰術卡與搭檔卡的對應魔物
- 戰術卡:尾行段落符合「<魔物名>第N の術」格式(N 為數字或「X」,如 S-100「ゼオン第Xの術」)(魔物名可包在 `<a>` 連結中,亦可為純文字,兩者皆 MUST 支援)時,SHALL 取魔物名存入 related_mamodo_ja、取 N 存入 spell_no(數字照原文,「X」/「Ｘ」存為「X」),並排除於效果文之外;段落若為以「/」分開的兩個以上魔物名加「の術」(多魔物戰術,如 PR-026「ガッシュ・ベル/ティオの術」,魔物名可包在連結中、斜線兩側可有空白),related_mamodo_ja SHALL 存為去掉空白的「名稱/名稱」、spell_no 為空,並排除於效果文之外;只有一個魔物名而沒有「第N」的尾行 MUST NOT 視為多魔物戰術;段落若為「<魔物名>専用コマンド」(專用指令,如 S-213「ビクトリーム専用コマンド」),related_mamodo_ja SHALL 存整段「ビクトリーム専用コマンド」、spell_no 為空,並排除於效果文之外(「ビクトリーム専用」MUST NOT 留在效果文);段落若為「コマンド」(指令戰術,不屬於特定魔物,對應英文 `related_mamodo: "Command: All"`),related_mamodo_ja MUST 存為「コマンド」、spell_no 為空,並同樣排除於效果文之外。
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

#### Scenario: 多魔物戰術的尾行
- **WHEN** 解析尾段為「ガッシュ・ベル / ティオ の術」的 PR-026 與「ガッシュ・ベル/キャンチョメ/ウマゴンの術」的 PR-027
- **THEN** related_mamodo_ja 依序為「ガッシュ・ベル/ティオ」與「ガッシュ・ベル/キャンチョメ/ウマゴン」,spell_no 為空,該段落不出現在 effect_ja 中

#### Scenario: 專用指令的尾行
- **WHEN** 解析尾段為「ビクトリーム専用コマンド」的 S-213
- **THEN** related_mamodo_ja 為「ビクトリーム専用コマンド」,spell_no 為空,effect_ja 不含「ビクトリーム専用」

#### Scenario: 單一魔物沒有術號
- **WHEN** 一張戰術卡的尾段為「ガッシュ・ベルの術」,卡號未登記於已知資料缺漏清單
- **THEN** raise ValueError(缺少對應魔物),不視為多魔物戰術

## ADDED Requirements

### Requirement: 第 6 賽季卡片資料
卡片資料 SHALL 涵蓋第 6 賽季的 96 張卡,以及特別歸屬第 7 賽季的 3 張特典卡:
- LEVEL:6:M-108–M-125、S-180–S-214、P-057–P-065、E-061–E-066
- LEVEL:0:M-126–M-131、S-215–S-221、P-066–P-070、E-067–E-070
- 特典卡:PR-019–PR-027(PR-020–PR-022 屬第 7 賽季,見「賽季定義」)

每張卡 SHALL 有日文權威資料、`cards.json` 的資料與四種語言的卡片文字。繁中卡名、繁中效果文與英文效果文是初版翻譯,尚待校對。這 99 張 SHALL 全部列入尚未開放的卡,直到各自的效果實作完成。卡片資料 SHALL 共 633 張。

#### Scenario: 卡號齊全
- **WHEN** 載入卡片資料
- **THEN** 含上述每一張卡,四種語言的卡片文字都有對應項目
- **THEN** `cards.json` 共 633 張

#### Scenario: 新卡尚未開放
- **WHEN** 建房時的自訂牌組含 M-108、M-126、M-125 或 PR-026
- **THEN** 回應 422 與原因碼 `deck.card_pending`

### Requirement: 第 6 賽季產品的代號
「收錄產品資料」的對照表 SHALL 在 `ex-sheet-4` 之後、`promo` 之前依序包含:LEVEL:6 → `level-6`、LEVEL:0 → `level-0`。抓取工具 SHALL 把卡頁的 `LEVEL:6`、`LEVEL:0` 行(含後接稀有度與販售形式,如「LEVEL:6　SR自販機」)辨認為收錄產品,不併入風味文。

#### Scenario: 第 6 賽季的產品
- **WHEN** 轉換 M-108 與 M-126
- **THEN** 兩者的 `sets` 依序以 `level-6`、`level-0` 開頭,風味文不含產品行

### Requirement: W石版魔物的標記
atwiki 卡頁資料頭以「W石版魔物」取代「魔物」的卡(如 M-125「W石版魔物　6000」)SHALL 解析為魔物卡,同時具有「石版魔物的標記」與「W魔物的標記」的欄位:`stone_tablet: true`、`w_mamodo: true`、`w_names`、`w_partners`。特典卡頁 SHALL 也能依卡頁資料頭判斷 W石版魔物為魔物卡。

#### Scenario: W石版魔物
- **WHEN** 轉換 M-125
- **THEN** 類型為魔物,`stone_tablet` 與 `w_mamodo` 都為 true
- **THEN** `w_names` 為 `["レイラ", "ビクトリーム"]`,`w_partners` 為 `["アルベール", "モヒカン・エース"]`

### Requirement: 多魔物戰術
對應魔物為多魔物戰術的戰術卡(見「atwiki 戰術卡與搭檔卡的對應魔物」)SHALL 在 `cards.json` 記 `joint_mamodo`:以「/」分開的魔物名稱,依卡面順序;`related_mamodo` 照「卡片資料轉換」直接取 `related_mamodo_ja`。拆不出兩個以上非空名稱時 MUST 報錯。其他卡 MUST NOT 有 `joint_mamodo`。

多魔物戰術由誰使用、使用條件,不在本需求,留給實作這些卡片的 change,並在那時寫進 `game-engine` 或 `card-effects` 規格。

#### Scenario: 多魔物戰術
- **WHEN** 轉換 PR-026 與 PR-027
- **THEN** PR-026 的 `joint_mamodo` 為 `["ガッシュ・ベル", "ティオ"]`,`related_mamodo` 為「ガッシュ・ベル/ティオ」
- **THEN** PR-027 的 `joint_mamodo` 為 `["ガッシュ・ベル", "キャンチョメ", "ウマゴン"]`

#### Scenario: 一般戰術
- **WHEN** 轉換 S-001
- **THEN** 沒有 `joint_mamodo` 欄位

### Requirement: 專用指令
對應魔物為專用指令的戰術卡(`related_mamodo_ja` 為「<魔物名>専用コマンド」)SHALL 在 `cards.json` 記 `related_mamodo: "コマンド"`(仍是指令戰術)與 `command_mamodo`(専用的魔物名,如 S-213 → 「ビクトリーム」)。其他卡 MUST NOT 有 `command_mamodo`。

專用指令由誰使用、與一般指令戰術的差異,不在本需求,留給實作這些卡片的 change。

#### Scenario: 專用指令
- **WHEN** 轉換 S-213 與 S-214
- **THEN** 兩者的 `related_mamodo` 為「コマンド」,`command_mamodo` 為「ビクトリーム」

#### Scenario: 一般指令戰術
- **WHEN** 轉換 S-145
- **THEN** 沒有 `command_mamodo` 欄位
