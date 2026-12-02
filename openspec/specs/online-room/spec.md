# online-room — 房間生命週期與線上身分

## Purpose

房號約戰、無帳號。Room 包裹既有 Game;token 即身分;計時器與逾時代打在 API 層,引擎無感。NPC 房的 NPC 座位與其驅動(何時、以什麼節奏代 NPC 送出指令)也在房間層;NPC 如何決定指令見 `npc-opponent`。

## Requirements

### Requirement: 建立房間
系統 SHALL 提供建房端點:指定模式(online/local/npc)、計時選項(關/30/60/120 秒;NPC 房不使用計時器)、可選的牌組(缺省為 level1 預組;自訂牌組為 32 個卡號的頁序,本機房可為雙方各指定一副;NPC 房的 NPC 牌組見「NPC 房」)與**可選的玩家暱稱**(線上房與 NPC 房為建房者、本機房可為雙方各一;缺省沿用預設「玩家N」),回傳房號(6 碼英數)、玩家 token 與觀戰連結;線上房另回傳加入連結。暱稱 MUST 於受理前清理(去頭尾空白、移除控制字元、限長);清理後為空 SHALL 視為未設(顯示回退預設)。自訂牌組 MUST 於受理前以構築規則驗證,違規回 422 與對應原因碼。線上房 MUST 於第二位玩家加入後才建立對局並開局;本機房 MUST 立即開局並一次回傳雙方 token;NPC 房 MUST 立即開局並只回傳玩家的 token。牌組與暱稱 MUST 只存在於房間生命週期內,伺服器不持久化。

#### Scenario: 建立線上房
- **WHEN** 客戶端 POST 建房(mode=online, timer=60)
- **THEN** 回傳房號、player_token、join_url、spectate_url,且對局尚未開始

#### Scenario: 本機房立即開局
- **WHEN** 客戶端 POST 建房(mode=local)
- **THEN** 回傳雙方玩家 token 與初始狀態,行為等同 v1 hotseat

#### Scenario: NPC 房立即開局
- **WHEN** 客戶端 POST 建房(mode=npc)
- **THEN** 回傳房號、一個 player_token、spectate_url 與初始狀態,不含 join_url

#### Scenario: 帶自訂牌組建房
- **WHEN** 客戶端 POST 建房並附上合法的 32 頁自訂牌組
- **THEN** 建房成功;開局後該玩家的魔書為其自訂內容

#### Scenario: 非法牌組被拒
- **WHEN** 建房牌組將上級卡置於第 3 頁
- **THEN** 回應 422 與違規原因碼(deck.superior_page),不建立房間

#### Scenario: 帶暱稱建房
- **WHEN** 建房者附上暱稱「阿賢」
- **THEN** 房間記錄該暱稱;之後的房間 meta 回應含此暱稱

#### Scenario: 空白或過長暱稱清理
- **WHEN** 暱稱為純空白、或超過長度上限、或含控制字元
- **THEN** 清理後為空者視為未設(顯示預設),過長者截斷至上限,控制字元被移除

### Requirement: 加入房間與開局
系統 SHALL 提供加入端點:以房號換取第二位玩家的 token,可附上加入者自己的牌組(缺省 level1;自訂牌組 MUST 通過構築規則驗證,違規回 422 且不佔用玩家位)與**可選暱稱**(清理規則同建房)。雙方到齊即以各自的牌組建立引擎對局並向所有連線廣播開局。已滿的房間 MUST 拒絕再加入為玩家(仍可觀戰);不存在的房號 MUST 回 404。牌桌的房間(見 `game-tables`)MUST NOT 以房號加入,回 409 `room.table_only`;須經牌桌入座。

#### Scenario: 對手加入即開局
- **WHEN** 第二位玩家以房號 POST join
- **THEN** 回傳其 player_token,雙方 WebSocket 均收到開局狀態

#### Scenario: 雙方各用自己的牌組
- **WHEN** 建房者與加入者各附上不同的合法牌組
- **THEN** 開局後兩人的魔書內容互異,各自視角只見自己的翻開頁內容

