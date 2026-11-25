# Design

## M-097:留下下層的常駐效果

M-027 的「下のカードを場に残す」寫在框內,是規則(`detach_keep_under`)。M-097 的同一句寫在「このカードが場にある→」之後,是效果,所以另設 `reg.keep_under_on_discard(number, effect)`:

- `_discard_slot`:頂層有這個效果、且沒被「使えない」擋下時,改走 `_detach_top`(只棄頂層)。被擋下時照一般規則整疊與搭檔一起棄掉。
- `_detach_top`:棄掉的頂層有這個效果時,執行 effect(M-097 為 `TurnPagesBack(1)`)。這樣 E-057 這類只棄上層的效果也會觸發:M-097 被棄掉、コルル留下了,回翻照樣發生(使用者確認)。
- 回翻走既有的 `own_book_turn_effect`,所以 M-086 / P-049 擋下回翻時,コルル照樣留下、只是不回翻(使用者確認)。
- `empties_own_field`:M-097 的效果沒被擋時,算作會留下下層。
- 下層コルル沒有入墓,不觸發 M-009 的「捨て札になったとき」。干擾鏈快照上的靜默支付(`_discard_jammer_silently`)不經這裡;目前沒有能以 M-097 支付的干擾費用。

## M-102 / S-175

- S-175 比照 S-086:`CanStackFromBook("M-102")` + `StackFromBookOnto`。
- `StackFromBookOnto` 原本沒有呼叫 `run_on_play`,補上。它疊放的 M-046、M-074、M-027、Ex-077 都沒有 `on_play`,行為不變。
- 出場時:`SetBothMp(value=5, lower_only=True)`,沿用 Ex-048 的判斷,減少的一方算「MPをへらす」。P-021 擋得住對手的部分,也計入被減少量、MJ-006、M-094。
- 上限:`reg.mp_cap("M-102", 5)`。`engine.mp_cap(game)` 取雙方場上生效中(沒被「使えない」擋下)的最小上限。
  - `_allowed_mp_gain`(效果、開始階段與結束階段的翻頁)與 `refund_mp`(E-052 的退費、`RefundAttackCost`)都把結果限制在上限內。
  - 擋下的增加發 `mp_gain_prevented`(`why: "cap"`,附 `cap`),見「擋下 MP 增加的紀錄文字」。
- 已超過 5 時:增加量為 0,但不往下調(效果文只有出場時寫「5にする」,上限的部分寫「ならない」)。

## M-007 / M-010

改為 `stack_on(family=...)`,依效果文的名稱疊放。卡名完全相同的檢查(M-010 與 M-097 同為「コルル（変身後）」)讓它們不能互疊。

## 擋下 MP 增加的紀錄文字

原本 P-020、P-044、M-076 共用 `mp_gain_prevented` 和同一句 P-020 的文字(「戰鬥階段中不會因自己的效果增加,{source} 沒有增加 MP」)。但 `_allowed_mp_gain` 發出的事件,`source` 是擋下的卡,不是想增加 MP 的效果,所以 P-044、M-076 的紀錄一直不對。

- 修法:`_allowed_mp_gain` 的事件加上 `why`(`no_gain` / `start_cap` / `cap`),M-076、M-102 另附 `cap`。前端依 `why` 選 `log.mp_gain_blocked` / `log.mp_gain_start_capped` / `log.mp_gain_capped`。
- 沒有 `why` 的事件照用原本的句子,包括 P-020(`gain_mp` 發出)與舊的紀錄。
- 同時有兩個原因時,記最後一個擋下增加量的(順序:P-044 → M-076 → M-102)。
