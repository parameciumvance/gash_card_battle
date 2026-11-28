# Design

## Context

- 誘發在 `game.emit` → `_dispatch_triggers` 中同步執行。外層可能是:
  - 效果樹的節點,例如回翻節點 → `turn_back_pages`;
  - 引擎流程,例如魔力勝負中的 M-071、擲硬幣時的 M-072、減少 MP 時的 M-094。
  Python 的呼叫堆疊沒辦法存進 state 之後再接續。
- 效果樹能停下,是因為停點都在節點上,續體只存 `{effect_id, path, ctx, floor}`。
- 需要決策的誘發(P-041 選效果、選魔物、對手的保護;M-099 擲硬幣)目前登記為 `reg.deferred`:觸發時只排定 `deferred` 待命,`engine.submit` 在 pending 與干擾都處理完後才執行。
- 2026-11-27 explore 比較了三種做法:
  - **快照重跑**;
  - **節點之間的續體堆疊**:引擎流程的每個事件發出點都要改成能接續,以後每張新卡也都要檢查;
  - **協程 / greenlet**:停住的堆疊無法複製,NPC 的 determinize 與保護的後果預告都會壞掉。
  採用快照重跑。

**實測與現況**
- 自我對戰中深複製一次 `GameState`:中位數 0.09 ms,最大 0.28 ms。
- 引擎只用到 `rng.random()` 與 `rng.randint()`。
- `finally` 只還原行程內的暫存:`_trigger_depth`、`current_use`、擲幣的 `_INFLIGHT`、條件檢查暫時移走的魔物槽。
- API 層以 `game.events[since:]` 讓斷線重連補事件。

## Goals / Non-Goals

**Goals:**

- 誘發效果可以在任何發出事件的地方停下等玩家決策,不必改動外層的效果樹或引擎流程。
- 停下、回答後的結果和「沒有停下」完全相同:擲幣不重擲,事件不重送,序號連續。
- P-041、M-099 改成當下解決,移除 `reg.deferred`。
- state 維持純資料,NPC 的副本照常可用。

**Non-Goals:**

- 替代效果(M-089 在 `gain_mp` 內停下)與 `Standby.then` 停下(M-092)留到 C2b,沿用同一機制。
- 同時誘發的順序不變(`Pending Confirmation`,見 `game-engine/design.md`)。

## Decisions

### 快照重跑的流程

```text
submit(command)
  │ 會用到時:存快照 S = (state, jammer, jammer_coin, len(events)),RNG 換成錄製器
  ▼
_submit ─ … ─ emit ─ _dispatch_triggers ─ handler(誘發效果)
                                        │ handler 結束後有新的 pending
                                        │   重跑中、還有錄下的答案 → 直接 _handle_choose(答案),再檢查
                                        │   沒有答案 → raise TriggerSuspended
  ◀──────────────────────────────────────┘
  捕捉 TriggerSuspended:
    保留執行到一半的盤面(含這個 pending)
    game.suspended = {snapshot: S, command, answers: [], tape: 已抽的亂數, published: 已送出的事件數}
    回傳已產生的事件(含 choice_required)

submit(choose)(pending 屬於中止中的誘發)
  │ 先依 pending 的選項驗證(非法 → 拒絕,盤面不動)
  ▼
  還原 S;events 截到 S 的長度;RNG 先依序回放 tape、用完才接續當下的 RNG
  以 answers + [這次的答案] 重跑 command
    再次中止 → 更新 game.suspended(answers、tape、published),回傳新增的事件
    完成     → 清除 game.suspended,回傳 published 之後的事件
```

- **中止點**只在 `_dispatch_triggers`:以 handler 執行前後的 `st.pending` 物件是否不同來判斷。建立 pending 的 20 個地方都不必改。
  - 效果樹的選擇、保護、擲硬幣子階段的詢問都適用。
  - 擲硬幣子階段的 pending 帶著 `TOKEN_KEY`,重跑時 `Coin.run` 已經結束,`_INFLIGHT` 裡找不到 token,resolver 就走一般的 `resume`。
- **何時存快照**:指令開始時,雙方的魔書、場上或棄牌區有「可停下的誘發卡」,就存快照。
  - 「可停下的誘發卡」是 `reg.TRIGGERS` 中效果樹 `may_suspend` 的卡,登記時收集到 `reg.SUSPENDING_TRIGGERS`。
  - 只看場上會漏掉同一個指令中才從魔書或棄牌區出場的卡。測試與金手指(`local-test-mode`)會直接把卡放到場上,所以場上也要看。
  - 沒有這類卡的對局不存快照、不錄亂數,行為和效能都和現在相同。
- **沒有快照卻需要中止**(理論上不會發生):拋出引擎內部錯誤,不默默延後。測試會掃描確認。
- **重跑的完成判斷**:重跑結束時,誘發效果的答案必須全部用完;沒用完代表重跑不一致,拋出內部錯誤。
- **事件**:
  - 中止時已送出的事件數記為 `published`,以快照之後的事件數相對計算。NPC 的副本不帶事件記錄,也能用。
  - 重跑產生的前 `published` 個事件和已送出的相同,不回傳;測試會比對兩者一致。
  - `game.events` 先截回快照時的長度再重新附加,所以序號與內容不變,`since` 照常可用。
