# Design

## Context

- 干擾框架(engine.py):
  - `reg.jammer(number, mp_cost, discard_self, on, per_turn, coin, redo_cost, in_battle, opponent_turn)`。
  - `_jammer_holders` 只掃場上的魔物 / 搭檔;`_jammer_snapshot` 在對手行動前、我方有可能回應的干擾時存快照。
  - `_queue_action_jammer` 在行動的 handler 回傳後**立刻**以 `batch[start:]` 判斷 `mp_reduced`;行動還有待決的選擇時(M-087 的 `Choose`),棄牌發生在之後的指令,不在那個 batch 裡。
  - `_offer_jammer_if_ready` 在待決事項解決後才詢問。
  - `_jammer_resolver`:還原快照後支付費用;只有魔物區的干擾會建立連鎖(對手的 M-026)。
  - `_special_jammer_use`:擲幣型(M-065,`jammer_coin` 日誌)與重新解決(Ex-034 的 `_redo_event`:還原、棄掉 Ex-034、對手付 3、重跑 `reg.EVENT[negated]`)。
- 事件卡的使用條件全部寫在 `_use_book_card` 裡(戰鬥圖示時機、`event_limit`、`ad`、E-045 名稱封鎖、`NO_EVENTS`、`_opponent_event_locks`、Ex-051、M-079、Ex-060、M-086、`EVENT_CONDITION`、`event_cost`),任意頁由 `_spell_any_page_standby` / `_consume_any_page` 處理。
- 棄牌事件:`mamodo_discarded`(整隻,含 `slot`、`cards`、`reason`)、`card_discarded`(`zone` 為 `partner` / `field` / `mamodo`(疊放頂層單獨離場)/ `book`;隨魔物離場的搭檔 `reason="attached"`)。`game.events` 保留整局事件,可以用行動開始時的長度切出這次行動的事件。
- Ex-096:事件卡、`effect_icon="jammer"`、`ad="AD"`、費用 0。

## Goals / Non-Goals

**Goals:**

- 開放 Ex-096;干擾可以從魔書的事件卡提供;事件卡干擾可被對手的事件卡干擾回應。

**Non-Goals:**

- 擴大「對手的行動」的範圍(放出卡片、攻擊、1 個行動不提供干擾,同 M-065)。
- VS 魔物(尚未收錄;atwiki:放出時的棄掉不能無效)。

## Decisions

### 1. 偵測 `field_discard`:行動結束後以事件判斷

- `reg.jammer` 的 `on` 加上 `"field_discard"`。
- `_queue_action_jammer` 把行動開始時的 `len(game.events)` 存進 offer;`field_discard` 在 `_offer_jammer_if_ready`(對手的選擇都完成後)才以 `game.events[start:]` 判斷,並把這次被棄掉的我方卡列表(`discarded`)存進 offer。
- 計入的事件(持有者 = 我方):
  - `mamodo_discarded`(reason 不是傷害)→ 1 張(整疊算 1 張);
  - 同一隻隨之離場的搭檔(`card_discarded` zone `partner`、reason `attached`、同 slot)→ 1 張,牠的魔物因傷害離場時不算;
  - `card_discarded` zone `partner`(其他原因)、`field` → 各 1 張;zone `mamodo`(上層單獨離場)→ 同一隻魔物在這次行動中分離的上層合起來 1 張(E-057 分離多張時也是;使用者 2026-11-30 選 C);
  - zone `book`(魔本破壊)不算。
- 「傷害」的 reason 在實作時依傷害流程列出(`damage` 及傷害流程中的其他 reason),寫成常數並在 design 的實作備註列出。

**理由:** 效果文「相手が直前に使った…効果」;使用者 Q1 = A(只算當下實際棄掉的,和 M-065 只看實際減少一致);以事件判斷才能涵蓋有選擇的行動(M-087)。atwiki Ex-096 卡頁:對象是「自分の場のカード」,魔本破壊不能無效。

**確認狀態:** `Confirmed`(Q1,使用者 2026-11-29;分離的上層合起來 1 張,使用者 2026-11-30);傷害 reason 的範圍:`Inferred`。

### 2. 從魔書提供事件卡干擾

- 從 `_use_book_card` 抽出事件卡的使用檢查 `event_use_block(game, player, number, page, any_page)`(回傳錯誤碼或 None),一般使用與干擾共用。
- `_jammer_holders` 另外掃持有者魔書中可使用的頁:翻開的頁,以及 P-037 / Ex-037 待命可用的頁;`event_use_block` 為 None、MP 付得起 `event_cost`(含 Ex-037 的 +1、M-098)才列出。holder 的 `zone` 為 `"book"`,附 `page`。
- 一般的 `use_book_card` 對 `reg.JAMMER` 中的事件卡回 `event.jammer_only`。
- 使用時:`events_used_this_turn += 1`、`pay_mp`(事件卡費用)、任意頁時 `_consume_any_page`、發 `book_card_used`;是自己的行動(`_jammer_action_taken`)。

