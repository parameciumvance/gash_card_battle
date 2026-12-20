# battle-api — 後端對局 API

## Purpose

FastAPI 薄殼:房間內對局的指令轉發、視角化狀態快照與事件、WebSocket 推送。引擎為唯一規則權威;所有回應經觀看者視角過濾。

## Requirements

### Requirement: 建立對局
對局 SHALL 經由房間流程建立(見 `online-room`):線上房於雙方到齊時、本機房於建房時,載入預組魔書、初始化引擎(可選指定 RNG seed)、執行準備階段。牌組欄位 SHALL 解析為下列之一:`{preset: id}` 依 id 自掃描集合載入對應預組(id MUST 限縮在掃描到的集合,絕不轉為任意檔案路徑;未知 id 回 4xx);`{pages:[...]}` 自訂牌組以構築規則驗證(違規回 422);缺省(無牌組欄位或 `{preset:"level1"}`)為預設預組 level1。直接建立無主對局的舊端點 MUST 移除。

#### Scenario: 開局初始狀態
- **WHEN** 房間雙方到齊而建立對局
- **THEN** 狀態為先攻玩家的開始階段,雙方 MP 2、首頁魔物已在場

#### Scenario: 指定具名預組開局
- **WHEN** 建房或加入請求帶 `{preset: "<掃描到的預組 id>"}`
- **THEN** 開局後該方魔書為對應預組內容

#### Scenario: 未知預組被拒
- **WHEN** 請求帶 `{preset: "../../etc/passwd"}` 或任何不在掃描集合中的 id
- **THEN** 回應 4xx 與原因碼,不讀取任何非預組檔案,對局不建立

#### Scenario: 自訂牌組仍驗證
- **WHEN** 請求帶 `{pages:[...]}` 且違反構築規則
- **THEN** 回應 422 與構築規則原因碼

### Requirement: 指令提交
API SHALL 提供指令提交端點:以 token 鑑別玩家(payload 的 `player` 欄位 MUST 被忽略,由伺服器填入),轉交引擎;回傳引擎結果(成功=新狀態摘要+本次事件列表,均經提交者視角過濾;失敗=原因碼)。指令 MUST 逐一循序處理,同一對局不併發。

#### Scenario: 提交合法指令
- **WHEN** 回合玩家以自己的 token 提交翻頁指令
- **THEN** 回應含 PagesFlipped/MPChanged 事件與更新後(自己視角的)狀態

#### Scenario: 提交非法指令
- **WHEN** 玩家提交時機不符的指令
- **THEN** 回應 4xx 與引擎原因碼,對局狀態不變

### Requirement: 狀態快照與資訊隱藏
狀態快照 SHALL 依觀看者(player0/player1/觀戰)產生:包含渲染所需完整公開狀態(階段、行動權、雙方 MP、場面、魔書進度、戰鬥子狀態、pending 的 kind、決策者與來源卡號(`source`,無來源時為 null)、事件序號、雙方玩家暱稱)。對手與觀戰者的回應中,任一玩家未翻開頁的內容 MUST NOT 出現(僅頁碼/張數);翻開頁的卡片內容 MUST 只對持有者可見,對手與觀戰者僅見頁碼(例外見「翻開頁對他人公開的例外」);翻開頁中的事件卡 SHALL 附加成後的費用(`cost`,含對手 M-040 的 +1),與戰術卡相同;持有者本人的視角 MAY 含自己完整魔書內容(`book`,全 32 頁順序),MUST NOT 出現在對手或觀戰者的回應中;pending 的選項細節 MUST 只對決策者可見。本機模式的 client 持有雙方 token,視為全視角(雙方 book 皆含)。

#### Scenario: 對手未翻頁內容不外洩
- **WHEN** 玩家 A 查詢狀態
- **THEN** 玩家 B 的未翻開頁僅以頁碼/張數表示,B 的 `book` 完整內容 MUST NOT 出現在 A 的回應中

#### Scenario: 己方全魔書對本人可見
- **WHEN** 玩家 A 查詢狀態
- **THEN** A 自己的 player_view 含 `book`(全 32 頁卡號),搭配 consumed_pages/pos 足以標示每頁狀態

#### Scenario: 觀戰者看不到任一方魔書內容
- **WHEN** 觀戰者查詢狀態
- **THEN** 雙方的未翻開頁與 `book` 完整內容皆不出現,僅見頁碼與公開場面

#### Scenario: 對手翻開頁不可見
- **WHEN** 玩家 A 查詢狀態且 B 無宣告中的攻防戰術
- **THEN** 玩家 B 的 open_pages 僅含頁碼,無卡號與費用;A 自己的 open_pages 完整

#### Scenario: 宣告中的攻擊戰術對對手可見
- **WHEN** 玩家 B 以第 9 頁的戰術宣告攻擊(battle_in 或 battle 進行中),玩家 A 查詢狀態
- **THEN** A 看到 B 的第 9 頁含卡號並標記 `in_use`;B 其餘翻開頁仍僅頁碼

#### Scenario: 防禦戰術同樣揭露且歸屬正確
- **WHEN** 戰鬥中防方 A 以第 5 頁宣告防禦,觀戰者查詢狀態
- **THEN** A 的第 5 頁與攻方的攻擊頁皆含卡號;攻方頁不會誤掛在防方(反之亦然)

#### Scenario: 戰鬥結束恢復保密
- **WHEN** 該場戰鬥結算完畢(battle 清空)後對手查詢狀態
- **THEN** 原使用中頁恢復僅頁碼(無卡號、無 `in_use`)

#### Scenario: 決策選項只送決策者
- **WHEN** M-011 效果等待玩家 A 從 B 的魔書挑選魔物
- **THEN** 只有 A 的視角含選項(頁碼與卡號);B 與觀戰者僅見「A 決策中」

#### Scenario: 快照可完整重繪
- **WHEN** 前端重新整理後以 token 查詢狀態
- **THEN** 回應足以完整重建該視角畫面(含行動 log 與暱稱),無需重放指令

#### Scenario: P-024 公開翻開頁
- **WHEN** 玩家 A 場上有 P-024,A 查詢狀態
- **THEN** B 的 open_pages 含卡號;觀戰者與 B 自己的視角規則不變

