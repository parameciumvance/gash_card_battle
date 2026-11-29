# Design

## Context

- `opponent_field_card_count(game, player)`(tree.py)以 `len(s.stack)` 計每隻魔物,搭檔與獨立卡區各 1 張,石版状態的魔物計 0。只有 M-087 的條件 `OpponentFieldCardsAtLeast(6)` 使用它。
- 這個數法來自 2026-11-24 日本玩家的回覆,記在 card-effects/design.md「第 5 賽季魔物 C1 後半」。

## Goals / Non-Goals

**Goals:**

- 場上的卡數一疊魔物算 1 張(使用者 2026-11-29 定調)。

**Non-Goals:**

- P-013(數進棄牌區的魔物卡)不變,疊 2 張整隻入墓仍翻 2 頁(使用者選 A)。
- E-057(以疊放層數為條件)不變。
- Ex-096 的實作留給之後的 change,只沿用這裡的數法。

## Decisions

### 1. 一疊算 1 張

`opponent_field_card_count` 把每隻魔物計為 `0 if s.petrified else 1`,搭檔、獨立卡區不變。

**理由:** 使用者定調「重疊算一張」:場上的一疊魔物是一張卡的狀態,不是多張卡。P-013 數的是進棄牌區的卡,疊放已經分開,所以不適用(使用者 2026-11-29)。

**確認狀態:** `Project Decision`(使用者 2026-11-29),推翻日本玩家回覆的逐層計數。

## Risks / Trade-offs

- 與日本玩家回覆的數法不同;若之後取得官方裁定,依官方改。
