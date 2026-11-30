# Design

## Context

`POOL_TAGS` 的每個標籤有 `group`(同組互斥)與 `has`(判斷),標籤網格依 `group` 分列,構築器與金手指共用。

## Goals / Non-Goals

**Goals:** 加上 W 魔物、A、D、AD 標籤。

**Non-Goals:** 戰鬥、非戰鬥圖示的標籤。

## Decisions

### 1. W 魔物自成一組,A、D、AD 同一組

- `w_mamodo`(group `w`):`!!def.w_mamodo`,和干擾、石版同一列。
- `ad:A` / `ad:D` / `ad:AD`(group `ad`):`def.ad` 完全相等,另成一列。文字是卡面的圖示 A、D、AD,四種語言相同,不用翻譯;「W 魔物」加翻譯 `card.tag.w_mamodo`。

**理由:** 使用者選擇 A、D、AD 三選一,而不是可同時勾選、包含 AD 的兩個標籤,所以「A」不含 AD 的卡。

**確認狀態:** `Confirmed`(三選一,使用者 2026-11-30);W 魔物與干擾、石版同列且不互斥:`Inferred`(比照石版)。

## Risks / Trade-offs

- 要同時看 A 與 AD 的卡,需分兩次篩選。