#### Scenario: 事件卡費用含加成
- **WHEN** 玩家 A 場上有 M-040,B 翻開費用 0 的事件卡,B 查詢狀態
- **THEN** 該頁的 `cost` 為 1

### Requirement: 事件記錄
對局 SHALL 累積自開局以來的全部事件(含序號);API MUST 支援自指定序號起增量取得事件,且回放內容 MUST 與即時推送同樣經視角過濾:帶 viewer 標記的事件(檢視魔書/偷看頁面)只對該玩家可見,choice_required 對非決策者去除選項細節。

#### Scenario: 增量取得事件
- **WHEN** 客戶端以上次已知序號查詢事件
- **THEN** 僅回傳其後發生、且該視角可見的事件,序號遞增

#### Scenario: 檢視類事件不外洩
- **WHEN** 玩家 A 以 M-011 檢視了 B 的魔書
- **THEN** book_revealed 的卡片清單只出現在 A 的事件流;B 與觀戰者僅知檢視發生

### Requirement: WebSocket 事件推送
API SHALL 提供房間 WebSocket 端點:以 token 鑑別視角;連線即送 welcome(該視角完整快照+下一事件序號);此後每次指令產生的事件 MUST 即時推送給所有連線,內容經各自視角過濾。WS 斷線 MUST NOT 影響 HTTP 指令提交。

#### Scenario: 對手行動即時可見
- **WHEN** 玩家 A 提交指令產生事件
- **THEN** 玩家 B 與觀戰者的 WS 各自收到過濾後的事件批次,無需輪詢

#### Scenario: 重連對齊序號
- **WHEN** 玩家重建 WS 連線
- **THEN** welcome 含 next_seq,前端以序號去重,不重複顯示既有記錄

### Requirement: 預組魔書探索
API SHALL 提供 `GET /api/decks` 端點,回傳伺服器 `data/decks/` 目錄下所有預組魔書的清單(每項含 `id`、顯示名 `name`,以及牌組 JSON 有 `name_key` 時的 `name_key`)。顯示名 SHALL 依牌組 JSON 解析:有 `name_key` 則經中文 i18n 字典解析,否則用內嵌 `name`,再無則退回 `id`。前端 SHALL 以 `name_key` 依目前語言解析顯示名,字典中沒有時使用 `name`。清單 SHALL 於啟動時掃描並可快取;無法解析為合法牌組的檔案 MUST 被排除而不使端點失敗。

#### Scenario: 列出預組
- **WHEN** 前端請求 `GET /api/decks`
- **THEN** 回應含至少 level1 一項,每項有 `id` 與可顯示的 `name`;level1 另含 `name_key`

#### Scenario: 丟檔即現
- **WHEN** 開發者於 `data/decks/` 放入一個合法的新預組 JSON 並重啟伺服器
- **THEN** 該預組出現在 `GET /api/decks` 回應中,無需其他程式碼改動

#### Scenario: 預組名稱依語言
- **WHEN** 語言為英文,玩家打開 NPC 對戰設定頁的牌組選單
- **THEN** level1 以英文字典中 `deck.level1` 的名稱顯示

### Requirement: 執行環境中繼資訊
API SHALL 提供 `GET /api/meta` 回傳執行環境資訊:`assets`(卡圖安裝狀態:`installed`、既有張數 `count`、應有張數 `expected`、卡圖目錄 `install_dir`,未安裝時提示放置位置)與 `version`(版本號:Docker 部署為觸發建置的 git tag 名稱,開發環境為當下的 `git describe`,都取不到時為 `dev`),以及 `runtime`(服務啟動以來的執行統計:NPC 思考的次數、近期的中位數 / p95 / 最大時間與超過門檻的次數、目前正在思考的 NPC 數,以及事件迴圈延遲的近期 p95 與最大值;MUST NOT 含房號、玩家或牌組等對局資訊)。`first_page_blocked` SHALL 列出不能放在魔書第 1 頁的魔物卡號(`card-data`「不能在準備階段放出的魔物不能放在第 1 頁」),供構築畫面檢查。`count` SHALL 只計卡圖目錄中的 `{卡號}.webp`(格式見 `card-data`「卡圖資產與備援」),其他格式的檔案 MUST NOT 計入。回應 MUST NOT 含 `tunnel_url`。

#### Scenario: 卡圖未安裝時回報狀態
- **WHEN** 卡圖目錄不存在時請求 `GET /api/meta`
- **THEN** `assets.installed` 為 false 且 `install_dir` 為卡圖目錄

#### Scenario: 舊格式卡圖不計入
- **WHEN** 卡圖目錄只有 `.jpg` 卡圖時請求 `GET /api/meta`
- **THEN** `assets.count` 為 0

#### Scenario: 回報版本號
- **WHEN** 以 `GASH_VERSION=v0.9.1` 啟動的服務收到 `GET /api/meta`
- **THEN** 回應的 `version` 為 `v0.9.1`

#### Scenario: 不回報通道網址
- **WHEN** 前端請求 `GET /api/meta`
- **THEN** 回應只含 `assets`、`version`、`runtime` 與 `first_page_blocked`,不含 `tunnel_url`

#### Scenario: 回報執行統計
- **WHEN** 服務啟動後 NPC 思考過 3 次,再請求 `GET /api/meta`
- **THEN** `runtime` 的 NPC 思考次數為 3,並有中位數、p95 與最大時間

#### Scenario: 不能放第 1 頁的魔物
- **WHEN** 前端請求 `GET /api/meta`
- **THEN** `first_page_blocked` 含 M-126、M-046 與 M-131,不含 M-001

### Requirement: 卡圖靜態資源外部化
卡圖目錄 SHALL 為環境變數 `GASH_ASSETS_DIR` 指定的目錄,設定時即使該目錄不存在也 MUST NOT 改用其他位置;未設定時 SHALL 為 repo 的 `frontend/assets/`。卡圖靜態路由(`/static/assets/`)SHALL 掛載自該目錄。目錄下沒有 `cards/` 時 SHALL 視為未安裝:伺服器照常啟動,遊戲可完整進行。

