# Design

## Context

可選賽季與缺省賽季都讀自 `data/seasons.json`,後端、設定頁、構築器與規則頁沒有寫死的清單。第 5 賽季的上限已由 season5-card-data 定義。

## Goals / Non-Goals

**Goals:** 開放第 5 賽季並設為缺省。

**Non-Goals:** 不改各賽季的卡號範圍;不新增預組。

## Decisions

### 1. 只改定義檔的 `selectable` 與 `default`

`selectable` 改為 `[1, 2, 3, 4, 5]`、`default` 改為 5,程式不用改。

**理由:** 與 season4-open 相同;次版本號對應賽季,新版的缺省是最新的賽季。

**確認狀態:** `Confirmed`(使用者 2026-11-30 同意)

## Risks / Trade-offs

- 瀏覽器記住了賽季的玩家,仍會看到上次選的賽季(既有行為)。
- 正式站的卡圖不隨映像檔更新,開放前要執行 `python tools/vps.py cards`,否則新卡沒有卡圖。
