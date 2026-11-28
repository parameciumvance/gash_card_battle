# Proposal

## Why

第 5 賽季魔物 C2 剩下的 M-089、M-092、S-153 需要新機制,所以和 C2a 分開做:
- M-089:在 MP 增加的途中替代接受者,而且要擲硬幣;
- M-092:結束階段的待命要讓玩家選擇;
- S-153:對手攻擊時觸發的待命。

effect-resolution-model 與 trigger-suspend-replay 已經準備好術語與「誘發效果的中途決策」機制,這個 change 依日文效果文實作這 3 張卡。解讀已於 2026-11-28 explore 和使用者確認。

## What Changes

- **M-089《ケーキ強奪!》**:戰鬥階段中對手的 MP 增加時,持有者擲硬幣,正面時改成持有者的 MP 增加。
  - 這是替代,不是先加再搬:先決定由誰增加,再對實際的接受者套用 P-044、M-102 等限制。
  - 替代後的增加算持有者自己的效果(P-020 會擋)。
  - 替代後的增加也是「相手のMPがふえるとき」,對手的 M-089 也會誘發,雙方可能來回擲幣(不設規則上限;超過 100 輪拋出內部錯誤)。
  - 同一方有多張時依序擲,直到有一張擲出正面。
  - 擲硬幣子階段可以停下,沿用快照重跑。
- **M-092《無敵のキャンチョメ様》**:這張卡被棄掉時(受「使えない」限制時不誘發),排定本回合結束階段的待命。
  - 解決時由持有者依序選擇:捨て札的「キャンチョメ」1 張或不選(可選 M-092 自己),「パルコ・フォルゴレ」1 張或不選,放到場上。
  - フォルゴレ只在有沒有搭檔的キャンチョメ可裝時才列出;可以裝的魔物有多隻時,由持有者選。
- **S-153 ディオジュガロ**(攻擊戰術):攻擊成功時(同 S-019)排定待命。
  - 下一個回合(對手的回合)中,對手每次宣告攻擊時,都由對手擲硬幣。
  - 反面時那次攻擊無效(費用不退),對手的魔書翻 2 頁。
- **引擎**:
  - `gain_mp` 新增 MP 增加的替代掛鉤(`reg.mp_gain_replacement`);
  - 可以停下的結束階段待命;
  - 攻擊時的待命(`on_attack`)可以由防禦方持有;
  - 新增事件 `mp_gain_replaced`,在戰鬥紀錄中顯示。
- **E-011、S-090、E-022**:從棄牌區裝上搭檔時,可裝的魔物有多隻,改由使用者選擇(原本自動選第一隻;使用者 2026-11-28 決定比照 M-092)。
- 這 3 張卡自 `data/pending_cards.json` 移除。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-effects`:新增 C2b 開放與 M-089、M-092、S-153 的需求;E-011、S-090、E-022 的裝備對象改由使用者選擇。
- `game-engine`:
  - 新增「MP 增加的替代」(替代效果的決策依「誘發效果的中途決策」停下並接續);
  - 「MP 增加的限制」註明在替代之後套用。
- `battle-ui`:戰鬥紀錄顯示 MP 增加被替代。

## Impact

- 程式:
  - `src/gash/engine/engine.py`:`gain_mp`、結束階段的效果、攻擊時待命的啟用;
  - `src/gash/engine/state.py`:中止點改為通用,收集可停下的卡;
  - `src/gash/engine/effects/registry.py`、`tree.py`、`cards/mamodo.py`、`cards/spells.py`。
- 前端:
  - `frontend/app.js` 的 `logLine` / `effectText`;
  - `frontend/i18n/*.json`(簡中由 `tools/build_zh_cn.py` 產生)。
- 資料:`data/pending_cards.json`。
- 測試:新增 `tests/test_season5_mamodo_c2b.py`(含 slow 自我對戰)與對應的 UI 測試。
