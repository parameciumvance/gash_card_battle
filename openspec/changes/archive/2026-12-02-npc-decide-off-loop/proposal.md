# Proposal

## Why

`_drive_npc` 在主事件迴圈上同步執行 NPC 的思考(`decide`)。服務只有一個 uvicorn 行程(房間狀態在記憶體),思考期間所有房間的指令、推送與計時檢查都要等它結束。

2026-12-02 的量測(本機 8 局自我對戰、1331 次思考):中位 21ms、p99 98ms、最大 147ms;正式站的 VPS 只有 2 顆 vCPU,應該會慢上數倍(推估)。每次出手前刻意停頓 1.2〜2.3 秒,單一 NPC 房只占約 1〜3% 的時間,但 NPC 房同時越多,所有人的延遲越明顯。目前在線人數不多,也沒有正式站的實際數據。

使用者選定:先量測,並把思考移到別的執行緒,讓其他請求不必等 NPC 整段思考完(CPU 不足造成的延遲不在範圍內,由量測結果決定是否需要行程池)。

## What Changes

- **思考移出事件迴圈**:在房間的鎖內複製局面,以 `asyncio.to_thread` 在別的執行緒依複本思考;送出前照舊確認局面沒有改變,有變就重新思考。NPC 的決定與原本完全相同(可重現)。
- **量測**:記錄每次思考的時間與事件迴圈的延遲(其他玩家實際等多久)。
  - `GET /api/meta` 新增 `runtime` 統計,不含任何對局資訊。
  - `tools/vps.py status` 顯示這些統計。
  - 超過門檻時寫一行 WARNING 到 log。
- 行程池(真正並行)與減少抽樣次數(會改變 NPC 強度)不在範圍內。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `online-room`:「NPC 座位的驅動」加上思考不得卡住其他房間、依局面複本思考。
- `battle-api`:「執行環境中繼資訊」加上 `runtime`。
- `docker-deployment`:「正式站狀態查詢」顯示執行統計。

## Impact

- `src/gash/api/app.py`(`_drive_npc`、`_npc_decide`、`lifespan`、`/api/meta`)、新增 `src/gash/api/runtime_stats.py`、`src/gash/npc/__init__.py`(局面複本)。
- `tools/vps.py`(`status`)。
- 測試:`tests/test_npc_room.py`、`tests/test_version.py` 或新的 `tests/test_runtime_stats.py`、`tests/test_vps_tool.py`、`tests/test_npc.py`。