#### Scenario: 環境變數指定卡圖目錄
- **WHEN** `GASH_ASSETS_DIR` 指向某目錄且前端請求 `/static/assets/cards/S-001.webp`
- **THEN** 回應該目錄中的 `cards/S-001.webp`

#### Scenario: 環境變數優先
- **WHEN** `GASH_ASSETS_DIR` 指向不存在的目錄
- **THEN** 卡圖目錄仍為該目錄並回報未安裝,不改用 repo `frontend/assets/`

#### Scenario: 開發模式預設
- **WHEN** 於 repo 以 `uvicorn gash.api.app:app` 啟動且未設定 `GASH_ASSETS_DIR`
- **THEN** 卡圖取自 repo `frontend/assets/`

#### Scenario: 完全未安裝卡圖
- **WHEN** 卡圖目錄下沒有 `cards/`
- **THEN** `GET /api/meta` 回報未安裝,伺服器正常啟動且遊戲可完整進行

### Requirement: 非對戰術使用紀錄快照

玩家的持有者可見快照 SHALL 包含 used_nonbattle_pages，值為該玩家本回合已使用的非對戰術所在頁碼的排序陣列；無紀錄時 SHALL 為空陣列。此欄位 SHALL 只在 can_see_player 對應的完整持有者視角提供，本機全視角 SHALL 包含雙方欄位，對手與觀戰者 SHALL 不含不可見玩家的此欄位。所有提供狀態快照的既有 HTTP 回應與 WebSocket 訊息 SHALL 使用同一視角化規則。使用後及引擎重置後 SHALL 反映最新集合，以頁碼記錄(同名的另一頁不受影響)，也不在 API 自行計算重置時機。

#### Scenario: 初始持有者快照
- **WHEN** 玩家取得尚未使用非對戰術的己方快照
- **THEN** used_nonbattle_pages 為空陣列

#### Scenario: 使用與重連恢復
- **WHEN** 玩家使用第 5 頁的 S-026 後取得新快照或重新連線
- **THEN** 己方 used_nonbattle_pages 含 5，前端可直接恢復已使用狀態

#### Scenario: 引擎重置後更新
- **WHEN** 引擎依既有回合規則清除玩家的非對戰術使用紀錄
- **THEN** 後續快照的該玩家陣列同步清空

#### Scenario: 視角隔離
- **WHEN** 線上本人、對手、觀戰者與本機全視角取得同一對局的快照
- **THEN** 本人只獲得己方使用紀錄，對手與觀戰者不獲得他方欄位，本機全視角獲得雙方紀錄

### Requirement: 決策與戰鬥的公開脈絡
狀態快照 SHALL 另含下列公開資訊,對所有視角(雙方玩家與觀戰者)相同:
- **pending 的公開脈絡**:擲幣相關的決策(重擲自己的硬幣、要求對手重擲、付費重擲)SHALL 含目前各枚硬幣的結果(依擲出順序)。保護的決策 SHALL 含目前這份傷害:對象種類(魔書或魔物)、受傷害的玩家、傷害值、對象為魔物時的魔物槽與它是否已負傷,以及對象為魔書時受到後是否會使魔書耗盡。
- **戰鬥的即時明細**:戰鬥中 SHALL 含攻防雙方合計魔力的逐項明細,內容與計算方式同 `game-engine`「魔力勝負明細」。
- **作用中效果清單**:目前作用中的待命效果與持續效果,每項含來源卡號、擁有者、效果種類、對象(玩家、魔物)、數值與時效。

作用中效果清單 MUST NOT 含效果的內部資料(如效果樹的續體);戰鬥開始時已被消耗的待命 MUST NOT 列入。

#### Scenario: 擲幣重擲詢問帶目前結果
- **WHEN** 擲幣效果擲出 2 枚後,等待玩家 A 決定是否以 M-012 重擲
- **THEN** A、對手與觀戰者的快照中,pending 都含兩枚的目前結果

#### Scenario: 付費重擲詢問帶目前結果
- **WHEN** E-011 擲出反面,等待玩家決定是否付費重擲
- **THEN** 快照的 pending 含該次擲幣的結果(反面)

#### Scenario: 戰鬥中帶即時明細
- **WHEN** 攻防雙方皆已宣告,任一方查詢狀態
- **THEN** 快照的戰鬥狀態含雙方明細,加總分別等於快照中的雙方合計魔力

#### Scenario: 列出作用中效果
- **WHEN** 玩家以效果使自己的魔物本回合魔力 +1000,並設置了一個待命效果
- **THEN** 雙方快照的作用中效果清單含這兩項,各有來源卡號、擁有者、種類、對象與時效

#### Scenario: 清單不含內部資料
- **WHEN** 作用中效果清單含由效果樹設置的待命
- **THEN** 該項只含整理過的欄位,不含續體或其他內部資料

#### Scenario: 已消耗的待命不列
- **WHEN** 「下一場戰鬥」的待命在戰鬥開始時被消耗
- **THEN** 之後的快照中,作用中效果清單不再列出該待命

#### Scenario: 保護決策帶傷害內容
- **WHEN** 攻擊成功要對玩家 B 的魔書造成 3 點傷害,等待 B 決定是否保護
- **THEN** A、B 與觀戰者的快照中,pending 都含對象為魔書、玩家 B、傷害值 3,以及是否會耗盡魔書

### Requirement: 推送標明行動者
WebSocket 的更新推送與指令提交的回應 SHALL 帶 `actor`,標明發起這批事件的玩家(0 / 1):
- 玩家提交的指令:該玩家。
- NPC 送出的指令:NPC 的座位。
- 逾時代打:被代打的玩家。
- 金手指套用:`null`。

同一批事件經推送與回應兩條路徑到達時,`actor` MUST 相同。`actor` 只標明誰發起,不改變事件內容與視角過濾。

#### Scenario: 對手的指令標明對手
- **WHEN** 線上房中玩家 1 提交指令
- **THEN** 玩家 0 收到的推送 `actor` 為 1;玩家 1 的指令回應與推送 `actor` 也為 1

#### Scenario: NPC 與逾時代打
- **WHEN** NPC 送出指令,或伺服器替逾時的玩家 0 代送指令
- **THEN** 推送的 `actor` 分別為 NPC 的座位與 0

