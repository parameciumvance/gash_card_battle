## Why

第 6 賽季石版魔物中有 5 張的條件相同:自己場上有 3 隻石版魔物時,常駐效果才生效。其中 3 張是「相手は…効果を使えない」,限制的是「某一類內容的效果」,現有機制只有 M-086(回翻魔書)一個例子,需要擴充。

## What Changes

- **開放 5 張魔物**:M-115、M-116、M-117、M-119、M-120,共用「場上有 3 隻石版魔物」的條件。
- **不能使用某類效果**:
  - M-115:對手不能使用減少我方 MP 的效果。
  - M-116:對手不能使用翻我方魔書的效果(傷害除外)。
  - M-117:對手不能使用回翻對手自己魔書的效果。
- **M-119**:「かばうことができない」時,自己的任何魔物仍可保護(E-031 的常駐版)。
- **M-120**:對手不能以對手自己的卡的效果,從魔書放出卡。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-effects`:新增「第 6 賽季的石版魔物(第 2 批)」的各項需求。
- `battle-ui`:被擋下的卡停用並寫出原因,作用中的效果列出這 5 張。
- `battle-api`:快照的 `effect_lock`、`<類別>_locked` 錯誤碼與 `effect_blocked` 的新時機。

## Impact

- **引擎**:`effects/registry.py`(登記)、`effects/cards/mamodo.py`、`effects/primitives.py`(減 MP、翻頁、回翻)、`effects/tree.py`(從魔書放出的選項、多選一的選項)、`engine.py`(使用檢查、保護、待命)。
- **前端**:停用原因、作用中效果、記錄的四語言文字。
- **資料與測試**:`data/pending_cards.json`、`tests/test_season6_cards.py`、新測試檔。
