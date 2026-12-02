# Proposal

## Why

v1.5.0 發布時,同一個 commit 的全套測試在 CI 跑了三份(`main`、`dev`、tag),分別是:Deploy 20.9 分、`dev` 26.1 分、`main` 超過 30 分鐘上限而逾時。如果逾時的是 Deploy,這一版就發不出去。

2026-12-01 在本機量測(各項時間加總 1378 秒):不用瀏覽器的 slow 測試 905 秒(66%),幾乎都是自我對戰;瀏覽器 467 秒(34%)。全部依序執行。

## What Changes

- 全套測試分成兩部分:不用瀏覽器的測試以 `pytest-xdist` 的 4 個 worker 同時執行(同一個測試檔在同一個行程),瀏覽器測試照舊依序執行。CI 和本機用同樣的指令;CI 以兩台機器同時執行兩部分。
- CI 測試的上限由 30 分鐘改為 45 分鐘。
- 推送到 `main`、`dev` 的 commit 已有遠端的 `v*` tag 時,跳過分支的測試,由 Deploy 測試;無法確認就照常測試。PR 與 Deploy 一律測試。
- README 的發版步驟改為以 `git push --atomic` 一起推送分支和 tag。
- AGENTS.md、README、`test.yml` 的測試時間改為實測值。

瀏覽器測試同時執行、減少自我對戰的 seed 不在範圍內(已記 todo)。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `docker-deployment`:「CI 測試與建置分流」(跳過重複測試)、「CI 執行全套測試」(同時執行、45 分鐘)、「發布前的測試關卡」(發布流程不跳過)。

## Impact

- `.github/workflows/test.yml`;`deploy.yml` 不改。
- 新增 `tools/ci_tag_gate.py`(只用標準函式庫)。
- 相依:`pyproject.toml` 的 dev 加 `pytest-xdist`,更新 `requirements-dev.lock`;正式映像檔的 `requirements.lock` 不變。
- 測試:新增 `tests/test_ci_tag_gate.py`,擴充 `tests/test_ci_supply_chain.py`。
- 文件:`AGENTS.md`、`README.md`。