#### Scenario: 金手指沒有行動者
- **WHEN** 本機房或 NPC 房套用金手指
- **THEN** 推送的 `actor` 為 null

### Requirement: 前端資源每次確認更新
伺服器回應前端資源(`/`,以及 `/static/`、`/data/` 之下、卡圖 `/static/assets/` 以外的檔案)時 SHALL 帶 `Cache-Control: no-cache`,讓瀏覽器每次使用前向伺服器確認;檔案未變時 SHALL 以 304 回應帶相同 `ETag` 的條件請求。卡圖(`/static/assets/`)MUST NOT 套用此標頭。部署新版後,瀏覽器 MUST NOT 混用新舊版本的前端檔案。

#### Scenario: 前端檔案每次確認
- **WHEN** 瀏覽器請求 `/static/app.js`
- **THEN** 回應帶 `Cache-Control: no-cache` 與 `ETag`

#### Scenario: 未變更時回 304
- **WHEN** 瀏覽器以上次取得的 `ETag` 再次請求 `/static/app.js`,且檔案未變
- **THEN** 伺服器回 304,不傳送內容

#### Scenario: 卡圖不套用
- **WHEN** 瀏覽器請求 `/static/assets/cards/S-001.webp`
- **THEN** 回應不帶 `Cache-Control: no-cache`

### Requirement: 卡圖回應標頭
卡圖(`/static/assets/` 之下)的 `.webp` 回應 SHALL 帶 `Content-Type: image/webp`,MUST NOT 因執行環境的 Python 版本或系統 MIME 對照檔而不同。卡圖的成功回應(200,以及條件請求的 304)SHALL 帶 `Cache-Control: public, max-age=604800`;找不到的卡圖(404)MUST NOT 帶此標頭。卡圖仍依「前端資源每次確認更新」不帶 `no-cache`。

#### Scenario: WebP 的 Content-Type
- **WHEN** 系統 MIME 對照表沒有 `.webp`(如 `python:3.12-slim`),瀏覽器請求 `/static/assets/cards/S-001.webp`
- **THEN** 回應帶 `Content-Type: image/webp`

#### Scenario: 卡圖可長期快取
- **WHEN** 瀏覽器請求存在的 `/static/assets/cards/S-001.webp`,或以上次取得的 `ETag` 再次請求
- **THEN** 回應(200 或 304)帶 `Cache-Control: public, max-age=604800`

#### Scenario: 缺圖不長期快取
- **WHEN** 瀏覽器請求不存在的 `/static/assets/cards/ZZ-999.webp`
- **THEN** 回應 404,不帶 `Cache-Control: public, max-age=604800`

### Requirement: 戰術頁的可使用魔物
持有者本人視角的快照中,翻開的戰術頁 SHALL 附上可使用此戰術的自己場上魔物清單 `users`:每項含魔物的 `slot_uid`、依該魔物使用時的費用 `cost`、是否被封鎖 `locked`。清單以引擎的戰術相容判定為準(家族相符、戰術相容性擴充;指令戰術為所有魔物)。待命允許從魔書任意頁使用的戰術(P-015)SHALL 以 `any_page_spells` 列出(不含翻開的頁與已離開魔書的頁),每項含頁碼 `page`、卡號 `card`、費用 `cost` 與同樣的 `users`。對手與觀戰視角 MUST NOT 含這些欄位。

#### Scenario: 兩隻魔物都能使用
- **WHEN** 自己場上有賈修與 M-029 ゼオン,翻開一張名為「ザケル」的賈修戰術
- **THEN** 該頁的 `users` 含兩隻魔物,各附其費用

#### Scenario: 名稱只部分相符時不列入
- **WHEN** 自己場上有賈修與 M-029 ゼオン,翻開「バオウ・ザケルガ」
- **THEN** 該頁的 `users` 只有賈修

#### Scenario: 任意頁戰術的頁
- **WHEN** 自己 P-015 的待命生效中,魔書第 20 頁(未翻開、未離開魔書)是「ビライツ」
- **THEN** 快照的 `any_page_spells` 含第 20 頁,附卡號、費用與 `users`;待命用掉或回合結束後不再列出

#### Scenario: 對手看不到
- **WHEN** 對手或觀戰者取得快照
- **THEN** 翻開頁不含 `users`,也沒有 `any_page_spells`

### Requirement: 魔書中卡片的使用條件
持有者本人視角的快照中,翻開的事件卡與非戰鬥戰術頁 SHALL 附上 `condition_ok`:該卡登記的使用條件目前是否成立(沒有登記條件時為 true)。只反映卡片的使用條件,不含 MP、時機與每回合次數(那些已由其他欄位判斷)。對手與觀戰視角 MUST NOT 含此欄位。

#### Scenario: S-048 沒有可選的對象
- **WHEN** 自己翻開 S-048,魔書中沒有 M-027
- **THEN** 該頁的 `condition_ok` 為 false

#### Scenario: 事件卡的使用條件
- **WHEN** 自己翻開 E-021,場上只有 1 隻魔物
- **THEN** 該頁的 `condition_ok` 為 false;場上有 2 隻時為 true

### Requirement: 連續 pass 次數快照
狀態快照 SHALL 對所有視角(雙方玩家與觀戰者)公開非戰鬥中雙方的連續 pass 次數:任一方在非戰鬥中 pass 加 1,任一方進行行動或進入新的回合時歸零。這個次數是公開資訊,與引擎判斷「雙方連續 pass 結束戰鬥階段」所用的次數相同;戰鬥中效果步驟的 pass 不計入。

#### Scenario: pass 後次數為 1
- **WHEN** 非戰鬥中回合玩家 pass
- **THEN** 雙方與觀戰者的快照中連續 pass 次數皆為 1

#### Scenario: 行動後歸零
- **WHEN** 連續 pass 次數為 1 時,非回合玩家放了一張卡
- **THEN** 快照中的連續 pass 次數為 0

#### Scenario: 新回合歸零
- **WHEN** 雙方連續 pass,進入下一個回合
- **THEN** 快照中的連續 pass 次數為 0

#### Scenario: 戰鬥中的 pass 不計入
- **WHEN** 戰鬥效果步驟中一方 pass
- **THEN** 快照中的連續 pass 次數不因此增加

