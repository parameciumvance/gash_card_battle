## Why

日本玩家回覆(2026-11-24):「魔物すべて」不指定特定的魔物卡,之後新放出的魔物也適用(E-048)。S-033「相手の魔物すべてを選び、その魔物の魔力を-2000」同屬這種寫法,但現行實作只給使用當時在場的魔物。使用者決定比照修正。

## What Changes

- S-033 的 -2000 改為對手玩家層級的持續效果:之後放出的對手魔物也 -2000;效果文寫了「選び」,計算時排除當下選不到的魔物(S-121 的バランシャ、M-075、Ex-099、石版状態)。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-effects`:新增「S-033 的魔力減少對象」。

## Impact

- 引擎:`effects/tree.py`(`AddPowerToAllOpponentMamodo`)、`engine.py`(`power_all` 的「選び」排除)。
- 測試:`tests/test_level2.py`、`tests/test_effect_tree.py`。
