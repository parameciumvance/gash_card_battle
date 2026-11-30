# Tasks

- [x] 1.1 測試先行(`tests/test_pool_tags_ui.py`):標籤順序與分列、W 魔物、A / D / AD 完全相符且互斥、與類型複合、金手指。驗證:修改前執行,記錄失敗的測試。結果:15 項中 6 項失敗(都是還沒有新標籤)。
- [x] 2.1 `POOL_TAGS` 與分列、i18n。驗證:1.1 通過。
- [x] 2.2 更新內容加一條(四種語言)。驗證:`tools/release_notes.py check v1.5.0` 與 i18n 測試通過。
- [x] 3.1 快速組、卡池篩選相關的瀏覽器測試、`openspec validate --strict`;發布前的全套測試在合併後的 `dev` 執行。結果:快速組 2654 passed / 15 skipped;卡池、構築器、更新內容的瀏覽器測試 101 passed;桌面與 390px 寬截圖檢查過排版。
- [x] 4.1 Reconciliation:同步 delta spec,更新 `deck-builder/design.md`,檢查 capability map(涵蓋範圍不變,不用改)。
