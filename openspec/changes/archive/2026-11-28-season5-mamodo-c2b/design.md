# Design

## Context

- **M-089**:「このカードが場にある→バトルフェイズ中、相手のMPがふえるとき、自分がコインを投げてオモテなら、相手のMPではなく自分のMPがふえる。」
  - atwiki 卡頁(pages/473)的解說:
    - 「MPが増える対象を差し替える」處理;
    - 每次條件成立都誘發;
    - 自己的效果使對手 MP 增加時也誘發;
    - 只在戰鬥階段(E-038 等結束階段的增加不算)。
- **M-092**:「このカードが場にある→このカードが捨て札になったとき、次の効果を使う。【スタンバイ】このターンのエンドフェイズに、自分の捨て札の『キャンチョメ』1枚までと、『パルコ・フォルゴレ』1枚までを選び、自分の場に出す。」
  - atwiki 卡頁(pages/1523)的解說:
    - 可以讓自己與フォルゴレ一起復活(「手駒ループ」);
    - 兩張都是「1枚まで」,出不了其中一張也能使用;
    - W 魔物出場時的「捨て札にする」也滿足條件;
    - 待命會被移除待命的效果拿掉。
- **S-153**(スギナ的攻擊戰術,MP 2、+4000、木):「【スタンバイ】次のターン中に、相手が攻撃するとき、相手はコインを投げる。ウラなら、相手の攻撃は無効になり、相手の魔本を2枚めくる。」
  - atwiki 卡頁(pages/1564)的解說:在自己的回合中先佈下,對手不攻擊就沒有效果。
- **現況**:
  - `gain_mp` 是同步的,有 15 個呼叫端,包括魔力勝負中的 M-071、擲硬幣時的 M-072、M-094。效果造成的翻頁不增加 MP;退費走 `refund_mp`,不是 MP 增加。
  - 誘發效果的中途決策(trigger-suspend-replay)只在 `_dispatch_triggers` 有中止點。
  - 結束階段的效果由 `_resolve_end_phase_effects` 逐一解決。已經能停下等決策(石版魔物回復),resolver 之後再呼叫它接續。
  - `on_attack` 待命(M-055、P-043)在戰鬥開始時,只有持有者是攻擊方才啟用。效果樹尾端接 `ContinueAttackDeclaration`,本來就能停下。
  - 從棄牌區放出魔物有 `MamodoDiscardedThisTurn` / `DeployMamodoFromDiscard`(Ex-094),裝上搭檔有 `PlayablePartnerInDiscard` / `AttachPartnerFromDiscard`(E-011)。

## Goals / Non-Goals

**Goals:**

- 3 張卡依效果文與 2026-11-28 的解讀實作。
- MP 增加的替代是 `gain_mp` 內的通用掛鉤:擲硬幣可以停下,替代先於限制。

**Non-Goals:**

- 其他事件類型(傷害、棄牌)的替代階段:沒有卡需要,不預先建立。

## Decisions

### MP 增加的替代(M-089)

```text
gain_mp(game, batch, player, amount, reason, by)
  └ _replace_mp_gain:在戰鬥階段中,重複以下步驟(最多 100 輪,超過時 RuntimeError):
       對 1 - player 場上依魔物槽順序、未被「使えない」擋下的 reg.MP_GAIN_REPLACEMENT 卡:
         run_effect(替代效果樹, ctx={player: 持有者, recipient: player, amount})
         game._settle_nested_choices(batch, before)    ← 擲硬幣子階段在這裡中止或套用答案
         樹的結果(正面)→ emit mp_gain_replaced;player, by = 持有者, 持有者;進入下一輪
       沒有任何一張成立 → 結束
  └ 之後照舊:P-020(by == player)→ _allowed_mp_gain(P-044、M-076、M-102)→ mp_changed
```

- **登記**:`reg.mp_gain_replacement("M-089", effect=Coin(count=1, then=ReplaceMpGainRecipient()))`。
  - `ReplaceMpGainRecipient` 把結果寫進 `game.mp_gain_replaced_by`(行程內暫存,不進 state);`_replace_mp_gain` 執行前清空、執行後讀取。
  - 讀取時效果樹一定已經完成:`_settle_nested_choices` 只會在套用完答案後返回,不然就拋出中止。
- **中止點**:`Game._settle_trigger_choices` 改名為 `_settle_nested_choices`,供觸發器與替代共用。
- **快照**:可停下的卡號集合改名為 `reg.SUSPENDING_CARDS`,觸發器與替代登記時都會收入,讓 `_suspend_snapshot` 判斷。
- **擲幣者**:持有者(「自分がコインを投げて」)。
- **限制的先後**:先替代、再套用限制(使用者 2026-11-27 選定,記在 effect-resolution-model)。
  - 替代後 `by` 改為持有者,所以持有者的 P-020 會擋下(2026-11-28)。
  - M-102 的上限、P-044 對新的接受者套用。

### M-092 的結束階段復活

- `reg.on_discard("M-092", effect=ScheduleEndPhaseTree())` 排定待命 `end_phase_tree`(`data["effect_id"] = "M-092:end_phase_tree"`,本回合)。
  - 現有的 `_discard_slot` 對疊放中的每張卡、在當下判斷「使えない」後執行 `ON_DISCARD`,M-092 沿用。
- `_end_phase_effects` 收集 `end_phase_tree` 待命(依建立的回合,同 E-038),和其他效果一起由回合玩家排序。
- 解決時 `run_effect` 執行效果樹,樹尾接 `ContinueEndPhase`(仿 `ContinueAttackDeclaration`),再呼叫 `_resolve_end_phase_effects`。
  - 樹中途停下等選擇時,解決函式直接返回,由效果樹結束時接續。
  - 這不是誘發途中,不需要快照重跑。