#### Scenario: 加入者帶暱稱
- **WHEN** 加入者附上暱稱「小美」
- **THEN** 房間記錄玩家 1 的暱稱;雙方畫面皆以該暱稱顯示玩家 1

#### Scenario: 滿房拒絕第三位玩家
- **WHEN** 已有兩位玩家的房間再收到 join
- **THEN** 回應錯誤,房內對局不受影響

#### Scenario: 牌桌的房間不能用房號加入
- **WHEN** 有人以牌桌上等待中房間的房號 POST join
- **THEN** 回應 409 `room.table_only`,牌桌與房間狀態不變

### Requirement: token 即身分
所有指令與連線 SHALL 以 token 鑑別:伺服器由 token 推導玩家索引並填入指令,payload 中自報的 player 欄位 MUST 被忽略;無效 token MUST 被拒絕。觀戰 token MUST 不可提交任何指令。

#### Scenario: 冒名指令無效
- **WHEN** 玩家 A 以自己的 token 提交 payload 標示 player=B 的指令
- **THEN** 指令以 A 的身分處理(或因非 A 的時機而被拒),B 的狀態不受影響

#### Scenario: 觀戰者不能出招
- **WHEN** 持觀戰 token 提交指令
- **THEN** 回應 403,對局狀態不變

### Requirement: 回合計時與逾時代打
房間設定計時器時,系統 SHALL 追蹤「目前等待輸入的玩家」並於其改變時重置期限;逾時 MUST 由伺服器代送該局面的安全預設指令(開始階段=不翻頁、行動權=pass、進入戰鬥確認=同意進入戰鬥、防禦=不防禦、保護=不保護、硬幣=保留、付費重擲=放棄、選擇類=第一個選項),經正常提交路徑處理並於事件標記逾時。逾時 MUST NOT 直接判負。

#### Scenario: 逾時自動 pass
- **WHEN** 非戰鬥中輪到玩家行動且超過房間計時秒數無指令
- **THEN** 伺服器代送 pass,事件帶逾時標記,對局繼續

#### Scenario: 決策逾時採安全預設
- **WHEN** 保護決策等待超時
- **THEN** 伺服器代送「不保護」,傷害正常結算

#### Scenario: 計時器關閉時不逾時
- **WHEN** 房間 timer=關,玩家長時間無動作
- **THEN** 不發生任何代打

### Requirement: 棄權
對局中的玩家 SHALL 可經棄權端點(以自己的 token)隨時棄權,不論是否輪到自己;結果為對手獲勝,原因 `forfeit`,產生對局結束事件並推送給房間的連線。自由調查時間(本機房)MUST NOT 提供;觀戰者回 403;尚未開局或已結束回 409。

#### Scenario: 對手的回合棄權
- **WHEN** 線上房對戰中,不是輪到自己時呼叫棄權
- **THEN** 對局結束,對手獲勝,原因為 forfeit

#### Scenario: 本機房不能棄權
- **WHEN** 自由調查時間的玩家呼叫棄權
- **THEN** 回 409,對局繼續

### Requirement: 對手沒有回應
兩位真人玩家的線上房(含牌桌)對局中,系統 SHALL 判定一方「沒有回應」:計時房為該方連續被逾時代打 2 次(其間沒有自己送出指令);不計時房為輪到該方時該方沒有任何連線超過 60 秒。判定結果 SHALL 公開在房間資訊中(`unresponsive`,每座位一個布林值),改變時推送。另一方 SHALL 可經端點選擇:「結束」使對局結束、自己獲勝,原因 `absent`;「繼續等」清除這次的判定,之後該方自那時起再連續被逾時代打 2 次、或再斷線 60 秒才再次判定。被判定的一方自己送出指令時 SHALL 清除判定與計數。對手未被判定時回 409。逾時本身 MUST NOT 判負(見「回合計時與逾時代打」)。

#### Scenario: 連續逾時
- **WHEN** 計時房中玩家 1 連續 2 次被逾時代打
- **THEN** 房間資訊標示玩家 1 沒有回應;玩家 2 選「結束」後對局結束,玩家 2 獲勝,原因 absent