### Requirement: 強制翻頁落敗快照
狀態快照 SHALL 對所有視角公開每位玩家的「本回合結束時強制翻頁會落敗」(`end_flip_loses`):該玩家是回合玩家、對局未結束、魔書已翻開最後一對頁(沒有下一張可翻),且沒有該玩家的「本回合結束階段不翻魔書」待命時為真,其餘為假。這個值只依公開資訊(翻開的頁、作用中的待命)算出。

#### Scenario: 最後一對頁的回合玩家
- **WHEN** 回合玩家的魔書翻開到最後一頁(第 32 頁)
- **THEN** 雙方與觀戰者的快照中,該玩家的 `end_flip_loses` 為真,對手為假

#### Scenario: 有跳過強制翻頁的待命
- **WHEN** 回合玩家的魔書翻開到最後一頁(第 32 頁),且本回合使用了「本回合結束階段不翻魔書」的效果
- **THEN** 該玩家的 `end_flip_loses` 為假

#### Scenario: 還有頁可翻
- **WHEN** 回合玩家的魔書翻開第 30–31 頁
- **THEN** 該玩家的 `end_flip_loses` 為假

### Requirement: 魔物槽欄位快照
狀態快照中每個魔物槽 SHALL 含其欄位(0–2),所有視角相同(場上位置是公開資訊)。

#### Scenario: 快照帶欄位
- **WHEN** 第 0 欄的魔物送墓後查詢狀態
- **THEN** 其餘魔物槽的欄位分別為 1 與 2,沒有欄位為 0 的魔物槽

### Requirement: 維護公告
API SHALL 提供 `GET /api/announcement`,回傳目前的公告:`{"announcement": null}` 或 `{"announcement": {"id", "message", "until"}}`。公告來自卡圖目錄(`GASH_ASSETS_DIR`)下的 `announcement.json`,每次請求即時讀取,編輯檔案即可發布或撤下,MUST NOT 需要重新部署或重啟。`message` 為語言代碼對應文字的物件;`until`(ISO 8601,可省略)已過時 SHALL 回傳 null。檔案不存在、格式錯誤、缺少 `id` 或 `message` 時 SHALL 回傳 null,MUST NOT 讓請求失敗。

#### Scenario: 發布公告
- **WHEN** 卡圖目錄下有 `{"id": "m1", "message": {"zh-TW": "今晚維護"}}` 的公告檔
- **THEN** `GET /api/announcement` 回傳該公告

#### Scenario: 撤下公告
- **WHEN** 公告檔被刪除
- **THEN** 下一次 `GET /api/announcement` 回傳 null,不需重啟

#### Scenario: 過期的公告
- **WHEN** 公告檔的 `until` 早於現在
- **THEN** 回傳 null

#### Scenario: 格式錯誤
- **WHEN** 公告檔不是合法的 JSON 或缺少 `message`
- **THEN** 回傳 null,狀態碼 200

### Requirement: 魔書中卡片的放出可否
持有者本人視角的快照中,翻開的魔物頁與搭檔頁 SHALL 附上 `play_block`:目前不能放出時為 `play_card` 會回傳的錯誤碼(不含 `play.` 前綴,例如 `spell_only`、`no_base`、`field_full`、`same_name`、`no_mamodo`、`partner_exists`),可以放出時為 null。判斷與 `play_card` 指令相同,只反映卡片與場面,不含時機(是否輪到該玩家行動)。搭檔頁 SHALL 另附 `targets`:可裝備的自己魔物槽 uid 清單(對應且尚未裝搭檔,家族依視為的名稱判定)。對手與觀戰視角 MUST NOT 含這些欄位。

#### Scenario: 只能經戰術疊放的魔物
- **WHEN** 自己翻開 M-046,場上有ウマゴン
- **THEN** 該頁的 `play_block` 為 `spell_only`

#### Scenario: 場上魔物已滿
- **WHEN** 自己場上已有 3 隻魔物,翻開另一張非疊放的魔物卡
- **THEN** 該頁的 `play_block` 為 `field_full`

#### Scenario: 疊放型沒有可疊的魔物
- **WHEN** 自己翻開 M-007,場上沒有ゴフレ
- **THEN** 該頁的 `play_block` 為 `no_base`;場上有 M-006 時為 null

#### Scenario: 同名魔物已達上限
- **WHEN** 自己場上已有 1 隻ガッシュ・ベル,翻開另一張ガッシュ・ベル(非疊放型)
- **THEN** 該頁的 `play_block` 為 `same_name`

#### Scenario: M-047 視為ガッシュ・ベル時的搭檔
- **WHEN** 自己場上的ガッシュ・ベル疊著 M-047 且未裝搭檔,翻開對應ガッシュ・ベル的搭檔卡
- **THEN** 該頁的 `play_block` 為 null,`targets` 含該魔物槽

#### Scenario: 對手視角不含
- **WHEN** 對手的翻開頁因 P-024 對自己公開
- **THEN** 那些頁不含 `play_block` 與 `targets`

### Requirement: 效果的使用可否快照
持有者本人視角的快照中,場上魔物槽 SHALL 附上 `ability_block`(頂層魔物的啟動效果)與 `partners` 每項的 `ability_block`,玩家 SHALL 附上 `borrowed_block`(本回合借用的搭檔效果):目前不能使用時為原因代碼,可以使用或沒有該效果時為 null。代碼依指令的檢查順序取第一個:`partner_restricted`(搭檔效果失效)、`mamodo_locked` / `mamodo_restricted`(魔物效果被封鎖)、`timing_battle`(只能戰鬥中)、`timing_nonbattle`(只能非戰鬥中)、`own_turn`(只能自己的回合)、`used`(本回合已使用)、`per_game`(一場限 1 次已使用)、`mp`(MP 不足)、`condition`(使用條件不成立)。判斷 MUST 與 `use_field_ability` / `use_borrowed_effect` 指令相同,不含行動權(是否輪到該玩家、是否在等決策)。對手與觀戰視角 MUST NOT 含這些欄位。

#### Scenario: 只能戰鬥中的效果
- **WHEN** 非戰鬥中,自己場上的魔物有只能在戰鬥中使用的效果
- **THEN** 自己視角該槽的 `ability_block` 為 `timing_battle`;對手視角沒有這個欄位

