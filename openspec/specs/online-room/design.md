# online-room — 設計

目前只整理了等待者推導、NPC 座位與對戰中人數;其餘房間設計(token、計時器、重連、觀戰)尚未文件化,以 `src/gash/api/rooms.py`、`app.py` 與測試為準。

## 等待者與安全預設

`engine/awaiting.py` 提供兩個對引擎狀態的純查詢:
- `awaited_player`:目前等待哪位玩家輸入。
- `default_command`:安全預設指令。

房間層用它們做兩件事:計時器期限(`Room.reset_deadline`)與逾時代打(`app._fire_due_timeouts`)。NPC 也共用這兩個查詢:木人樁就是送安全預設,NPC 的候選全部被拒時也退回安全預設。

## NPC 座位

- `Room.npc` 為 `NpcSeat`:
  - `seat`:固定為 1。
  - `level`。
  - `rng`。
  - `deck`:實際使用的牌組,`{preset}` 或 `{pages}`。
  - `task`:目前的驅動 task。
- `rng` 由房間 seed 衍生(`Random(f"npc:{seed}")`;seed 為 None 時隨機),隨機牌組抽選與 NPC 決策共用,所以同 seed 可重現整局。
- 建房時先驗證 NPC 難度與所有候選牌組,全部通過才抽選並建房。
- 房間 meta 的 `npc` 為 `{seat, level, deck}`,`deck` 在對局結束前為 `None`。
- NPC 房的玩家視角為 0(`_effective_viewer` 只有本機房給全視角)。

## NPC 驅動

```text
_kick_npc(room):輪到 NPC、且沒有執行中的驅動 task 時才建立 task

_drive_npc(room):
  while 輪到 NPC:
      async with 房間鎖:
          version = 事件數
          snapshot = decision_snapshot(game)     # 局面複本
      ranked = await to_thread(decide, snapshot)  # 別的執行緒;例外時記錄並改用安全預設
      await 稍候(依首選指令型別)
      async with 房間鎖:
          事件數變了或已不是 NPC → continue(重新決定)
          submit_ranked;全被拒時記錄並結束
      broadcast
```

- 觸發點:NPC 房開局、玩家指令被接受後、金手指套用後。`_timeout_loop` 每秒對所有房間 kick 一次作為保險。
- 先決定再稍候,才能依指令型別決定等多久:pass、同意進入戰鬥、不防禦、不翻頁為 `NPC_QUIET_DELAY`(1.2 秒),其他為 `NPC_ACTION_DELAY`(2.3 秒)。兩者略長於前端標準速度的聚焦展示(pass 1 秒、其他 2 秒),畫面才跟得上 NPC;跟不上時前端會自動加快(見 `battle-ui/design.md`)。
- 稍候後在鎖內比對事件數,局面變了(例如套用金手指)就依新局面重新決定。
- 每房只有一個驅動 task,加上鎖內的事件數比對,確保同一決策點只送出一次。
- **思考在別的執行緒**(npc-decide-off-loop,2026-12-02):原本 `decide` 在事件迴圈上同步執行,思考期間所有房間的指令、推送與計時檢查都要等。現在在鎖內以 `gash.npc.decision_snapshot` 複製局面(state、jammer、jammer_coin、suspended 深層複製;引擎 rng 複製狀態;events 複製清單;db 共用),以 `asyncio.to_thread` 依複本思考。思考期間玩家可以改動原局面,送出前的事件數比對照舊攔下舊決定。`seat.rng` 只有這個房間的驅動會用,而且驅動會等思考完成,所以 NPC 的決定與原本相同(`npc-opponent`「NPC 決策可重現」)。
  - GIL 的限制:同一時間只有一個執行緒在跑 Python,所以總計算量不變。  - 改動前後的實測(本機 16 核,8 局自我對戰之外另以 K 間 NPC 房同時對局量事件迴圈延遲):
    - 壓力測試(NPC 停頓 0,20 秒):1 間 p95 160 → 55ms、最大 191 → 108ms;8 間 p95 519 → 189ms、最大 638 → 324ms。
    - 真實停頓(30 秒):8 間 p95 2.5 → 3.8ms、最大 237 → 258ms;16 間 p95 22.8 → 19.9ms、最大 420 → 359ms,沒有明顯差異。
    - 以 asyncio 除錯模式檢查:改動後,連喚醒 task、計時器這類很短的步驟偶爾也超過 50ms,事件迴圈在等 GIL。多個 NPC 同時思考時,事件迴圈要和它們輪流拿 CPU;NPC 自己的思考時間也被拉長(壓力測試 8 間最大 136 → 730ms)。
    - 結論:一個 NPC 長時間思考時明顯改善;多個同時思考時幫助有限,要真正並行需行程池。使用者 2026-12-02 選擇維持這個 change,上線後依 `runtime` 統計決定是否做行程池。
  - 行程池延後:正式站 2 顆 vCPU、平時 CPU 0.13%;依 `/api/meta` 的 `runtime`(`tools/vps.py status`)判斷。

