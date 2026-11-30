# Tasks

## 1. 依規格的測試(先失敗)

- [x] 1.1 改寫 `tests/test_season5_mamodo_c1b.py` 的 M-087 測試:疊 2 張 + 搭檔 + 另 1 隻 + 2 張 MJ12 被拒絕(精確比對 `ability.condition`);加 1 張 MJ12 可用;石版魔物(裝搭檔)+ 另 1 隻 + 3 張 MJ12 被拒絕、再加 1 張可用,選項不含石版魔物本身。驗證:修改程式前執行,記錄失敗的測試。
  結果:修改前「一疊算 1 張(5 張被拒絕)」失敗;其餘在舊數法下也成立。`_m087()` 預設改為 3 張 MJ12,讓沿用它的選項測試在新數法下仍達 6 張。

## 2. 引擎

- [x] 2.1 `opponent_field_card_count` 每隻魔物計 1 張(石版計 0),更新 docstring 與 mamodo.py M-087 的註解(design 1)。驗證:1.1 的測試與既有石版測試通過。

## 3. 驗證

- [x] 3.1 `python -m pytest tests -m "not slow and not browser" -q` 全部通過(只改引擎計數,沒有前端改動,不需瀏覽器測試)。
  結果:2612 passed / 15 skipped。

## 4. Reconciliation(docs/specification-guide.md §13)

- [x] 4.1 同步 delta spec 回主 spec(`card-effects`)。
- [x] 4.2 更新 `openspec/specs/card-effects/design.md`:M-087 的數法改為一疊 1 張、`Project Decision`(使用者 2026-11-29)推翻日本玩家回覆;註明 P-013 不受影響。
- [x] 4.3 檢查 `openspec/capability-map.md`(涵蓋範圍不變,不用改)。

## Workflow follow-up

- 歸檔:`openspec archive stack-counts-as-one -y`,提交(不含 todo.md),等使用者指示合併回 `dev`。