#### Scenario: 使用條件不成立
- **WHEN** 自己場上有 M-030,魔書沒有翻開到最後一頁
- **THEN** 該槽的 `ability_block` 為 `condition`

#### Scenario: 可以使用
- **WHEN** 效果的時機、次數、MP 與條件都符合
- **THEN** `ability_block` 為 null,即使現在輪到對手行動

### Requirement: 戰術的預估合計魔力快照
持有者本人視角的快照中,翻開頁與可從任意頁使用的攻防戰術,其每個可使用魔物(`users` 的每一項)SHALL 附上宣告時的預估合計魔力 `power` 與逐項明細 `power_breakdown`(各項加總等於 `power`,格式同魔力勝負明細)。計算方式 SHALL 與魔力勝負相同,並 SHALL 含該戰術自身在宣告前就能確定的宣告時加成(依攻擊或防禦、依公開的場面條件);MUST NOT 含擲硬幣的結果與戰鬥中的效果(戰鬥開始時才生效的待命加成、追加費用、對手的效果)。計算的一方:只有攻擊圖示為攻擊,只有防禦圖示為防禦,攻防兩用者回合玩家為攻擊、非回合玩家為防禦。非戰鬥戰術 MUST NOT 附預估。對手與觀戰視角 MUST NOT 含這些欄位。

#### Scenario: 攻擊戰術的預估
- **WHEN** 自己是回合玩家,場上ガッシュ・ベル(魔力 4000),翻開魔力 +2000 的攻擊戰術
- **THEN** 該戰術 `users` 中ガッシュ・ベル的 `power` 為 6000,明細為魔物的魔力 4000 與戰術的魔力 +2000

#### Scenario: 與實際魔力勝負一致
- **WHEN** 沒有擲硬幣與戰鬥中的效果,以該戰術與魔物宣告攻擊
- **THEN** 戰鬥中攻方的合計魔力等於宣告前的預估

#### Scenario: 攻擊時的宣告加成
- **WHEN** 自己是回合玩家,以 S-092 ザケルガ宣告攻擊前查看預估
- **THEN** 預估含 S-092「攻擊使用時魔力 +2000」的加成,明細列出這一項,與宣告後實際的合計魔力相同

#### Scenario: 擲硬幣的加成不算
- **WHEN** 查看 S-040 的預估
- **THEN** 預估不含依擲硬幣正面數的加成

#### Scenario: 非回合玩家的攻防兩用戰術
- **WHEN** 對手的回合,自己翻開攻防兩用的戰術
- **THEN** 預估以防禦計算

### Requirement: 魔力明細快照
快照中每隻場上魔物 SHALL 附 `power_breakdown`:逐項明細(`kind`、`source` 卡號或 null、`amount`),各項 `amount` 加總等於該魔物的 `power`,與魔力勝負明細的魔物部分相同(魔物的魔力、常駐效果、持續效果、設為某值、不低於 0 等)。場上魔物的魔力是公開資訊,所有視角都提供。

#### Scenario: 常駐效果的加成
- **WHEN** 場上的 M-003 負傷
- **THEN** 該魔物的 `power` 為 5000,`power_breakdown` 為魔物的魔力 4000 與 M-003 常駐效果 +1000

### Requirement: 費用明細快照
快照中帶 `cost` 的翻開頁(戰術頁、事件頁)SHALL 同時附 `cost_breakdown`(`kind`、`source`、`amount`),各項加總等於 `cost`:卡面費用、最後一頁(ADV)使本來費用為 0、本來費用為 0 的效果(S-088、P-005 等)、待命的費用加減(M-008 等)、對手 M-040 等的事件卡費用增加、費用不低於 0。戰術頁的明細對應 `cost` 所取的那隻使用魔物。可見範圍與 `cost` 相同。

#### Scenario: M-040 使事件卡費用增加
- **WHEN** 對手場上有 M-040,自己翻開費用 1 的事件卡
- **THEN** 該頁的 `cost` 為 2,`cost_breakdown` 為卡面 1 與 M-040 +1

#### Scenario: 最後一頁
- **WHEN** 自己翻到最後一頁,該頁的戰術卡面費用為 3
- **THEN** 該頁的 `cost` 為 0,`cost_breakdown` 為卡面 3 與最後一頁 -3

### Requirement: 傷害被防止事件的來源
`damage_prevented` 事件 SHALL 在由效果防止時附 `source`(造成防止的卡號):魔物的不受傷害效果(M-031、M-051、M-053、M-047 等)為該魔物的卡號,持續效果(M-013、M-015、S-037 等)與保護時不受傷害(S-079)為其來源卡。對象已消失而作廢的傷害沒有 `source`。

#### Scenario: M-031 擋下傷害
- **WHEN** 合計魔力 6000 以下的戰術傷害以 M-031 為對象
- **THEN** `damage_prevented` 的 `source` 為 M-031

### Requirement: 失效中的常駐效果快照
快照中每隻場上魔物 SHALL 附 `blocked_effects`:該魔物頂層與搭檔中,「このカードが場にある→」的效果目前被「使えない」擋下者,每項為 `card`(卡號)與 `by`(造成限制的來源卡號清單,依限制的建立順序)。沒有失效的效果時為空清單。只列持續中或之後仍可能發動的常駐效果;出場時的效果(已解決)與效果文寫明「使えないときにも使える」者(M-038)不列。限制是公開資訊,所有視角都提供。

#### Scenario: E-025 使 M-031 失效
- **WHEN** 對手使用 E-025,玩家場上有 M-031
- **THEN** M-031 的 `blocked_effects` 為 `[{card: "M-031", by: ["E-025"]}]`

#### Scenario: E-008 使搭檔失效
- **WHEN** E-008 生效中,玩家場上的魔物裝有 P-030
- **THEN** 該魔物的 `blocked_effects` 含 `{card: "P-030", by: ["E-008"]}`

#### Scenario: 已解決的出場效果不列
- **WHEN** 玩家受 E-025 限制,場上有 M-006
- **THEN** M-006 的 `blocked_effects` 為空

