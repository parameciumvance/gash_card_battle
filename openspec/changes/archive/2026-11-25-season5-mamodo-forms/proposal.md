# Proposal

## Why

M-097、M-102、S-175 先前因疊放規則未定而延後。`stack-by-name` 依 atwiki よくある質問「変身する魔物」定好疊放與同名的規則後,這三張已經可以實作。explore 時也發現,M-010「自分の『コルル』に重ねる」實作成只能疊在 M-009 上,第 3、5 賽季加入的 M-064、M-096 コルル都疊不上去。M-007 也是依卡號實作。使用者決定一起修正(2026-11-25)。

## What Changes

- **M-097**:
  - 疊在コルル上。
  - 被棄掉時只棄它、留下下層コルル,再回翻自己魔書 1 張(新的常駐效果掛鉤 `keep_under_on_discard`)。
  - 「不能自己讓場上變成 0 體」把它算進「會留下下層」。
- **S-175**:從魔書任意頁把 M-102 疊到グリサ上。
- **M-102**:
  - 出場時雙方 MP 6 以上的降為 5。
  - 在場時雙方 MP 不超過 5(新的常駐效果 `mp_cap`,適用於增加與退費)。
- **透過戰術疊放的出場時效果**:`StackFromBookOnto` 補上 `run_on_play`。既有透過它疊放的卡都沒有出場時效果,行為不變。
- **M-007 / M-010**:改為依名稱疊放。
- **擋下 MP 增加的紀錄**:事件附上原因(`why`),前端分別顯示 P-044、M-076、M-102 的句子;原本三者都套用 P-020 的文字(使用者決定一起修正)。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-effects`:
  - 新增「第 5 賽季的變身魔物」。
  - 修改「依家族疊放只看名字」(加入 M-007、M-010、M-097、M-102)。
- `game-engine`:「MP 增加的限制」加上 M-102 的上限。

## Impact

- `src/gash/engine/engine.py`:`_discard_slot`、`_detach_top`、`mp_cap`、`refund_mp`、`_allowed_mp_gain`。
- `src/gash/engine/effects/registry.py`:`KEEP_UNDER_ON_DISCARD`、`MP_CAP`。
- `src/gash/engine/effects/primitives.py`:`empties_own_field`。
- `src/gash/engine/effects/tree.py`:`SetBothMp(lower_only)`、`StackFromBookOnto`、`RefundAttackCost`。
- `effects/cards/mamodo.py`、`spells.py`;`data/pending_cards.json`。
- `frontend/app.js` 與 i18n 的 `log.mp_gain_blocked`、`log.mp_gain_start_capped`、`log.mp_gain_capped`。
