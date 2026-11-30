# Tasks

## 1. 依規格的測試(先失敗)

- [x] 1.1 新增 `tests/test_ex096_field_discard_jammer.py`,依 delta 情境:
  - 偵測:M-087 選完後才詢問(`jammer_negate`,含 skip);傷害造成的不詢問;魔本破壊不詢問;E-042 結束階段的棄牌不詢問;對手只棄自己的卡不詢問。
  - 使用條件:主動使用被拒絕(`event.jammer_only`);本回合事件卡已達上限 / `NO_EVENTS` 時不詢問;使用後計入張數、付費用;P-037 / Ex-037 待命時其他頁的 Ex-096 可用(Ex-037 費用 +1)。
  - 1 張:整疊回到場上、對手費用照付;不使用時維持。
  - 2 張以上:選項由持有者選、搭檔不能單獨選、留魔物時搭檔被棄掉(`reason`、`source` 為 Ex-096);0 體限制只能留魔物;P-048 作用中只能留魔物、兩隻魔物時不詢問;非法選擇被拒絕(`choose.invalid`)且保留決策;對手自己被棄掉的卡回到場上。
  - 連鎖:M-032 / P-046 回應時回到 Ex-096 使用前(張數照算);Ex-034 回應時付 3 重新選擇、付不起時無效且 MP 變 0。
  驗證:修改程式前執行,記錄失敗的測試。
  結果:23 個中 16 個失敗(全部停在「沒有詢問 Ex-096」或未實作);通過的 7 個是「不詢問」的情況(傷害、魔本破壊、排定的棄牌、只棄對手自己的卡、事件卡已達上限、`NO_EVENTS`、P-048 下沒有合法選項),各自斷言了棄牌確實發生,實作後仍通過。0 體限制在一次行動中難以組出,以 `ex096_keep_options` 直接檢查。
  追加(2026-11-30,使用者選 C):E-057 分離的上層合起來算 1 張。改寫的 2 個測試(整個無效、P-048 下照常可用)修改前失敗;P-048 兩隻魔物不詢問改以 `_jammer_holders` 搭配構造的 offer 檢查(含沒有 P-048 的對照)。

## 2. 引擎

- [x] 2.1 `event_use_block` 從 `_use_book_card` 抽出,一般使用改呼叫它;`event.jammer_only`(design 2)。驗證:既有事件卡測試全部通過,1.1 的主動使用測試通過。
- [x] 2.2 `reg.jammer(on="field_discard")`,`_queue_action_jammer` / `_offer_jammer_if_ready` 以 `game.events` 判斷並記下 `discarded`(design 1)。驗證:1.1 的偵測測試通過;既有干擾測試通過。
- [x] 2.3 `_jammer_holders` 掃魔書的事件卡干擾(翻開頁與任意頁待命)、合法選項檢查(design 2、4)。驗證:1.1 的使用條件與 P-048 不詢問測試通過。
- [x] 2.4 Ex-096 的解決與 `pick_field_card_to_keep` 決策(design 3、4),登記 Ex-096。驗證:1.1 的 1 張 / 2 張以上測試通過。
- [x] 2.5 事件卡干擾的連鎖:M-032 / P-046 / M-090 回應、Ex-034 以累計費用重新解決(design 5)。驗證:1.1 的連鎖測試與既有 M-032 / Ex-034 / M-090 測試通過。
- [x] 2.6 從 `data/pending_cards.json` 移除 Ex-096;更新 `tests/test_season5_cards.py`(IMPLEMENTED、移除未開放卡的房間測試或改為空清單的檢查)。驗證:`tests/test_season5_cards.py` 通過。

## 3. 前端與 NPC

- [x] 3.1 `choice.title.pick_field_card_to_keep`、`error.event.jammer_only`、翻開頁 Ex-096 的停用原因(zh-TW / ja / en,`tools/build_zh_cn.py` 產生簡中);`frontend/app.js` 的使用按鈕與選項標籤。驗證:i18n 鍵一致性測試通過;新增 UI 測試(停用原因、保留卡的對話框標題)。
- [x] 3.2 slow 自我對戰測試:含 Ex-096 的牌組跑完不出錯(`@pytest.mark.slow`)。驗證:該測試通過。

## 4. 驗證

- [x] 4.1 `python -m pytest tests -m "not slow and not browser" -q` 全部通過;grep 呼叫 `choiceLabel` / 干擾對話框 / 事件卡按鈕 / 改到的 i18n 文字的瀏覽器測試並執行;執行 3.2 的 slow 測試。
  結果:快速組 2645 passed / 15 skipped;瀏覽器 23 個檔案 217 passed(含新增的 `test_ex096_field_discard_jammer_ui.py` 3 個);slow 自我對戰 1 passed(NPC 對局中有詢問到 Ex-096)。

## 5. Reconciliation(docs/specification-guide.md §13)

- [x] 5.1 同步 delta spec 回主 spec(`game-engine`、`card-effects`)。
- [x] 5.2 更新 `openspec/specs/game-engine/design.md`:干擾的對應動作加 `field_discard`、從魔書提供的事件卡干擾、事件卡干擾的連鎖與 Ex-034 的累計費用。
- [x] 5.3 更新 `openspec/specs/card-effects/design.md`:Ex-096 的解讀與確認狀態;「Ex-096 延後」一項移除。
- [x] 5.4 更新 `openspec/capability-map.md` 的 card-effects 涵蓋範圍(第 5 賽季全部)。

## Workflow follow-up

- 歸檔:`openspec archive ex096-field-discard-jammer -y`,提交(不含 todo.md),等使用者指示合併回 `dev`。