### Requirement: 一次性時點的效果被擋下事件
出場時、捨て札になったとき、開始階段的常駐效果,以及魔物的不受傷害效果,在該時點因「使えない」而不發動時,引擎 SHALL 發出 `effect_blocked` 事件(`player`、`card`、`slot`、`by` 來源卡號清單、`when`:`play` / `discard` / `start_phase` / `damage`)。傷害免疫只在「沒被擋下就會免疫」時發出。觸發型常駐效果(事件發生時)被擋下時 MUST NOT 發出此事件。

#### Scenario: M-031 的免疫被擋下
- **WHEN** 玩家受 E-025 限制,合計魔力 6000 以下的戰術傷害以 M-031 為對象
- **THEN** 發出 `effect_blocked`(`card` M-031、`by` 含 E-025、`when` damage),M-031 受到傷害

#### Scenario: 不會免疫的傷害不發出
- **WHEN** 玩家受 E-025 限制,合計魔力 7000 的戰術傷害以 M-031 為對象
- **THEN** 不發出 `effect_blocked`

#### Scenario: 觸發型不發出
- **WHEN** 持有 P-013 的玩家受「パートナーの効果を使えない」限制,對手的魔物卡入墓
- **THEN** 不發出 `effect_blocked`,也不翻頁

### Requirement: 預組的賽季
`GET /api/decks` 的每個預組 SHALL 含 `season`:該預組魔書的賽季(見 `card-data`「魔書的賽季」)。

#### Scenario: 預組清單含賽季
- **WHEN** 前端請求 `GET /api/decks`
- **THEN** level1 的 `season` 為 1、level2 為 2、zeon 為 3

### Requirement: 保護的後果預告快照
保護決策的快照 SHALL 對決策者附上每個保護選項的後果預告:以該魔物保護後,該魔物確定會離場(進入棄牌區)時,標示會離場與原因(已負傷,或造成離場的效果來源卡)。後果 SHALL 依實際的保護與傷害結算判定,包含卡片效果,MUST NOT 只依負傷狀態推算。後果取決於擲硬幣或之後的選擇而不確定時 MUST NOT 標示。只會負傷或不受傷害的選項不標示。對手與觀戰視角 MUST NOT 含這些欄位。

#### Scenario: 雪莉生效時保護
- **WHEN** 對手的 P-012 雪莉效果生效中,對手的布拉葛攻擊造成傷害,自己場上健康的ティオ可以保護
- **THEN** 保護決策中ティオ的選項標示會離場,原因為 P-012

#### Scenario: 已負傷的魔物保護
- **WHEN** 自己場上已負傷的魔物可以保護
- **THEN** 該選項標示會離場,原因為已負傷

#### Scenario: 健康的魔物保護
- **WHEN** 沒有額外效果,自己場上健康的魔物保護
- **THEN** 該選項沒有後果標示

#### Scenario: 對手看不到
- **WHEN** 自己正在做保護決策
- **THEN** 對手與觀戰者的快照沒有後果預告

### Requirement: 翻頁後落敗的快照
開始階段輪到回合玩家選擇翻頁張數時,快照 SHALL 對該玩家的每個可選張數(含不翻頁)標示「翻了之後,本回合結束時強制翻頁會落敗」:判定與 `end_flip_loses` 相同,以翻頁後的位置計算(翻頁後已翻開最後一對頁,且沒有該玩家「本回合結束階段不翻魔書」的待命)。這個值只依公開資訊算出。

#### Scenario: 翻到最後一對頁
- **WHEN** 開始階段,回合玩家目前翻開第 28–29 頁(最多可翻 2 張)
- **THEN** 不翻頁與翻 1 張(到第 30–31 頁)不標示;翻 2 張(到第 32 頁)標示會落敗

#### Scenario: 有跳過強制翻頁的待命
- **WHEN** 同上,但該玩家有「本回合結束階段不翻魔書」的待命
- **THEN** 所有張數都不標示

### Requirement: 非回合玩家可用行動的快照
戰鬥階段等待非回合玩家輸入、且沒有進行中的決策時,該玩家視角的快照 SHALL 標示除了預設回應(進入戰鬥確認為同意進入戰鬥、防禦步驟為不防禦、其他為 pass,與逾時代打相同)之外,是否還有其他合法的行動;沒有時 SHALL 附上預設回應的指令。可用行動的判斷 SHALL 由引擎以實際送出的合法性決定,防禦包含戰術與魔物效果的防禦。對手、觀戰者,以及等待回合玩家或有決策時,MUST NOT 含這個欄位。

#### Scenario: 沒有可用行動
- **WHEN** 非戰鬥中輪到非回合玩家,他沒有能放出、使用或啟動的卡
- **THEN** 他的快照標示沒有其他可用行動,並附上 pass 指令

#### Scenario: 進入戰鬥確認可以插入行動
- **WHEN** 進入戰鬥確認時,非回合玩家翻開的頁有可以使用的事件卡
- **THEN** 他的快照標示有其他可用行動,不附自動指令

#### Scenario: 只有魔物效果防禦
- **WHEN** 防禦步驟,非回合玩家沒有可用的防禦戰術,但場上有可用魔物效果防禦的魔物
- **THEN** 快照標示有其他可用行動

#### Scenario: 沒有可用的防禦
- **WHEN** 防禦步驟,非回合玩家沒有任何可用的防禦
- **THEN** 快照標示沒有其他可用行動,並附上不防禦的指令

#### Scenario: 對手看不到
- **WHEN** 等待非回合玩家輸入
- **THEN** 回合玩家與觀戰者的快照沒有這個欄位

### Requirement: 獨立卡區快照
每位玩家的快照 SHALL 含 `field_cards`:依出場順序的獨立卡區卡片 `{uid, card, ability_used}`,對所有視角公開;持有者另含 `ability_block`(效果目前不能使用的原因代碼,同魔物槽)。翻開頁的 MJ12 SHALL 對持有者附 `play_block`(與 `play_card` 同一判斷)。

#### Scenario: 場上的 MJ12
- **WHEN** 自己場上有 MJ-004 且本回合已使用
- **THEN** 雙方的快照都列出該卡且 `ability_used` 為真;只有自己的快照有 `ability_block`

