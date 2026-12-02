## MODIFIED Requirements

### Requirement: 正式站狀態查詢
維運腳本 SHALL 提供唯讀的狀態查詢,一次顯示:公開網域 `GET /api/meta` 回報的版本、VPS 上各 compose 服務的狀態(含健康檢查)、卡圖 volume 中的卡圖張數與本機的張數,執行統計(`/api/meta` 的 `runtime`:NPC 思考與事件迴圈延遲),以及目前的公告(`id`、`until` 與 `zh-TW` 訊息,沒有時說明沒有公告)。狀態查詢 MUST NOT 修改 VPS 上的任何檔案或容器。

#### Scenario: 查詢狀態
- **WHEN** 執行狀態查詢
- **THEN** 顯示線上版本(例如 `v1.3.3`)、`app` / `cloudflared` / `watchtower` 的狀態、VPS 與本機的卡圖張數、目前公告
