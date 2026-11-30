# Proposal

## Why

v1.5 對應第 5 賽季(次版本號 = 賽季)。第 5 賽季的 102 張卡都已收錄並實作完成,尚未開放清單為空,但 `data/seasons.json` 的可選賽季仍是 1~4,玩家還選不到第 5 賽季。使用者 2026-11-30 要求準備定版。

## What Changes

- `data/seasons.json`:`selectable` 加入 5,`default` 改為 5。建房、開桌、設定頁的賽季選單都可選第 5 賽季,缺省為第 5 賽季。
- 規則頁賽季表出現第 5 賽季(由資料產生,內容檔不用改)。
- README 的賽季說明更新。
- v1.5.0 的更新內容與維護公告不在這個 change,另外處理。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `online-room`:「房間的賽季」(1~5,缺省 5)。
- `game-tables`:「牌桌的賽季」(缺省 5)。
- `battle-ui`:「設定頁的賽季選單」(1~5,缺省 5)、「規則頁的賽季段落」(情境更新)。

## Impact

- `data/seasons.json`、`README.md`。
- 測試:`tests/test_room_seasons.py`、`tests/test_tables.py`、`tests/test_season_reference_ui.py`、`tests/test_seasons_ui.py`、`tests/test_pool_filters_ui.py`。
