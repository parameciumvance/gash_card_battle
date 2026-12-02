# Tasks

## 1. 測試先行

- [x] 1.1 `tests/test_npc.py`(或新檔):`decision_snapshot` 的複本與原局面得到相同的 `decide` 結果(同一 seed、多個決策點,含戰鬥中與中途決策);思考進行中修改原局面(送出指令),複本的結果不受影響;複本使用的引擎亂數不會推進原局面的亂數。驗證:實作前執行,記錄失敗的測試。
  結果:3 項在實作前失敗(沒有 decision_snapshot)。
- [x] 1.2 `tests/test_npc_room.py`:NPC 思考時(以會阻塞的假 `decide` 模擬),另一個房間的指令仍能完成;思考期間同一房間局面改變時,不送出舊決定並重新思考;同 seed、同玩家指令的兩房事件相同(既有的可重現測試仍通過)。驗證:實作前執行,記錄失敗的測試。
  結果:「思考期間局面改變」在實作前失敗;「其他房間照常」第一版在實作前就通過——舊程式在 NPC 想完後才讓出,測試量到的是想完之後;改為檢查指令在 NPC 想完前就處理完,實作前失敗。
- [x] 1.3 統計:`runtime_stats` 的計數、近期中位數 / p95 / 最大、超過門檻的次數與 WARNING;`/api/meta` 的 `runtime` 欄位與沒有資料時的值;事件迴圈延遲的取樣。`tests/test_vps_tool.py`:`status` 顯示統計,取不到時不影響其他項目。驗證:實作前執行,記錄失敗的測試。
  結果:`test_runtime_stats.py` 在實作前無法載入;`vps.py status` 的 2 項失敗。

## 2. 實作

- [x] 2.1 `gash.npc.decision_snapshot`(design 1)。驗證:1.1 通過。
- [x] 2.2 `_drive_npc` 在鎖內建立複本、以 `asyncio.to_thread` 思考;`_npc_decide` 改為接收複本(design 1、2)。驗證:1.2 與既有的 NPC 房、教學測試通過。
- [x] 2.3 `runtime_stats`、事件迴圈延遲的 task(`lifespan`)、`/api/meta` 的 `runtime`、`vps.py status`(design 3)。驗證:1.3 通過。

## 3. 驗證

- [x] 3.1 快速組、NPC 與教學相關的 slow 測試、NPC 對戰與首頁相關的瀏覽器測試(grep `/api/meta`、`npc`)。
- [x] 3.2 本機實測:啟動伺服器,同時開數間 NPC 房讓 NPC 對打,另一個連線持續送出請求,比較改動前後其他請求的延遲與 `runtime` 統計。改動前的數據先量,作為對照。
  結果:見 design「實測結果」。
  結果:快速組 2703 passed / 15 skipped;NPC、教學、統計、vps 與 `/api/meta` 相關 84 passed(含 slow);`test_meta.py` 等 25 passed;NPC 對戰、首頁、教學等 15 個瀏覽器測試檔 141 passed。

## 4. Reconciliation(docs/specification-guide.md §13)

- [x] 4.1 同步 delta spec 回主 spec(`online-room`、`battle-api`、`docker-deployment`)。
- [x] 4.2 更新 `online-room/design.md`「NPC 驅動」(複本與執行緒)、`battle-api` 與 `docker-deployment` 的 design(統計、門檻、公開範圍);改寫 todo 的「NPC 決策移出事件迴圈」為評估結論(行程池延後的條件)。
- [x] 4.3 檢查 `openspec/capability-map.md`。
  結果:涵蓋範圍不變,不用改。

## Workflow follow-up

- 歸檔、提交(不含 todo.md),等使用者指示合併回 `dev`。
- 上線後一段時間,以 `tools/vps.py status` 看統計,決定是否需要行程池或調整 NPC。
