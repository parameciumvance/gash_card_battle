# Design

## Context

- `MamodoDiscardedThisTurn._targets`(Ex-094)先以「場上已滿」整個回傳空清單,再對每張卡套一般魔物的判斷(疊放要有對象、否則不與場上同名)。W 魔物與底同名,所以有底時被擋下;沒有底時通過,`DeployMamodoFromDiscard` → `place_w_mamodo` 找不到底而丟出 `ValueError`。
- `DeployableMamodoInOwnBook._targets`(E-012)的寫法:W 魔物以 `w_place_block(game, player, card) is None` 判斷(要有底、P-048 等),不看場上已滿;其他魔物才看已滿、疊放、同名。

## Goals / Non-Goals

**Goals:** Ex-094 的 W 魔物依 W 的放出規則列出。

**Non-Goals:** E-061 等第 6 賽季的其他從棄牌區放出的卡(各自的 change);M-092 只選卡名「キャンチョメ」,不會選到 W 魔物,不改。

## Decisions

### 1. 比照 E-012 的判斷順序

`discard_return_blocked`(M-085)仍整個擋下;「場上已滿」改為逐卡判斷,W 魔物以 `w_place_block` 判斷且不看已滿,其他魔物照舊。本回合進入棄牌區的張數計算(`quota`)在判斷之前,不變。

沒有新的效果文解讀:W 魔物的放出規則與「場上已滿也能放出」已在 game-engine 規格與 design(season5-w-mamodo-rules)中。

## Risks / Trade-offs

- 改的是已開放的卡(第 5 賽季)。行為只在場上有 W 魔物的底、棄牌區有 W 魔物時改變;先寫依規則的測試並確認修正前失敗。
