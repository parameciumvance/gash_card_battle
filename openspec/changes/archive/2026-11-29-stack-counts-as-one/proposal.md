# Proposal

## Why

M-087「相手の場のカードが6枚以上」目前把疊放的魔物一層一層數(依 2026-11-24 日本玩家的回覆)。使用者 2026-11-29 定調:**場上一疊魔物算 1 張卡**,推翻逐層計數。這個數法之後也用在 Ex-096「2枚以上のカードが捨て札になるとき」,先在這個 change 定下來。

## What Changes

- **M-087**:對手場上的卡數改為一疊魔物算 1 張;搭檔、MJ12 卡各 1 張、石版状態的魔物不數(牠的搭檔照數)維持不變。
- **P-013 不變**(使用者 2026-11-29 選 A):「相手の魔物カード1枚が捨て札になるたびに」數的是進棄牌區的卡,疊 2 張的魔物整隻入墓仍翻 2 頁。
- E-057「2枚以上のカードが重なった魔物」本來就以層數判斷,不受影響。
- 推翻 card-effects/design.md 中「疊放的卡一張一張數(日本玩家回覆)」的解讀。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-effects`:「依場上卡片張數的效果」的計數方式與情境。

## Impact

- 程式:`src/gash/engine/effects/tree.py` 的 `opponent_field_card_count`;`src/gash/engine/effects/cards/mamodo.py` M-087 的註解。
- 測試:`tests/test_season5_mamodo_c1b.py` 的 M-087 測試改為新數法。
