# Proposal

## Why

Ex-094「自分の捨て札の、このターン中に捨て札になった魔物カード1枚を選び、場に出す」的選項(`MamodoDiscardedThisTurn`)沒有套用 W 魔物的放出規則(game-engine「W魔物的放出」):場上有底時 W 魔物被同名擋下而不列出;沒有底時反而列出,選了之後引擎丟出 `ValueError`、局面卡住;場上已滿但有底時也不能用。E-012 從魔書放出(`DeployableMamodoInOwnBook`)處理正確,game-engine design 也寫明 Ex-094 走同一套規則,只有選項漏掉。

season6-two-partners 實作時發現(2026-12-05),使用者決定另開 change 修正。

## What Changes

- Ex-094 的選項對 W 魔物改依 W 魔物的放出規則:場上有底才列出,場上已滿也列出(底會被棄掉);非 W 魔物不變。
- 本回合進棄牌區的張數限制、M-085、Ex-053 照舊。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-effects`:新增「從棄牌區放出 W 魔物(Ex-094)」。

## Impact

- `src/gash/engine/effects/tree.py`(`MamodoDiscardedThisTurn`)。
- 測試:`tests/test_w_mamodo_rules.py`。
