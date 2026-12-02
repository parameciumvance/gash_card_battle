# Design

## Context

- `test.yml` 在 push / PR 到 `main`、`dev` 時執行,也由 `deploy.yml` 以 `workflow_call` 呼叫,`build-and-push` 設 `needs: test`。`concurrency` 以 ref 分組,不同的 ref 不會互相取消。
- 被呼叫的 workflow 看到的是呼叫端的 `github` context:Deploy 呼叫時 `event_name` 也是 `push`,`ref` 是 `refs/tags/v*`。只看 `event_name` 分不出分支的推送和 Deploy。
- `tests/conftest.py` 自動為用到 `browser` fixture 的測試加上 `browser` 標記。目前收集到 3603 項:瀏覽器 651 項,其他 2952 項。
- `server` 是 session 範圍,xdist 的每個 worker 會各有一台;`test_npc.py` 有 module 範圍的共用對局。

## Goals / Non-Goals

**Goals:**

- 縮短全套測試的時間,讓 CI 離上限有足夠餘裕。
- 分支和 tag 一起推送時,只跑一份全套測試,而且不會漏測。

**Non-Goals:**

- 瀏覽器測試同時執行、減少自我對戰的 seed(已記 todo)。
- 重跑 `main` 上 v1.5.0 逾時的測試(Deploy 已用同一個 commit 通過全套)。

## Decisions

### 1. 全套測試分兩部分

- 指令:
  1. `pytest -m "not browser" -n 4 --dist loadfile`
  2. `pytest -m browser`
- 第 1 部分包含 slow 測試。兩個條件互補,不會遺漏或重複。
- `--dist loadfile` 把同一個檔案的測試交給同一個 worker,module 範圍的 fixture 不會重複產生,同檔測試之間的依賴也維持不變。
- worker 固定 4 個,不用 `-n auto`。`-n auto` 在 16 核的開發機會開 16 個 worker,占滿所有核心;在 4 核的 CI 機器上和 `-n 4` 相同。
  - 實測 `-n 4`(開發機):245 秒,測試行程的記憶體合計最高 564MB;依序執行約 911 秒(同一台電腦先前的量測,當時還沒有這個 change 新增的 34 項測試)。
  - 2026-12-01 以 `-n auto`(16 個 worker)執行約 1 分鐘後,測試紀錄停止更新,這一輪中斷,沒有結果。當時 VS Code 與 WSL 的連線中斷(Windows 端的 `wslDaemon` 卡住,使用者關閉後恢復)。無法確定和測試有沒有關係;沒有記憶體不足的證據,但沒有量過 16 個 worker 的用量。
- 不把 `-n` 寫進 `pyproject.toml` 的 `addopts`:快速組、單一檔案與瀏覽器測試維持依序執行。
- CI 的兩部分各用一台機器同時執行(`test` job 的 matrix `part: [engine, browser]`),Deploy 仍等整份 `test.yml` 完成才建置。
  - `fail-fast: false`:預設一邊失敗就會取消另一邊。
  - 每個 `part` 剛好對應一個 pytest 步驟。名稱對不上時,步驟會全部略過卻顯示通過,所以守門測試逐一檢查。
  - 只有 `browser` 安裝 Chromium、上傳失敗截圖。不用瀏覽器的測試在找不到 Chromium 的環境執行過,結果相同。
  - 原本兩部分在同一個 job 依序執行,也因為「要重複安裝環境、本機不會變快」而不採用拆分。PR #6 的實測推翻了這個判斷:CI 機器的 4 個 CPU 是 2 個實體核心 × 2 個執行緒(AMD EPYC 7763),第 1 部分 737 秒、第 2 部分 614 秒,整個 job 1385 秒,落在 v1.5.0 的範圍內(pytest 20.0〜29.7 分以上);安裝環境只要約 25 秒。使用者 2026-12-01 改選拆分。
  - 拆分後在 PR #6 的實測:從第一個 job 開始到全部結束共 639 秒。`engine` 560 秒(pytest 542 秒,Intel Xeon 8573C),`browser` 632 秒(pytest 602 秒,AMD EPYC 7763);兩台都是 2 個實體核心 × 2 個執行緒。`engine` 兩次分到不同型號的機器,不能直接比較。
- `python -m pytest tests -q` 仍可依序跑完全部測試。

**理由:** 自我對戰各自建立對局,占了大部分時間,適合同時執行;動畫計時在 CPU 忙碌時可能不穩定,所以瀏覽器測試照舊。以本機量測推算,4 個 worker 約可從 1378 秒降到 700 秒(理想值,未計啟動與搶占 CPU 的時間)。這個推算在 CI 上過於樂觀,因為只有 2 個實體核心;CI 主要靠兩台機器同時執行來縮短時間。