## 對戰中人數

- `RoomStore.online_count()` 加總所有房間的 `Room.sockets`:玩家連線依 `(房號, 座位)` 去重,觀戰連線每條算一人。`GET /api/online` 只回 `{"count": N}`,不含任何房間資訊。
- 連線在 `room_ws` 接受後加入 `sockets`,`WebSocketDisconnect` 或推送失敗時移除,所以人數就是目前開著的連線;不另外記錄在場狀態,也不持久化。
- 誰有連線取決於前端:線上房的等待與對局、NPC 對戰、觀戰都會開 WebSocket;本機測試不開,所以不計入。NPC 在伺服器內執行,沒有連線。
- 網路突然中斷時,要等 uvicorn 的 ping 逾時才會移除舊連線;期間重連的玩家因為去重不會多算,觀戰者可能短暫多算一人。
- 用獨立端點而不放進 `GET /api/meta`:前端只在啟動時抓一次 meta,從對局回到首頁時無法單獨更新;meta 的定位是執行環境資訊。

## 房間的賽季

- `Room.season` 由建房請求的 `season` 決定(未指定時為 `data/seasons.json` 的 `default`,不可選的值回 `room.bad_season`),房間 meta 帶出;牌桌的房間由開桌者決定、再戰沿用(見 `game-tables/design.md`)。
- 所有魔書都經 `_resolve_deck(spec, season)` 驗證:建房者、加入者、本機雙方、NPC 指定魔書與每副隨機候選。預組與缺省的 level1 也照賽季驗證(原本預組只在啟動時驗證一次)。`deck.season` 的回應 detail 附 `season`,前端據此組出「此房間為第 N 賽季」。
- 加入端點先取得房間再驗證加入者的魔書,違規時不佔用玩家位。

## 行為決定與理由

### 對戰中人數只計算房間的連線

**相關規格:** `online-room` › 需求「對戰中人數」

**決定:** 人數只由房間的 WebSocket 連線計算。停在首頁、構築器、規則頁的人,以及沒有連線的本機測試都不計入。

**理由:** 不必為了計數新增心跳或全站連線,也不需要持久資料。首頁以「對戰中」稱呼這個數字,語意與計數範圍一致(見 `battle-ui/design.md`「首頁與設定頁」)。累積人次需要持久儲存,不在此範圍。

**依據:** 專案負責人規劃時在「房間連線」「全站心跳」「全站 WebSocket」三者中選定房間連線。

**確認狀態:** `Project Decision`

### 玩家依座位去重、觀戰者依連線計數

**相關規格:** `online-room` › 需求「對戰中人數」 › 情境「同一座位多條連線只算一人」「玩家與觀戰者都計入」

**決定:** 同一房間同一座位的多條連線只算一人;觀戰連線每條算一人。

**理由:** 同一玩家多開分頁,或重連時舊連線尚未移除,都不應重複計算。觀戰者共用房間的觀戰 token,無從區分是不是同一人,只能依連線數。

**依據:** 專案負責人採納規劃時的建議。

**確認狀態:** `Project Decision`

### 隨機 NPC 牌組在對局結束後才公開

**相關規格:** `online-room` › 需求「NPC 房」 › 情境「對局中不公開 NPC 牌組」「對局結束後公開 NPC 牌組」

