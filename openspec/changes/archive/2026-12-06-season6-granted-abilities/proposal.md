# Proposal

## Why

第 6 賽季的 M-114 パティ《地獄の天使》、S-207 アムルク、S-208 ギガノ・アムルク 都是「以下の『魔物の効果』を持つ」的賦予攻擊。S-207 / S-208 與既有的 S-165 / S-171 同型,但兩張同時作用時,ガンツ 要有兩個各自可用的攻擊效果(atwiki 卡頁:「別々の『魔物の効果』として扱われる」);引擎目前每隻魔物只取得一個魔物效果攻擊。M-114 另外以「石版魔物」為對象、賦予的效果帶 MP 費用,且依卡頁 FAQ Q3,魔物本身的《格闘》與賦予的《格闘》是不同效果、各自可用。

第 6 賽季的 explore(2026-12-05)規劃為 season6-joint-spells 之後的 change;本 change 的解讀經使用者確認(2026-12-06)。

## What Changes

- **一隻魔物可有多個魔物效果攻擊**:卡片本身的與各張卡賦予的分開,各自每回合 1 次;同一張卡重複賦予不疊加(M-114 FAQ Q2)。
- **攻擊宣告指定效果**:以魔物效果攻擊時可指定用哪一個;那隻魔物有兩個以上時必須指定。
- **賦予的效果可帶 MP 費用**、**可以石版魔物為對象**(含之後放出的,比照 Ex-069)。
- **M-114 / S-207 / S-208** 依日文效果文實作,並自尚未開放清單移除。
- **API / UI / NPC**:快照每個魔物槽列出全部魔物效果攻擊;畫面每個效果一個按鈕,賦予的標出來源卡;NPC 逐一列為候選。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `game-engine`:新增「一隻魔物的多個魔物效果攻擊」;修改「賦予的魔物效果」。
- `card-effects`:新增「賦予攻擊的第 6 賽季卡(M-114 / S-207 / S-208)」。
- `battle-api`:新增「魔物效果攻擊清單」。
- `battle-ui`:新增「多個魔物效果攻擊的按鈕」「賦予的魔物效果攻擊的舞台與記錄」。

## Impact

- `src/gash/engine/engine.py`(魔物效果攻擊的規格、宣告、準備)、`effects/tree.py`、`effects/cards/mamodo.py`、`effects/cards/spells.py`。
- `src/gash/api/views.py`、`src/gash/npc/candidates.py`、`src/gash/npc/settle.py`、`frontend/app.js`、`frontend/i18n/*.json`、`data/pending_cards.json`。
- 快照欄位 `mamodo_attack` / `mamodo_attack_used` 改為 `mamodo_attacks` 清單,相關測試一併更新。
