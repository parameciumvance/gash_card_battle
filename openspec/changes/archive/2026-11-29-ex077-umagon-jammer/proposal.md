# Proposal

## Why

Ex-077 ウマゴン(シュドルク形態)是第 5 賽季最後兩張未開放的卡之一(另一張是 Ex-096)。它的干擾「相手が直前に使った、自分のMPをへらす効果1つを無効にする」可以沿用 M-065 的 `mp_reduced` 干擾機制。

同時,S-086「シュドルク」的效果文是「『ウマゴン(シュドルク形態)』1枚を選び」,依**卡名**選;目前實作以卡號 M-046 選,Ex-077(同名)選不到。Ex-077 未開放前沒有可觀察的差異,開放 Ex-077 必須一起修正。

## What Changes

- **Ex-077**:
  - 「シュドルク」を使わないと場に出せない:只能由 S-086 疊在自己的ウマゴン上(比照 M-046)。
  - 1 個行動棄掉這張、留下下層(比照 M-046)。
  - 《金色のたてがみ》干擾:對手的行動使自己的 MP 實際減少後詢問;支付 MP 1 使那個行動無效(還原到行動之前)。MP 的判斷在減少之後(atwiki Ex-077 卡頁)。每回合 1 次,戰鬥中不能用,屬於魔物的效果(對手可用 M-026 連鎖)。
- **S-086**:改為依卡名「ウマゴン(シュドルク形態)」從魔書選卡,M-046、Ex-077 都是候選;Ex-083 經由 S-086 也一樣。
- 從 `data/pending_cards.json` 移除 Ex-077,開放構築。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-effects`:新增 Ex-077 的干擾;S-086 依卡名選疊放的卡。

## Impact

- 程式:`src/gash/engine/effects/cards/mamodo.py`(Ex-077 登記)、`cards/spells.py`(S-086)、`src/gash/engine/effects/tree.py`(依卡名的魔書候選與使用條件)。
- 資料:`data/pending_cards.json`。
- 測試:新增 `tests/test_ex077_umagon_jammer.py`;`tests/test_season5_cards.py` 的 IMPLEMENTED 與未開放卡房間測試。
