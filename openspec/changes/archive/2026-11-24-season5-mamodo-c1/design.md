## Context

- 2026-11-23 explore 逐張對照日文效果文與 atwiki 卡頁解說(都沒有 FAQ),解讀由使用者確認。
- 既有對照:P-049 `BLOCK_TURN_BACK`、M-032 / M-026 / M-065 的干擾(含擲幣)、M-040 `OPPONENT_EVENT_COST`、P-041 的回翻觸發、E-052 的退費(`REFUND_REASON`)、M-080《バトル乱入》`NegateAttack`、E-028 的 `mp_reduced_by_opponent`、MJ-001 `DamageOpponentBook`。

## Goals / Non-Goals

**Goals:** 14 張魔物開放,每張至少一個依效果文的行為測試。

**Non-Goals:** M-087、Ex-078〜080(待日本玩家回覆);C2 的 10 張;等待中的 M-097、M-102、S-175、M-103〜105、PR-015、Ex-077、Ex-096。

## Decisions

### D1 登記

| 卡 | 登記 |
|---|---|
| M-086 | 常駐表 `BLOCK_TURN_BACK_EFFECTS`:戰鬥階段中雙方含回翻節點的效果不能使用(事件、啟動效果);其他路徑的回翻也不發生 |
| M-090 | `treated_as("ゾフィス")`;`jammer(on="event", mp_cost=2, coin=True)` |
| PR-018 | `jammer(on="mamodo_effect", coin=True)` |
| M-093 | `activated(mp 1)` → `RestrictOpponent(ATTACK_ONCE, DUR_TURN)`;宣告攻擊時檢查本回合已開始的戰鬥數 |
| M-094 | 常駐表 `MP_ZERO_BONUS`:對手 MP 被自己的效果從 1 以上減到 0 時 +2 |
| M-096 | `activated(mp 1, battle, 自己攻擊中且未被無效)` → `NegateAttack` + 退回攻擊費用 |
| M-098 / M-101 | 常駐表 `OPPONENT_FREE_EVENT_COST` / `FREE_EVENTS_AT_ZERO_MP`,`event_cost_breakdown` 最後套用 |
| M-099 | `trigger("pages_turned", DeferOnOpponentTurnBack)` + `deferred(Coin(1) → 翻對手 3 張)` |
| M-100 | `activated(declare, 條件:自己 MP 被對手減少過)` → `Coin(1) → Choose(對手魔物) → 棄掉` |
| M-106 | `activated(mp 1, own_turn, 條件:最後一頁)` → `DamageOpponentBook(5)` |
| Ex-075 | `activated(mp 1, battle, 條件:對手以戰術以外攻擊中)` → `NegateAttack` |
| Ex-076 | `activated(declare, 條件:本回合魔書受傷 3 以上)` → `DamageOpponentBook(2)` |
| Ex-081 | `activated(mp 3)` → `RestrictBothPlayers(NO_EVENTS, DUR_TURN)` |

### D2 解讀

- M-086「魔本をもどす効果を使えない」:照字面整個效果不能使用(與 P-049「もどすことができない」不同);效果內容含回翻魔書的(E-005 也算)在戰鬥階段中不能使用。行動都在戰鬥階段,所以 E-005、P-018、PR-007 在 M-086 在場時實際上不能用。被「魔物の効果を使えない」擋下時沒有作用。
- M-090 / PR-018:「このカードが場にある→」不是干擾的對象(同 M-026);每回合 1 次。
- M-093「1ターンに1回までしか攻撃できない」:以實際開始的戰鬥計次(進入戰鬥前被插入行動打斷、可重新宣告的不算;MJ-007 的攻擊擲幣失敗沒有開始戰鬥,也不算);在對手的回合使用時,本回合已攻擊過的也算。「攻撃」不是 E-045 的三種限制。
- M-094:減少對手 MP 的效果、E-004 的歸 0、自己場上 MJ-006 的鏡像減少都算;對手自己付費變 0 的不算。被「魔物の効果を使えない」擋下時沒有作用。
- M-096:退回戰術費用加上追加費用(魔物效果攻擊為其 MP 費用);比照 E-052 的退費,不是 MP 增加(不受 P-044 擋)。只有自己是攻擊方、攻擊尚未被無效時能用。
- M-098 / M-101:M-101「自分のMPが0のとき」費用 1 以下(含其他費用調整後)的事件卡費用 0,不提供「不用」的選項(MP 0 本來就付不起);之後若對手有 M-098,費用 0 的變成 2。
- M-099「相手が相手の魔本をもどしたとき」:照字面,對手實際回翻對手自己的魔書時,排到對手的效果解決之後擲幣(同 P-041)。卡頁解說說自己回翻對手魔書也會觸發,目前沒有這種卡。
- M-100:同 P-051,要實際減少過;擲幣正面後才選對手魔物。
- M-106:自己的回合、不在戰鬥中;魔書在最後一頁(pos ≥ 32);5 傷害可保護,受 P-053 擋。
- Ex-075「術以外による攻撃」:魔物效果攻擊(含賦予的)與場上卡的攻擊(MJ-007)。
- Ex-076「自分が…ダメージを受けて」:只算自己魔書實際受到的傷害(被保護、魔物受到的不算),每回合歸 0。
- Ex-081「イベントカードを使えない」不是 E-045 的三種限制。

## Risks / Trade-offs

- 實作時發現:擲幣型干擾(M-065 的機制)擲出正面時還原到對手行動之前,干擾自己支付的 MP 與每回合次數也被還原。M-065 不付費所以沒出過問題;M-090 要付 MP 2。改為把干擾自己的付費記入擲幣日誌,還原後補回(`test_m090_heads_negates_event` 在修正前失敗),已告知使用者。
