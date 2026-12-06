# Proposal

## Why

使用者要求(2026-12-06,todo「卡池篩選器」):產品由新到舊、PR 最前;魔物家族多了以後要能分組找,依序為主要、媒體原創、次要並加組名。

## What Changes

- 產品網格的排改為由新到舊,PR 與 Ex 同排在最前(PR 在前);排內維持主商品在前。
- 魔物網格分成主要、媒體原創、次要三組,每組前加組名(依顯示語言),「無」在最前。組內順序沿用原設定;設定檔沒列的家族接在次要的最後。
- 設定檔 `frontend/pool-filters.json` 的 `mamodo` 改為 `mamodo_groups`。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `deck-builder`:修改「魔物篩選圖示與順序」「產品篩選分排」;新增「魔物篩選分組」。

## Impact

- `frontend/pool-filters.json`、`frontend/app.js`(`mamodoFilterItems`、篩選面板)、`frontend/style.css`、`frontend/i18n/*.json`。
- 構築器與金手指共用篩選器,兩邊都改變。
