# Tasks

## 1. 測試先行

- [x] 1.1 `test_room_seasons.py`、`test_tables.py`:缺省賽季為 5、可建第 5 賽季房、不存在的賽季改用 6。驗證:修改資料前執行,記錄失敗的測試。
  結果:修改前後端測試 3 個失敗(兩個缺省賽季、第 5 賽季可選);瀏覽器測試只在修改後執行。

## 2. 開放

- [x] 2.1 `data/seasons.json`:`selectable` 加 5、`default` 改 5。驗證:1.1 的測試通過。
- [x] 2.2 更新賽季相關的瀏覽器測試(設定頁缺省、構築器賽季篩選、規則頁賽季表的第 5 賽季)。驗證:`test_seasons_ui.py`、`test_season_reference_ui.py`、`test_pool_filters_ui.py` 通過。
- [x] 2.3 README 的賽季說明。驗證:範圍與產品和 `data/seasons.json`、規則頁一致。

## 3. 驗證

- [x] 3.1 `python -m pytest tests -m "not slow and not browser" -q`,以及 grep 找出的其他斷言賽季的瀏覽器測試;`openspec validate season5-open --strict`。
  結果:快速組 2646 passed / 15 skipped;賽季、構築器、牌桌、NPC 的瀏覽器測試全部通過(`test_pool_filters_ui`、`test_tables_ui`、`test_npc_ui`、`test_seasons_ui`、`test_season_reference_ui` 共 72 項)。

## 4. Reconciliation(docs/specification-guide.md §13)

- [x] 4.1 同步 delta spec(`online-room`、`game-tables`、`battle-ui`)。
- [x] 4.2 `openspec/specs/card-data/design.md`:`selectable` / `default` 的說明改為 v1.5 起 1~5、缺省 5。
- [x] 4.3 檢查 `openspec/capability-map.md` 是否需要更新(涵蓋範圍不變,不用改)。

## Workflow follow-up

- 歸檔、提交(不含 todo.md),等使用者指示合併回 `dev`;之後的定版步驟見 README「發布新版本」。
