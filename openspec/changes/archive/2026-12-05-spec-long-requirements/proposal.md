# Proposal

## Why

`openspec validate --specs --strict` 目前不通過:5 份主規格共 15 個需求的內文(不含 scenario)超過 500 字,OpenSpec 會給 WARNING,`--strict` 把 WARNING 當作失敗。不加 `--strict` 時 13 份全部通過,所以只是寫法問題,不是規格錯誤。

其中 4 個(身分行的寫法、atwiki 對應魔物、賽季定義、魔物篩選圖示與順序)是 season6-card-data 加入多魔物戰術、專用指令與第 6 賽季後才超過;其餘本來就超過。之後每個賽季都會再往這些需求加內容,長需求也比較難對照 scenario。

使用者選定:15 個一起處理,讓主規格 `--strict` 全部通過;只改規格文件,行為不變。

## What Changes

- 15 個需求各自縮短到 500 字內(MODIFIED):保留原名稱與全部 scenario,把可以獨立的規則移到新的子需求,原處留「見「…」」的指引。
- 新增 17 個子需求(ADDED),內容是從原需求移出的文字(原文照搬,只改必要的銜接語),每個子需求加一個新 scenario,描述原本就有的行為。
- card-data「多魔物戰術」的兩個引用改指新的子需求(MODIFIED,只改引用)。
- deck-builder「卡池賽季篩選」寫的「第 1、2、3 賽季」已過時(實作與測試依 `selectable` 列出第 1–5 賽季),改為「可選的賽季」並補 scenario(使用者決定一起改,2026-12-05)。
- 不改程式、資料與測試的行為;新 scenario 沒有測試涵蓋時補測試。

| 規格 | 縮短的需求 | 新增的子需求 |
|---|---|---|
| battle-api | 狀態快照與資訊隱藏 | 翻開頁對他人公開的例外 |
| battle-ui | 操作與決策互動 | 決策選項的呈現位置 |
| battle-ui | 非對戰術使用入口 | 非對戰術的使用限制 |
| battle-ui | 音效 | 音效與畫面同步 |
| battle-ui | 語言選擇 | 切換語言 |
| battle-ui | 身分行的寫法 | 多魔物戰術與專用指令的身分行 |
| card-data | 卡片資料轉換 | 魔物家族識別鍵的推導、power 欄位的解析、戰術屬性與效果圖示的轉換 |
| card-data | 預組魔書資料 | 預組魔書的來源 |
| card-data | atwiki 戰術卡與搭檔卡的對應魔物 | 多魔物戰術與專用指令的尾行 |
| card-data | 日文與英文卡片文字 | 英文卡片文字的來源 |
| card-data | 已知的收錄產品與風味文錯誤 | 其他已登記的來源錯誤 |
| card-data | 賽季定義 | 卡片賽季的判定 |
| deck-builder | 魔物篩選圖示與順序 | W魔物、多魔物戰術與專用指令的篩選 |
| deck-builder | 產品篩選分排 | 產品的圖示與名稱 |
| game-engine | ジャマー的使用時機與對應動作 | 事件卡的干擾 |

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `battle-api`、`battle-ui`、`card-data`、`deck-builder`、`game-engine`:需求拆分,行為不變。

## Impact

- 只動 `openspec/specs/` 的 5 份 `spec.md`(經由 delta 同步)與相關 `design.md` 的需求名稱引用(如有)。
- 程式、資料不變;新 scenario 沒有測試時補測試。
