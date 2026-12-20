# Spec Delta

## MODIFIED Requirements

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