**理由:** Ex-096 是事件卡,使用它就是使用事件卡,一般條件都要符合;任意頁依 P-037「イベントカード1枚を使うことができる」字面(使用者 2026-11-29 同意)。干擾圖示不能主動使用(game-engine)。

**確認狀態:** `Confirmed`(使用者 2026-11-29)。

### 3. Ex-096 的解決

- 還原快照 S0(對手行動之前),再支付 Ex-096 的費用與張數(同 `_jammer_resolver` 的「還原後支付」)。
- `discarded` 為 1 張:結束(整個行動無效,`effect_negated`)。
- 2 張以上:`pending` 決策 `pick_field_card_to_keep`(持有者選),選項為 `discarded` 中的合法項(決定 4);選完後其餘由 Ex-096 棄掉,`reason="effect"`、`source="Ex-096"`:整隻的用 `_discard_slot`、搭檔用 `discard_attached_partner`、獨立卡區用 `discard_field_card`、分離的上層依原本的順序以 `_detach_top` 再分離。
- 對手自己被棄掉的卡隨 S0 回來,不再處理。

**理由:** 第一句「…効果1つを無効にする」與 M-065 / M-032 相同,以還原整個行動處理;第二句「残りのカードを捨て札にする」是 Ex-096 自己的效果(所以受 P-048 與「不能讓自己場上沒有魔物」限制)。atwiki Ex-096 卡頁:魔物 + 搭檔算 2 張,「魔物のみを場に戻す選択がベスト」。

**確認狀態:** `Confirmed`(Q2〜Q4、一疊 1 張,使用者 2026-11-29);整個行動無效沿用 M-065:`Inferred`。

### 4. 留下的卡的合法選項

- 魔物:整疊留下,搭檔不跟著留(其餘含牠的搭檔)。
- 搭檔:只有牠的魔物不在 `discarded` 中時才能選。
- 獨立卡區的卡:可以選。
- 其餘棄掉後持有者場上沒有魔物(`empties_own_field` 的判定)時,該選項不合法。
- 對手的 P-048 作用中(`own_mamodo_discard_blocked`),其餘含持有者魔物的選項不合法。
- 2 張以上且沒有任何合法選項時,`_jammer_holders` 不列出 Ex-096(不詢問)。

**理由:** P-048 與「不能讓場上沒有魔物」都在產生棄牌的選擇時判斷(p048-schedule-check 的標準;使用者 2026-11-29 指正:P-048 擋的是選擇,不是讓棄牌失效)。搭檔不能單獨留在場上。

**確認狀態:** `Confirmed`(使用者 2026-11-29)。

### 5. 事件卡干擾的連鎖

- Ex-096 解決前,建立連鎖快照 C(目前狀態的複本,已付 Ex-096 費用與張數),在 Ex-096 解決(含留下的選擇)後,對對手提供 `on="event"` 的干擾,`negated="Ex-096"`。M-032 / P-046 還原到 C;M-090 走既有的擲幣路徑。
- Ex-034 重新解決 Ex-096:不能直接重跑 `reg.EVENT`(Ex-096 的解決需要 S0 與 `discarded`)。offer 保留 S0、`discarded` 與 Ex-096 已付的費用;重新解決時還原 S0,再套用累計的費用(Ex-096 的費用 + 3、張數、對手為 Ex-034 棄掉的搭檔),然後重新進行決定 3(重新選擇)。重新解決不再詢問干擾(同 Ex-034 既有規則)。
- 連鎖中被無效的效果照 `record_negated` 記錄(game-engine「被無效的效果」)。

**理由:** Ex-034「相手が直前に使ったイベントカードを…解決しなおす」、M-032「イベントカード1つを無効にする」的對象包含 Ex-096。

**確認狀態:** `Inferred`(依各卡字面)。

### 6. 前端與 NPC

- 新決策種類 `pick_field_card_to_keep`,`choice.title.pick_field_card_to_keep`(四種語言);選項沿用場上卡的標籤(魔物 / 搭檔 / 獨立卡區)。
- `error.event.jammer_only`;快照中翻開頁的 Ex-096 帶停用原因,前端的使用按鈕停用並顯示原因。
- 干擾對話框的選項 `card` 為 Ex-096(來源是魔書的頁),沿用既有顯示。
- NPC:沿用干擾與一般 `Choose` 的決策;自我對戰測試涵蓋 Ex-096。

## Risks / Trade-offs

- 持有 Ex-096 時,對手每個行動都要存快照(同 M-065 / M-032);只在翻開頁或任意頁待命有 Ex-096 時才存。
- 連鎖的 Ex-034 重新解決需要累計費用的日誌,是這次最複雜的部分;若實作中發現與既有 `_redo_event` 衝突,暫停回報。
