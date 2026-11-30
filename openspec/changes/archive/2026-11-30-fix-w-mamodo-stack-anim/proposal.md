# Proposal

## Why

v1.5.0 發布前試玩時發現兩個問題,使用者 2026-11-30 決定發布前修正:

- 在 W 魔物上疊放後,不對應的搭檔沒有棄掉。FAQ「W魔物カード」Q4:裝著「高嶺清麿」的「ガッシュ・ベル&ウマゴン」疊上「ウマゴン(シュドルク形態)」後只算「ウマゴン」,高嶺清麿要棄掉。stack-by-name 把這條留給 W 魔物的 change,但 season5-w-mamodo-rules 漏做。
- 放出 W 魔物時,原本魔物的位置已經先顯示 W 魔物,魔書的卡才飛過來。飛入途中重繪會讓目標卡提前顯示,所有放出的卡都受影響。

## What Changes

- 疊在 W 魔物上時,棄掉不對應新最上層名稱的搭檔(4 條疊放路徑共用)。
- 飛入途中重繪時,目標卡維持隱藏。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `game-engine`:新增「疊放在 W 魔物上」。
- `battle-ui`:「事件動畫」加上飛入結束才顯示目標卡。

## Impact

- `src/gash/engine/effects/primitives.py`、`tree.py`、`src/gash/engine/engine.py`;`frontend/anim.js`、`app.js`。
- 測試:`tests/test_w_mamodo_rules.py`、新增 `tests/test_fly_card_ui.py`。
