# Proposal

## Why

使用者 2026-11-30 要求卡池的標籤篩選加上 W 魔物與 A/D 圖示,隨 v1.5.0 發布。卡片資料已有 `w_mamodo` 與 `ad`。

## What Changes

- 「W 魔物」標籤:和干擾、石版同一列,各自一組、不互斥。
- 「A」「D」「AD」標籤:另成一列,三選一,依圖示完全相符(使用者選定)。
- 構築器與金手指共用;更新內容加一條。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `deck-builder`:「卡池標籤篩選」加上 W 魔物與圖示。

## Impact

- `frontend/app.js`(`POOL_TAGS`、標籤網格的分列)、i18n 四種語言、更新內容。
- 測試:`tests/test_pool_tags_ui.py`。