#### Scenario: 繼續等
- **WHEN** 玩家 2 選「繼續等」,玩家 1 之後再被逾時代打 1 次
- **THEN** 不再判定;再被逾時代打第 2 次時再次判定

#### Scenario: 不計時房斷線
- **WHEN** 不計時房輪到玩家 1,玩家 1 沒有連線超過 60 秒
- **THEN** 房間資訊標示玩家 1 沒有回應

### Requirement: 雙方都沒有回應
兩位真人玩家的線上房對局中,計時房雙方都連續被逾時代打 2 次以上、或不計時房雙方都沒有連線超過 60 秒時,系統 SHALL 關閉房間(刪除房間,以關閉碼 4404 關閉仍連著的 WebSocket);牌桌的房間 SHALL 一併空出牌桌。

#### Scenario: 雙方都離開的牌桌
- **WHEN** 牌桌上的對局雙方都連續被逾時代打
- **THEN** 房間被關閉,牌桌轉為空

### Requirement: 斷線重連
玩家重新連線 SHALL 能無損續打:以 token 重建 WebSocket 即取得完整視角快照與下一事件序號;`events?since=N` 增量回放 MUST 與推送內容一致(同樣經視角過濾)。對局 MUST NOT 因斷線而暫停或判負(計時器照常計時)。

#### Scenario: 重連取回全量狀態
- **WHEN** 玩家瀏覽器重整後以原 token 重連
- **THEN** 收到 welcome(含視角快照與 next_seq),畫面完整重建,可立即行動

### Requirement: 觀戰
持觀戰連結者 SHALL 可隨時進房觀看:僅公開資訊視角(雙方翻開頁內容均不可見)、事件推送同樣過濾;觀戰人數不限;觀戰者的加入與離開 MUST NOT 影響對局。

#### Scenario: 觀戰視角無手牌
- **WHEN** 觀戰者連線至進行中的對局
- **THEN** 快照中雙方 open_pages 僅含頁碼,無卡號與費用

### Requirement: NPC 房
建房模式為 `npc` 時,建房者 SHALL 為玩家 0、NPC 為玩家 1。請求 SHALL 可指定 NPC 難度(`dummy` / `normal`,見 `npc-opponent`「NPC 難度」;缺省 `normal`,其他值回 422)與 NPC 牌組:指定一副(格式同建房牌組),或提供候選牌組清單,由伺服器從中隨機抽一副(抽選由房間 seed 決定);兩者皆未提供時 NPC 使用 level1,兩者同時提供回 422。指定的 NPC 牌組與每副候選 MUST 以構築規則驗證,任一違規回 422 且不建立房間。NPC 房 MUST NOT 可加入為玩家(回 409),MUST NOT 使用計時器(請求的計時選項不採用)。玩家 token 的視角 SHALL 與線上房相同,看不到 NPC 翻開頁的內容。房間 meta SHALL 標示 NPC 的座位與難度。NPC 使用的牌組 MUST NOT 在對局結束前出現在任何回應中;對局結束後 SHALL 於房間 meta 公開(預組以其 id、自訂牌組以其頁序)。

#### Scenario: NPC 房的座位與難度
- **WHEN** 客戶端 POST 建房(mode=npc, npc_level=dummy)
- **THEN** 房間 meta 標示玩家 1 為 NPC、難度 dummy,且沒有計時期限

#### Scenario: 指定 NPC 牌組
- **WHEN** 建 NPC 房時指定一副合法的 NPC 牌組
- **THEN** NPC 的魔書為該牌組

#### Scenario: 隨機 NPC 牌組
- **WHEN** 建 NPC 房時提供 3 副合法的候選牌組
- **THEN** NPC 的魔書為其中一副;以相同 seed 再建一次,抽到同一副

#### Scenario: 非法 NPC 牌組被拒
- **WHEN** 指定的 NPC 牌組或任一候選牌組違反構築規則,或難度不是 dummy / normal
- **THEN** 回應 422,不建立房間

#### Scenario: 對局中不公開 NPC 牌組
- **WHEN** NPC 房的對局進行中,玩家查詢房間狀態或收到推送
- **THEN** 回應不含 NPC 使用的牌組,NPC 翻開頁只有頁碼

