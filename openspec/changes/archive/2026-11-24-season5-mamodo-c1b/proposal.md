## Why

C1 中等日本玩家回覆的 M-087、Ex-078〜080 已有回覆(2026-11-24),未答的部分由使用者決定,補上這 4 張;回覆中「すべて」的判斷原則一併寫進 design。

## What Changes

- M-087:對手場上的卡 6 張以上時可用(疊放的卡一張一張數、搭檔與 MJ12 各算 1 張、石版状態的魔物不數但牠的搭檔照數);選對手場上 1 張卡棄掉:選魔物時整疊連同搭檔棄掉,石版状態的魔物本身不能選。
- Ex-078 / Ex-079 / Ex-080《見はり》:本回合對手全部魔物魔力 -1000(之後放出的也算),接著對手當下魔力 0 的魔物各受 1 次傷害(之後才變 0 的不受傷害)。
- design:「〜すべて」的對象範圍原則(日本玩家回覆)。
- 資料:以上 4 張自尚未開放清單移除。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-effects`:新增「依場上卡片張數的效果」「對手全體魔力減少後傷害魔力 0 的魔物」。

## Impact

- 引擎:`engine.py`(對手全體的魔力持續效果)、`effects/tree.py`(新節點與選項規格)、`effects/cards/mamodo.py`。
- 前端:魔力明細與作用中效果的文字(i18n)。
- 資料:`data/pending_cards.json`;`tests/test_season5_cards.py` 的已實作集合。