**確認狀態:** `Confirmed`(使用者 2026-12-01 選定只平行不用瀏覽器的測試,worker 固定 4 個;CI 拆成兩台機器同時執行);`loadfile` 為實作選擇,由連跑 3 次驗證。

### 2. 上限 45 分鐘

`timeout-minutes: 45`。

**理由:** 同一個 commit 的時間從 20.9 分到超過 30 分都有,需要餘裕;真的卡住時,比原本晚 15 分鐘失敗。穩定後再評估調低。

測試 job 開頭以 `lscpu` 印出核心數與 CPU 型號,時間差很多時可以對照機器。

**確認狀態:** `Confirmed`(使用者 2026-12-01)

### 3. 以 `gate` job 判斷是否跳過

- `test.yml` 新增 `gate` job,每次都執行 `tools/ci_tag_gate.py`,輸出 `skip=true` 或 `skip=false`。同時符合以下條件才輸出 `true`:
  1. `GITHUB_EVENT_NAME` 是 `push`;
  2. `GITHUB_REF` 是 `refs/heads/main` 或 `refs/heads/dev`;
  3. `git ls-remote --tags <repo> "refs/tags/v*"` 成功,而且有 `v*` tag 指向 `GITHUB_SHA`。
- annotated tag 以 `^{}` 那一行的 commit 比對;輕量 tag 直接比對。
- 其他情況,包括查詢失敗、逾時或輸出無法解析,都輸出 `false`,指令以 0 結束並印出原因。查詢有時間限制(30 秒)。
- `test` job 設 `needs: gate`,並以 `if: ${{ !cancelled() && needs.gate.outputs.skip != 'true' }}` 執行。`gate` 失敗或沒有輸出時照常測試;手動取消或 concurrency 取消時不執行。
- `gate` 有自己的 `timeout-minutes`,只有唯讀權限,checkout 以 commit SHA 引用。查詢公開 repo 不需要 token;以後改為私有時查詢會失敗,結果是照常測試。
- `gate` 在 Deploy 呼叫時也會執行,而不是以 job 的 `if` 跳過:被跳過的 job 會影響後續 job 的執行條件,`build-and-push` 可能跟著被跳過。

**安全性:** Deploy 的 `ref` 是 `refs/tags/v*`,不符合條件 2,所以一定會測試。這點最重要:如果 Deploy 的 `test` 被跳過,呼叫端可能仍視為成功而直接建置。所以工具的測試與 workflow 的守門測試都會檢查。

**不採的做法:**

- 以 commit SHA 作為 `concurrency` 的分組並互相取消:可能取消 Deploy 的測試。
- 推送 `main` 時不測試:`dev` 和 Deploy 仍會重複,而且直接推送到 `main` 的提交會沒有測試。
- 查詢該 commit 已有的測試結果:三份測試幾乎同時開始,當下還沒有結果。

**確認狀態:** `Confirmed`(使用者 2026-12-01:有 `v*` tag 才跳過,無法確認就照常測試)

### 4. 以 `--atomic` 一起推送

README 改為:在 `main` 合併並打 tag,讓 `dev` 跟上,再執行 `git push --atomic origin main dev v0.1.0`。

**理由:** 分支的測試開始時,tag 必須已經在遠端。先推分支再推 tag 時,仍可能重複測試,但不會漏測。`--atomic` 讓三者全部成功或全部失敗。

**確認狀態:** `Confirmed`(一起推送,使用者 2026-12-01);`--atomic` 為實作選擇。

### 5. 相依

`pytest-xdist` 加入 `pyproject.toml` 的 dev,用 README 記載的 `pip-compile` 指令更新 `requirements-dev.lock`,不加 `--upgrade`。差異應該只有 `pytest-xdist`、它的相依(`execnet`)與既有套件的 `# via` 註解;有其他套件的版本變動時先停下來確認。

## Risks / Trade-offs

- **測試互相干擾**:以檔案為單位分配,並連跑 3 次,比對通過、略過的數量。有干擾就修正;需要排除時,先告知使用者並記錄原因。
- **各 worker 收集到的測試不一致**:參數順序不固定時(例如直接走訪 `set`),xdist 會報錯;同樣由連跑 3 次檢查。
- **Deploy 失敗時,該 commit 的分支測試已經跳過**:Deploy 的失敗看得到,而且不會建置。要重測時重跑 Deploy;重跑分支的 workflow 會再次跳過。
- **CI 的時間無法在本機確認**:要開 PR 實測。推送和開 PR 前先徵得使用者同意。分支與 tag 一起推送的情況,要到下次發版才能在 CI 上實際確認,在那之前由工具的測試與守門測試涵蓋。
