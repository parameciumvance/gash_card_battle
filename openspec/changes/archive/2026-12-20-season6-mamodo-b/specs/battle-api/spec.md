# Spec Delta

## ADDED Requirements

### Requirement: 某類效果不能使用的快照與事件
對手的 M-115、M-116、M-117 生效中時(card-effects「對手不能使用某一類效果」),持有者本人視角的快照中,含該類內容的翻開事件卡與非戰鬥戰術頁(含可從任意頁使用的)SHALL 附上 `effect_lock`:`reduce_mp` / `turn_book` / `turn_back`;沒有被擋時 MUST NOT 有此欄位。啟動效果的使用可否 SHALL 為 `<類別>_locked`,拒絕的錯誤碼為 `event.` / `spell.` / `ability.` 加 `<類別>_locked`。

已經使用的攻防戰術、待命與放出時的效果中,該類部分因此不發生時,引擎 SHALL 發出 `effect_blocked`(`slot` 為 null、`by` 為擋下的卡、`when` 為類別)。觸發型常駐效果 MUST NOT 發出。

#### Scenario: 翻開的事件卡
- **WHEN** 對手的 M-115 生效中,玩家翻開的頁有 E-018
- **THEN** 該頁的 `effect_lock` 為 `reduce_mp`;條件不成立後沒有此欄位

#### Scenario: 攻擊戰術的附帶效果被擋下
- **WHEN** M-115 生效中,對手以 S-133 攻擊獲勝
- **THEN** 發出 `effect_blocked`(`card` S-133、`by` M-115、`when` reduce_mp)