#### Scenario: 對局結束後公開 NPC 牌組
- **WHEN** NPC 房的對局結束
- **THEN** 房間 meta 含 NPC 使用的牌組(預組 id 或頁序)

#### Scenario: NPC 房不可加入
- **WHEN** 有人對 NPC 房 POST join
- **THEN** 回應 409,對局不受影響

### Requirement: NPC 座位的驅動
NPC 房中,每當等待輸入的玩家是 NPC(開局後、玩家指令被接受後、金手指套用後),系統 SHALL 讓 NPC 經與玩家相同的提交路徑連續送出指令,直到等待的不是 NPC 或對局結束;NPC 指令產生的事件 SHALL 與玩家指令一樣推送給房間所有連線。NPC 每次送出前 SHALL 稍候,讓玩家看清前一個行動:pass、同意進入戰鬥、不防禦等不改變盤面的指令等待較短,其他指令較長。等待期間局面有變化(如套用金手指)時,NPC SHALL 依新局面重新決定。NPC 思考期間,其他房間與同一房間的指令、推送和計時檢查 MUST NOT 因此停住;NPC SHALL 依思考開始時的局面複本思考,MUST NOT 在思考期間讀取正在變動的局面,依複本得到的決定 SHALL 與依原局面相同。同一房間 MUST 同時只有一個 NPC 驅動;驅動因故中斷時,系統 SHALL 自動恢復,MUST NOT 讓對局永久停在等待 NPC。

#### Scenario: 玩家行動後 NPC 接手
- **WHEN** NPC 房中玩家在非戰鬥行動權 pass
- **THEN** NPC 隨後送出指令,玩家的 WebSocket 收到 NPC 行動的推送

#### Scenario: 開局即輪到 NPC
- **WHEN** NPC 房開局時先攻玩家為 NPC
- **THEN** NPC 自動進行開始階段與行動,直到輪到玩家

#### Scenario: NPC 送出前稍候
- **WHEN** NPC 依序送出 pass 與宣告攻擊
- **THEN** 兩個指令送出前都有等待,pass 的等待較短

#### Scenario: 等待期間套用金手指
- **WHEN** NPC 等待送出時玩家套用金手指
- **THEN** NPC 依套用後的局面決定要送出的指令

#### Scenario: 同一決策點只送出一次
- **WHEN** 玩家指令被接受與伺服器的定期檢查幾乎同時觸發 NPC
- **THEN** NPC 對同一決策點只送出一個指令

#### Scenario: NPC 思考時其他房間照常
- **WHEN** 一間 NPC 房的 NPC 正在思考,另一間房的玩家送出指令
- **THEN** 那個指令不必等 NPC 思考完就被處理並推送

#### Scenario: 思考期間玩家改變局面
- **WHEN** NPC 依局面複本思考時,玩家在同一房間套用金手指
- **THEN** NPC 不送出依舊局面得到的決定,依新局面重新思考

### Requirement: 對戰中人數
系統 SHALL 提供 `GET /api/online`,不需 token,回傳 `{"count": N}`。N 為所有房間目前的 WebSocket 連線換算的人數:玩家連線 SHALL 依 (房號, 座位) 去重,同一座位的多條連線只算一人;觀戰連線 SHALL 每條算一人。NPC 座位沒有連線,MUST NOT 計入;沒有任何連線的房間不計入。等待對手中的建房者與對局已結束但仍連線者 SHALL 計入。連線關閉後 SHALL 不再計入。回應 MUST NOT 含房號、暱稱或其他房間資訊。

#### Scenario: 玩家與觀戰者都計入
- **WHEN** 線上房的雙方玩家各有一條連線,另有兩條觀戰連線
- **THEN** `GET /api/online` 回傳 `{"count": 4}`

#### Scenario: 同一座位多條連線只算一人
- **WHEN** 同一位玩家以同一個 token 開了兩條連線
- **THEN** 該玩家只算一人

#### Scenario: NPC 不計入
- **WHEN** NPC 房的玩家有一條連線,且沒有其他房間有連線
- **THEN** 回傳 `{"count": 1}`