- **行動紀錄**:中止時不呼叫 `_record_action`。重跑完成時,依原本的指令記錄(原本是 `choose` 就不記),用的是完整的重跑事件(含不回傳的前段),Ex-025 的 MP 增加才算得對。
- **計時與預設指令**:中止中的 pending 是一般的 pending,`awaited_player` / `default_command` 不用改。逾時代打送出的 `choose` 一樣經過重跑。

### 亂數錄製器

`TapeRng` 包住目前的 RNG,把每次 `random()` / `randint()` 的結果記下。重跑時依序回放,用完才轉給當下的 RNG。

不把 RNG 的內部狀態存進快照,原因是:NPC 的副本換掉 RNG 是為了不知道之後的擲幣結果,存 RNG 狀態會把這些結果洩漏給副本。tape 只包含已經發生、玩家已經看到的結果。

### P-041、M-099 改用 `reg.trigger`

- P-041:`reg.trigger("P-041", "pages_turned", effect=When(對手實際回翻對手自己的魔書, then=Choose(...)))`,選項與現在的 `reg.deferred` 樹相同。
- M-099:同樣的條件,`then=Coin(...)`。
- 刪除 `reg.deferred`、`tree.register_deferred`、`DeferOnOpponentTurnBack`、`deferred` 待命。
- `_run_deferred_effects` 只剩 M-077 的結束戰鬥階段,改名為 `_after_command`。

### 與干擾的關係

干擾的快照(`_jammer_snapshot`)在行動開始前建立。行動和途中的誘發都解決後,才由 `_offer_jammer_if_ready` 詢問。使用干擾時還原到這份快照,所以途中誘發而已解決的 P-041 傷害、M-099 的翻頁一起還原。

**決定:** 全部還原,包括途中誘發而已解決的效果。

**理由:** 規則書第 39 頁「効果が無効にされると、効果が解決される前の状態にもどります」。被無效的是觸發它的效果,誘發的效果本身不能被干擾。但「解決される前の状態」指整個盤面,沒有規則或裁定說要保留誘發效果的結果。atwiki「わかりにくいルール」只提到回翻會「巻き戻す」。

**確認狀態:** `Project Decision`(使用者 2026-11-28 選定;另一種讀法是只還原被無效效果自己的結果)

**影響:** M-099 的擲幣結果會在決定要不要用干擾之前公開。現行做法是先問干擾才擲幣。依第 38 頁(當下解決)與第 39 頁(干擾在動作之後),新的順序才符合規則。

### NPC 與副本

- `determinize.build` 對 `game.suspended["snapshot"]` 套用同一份對手魔書替換,做法同干擾快照。
- `settle` 與 `engine._protect_outcome` 複製 `Game` 時,一併複製 `suspended`。
- 保護的後果預告在副本上直接 `_handle_choose`,不經過重跑。中止中的保護在副本上只會處理這份傷害,結果用來判斷「保護的魔物會不會離場」,足夠準確。

### 實作中補充的決定

- **物件換新**:回答後就地還原快照(`GameState.__dict__.update`)。`game.state` 物件本身不換,但底下的魔物槽等物件換成快照的副本,和干擾還原相同。P-041 的舊測試持有魔物槽參照,改成以 UID 重新查找;這是物件換新造成的,不是行為改變。
- **金手指**:中止期間使用金手指,改動會被重跑蓋掉,`cheat_applied` 事件也會被截掉、序號重用,所以以 409(`debug_state.suspended`)拒絕(`local-test-mode` 新需求)。
- **`_submit` 由外部傳入 `batch`**:中止時例外會丟掉 `_submit` 內的區域變數,需要已產生的事件才能回傳、記錄 `published`。
- **保護的後果預告**:副本中遇到 `TriggerSuspended` 時視為無法判定,不讓例外傳到真正的對局。
- **修正前的測試結果**:當下詢問、M-099 當下擲幣、干擾還原 3 個失敗;依序詢問在修正前就通過(沒有干擾時,延後的效果在同一個指令內跑完,決策順序相同)。

## Risks / Trade-offs

- **重跑不一致**:例如 state 以外的資料被改動、迭代順序依賴行程狀態。對策:
  - 重跑後比對前段事件、檢查答案是否用完,不一致就拋出內部錯誤;
  - NPC 自我對戰的測試用含 P-041 / M-099 的魔書,讓中止與重跑大量發生。
- **重跑的成本**:每次回答都從頭重跑指令,n 個決策是 O(n²)。P-041 最多 3 個決策,指令執行是毫秒級,可以接受。
- **中止時的盤面是「執行到一半」**:外層效果的後續步驟還沒執行。這正是「誘發效果解決後才繼續」的規則,畫面依事件顯示即可。
- **既有測試**:P-041 / M-099 的測試原本假設延後(在 P-018 解決後、干擾之後才詢問),依新時點改寫;改寫前先寫依效果文的新測試,並確認它在修正前失敗。
