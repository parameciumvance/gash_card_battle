# Design

## Context

- `_drive_npc(room)`(app.py):`while _npc_turn(room)`:記下 `len(game.events)`、`_npc_decide(room)`(同步)、`_npc_pause`(1.2 / 2.3 秒)、取得房間的鎖,局面沒變才 `submit_ranked` 並廣播,變了就重新思考。`_kick_npc` 保證同一房間同時只有一個驅動 task。
- `_npc_decide` 呼叫 `decide(room.game, seat, level, seat.rng)`(教學為 `opponent_commands`),例外時回傳空清單(送出安全預設)。
- `decide` 讀取 `game` 的 `state`、`db`、`events`(推測對手魔書)、`jammer`、`jammer_coin`、`suspended`,並以 `game.rng` 的狀態建立模擬(`settle.clone`);`seat.rng` 用於抽樣。
- 目前 `decide` 在事件迴圈上執行,期間沒有其他程式碼能改動 `game`,所以直接讀 `room.game` 是安全的。移到別的執行緒後就不再成立。
- 沒有設定 logging:`gash` 的 logger 只有 WARNING 以上會經由 Python 的預設處理器出現在 `docker logs`。
- 正式站:2 顆 vCPU(AMD EPYC 7713)、3.8GB;`app` 平時 CPU 0.13%、記憶體 81MB。

## Goals / Non-Goals

**Goals:**

- NPC 思考時,其他房間與同一房間的請求不再等它。
- 有正式站的數據,判斷之後要不要真正並行或調整 NPC。

**Non-Goals:**

- 行程池:CPU 目前幾乎閒置;一個 CPU 時間片同時只跑一個 Python 執行緒(GIL),這個 change 不增加計算能力,只讓出控制權。等數據顯示 CPU 不夠時再評估。
- 減少抽樣次數:會改變 NPC 強度。
- 改變 NPC 的停頓時間或決策內容。

## Decisions

### 1. 在鎖內建立局面複本

- `gash.npc.decision_snapshot(game) -> Game`:`state`、`jammer`、`jammer_coin`、`suspended` 以 `copy.deepcopy` 複製;`rng` 複製狀態(`Random().setstate(game.rng.getstate())`);`events` 複製清單(`list(game.events)`,事件發出後不再修改,不必深層複製);`db` 共用(唯讀)。
- `_drive_npc` 在 `async with _lock(room.code)` 內建立複本並記下 `version = len(game.events)`,鎖外交給執行緒。
- 送出前沿用既有的檢查:取鎖後局面已改變(`len(game.events) != version`)或不再輪到 NPC,就不送出、重新思考。

**理由:** 執行緒與事件迴圈同時存在時,玩家的指令會修改同一個 `game`;依複本思考才不會讀到改到一半的局面。複製成本約 0.07ms(本機)。

**確認狀態:** `Confirmed`(使用者 2026-12-02 選擇 A + B)

### 2. 以 `asyncio.to_thread` 執行思考

- `ranked = await asyncio.to_thread(_npc_decide, snapshot, seat)`;`_npc_decide` 改為接收複本,例外處理不變。教學的腳本對手也走同一條路(成本低,但路徑一致)。
- `seat.rng` 直接傳入:只有該房間的驅動 task 會用,而且驅動會等思考完成才繼續,不會同時被兩個地方使用。
- 房間關閉或驅動 task 被取消時,執行緒會跑完但結果被丟棄;複本與房間的狀態無關,不會留下副作用。
- 使用預設的執行緒池;多個 NPC 房同時思考時,會一起分攤 CPU。

**理由:** 改動最小,現有的「局面改變就重新思考」機制直接沿用;決定與原本相同,不影響 `npc-opponent`「NPC 決策可重現」。

**確認狀態:** `Confirmed`(使用者 2026-12-02)

### 3. 執行統計

- 新增 `src/gash/api/runtime_stats.py`(只在記憶體,服務重啟後歸零):
  - **NPC 思考**:總次數、最近 1000 次的時間(計算中位數 / p95 / 最大)、超過 0.5 秒的次數、目前正在思考的 NPC 數。時間在執行緒內以 `time.perf_counter` 量測。
  - **事件迴圈延遲**:`lifespan` 啟動一個 task,每 0.5 秒 `asyncio.sleep(0.5)`,記錄實際多睡了多久;保留最近 1200 筆(約 10 分鐘)算 p95,另記啟動以來的最大值。
- 超過門檻時寫 WARNING:NPC 思考 ≥ 0.5 秒(含房號、難度、時間、正在思考的 NPC 數),事件迴圈延遲 ≥ 0.5 秒。門檻為常數,依正式站數據再調整。
- `GET /api/meta` 加上 `runtime`:
  ```json
  {"npc_decide": {"count": 0, "recent": 0, "p50_ms": null, "p95_ms": null, "max_ms": null, "slow": 0, "thinking": 0},
   "loop_lag": {"window_s": 600, "p95_ms": null, "max_ms": null}}
  ```
  只有統計數字,不含房號、玩家或牌組。
- `tools/vps.py status` 多一行顯示這些統計(取不到時顯示「無法取得」,不影響其他項目)。

**理由:** 只看 NPC 思考時間不夠:移到執行緒後,玩家實際感受到的是事件迴圈延遲。WARNING 才會出現在 `docker logs`;每次都寫 INFO 在正式站看不到。統計放在 `/api/meta` 是因為 `vps.py status` 已經讀它,不必另開端點或連進容器。

**確認狀態:** `Confirmed`(使用者 2026-12-02 選擇量測);統計的形式與門檻為實作選擇。

## 實測結果

改動前後的實測(本機 16 核,8 局自我對戰之外另以 K 間 NPC 房同時對局量事件迴圈延遲):
  - 壓力測試(NPC 停頓 0,20 秒):1 間 p95 160 → 55ms、最大 191 → 108ms;8 間 p95 519 → 189ms、最大 638 → 324ms。
  - 真實停頓(30 秒):8 間 p95 2.5 → 3.8ms、最大 237 → 258ms;16 間 p95 22.8 → 19.9ms、最大 420 → 359ms,沒有明顯差異。
  - 以 asyncio 除錯模式檢查:改動後,連喚醒 task、計時器這類很短的步驟偶爾也超過 50ms,事件迴圈在等 GIL。多個 NPC 同時思考時,事件迴圈要和它們輪流拿 CPU;NPC 自己的思考時間也被拉長(壓力測試 8 間最大 136 → 730ms)。
  - 結論:一個 NPC 長時間思考時明顯改善;多個同時思考時幫助有限,要真正並行需行程池。使用者 2026-12-02 選擇維持這個 change,上線後依 `runtime` 統計決定是否做行程池。

## Risks / Trade-offs

- **GIL**:兩個執行緒同時只有一個在跑 Python,所以 CPU 忙碌時延遲仍會增加,只是不再一次卡住整段思考時間(切換間隔約 5ms)。統計會顯示實際情況。
- **複本遺漏欄位**:`decide` 若讀到沒有複製的欄位,會讀到正在變動的資料。以測試比對:同一局面、同一組亂數狀態下,依複本與依原局面得到相同的排序結果,並在思考時修改原局面確認複本不受影響。
- **思考期間的結果作廢**:局面改變時會多思考一次;原本就有這個機制(等待期間套用金手指)。
- **公開的統計**:`/api/meta` 是公開端點。統計只有時間與次數,不含對局資訊。
