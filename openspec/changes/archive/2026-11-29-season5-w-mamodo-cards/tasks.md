# Tasks

## 1. 依效果文的測試(先失敗)

- [x] 1.1 新增 `tests/test_season5_w_mamodo_cards.py`,依 delta 情境寫測試(這 4 張卡目前沒有效果,測試在修改程式前失敗):
  - M-103:
    - 重擲自己擲的硬幣(反面 → 選重擲);
    - 重擲對手擲的硬幣,對手的 M-072 增加 MP、持有者的不增加;
    - 兩種用法合計每回合 1 次;
    - 受 E-025 / Ex-084 時不提供;
    - 非法的擲幣選擇被拒絕且保留 pending。
  - M-104:
    - 對手有 2 張對象時由玩家選,選中的被棄掉;
    - 「高嶺清麿」「カフカ・サンビーム」以外的搭檔不是對象,沒有對象時以 `ability.condition` 拒絕;
    - M-049 保護的不是對象;
    - 對手的 P-031 擋下(精確比對錯誤碼)。
  - M-105:
    - 付 MP 1;
    - 「術を使えない」時仍可以用 ガッシュ・ベル 與 ウォンレイ 的戰術,其他魔物的戰術仍被擋;
    - 下一回合不再適用;
    - 「かばうことができない」時仍可保護;
    - 使用後才受到「魔物の効果を使えない」仍適用。
  - PR-015:
    - 宣告攻擊時費用 3 以上的ガッシュ・ベル / ブラゴ戰術支付 −1;
    - 費用 2 以下不減;
    - 其他效果已降到 2 以下時不再減;
    - 受 P-056 增加後再減(費用 2 → 5 → 4);
    - 防禦時不減;
    - 其他魔物的戰術不減;
    - 受「魔物の効果を使えない」時不減。

  驗證:修改程式前執行,記錄失敗的測試。

## 2. 引擎

- [x] 2.1 M-103:`reg.coin_reflip` 接受 `coins="either"`,`_reflip_slots` 把 `"either"` 算進 `"self"` 與 `"opponent"`。驗證:1.1 的 M-103 測試,以及 M-012 / M-019 / Ex-026 / Ex-084 的既有測試通過。
- [x] 2.2 M-104:`OpponentPartneredMamodo` 加 `names`。驗證:1.1 的 M-104 測試與 M-022 的既有測試通過。
- [x] 2.3 M-105:新增 `IgnoreSpellBlock` 節點與 `ignore_spell_block` 修正,`spell_block` 依 design 3 放行。驗證:1.1 的 M-105 測試,以及 M-038 / M-042 的既有測試通過。
- [x] 2.4 PR-015:
  - `reg.attack_spell_cost_down`;
  - `spell_cost` 系列加 `attack` 參數,在 design 4 的位置套用;
  - 以 `grep -n "spell_cost(\|spell_cost_breakdown(" -r src/gash` 逐一判斷呼叫端,攻擊宣告傳 `attack=True`,`views.py` / `npc/evaluate.py` 依 design 4。

  驗證:1.1 的 PR-015 測試,以及既有的費用測試(`grep -ln "spell_cost\|cost_breakdown" tests/*.py`)通過。
- [x] 2.5 依卡號排序登記 M-103、M-104、M-105、PR-015,自 `data/pending_cards.json` 移除,並更新 `tests/test_season5_cards.py` 的清單(`test_room_with_new_card_rejected` 改用仍未開放的卡)。驗證:`python -m pytest tests/test_season5_w_mamodo_cards.py tests/test_season5_cards.py tests/test_w_mamodo_rules.py -q` 通過。

## 3. 前端

- [x] 3.1 `frontend/app.js` 的 `effectText` 顯示 M-105 的 `ignore_spell_block` 持續效果,PR-015 的減費項目在費用明細中顯示來源。在 `frontend/i18n` 的 zh-TW / en / ja 補上文字,zh-CN 執行 `tools/build_zh_cn.py` 產生。
  - 需要時新增 `tests/test_season5_w_mamodo_cards_ui.py` 檢查文字。
  - 以 grep 找出斷言 `effectText` 或費用明細的瀏覽器測試一併執行。

  驗證:上述瀏覽器測試通過。

## 4. 自我對戰

- [x] 4.1 在 `tests/test_season5_w_mamodo_cards.py` 新增 slow 的 NPC 自我對戰,用含 4 張 W 魔物卡、它們的底與兩方戰術的魔書,斷言:
  - 每局正常結束;
  - 事件序號連續;
  - 至少放出過 W 魔物,並至少使用過一張 W 魔物卡的效果(M-103 重擲、M-104、M-105 或 PR-015 減費)。

  實作結果:
  - season5-w-mamodo-rules 的自我對戰魔書,對手沒有搭檔、也幾乎沒有擲硬幣。所以另組合法魔書(`validate_deck` 驗證):對手放高嶺清麿、カフカ・サンビーム與擲硬幣的戰術。
  - 4 局中 M-104、M-105 都有使用,M-103 的重擲選項有提供,但 NPC 依評估都選不使用。所以斷言「有提供」,實際的重擲由單元測試涵蓋。
  - PR-015 的減費沒有事件,由單元測試涵蓋。

  驗證:`python -m pytest tests/test_season5_w_mamodo_cards.py -m slow -q` 通過。

## 5. 文件

- [x] 5.1 更新文件:
  - `card-effects/design.md`:「行為決定與理由」新增 design 5 的解讀;「擲幣重擲」一節加上 `"either"` 模式;
  - `game-engine/design.md`:有需要時補充戰術費用的攻擊參數;
  - `effect-tree/design.md`:登記方式加上 `attack_spell_cost_down`,節點表加上 `IgnoreSpellBlock`;
  - `openspec/capability-map.md`:card-effects 的範圍加上 W 魔物卡。

  驗證:檢視 diff。

## 6. 驗證

- [x] 6.1 執行下列測試與驗證,全數通過:
  - `python -m pytest tests -m "not slow and not browser" -q`;
  - 3.1 的瀏覽器測試;
  - 4.1 與 `tests/test_w_mamodo_rules.py` 的 slow 測試;
  - `openspec validate season5-w-mamodo-cards`。

## Workflow follow-up

- 歸檔前依規格指南 §13 reconciliation。
- 歸檔、提交、合併回 `dev` 等使用者指示。
- 之後另開 change:石版魔物回復時的棄掉被 P-048 擋下。
