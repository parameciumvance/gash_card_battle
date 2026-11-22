## MODIFIED Requirements

### Requirement: 停點完成後上溯續行外層節點
停點節點完成後,直譯器 SHALL 沿 `path` 由深往淺上溯:父節點為 `Sequence` 時,依序解決該節點之後尚未執行的兄弟節點,再繼續上溯;父節點為 `RepeatWhile` 時,重新判斷條件、成立則繼續迴圈,不成立才繼續上溯;上溯途中再次遇到停點時,MUST 存入新續體並停止。每個節點的副作用 MUST 恰好執行一次,不得漏做或重做。擲幣的同步 callback(無 M-012 / M-019 時立即回呼)MUST NOT 造成外層 `Sequence` 重複續行。

#### Scenario: Choose 之後的兄弟節點仍會執行
- **WHEN** `Sequence(A, Choose(…, then=B), C)` 在 `Choose` 停下,玩家回應
- **THEN** 依序執行 B、C,A 不會重做

#### Scenario: 連續兩次 Choose
- **WHEN** 一個效果依序包含兩個 `Choose`
- **THEN** 第一次回應後進入第二個 pending,第二次回應後才完成,兩次選擇值分別綁定於各自的名稱

#### Scenario: 巢狀 Sequence
- **WHEN** 內層 `Sequence` 中的 `Choose` 停下,外層 `Sequence` 在內層之後還有節點
- **THEN** 回應後內層剩餘節點與外層剩餘節點皆依序執行各一次

#### Scenario: Coin 同步完成時外層節點只執行一次
- **WHEN** `Sequence(A, Coin(…), B)` 執行時雙方場上皆無 M-012 / M-019
- **THEN** A、Coin 分支、B 各執行一次

#### Scenario: Coin 進入確認鏈時外層節點只執行一次
- **WHEN** `Sequence(A, Coin(…), B)` 執行時自己場上有可用 M-012,玩家於確認 pending 選擇保留
- **THEN** A 只在停點之前執行一次,Coin 分支與 B 在確認結束後各執行一次

#### Scenario: RepeatWhile 的 body 停下後繼續迴圈
- **WHEN** `Sequence(A, RepeatWhile(條件, Choose(…, then=B)), C)` 的 `Choose` 停下,玩家回應
- **THEN** 執行 B 後重新判斷條件:成立時進入下一輪的 `Choose`,不成立時才執行 C;A 不會重做