- 以 `reg.end_phase_tree(number, effect=...)` 登記的效果樹:

```text
Choose(OrSkip(OwnDiscardMamodoNamed("キャンチョメ")), bind="card", prompt="pick_card_in_own_discard")
  → When(有選)DeployMamodoFromDiscard()
  → Choose(OrSkip(PlayablePartnerNamedInDiscard("パルコ・フォルゴレ")), bind="partner", prompt="pick_partner_in_discard")
  → When(有選)Choose(這張搭檔可裝的魔物, bind="slot", prompt="pick_mamodo_for_partner") → AttachPartnerFromDiscard(slot=Ref("slot"))
```

- 名稱以完全相符判斷(「キャンチョメ」不含「ガッシュ・ベル＆キャンチョメ」)。
- 先放出キャンチョメ再列出フォルゴレ,所以剛放出的也可以裝,沒有對象時自然不列出。
- `AttachPartnerFromDiscard` 加上可選的 `slot` 參照;不給時照舊用 spec 的對象,E-011 行為不變。
- 待命移除:目前收錄的移除效果只針對特定種類(E-036 / P-034 的「使えない」類、Ex-070 的加魔力),都不包括 M-092 與 S-153 的待命。atwiki 提到的ロップス《かう!》尚未收錄,收錄時再處理。

### S-153 的對手攻擊時擲幣

- `reg.spell_rider("S-153", on_win=ScheduleOnOpponentAttack())` 排定 `on_attack` 待命。
  - 待命資料:`data["opponent_attack"] = True`,`expires` 為新的值 `until_end_next_turn`:下一個回合結束時移除(effect-tree 的待命時效表一併更新)。
  - 不在攻擊時消耗,`repeat=True`。
- `_begin_battle` 啟用攻擊時待命:
  - 原本:`sb.owner == attacker`;
  - 新增:`sb.data.get("opponent_attack") and sb.owner == 1 - attacker and sb.created_turn < turn_no`。
  - `repeat` 的待命執行後不移除,改記下這場戰鬥已執行過,每場攻擊各執行一次。
- 效果樹:`Coin(count=1, flipper="opponent", otherwise=Sequence(NegateAttack(), TurnPagesForward(leaves=2, target="opponent")))`(反面走 `otherwise`),樹尾照舊接 `ContinueAttackDeclaration`。

### 前端

- `logLine`:`mp_gain_replaced`(來源卡、原接受者、新接受者、量)。
- `effectText`:`end_phase_tree`(M-092)與 S-153 的 `on_attack` 待命說明。
- 選項標籤沿用既有的種類(`pick_card_in_own_discard`、`pick_partner_in_discard`、`pick_mamodo_for_partner`、`skip`)。

## 行為決定(寫入 `card-effects/design.md`)

以下除了另外註明的,都由使用者 2026-11-28 確認,標 `Project Decision`。

1. **M-089 來回替代**:替代後的增加也是「相手のMPがふえるとき」,對手的 M-089 再判斷。不設規則上限;另設 100 輪的安全上限,超過時拋出內部錯誤,而不是像誘發深度上限那樣默默略過。
2. **同一方多張 M-089**:依魔物槽順序,前一張擲出反面時下一張接著擲。
3. **M-089 與 P-020**:替代後的增加算持有者自己的效果,P-020 會擋下,結果誰的 MP 都不增加。
4. **S-153 的持續期間**:待命一直持續到對手的回合結束,這個回合中對手每次攻擊都擲幣。
5. **M-092 的フォルゴレ**:沒有可裝的キャンチョメ時不列出;可裝的魔物有多隻時由持有者選。
6. **S-153 在攻擊成功時才排定**:比照 S-019。標 `Inferred`,攻擊戰術附帶的效果一律在攻擊成功時解決。
7. **M-092 可以選自己**:依 atwiki 卡頁解說(手駒ループ)。標 `Inferred`。

## 既有差異的修正

- **E-011 的裝備對象**:「自分の捨て札のパートナーカード1枚を選び、場に出す」。可以裝的魔物有多隻時,`PlayablePartnerInDiscard` 原本自動選第一隻。使用者 2026-11-28 決定比照 M-092,由使用者選擇(`Project Decision`)。
  - 先寫依效果文的測試,確認修正前失敗。
  - S-090、E-022 用同一個節點,有同樣的自動選擇;使用者決定一致,一併修正(測試先失敗)。

## 實作中發現的差異(列給使用者,不在此修正)

- **「バトルフェイズ中」在結束階段**:結束階段的處理期間 `st.phase` 仍是 `BATTLE`,下列既有的判斷因此在結束階段也生效:
  - P-020 的 `battle_phase_mp_lock`;
  - PR-012 / P-049 的 `_page_lock`;
  - M-086 的 `turn_back_effects_blocked`;
  - Ex-101 的 `battle_phase_mp_lost`(`Game.emit`);
  - 限制的 `phase: "battle"`(Ex-054)。
  M-089 改用新的 `in_battle_phase`(不含結束階段);既有的各卡是否改用,待使用者決定。

## Risks / Trade-offs

- **`gain_mp` 的呼叫端很多**:替代在 `gain_mp` 內中止時,由快照重跑接續,呼叫端都不用改。只有 M-089 在場、而且擲硬幣子階段有可用的改變方式時,才會中止。
- **`game.mp_gain_replaced_by` 是行程內暫存**:中止時跟著例外丟失,重跑時重新計算,不需要進 state。
- **結束階段的效果樹**:`Standby.then` 只能同步完成的限制不變。這裡是新的待命種類,由結束階段逐一解決,不經過開始階段的一次全觸發。
