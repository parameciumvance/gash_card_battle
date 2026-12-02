# Tasks

## 1. 測試先行

- [x] 1.1 新增 `tests/test_ci_tag_gate.py`(以假的查詢結果,不連網路):
  - 跳過:`main`、`dev` 的 push,輕量 tag 或 annotated tag(`^{}`)指向同一個 commit。
  - 照常測試:tag 指向其他 commit、只有 tag 物件的 SHA 相同、不是 `v*` 的 tag、沒有 tag、查詢失敗或逾時、輸出無法解析、缺少環境變數。
  - PR、其他分支,以及 Deploy(`push` + `refs/tags/v*`,tag 指向同一個 commit)一律照常測試。
  - 結果寫入 `GITHUB_OUTPUT`,指令以 0 結束。

  驗證:實作前執行,記錄失敗的測試。
  結果:工具不存在時,測試檔在收集時失敗。
- [x] 1.2 擴充 `tests/test_ci_supply_chain.py`:`test` job 依賴 `gate`,而且 `gate` 失敗時仍會執行;`gate` 沒有 job 層級的 `if`;兩部分測試的條件互補、第 2 部分在第 1 部分失敗時仍會執行;上限 45 分鐘;`build-and-push` 仍依賴 `test`。驗證:修改前執行,記錄失敗的測試。
  結果:15 項中 2 項失敗;Deploy 依賴關係的那項修改前就通過(防止以後改壞)。改用 `-n 4` 時先改守門測試,確認它擋下 `-n auto`。

## 2. 實作

- [x] 2.1 `pyproject.toml` 加 `pytest-xdist`,更新 `requirements-dev.lock`,依 lock 檔安裝到本機(design 5)。驗證:檢查 lock 檔的差異只有預期的套件;`requirements.lock` 不變;`test_ci_supply_chain.py` 通過。
  結果:只多了 `pytest-xdist` 3.8.0 與 `execnet` 2.1.2(以及 pytest 的 `# via` 註解);`requirements.lock` 沒有變動。
- [x] 2.2 `tools/ci_tag_gate.py`(design 3)。驗證:1.1 通過;在本機對真的遠端查詢(唯讀):`71211e8` 加 `refs/heads/main` 為 `true`,加 `refs/tags/v1.5.0` 為 `false`,其他 commit 為 `false`。
  結果:31 項通過;對真的遠端查詢,`71211e8` 加 `refs/heads/main`、`refs/heads/dev` 為 `true`,加 `refs/tags/v1.5.0` 為 `false`,`8cbd225` 與查詢失敗為 `false`。
- [x] 2.3 `test.yml`:`gate` job、兩部分測試、45 分鐘(design 1〜3)。驗證:1.2 通過。
  結果:守門測試 15 項通過。

## 3. 驗證

- [x] 3.1 以 `--collect-only` 確認兩部分合起來等於全部測試,沒有重複。
  結果:3637 = 2986 + 651,沒有遺漏或重複。
- [x] 3.2 第 1 部分以 4 個 worker 連跑 3 次,通過、略過的數量每次都和依序執行相同(加上這個 change 新增的測試);記錄每次的時間與記憶體。有不一致就停下來找原因,不以重跑掩蓋。
  結果:3 次都是 2971 passed / 15 skipped(245、237、232 秒);依序執行為 2937 passed / 15 skipped,差異是新增的 34 項。測試行程的記憶體合計最高 614MB,沒有用到 swap。
- [x] 3.3 用兩部分的指令跑完全套,通過與略過的合計和依序執行的結果一致(加上這個 change 新增的測試);記錄總時間。
  結果:2971 + 651 = 3622 passed / 15 skipped,共 673 秒(246 + 426 秒)。
- [x] 3.4 **徵得使用者同意後**推送 feature 分支並開 PR 到 `dev`:確認 `gate` 輸出 `false`、兩部分都有執行,記錄核心數與各步驟的時間。不同意時保留這一項,並告知使用者 CI 的時間尚未確認。

  結果:PR #6(`4bae1a9`):`gate` 輸出 `skip=false`;2971 passed / 15 skipped(737 秒)與 651 passed(614 秒),數量和本機一致;job 1385 秒,機器為 2 個實體核心 × 2 個執行緒(AMD EPYC 7763)。沒有明顯縮短,使用者改選 3.5。
- [x] 3.5 CI 的兩部分改用兩台機器同時執行(design 1,PR #6 實測後使用者選定):先改守門測試並確認失敗,再改 `test.yml`;第 1 部分在找不到 Chromium 的環境執行一次,數量與 3.2 相同;再次推送到 PR #6(使用者已同意),確認兩部分的數量與本機一致,整體時間明顯縮短。
  結果:修改前守門測試 2 項失敗。找不到 Chromium 時,第 1 部分為 2972 passed / 15 skipped(多了 1 項守門測試),對照的瀏覽器測試被略過。PR #6(`5e8bfec`):`engine` 2972 passed / 15 skipped(560 秒)、`browser` 651 passed(632 秒),共 639 秒。

## 4. 文件

- [x] 4.1 `AGENTS.md`、`README.md`、`test.yml` 的全套指令與時間改為實測值;README 的發版步驟改為 `git push --atomic`,並說明跳過的條件。驗證:grep 不再有過時的「約 8 分鐘」「約 10 分鐘」。
  結果:CI 的時間為 PR #6 的實測值。
- [x] 4.2 從 `todo.md` 移除已完成的兩項(「CI 重複測試」「全套測試變慢」),不提交。
  結果:另外記下「下次發版時確認跳過的功能」。

## 5. Reconciliation(docs/specification-guide.md §13)

- [x] 5.1 同步 delta spec 回主 spec(`docker-deployment`)。
- [x] 5.2 更新 `openspec/specs/docker-deployment/design.md`:兩部分的執行方式、上限、`gate` 的條件與安全性、不採的做法、實測時間;改寫被取代的內容(「`timeout-minutes: 30`(平常約 10 分鐘)」等)。
- [x] 5.3 檢查 `openspec/capability-map.md` 是否需要更新。
  結果:涵蓋範圍不變,不用改。

## Workflow follow-up

- 歸檔:`openspec archive ci-faster-full-suite -y`,提交(不含 todo.md),等使用者指示合併回 `dev`。
- 下次發版時,確認 `main`、`dev` 的測試跳過,而 Deploy 有完整執行測試。