### Requirement: 翻開頁對他人公開的例外
翻開頁的卡片內容對他人保密,有以下例外:
- 已宣告攻防戰術的「使用中頁」(攻擊宣告 `battle_in` 的攻方頁、戰鬥中 `battle` 的攻方 `attack_page` 與防方 `defense_page`)SHALL 對所有視角含卡片內容並標記 `in_use`(宣告即公開);戰鬥結束後 MUST 恢復僅頁碼。
- 對手場上有 P-024 時,該對手(P-024 的持有者)SHALL 看得到此玩家翻開頁的卡片內容;觀戰者與此玩家自己的視角不受影響。

`book`(持有者的全魔書內容)是己方隱藏資訊,規則上持有者本就已知,MUST NOT 因上述例外出現在他人的回應中。

#### Scenario: 攻擊宣告時觀戰者也看得到
- **WHEN** 玩家 B 以第 9 頁的戰術宣告攻擊,尚在 `battle_in`(進入戰鬥前),觀戰者查詢狀態
- **THEN** B 的第 9 頁含卡號並標記 `in_use`;B 的 `book` 不出現

### Requirement: 魔物槽的搭檔清單
狀態快照中每個魔物槽 SHALL 以 `partners` 清單列出裝著的搭檔,依裝上的順序;每項含 `card`、`owner`(借來的搭檔(M-058)的持有者,自己的為 null)與該張的效果資訊 `ability`、`ability_used`、`action_discard`(與頂層魔物的同名欄位相同,公開),持有者本人視角另含 `ability_block`。沒有搭檔時為空清單。魔物槽 MUST NOT 再有單一搭檔的欄位(`partner`、`partner_owner`、`partner_ability` 等)。

指定場上搭檔的指令(`use_field_ability` 的 `zone: "partner"` 等)SHALL 以 `card` 指出是哪一張;魔物槽只有 1 張搭檔時可省略。有 2 張而沒有指定、或指定的卡不在該魔物槽時 MUST 拒絕。

#### Scenario: 兩張搭檔的快照
- **WHEN** M-131 裝著 P-008 與 P-009,持有者查詢狀態
- **THEN** 該魔物槽的 `partners` 依序為 P-008、P-009,各自帶 `ability_block`;對手的視角有 `card`、`owner` 與 `ability_used`,沒有 `ability_block`

#### Scenario: 沒有指定是哪一張
- **WHEN** M-131 裝著兩張搭檔,玩家送出 `zone: "partner"` 的 `use_field_ability` 而沒有 `card`
- **THEN** 指令被拒絕,局面不變

### Requirement: 兩用戰術的翻開頁
兩用戰術(game-engine「兩用戰術」)的翻開頁 SHALL 帶 `dual_mode: true`(公開);持有者視角另含 `condition_ok`(攻擊時的條件,與一般攻擊戰術相同)。玩家 SHALL 附上 `used_attack_pages`:本回合已用掉「攻擊每回合 1 次」的頁(公開,攻擊本來就公開)。非戰鬥使用的可否以 `used_spell_pages`(本回合已達次數的頁)判斷,不看 `used_nonbattle_pages`。

#### Scenario: 兩用戰術的頁
- **WHEN** 翻開的頁有 PR-026
- **THEN** 該頁帶 `dual_mode: true`;本回合以它攻擊後,`used_attack_pages` 含這一頁

### Requirement: 魔物效果攻擊清單
狀態快照的每個魔物槽 SHALL 以 `mamodo_attacks` 清單列出它目前的全部魔物效果攻擊(公開),每項含 `ability`(宣告時指定用的識別)、`source`(魔物本身的為魔物卡號,賦予的為來源卡號)、`mp_cost`、`power`、`damage`、`per_turn` 與 `used`(不能用的原因代碼,可用時為 false)。魔物槽 MUST NOT 再有單一的 `mamodo_attack` / `mamodo_attack_used`。`declare_attack`(`mode: "mamodo"`)SHALL 接受選填的 `ability`。以效果賦予的攻擊宣告時,`battle_in` 與 `battle_in_check` / `battle_started` 事件 SHALL 帶 `granted_by`(賦予的卡號),戰鬥的 `attack_granted_by` 同值,魔力明細的固定魔力來源為那張卡;魔物本身的攻擊沒有這些欄位(戰鬥為 null)。

#### Scenario: 兩個賦予的攻擊
- **WHEN** 玩家的ガンツ同時有 S-207 與 S-208 賦予的攻擊,以 S-207 的攻擊過
- **THEN** 該魔物槽的 `mamodo_attacks` 有兩項,`source` 分別為 S-207、S-208;S-207 那項的 `used` 為 `turn`,另一項為 false

#### Scenario: 賦予的攻擊帶來源卡
- **WHEN** 玩家以ガンツ用 S-207 賦予的攻擊宣告並進入戰鬥
- **THEN** `battle_in.granted_by` 與戰鬥的 `attack_granted_by` 為 S-207,攻方明細的固定魔力來源為 S-207

### Requirement: 某類效果不能使用的快照與事件
對手的 M-115、M-116、M-117 生效中時(card-effects「對手不能使用某一類效果」),持有者本人視角的快照中,含該類內容的翻開事件卡與非戰鬥戰術頁(含可從任意頁使用的)SHALL 附上 `effect_lock`:`reduce_mp` / `turn_book` / `turn_back`;沒有被擋時 MUST NOT 有此欄位。啟動效果的使用可否 SHALL 為 `<類別>_locked`,拒絕的錯誤碼為 `event.` / `spell.` / `ability.` 加 `<類別>_locked`。

已經使用的攻防戰術、待命與放出時的效果中,該類部分因此不發生時,引擎 SHALL 發出 `effect_blocked`(`slot` 為 null、`by` 為擋下的卡、`when` 為類別)。觸發型常駐效果 MUST NOT 發出。

#### Scenario: 翻開的事件卡
- **WHEN** 對手的 M-115 生效中,玩家翻開的頁有 E-018
- **THEN** 該頁的 `effect_lock` 為 `reduce_mp`;條件不成立後沒有此欄位

#### Scenario: 攻擊戰術的附帶效果被擋下
- **WHEN** M-115 生效中,對手以 S-133 攻擊獲勝
- **THEN** 發出 `effect_blocked`(`card` S-133、`by` M-115、`when` reduce_mp)