**決定:** NPC 使用的牌組只在對局結束後出現在房間 meta(指定與隨機都一樣,規則只有一條)。

**理由:** 對局中公開就失去「隨機」的意義;指定的情況玩家本來就知道內容。

**依據:** 專案負責人於規劃 NPC 對戰時採納。

**確認狀態:** `Project Decision`

### NPC 房不計時

**相關規格:** `online-room` › 需求「NPC 房」

**決定:** NPC 房一律不使用計時器,建房請求的計時選項不採用。

**理由:** 對手是 NPC,玩家不需要被催促;NPC 自己不會逾時。

**依據:** 專案負責人於規劃 NPC 對戰時採納。

**確認狀態:** `Project Decision`

### 賽季預設最新、沒有「不限」

**相關規格:** `online-room` › 需求「房間的賽季」

**決定:** 賽季為 1 / 2 / 3,未指定時為第 3 賽季,不提供「不限」。

**理由:** 第 3 賽季包含目前全部的卡,舊客戶端不送賽季時行為與加入賽季前相同;「不限」與最新賽季等價,多一個選項只會混淆。之後有第 4 賽季時再檢討。

**依據:** 2026-10-28 explore 中專案負責人同意。

**確認狀態:** `Project Decision`

### NPC 隨機候選不默默剔除超出賽季的魔書

**相關規格:** `online-room` › 需求「魔書依房間賽季驗證」;`battle-ui` › 需求「牌組選單依賽季」

**決定:** 前端只送所選賽季可用的候選;伺服器仍驗證每一副,任一超出賽季就回 422,不自行剔除。

**理由:** 與既有「任一候選違規即拒絕」一致;默默剔除會掩蓋前端的錯誤,候選全不符時也沒有合理的退路。

**依據:** match-seasons change 的設計決定,專案負責人審閱 proposal 時同意。

**確認狀態:** `Project Decision`

## 牌桌的房間

牌桌(`game-tables`)底下的每一局是一間普通的線上房,只多 `Room.table`(桌號):加入端點看到它就回 409 `room.table_only`,牌桌的房間只能經牌桌入座。再戰或換人時牌桌建立新房間,經舊房間的 WebSocket 送 `table_moved`(見 `game-tables/design.md`);房間本身的計時、逾時代打、重連、觀戰都沿用。

## 棄權與對手沒有回應(forfeit-and-absence)

- 棄權與沒有回應不是遊戲規則的勝負,由房間層判定,引擎只提供 `end_game(game, winner, reason)`(原因 `forfeit` / `absent`)。端點 `/forfeit`、`/absence` 走與指令相同的房間鎖、推送與回應格式。
- 判定(`check_absence`,每秒的計時迴圈;只處理兩位真人的 online 房,含牌桌):房間記 `timeout_streak`(逾時代打 +1、自己送指令歸零)、`streak_base`(對方選繼續等時的次數)、`absent_since`、`wait_from`。計時房連續逾時 2 次(1 次可能只是長考),不計時房輪到時斷線 60 秒。結果公開為 `room.unresponsive`,改變時推送。
- 雙方都沒有回應(計時房雙方連續逾時 ≥2,不看繼續等的基準;不計時房雙方斷線 60 秒):`_close_room` 刪除房間、清空牌桌、以 4404 關閉連線。原本逾時只代打、不判負,雙方都離開的對局會被一直代打,牌桌一直被佔(使用者要求)。

## 關閉房間(close-rooms)

- `POST /api/rooms/{code}/close`:自由調查、NPC 房的真人、對手尚未加入的朋友房建房者可關閉;已開局的朋友房 409 `room.close_started`(請棄權)、牌桌 409 `room.close_table`(走牌桌的離開)、觀戰者 403。關閉沿用 `_close_room`(刪除、4404 關閉 WebSocket),NPC 房先取消驅動 task。
- 理由:測試開的房間會留在首頁「返回進行中的對局」直到閒置 2 小時回收,期間沒有任何結束方式(自由調查不能棄權、未開局不能棄權)。已開局的朋友房不能單方面刪除,對方還在;牌桌已有自己的離開規則(使用者 2026-11-13 決定依房間種類處理)。