#### Scenario: 等待對手的建房者計入
- **WHEN** 線上房建立後、對手加入前,建房者有一條連線
- **THEN** 建房者計入人數

#### Scenario: 沒有連線的房間不計入
- **WHEN** 存在本機房與線上房,但都沒有任何連線
- **THEN** 回傳 `{"count": 0}`

#### Scenario: 斷線後不再計入
- **WHEN** 玩家關閉其唯一的連線
- **THEN** 之後回傳的人數少一人

#### Scenario: 不洩漏房間資訊
- **WHEN** 任何人請求 `GET /api/online`
- **THEN** 回應只有 `count`,沒有房號、暱稱或其他房間資訊

### Requirement: 房間的賽季
建房請求 SHALL 可指定賽季(1、2、3、4、5,見 `card-data`「賽季定義」);未指定時為第 5 賽季,其他值回 422 `room.bad_season` 且不建立房間。線上、NPC、本機房都適用。房間 meta SHALL 含賽季。

#### Scenario: 指定賽季建房
- **WHEN** 客戶端 POST 建房(mode=online, season=1)
- **THEN** 建房成功,房間 meta 的賽季為 1

#### Scenario: 未指定賽季
- **WHEN** 客戶端 POST 建房且沒有指定賽季
- **THEN** 房間 meta 的賽季為 5

#### Scenario: 不存在的賽季
- **WHEN** 客戶端 POST 建房(season=6)
- **THEN** 回應 422 `room.bad_season`,不建立房間

### Requirement: 魔書依房間賽季驗證
建房者、加入者、本機房雙方的魔書,以及 NPC 房指定的 NPC 魔書與每副隨機候選,SHALL 以房間的賽季做構築規則驗證(見 `card-data`「構築規則的賽季限制」),預組也不例外。違規 MUST 回 422 `deck.season`,回應含房間的賽季;建房時不建立房間,加入時不佔用玩家位。

#### Scenario: 建房者的魔書超出賽季
- **WHEN** 以第 1 賽季建房並選用 level2 預組
- **THEN** 回應 422 `deck.season`,不建立房間

#### Scenario: 加入者的魔書超出賽季
- **WHEN** 第 1 賽季的線上房等待中,加入者附上 zeon 預組
- **THEN** 回應 422 `deck.season` 且含賽季 1,房間仍在等待中

#### Scenario: NPC 隨機候選含超出賽季的魔書
- **WHEN** 以第 2 賽季建 NPC 房,候選含 level1 與 zeon
- **THEN** 回應 422 `deck.season`,不建立房間

#### Scenario: NPC 隨機只抽到符合賽季的魔書
- **WHEN** 以第 2 賽季建 NPC 房,候選為 level1 與 level2
- **THEN** 建房成功,NPC 的魔書為 level1 或 level2

#### Scenario: 缺省魔書
- **WHEN** 以第 1 賽季建房且沒有指定魔書
- **THEN** 使用 level1,建房成功

### Requirement: 關閉房間
系統 SHALL 提供關閉房間端點(以玩家 token):自由調查時間的玩家、NPC 房的真人玩家,以及對手尚未加入的朋友房建房者 SHALL 可關閉房間——刪除房間、停止 NPC 的驅動、以關閉碼 4404 關閉仍連著的 WebSocket,房號之後不再有效。已開局或已結束的朋友房 MUST NOT 以此關閉(回 409 `room.close_started`,對局中可棄權);牌桌的房間 MUST NOT 以此關閉(回 409 `room.close_table`,依牌桌的離開規則);觀戰者回 403;無效 token 回 401。

#### Scenario: 關閉自由調查時間
- **WHEN** 自由調查時間的玩家呼叫關閉
- **THEN** 房間被刪除,之後以該房號查詢回 404

#### Scenario: 對局中的朋友房不能關閉
- **WHEN** 雙方都已加入的朋友房,一方呼叫關閉
- **THEN** 回 409 `room.close_started`,對局繼續

#### Scenario: 沒人加入的朋友房
- **WHEN** 朋友房建立後對手還沒加入,建房者呼叫關閉
- **THEN** 房間被刪除,之後以該房號加入回 404
