# Design

## Context

- 干擾框架(engine.py):`reg.jammer(number, mp_cost, on="mp_reduced", per_turn=1)`。`_queue_action_jammer` 在對手的行動之後,若 batch 中有自己的 `mp_changed` 負值就加入 `mp_reduced` 詢問;`_jammer_holders` 以**當下**(減少後)的 MP 判斷付不付得起;`_jammer_resolver` 還原快照後才支付費用。魔物區的干擾會建立連鎖快照,對手可再以 M-026 回應。
- M-065 已用 `on="mp_reduced"`(擲幣型,走 `_special_jammer_use`);Ex-077 沒有擲幣,走一般路徑(與 M-026 / M-032 相同)。
- M-046 的登記:`reg.stack_on(family="ウマゴン", spell_only=True)`、`reg.action_discard("top")`。
- S-086 以 `CanStackFromBook("M-046")` / `OwnBookCopiesOf("M-046")` 選卡號;同名的只有 M-046、Ex-077。

## Goals / Non-Goals

**Goals:**

- 開放 Ex-077;S-086 依卡名選。

**Non-Goals:**

- Ex-096 留到下一個 change。
- S-135、S-175、S-048 等依卡號選的戰術:目前每個卡名只有一張卡,不改。

## Decisions

### 1. Ex-077 的登記

- `reg.stack_on("Ex-077", family="ウマゴン", spell_only=True)`、`reg.action_discard("Ex-077", "top")`(效果文與 M-046 相同)。
- `reg.jammer("Ex-077", mp_cost=1, on="mp_reduced")`(`per_turn=1`、`in_battle=False`)。

**理由:** 「自分のMPをへらす効果1つを無効にする」與 M-065 的對象相同,沿用 M-065 的判定範圍(對手剛完成的行動、MP 實際減少;常駐效果與戰術獲勝時的效果不算)與「整個行動無效」的處理。「MPを1へらす」是費用;atwiki Ex-077 卡頁:MP 的判斷在減少之後,框架以當下的 MP 判斷即符合。干擾圖示戰鬥中不能用(game-engine「ジャマー的使用時機與對應動作」)。

**確認狀態:** `Inferred`(沿用 M-065 的已確認範圍;atwiki 卡頁)。

### 2. S-086 依卡名選

- 新增 `OwnBookCopiesNamed(name)`(魔書中卡名完全相符的頁)與 `CanStackFromBookNamed(name)`(魔書中有至少一張可疊放的同名卡);Ex-053 的名稱放出限制、`stack_base` 逐張判斷。
- S-086 改用 `name="ウマゴン（シュドルク形態）"`(資料的全形括號)。

**理由:** 效果文以「」卡名指定,依 AGENTS.md 卡名完全相符比對。由使用者選(「1枚を選び」)。

**確認狀態:** `Confirmed`(效果文字面;使用者 2026-11-29 同意修正)。

## Risks / Trade-offs

- Ex-077 與 M-065 同時可用時,沿用既有「多張可用時同時提供」的對話框。
