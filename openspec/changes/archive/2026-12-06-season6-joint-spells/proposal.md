# Proposal

## Why

第 6 賽季的 PR-026 / PR-027「バルドフォルス」是多魔物戰術(卡面「ガッシュ・ベル/ティオの術」「ガッシュ・ベル/キャンチョメ/ウマゴンの術」)。資料已由 season6-card-data 收錄(`joint_mamodo`),但引擎把對應魔物當成單一名稱比對,誰都不能使用;卡片本身還有兩種用法(非戰鬥的強化與攻擊)與「1ターンに2回まで」的次數規則,引擎都沒有。

第 6 賽季的 explore(2026-12-05)規劃為 season6-two-partners 之後的 change;本 change 的解讀經使用者確認(2026-12-06)。

## What Changes

- **多魔物戰術的規則**:列出的任一隻魔物都能單獨使用;這張戰術算是列出的每一隻的「〇〇の術」。
- **PR-026 / PR-027**:
  - 「〇〇と〇〇がいれば、1ターンに2回まで使える」:以頁計,兩種用法合計;
  - 強化(非戰鬥戰術,自己回合):選自己魔書任一頁的「バルドフォルス」,本回合下一場戰鬥以那一頁攻擊時魔力 +3000、傷害 +2(可疊加);
  - 攻擊:每頁每回合 1 次。
- **戰術每頁的次數**:卡片自身的上限(PR-026 / 027,之後的 S-210 / S-216 共用)併入既有的 `spell_use_limit`。
- **API / UI / NPC**:兩用戰術的翻開頁同時有攻擊與非戰鬥使用;快照標記兩用與本回合已攻擊的頁。
- PR-026 / PR-027 自尚未開放清單移除(金手指可試用;第 6 賽季開放前構築仍以賽季拒絕)。M-131 在 season6-two-partners 實作完成時漏了移除,一併移除。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `game-engine`:新增「多魔物戰術的使用者與所屬」「戰術卡自身的每回合次數」「兩用戰術」。
- `card-effects`:新增「バルドフォルス(PR-026 / PR-027)」。
- `battle-api`:新增「兩用戰術的翻開頁」。
- `battle-ui`:新增「兩用戰術的按鈕」。

## Impact

- `src/gash/engine/effects/primitives.py`(`spell_names`)、`engine.py`(使用者判定、次數、非戰鬥使用、待命表)、`effects/tree.py`、`effects/registry.py`、`effects/cards/spells.py`、`state.py`。
- `src/gash/api/views.py`、`src/gash/npc/candidates.py`、`frontend/app.js`、`frontend/i18n/*.json`。
