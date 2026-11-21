## Context

- 既有 MJ12(MJ-001〜006):獨立卡區的卡(`PlayerState.field_cards`,`FieldCard`),效果以 `use_field_ability`(`zone: "field"`)使用,每個效果每回合 1 次,不受「魔物 / 搭檔の効果を使えない」影響;Ex-054 以 `field_card_locked` 鎖定。
- 魔物效果攻擊(M-027 等):`declare_attack mode="mamodo"` → 進入戰鬥確認(`battle_in`,可被插入行動打斷並重新宣告)→ `_start_battle` 時 `_prepare_mamodo_attack` 付費、記使用次數,`AttackStart` 建立戰鬥。攻擊的宣告時點是 `_start_battle`(game-engine design「攻防效果的宣告時確定」)。
- 常駐的戰術魔力加成 `reg.STATIC_SPELL_POWER`(PR-004)只走 `_field_cards`(魔物頂層與搭檔),不含獨立卡區。
- MJ-007 實體卡(英文掃譯版卡圖)與 atwiki 卡頁都沒有「バトル攻撃」圖示;卡頁指出能否在對手回合攻擊、是否經過進入戰鬥確認都不明。
- 「次の相手のターン」類的結束階段待命:既有的 `end_phase_turn_opponent`(E-041)只看建立回合(本回合)。

## Goals / Non-Goals

**Goals:** 7 張開放;場上卡的效果攻擊;指定回合的結束階段待命;資料的自家規則覆寫。

**Non-Goals:** 其他種類的場上卡攻擊(バルカン等之後的卡,沿用同一機制再擴充)。

## Decisions

### D1 MJ-007 的圖示(使用者決定,2026-11-21)

- 卡片資料補「バトル攻撃」:`build_cards_json.HOUSE_RULE_FIELDS = {"MJ-007": {"ad": "A"}}`,轉換時套用,`cards_ja.csv` 維持與 atwiki 一致。不用 `KNOWN_DATA_GAPS`:那份是「實體卡有、atwiki 漏刊」,MJ-007 實體卡沒有(對照卡圖:M-027 印有 A 圖示,MJ-007 沒有)。
- 依圖示比照有「バトル攻撃」的效果:只在自己的回合、經過進入戰鬥確認。

### D2 場上卡的效果攻擊

- 登記:`reg.field_attack(number, mp_cost, power, damage, coin)`。指令 `declare_attack` 新增 `mode: "field"`、`field_uid`。
- 宣告時驗證:回合玩家、非戰鬥中、`NO_ATTACK` 限制、Ex-054 `field_card_locked`、每回合 1 次(鍵 `field_attack:<卡號>`)、MP。
- 戰鬥開始:同意進入戰鬥後,先付 MP、記使用次數,再擲幣(經擲硬幣子階段,以效果樹 `Coin` 執行);正面才建立戰鬥(`AttackStart`,`attack_slot=None`、`attack_spell=None`、`battle.data["attack_field_card"]`)。反面:不建立戰鬥,發出 `field_attack_failed`,行動權照「戰鬥結束後」的規則回到攻方。擲幣在戰鬥建立前,所以「下一場戰鬥」的待命不會被沒發生的攻擊消耗。
- 沒有攻擊魔物:盤點所有以 `attack_spell is None` 判斷「魔物效果攻擊」的地方,改用 `is_mamodo_effect_attack(battle)`(`attack_spell is None and attack_field_card is None`);以 `attack_slot` 找魔物的地方在 None 時略過。M-026 等「魔物の効果」的干擾不詢問。
- 合計魔力:比照魔物效果攻擊的固定值,`_side_power`(MJ-005)照常;魔物相關的 `_static_total` 因沒有魔物而略過。

### D3 MJ-008 / 010 / 011

- `reg.static_spell_power(..., value=AttrSpellPowerBonus(attr, 2000))`;`side_breakdown` 的常駐戰術加成另外列舉自己獨立卡區的卡(`field_card_locked` 的除外)。只加在戰術上,魔物效果攻防沒有戰術魔力,不受影響。

### D4 MJ-009 / MJ-012

- MJ-009:`mode="discard"` 後 `DiscardAllMj12(both=True)`。
- MJ-012:比照 MJ-003,`Mj12PagesInOwnBook`(任意頁,`own_book_pages` 的 Ex-060 限制、同名限制、M-085 無關)→ 放出到獨立卡區(沿用放出 MJ12 的共用函式)。

### D5 P-054

- `ScheduleOpponentTurnEndPhase(...)`:待命 `end_phase_mj12_assault`,`data["turn"]` 為使用時起算的下一個對手回合(自己的回合使用 → `turn_no + 1`;對手的回合使用 → `turn_no + 2`)。`_end_phase_effects` 收集 `data["turn"] == turn_no` 的這類待命(不看建立回合),與其他效果由回合玩家排序。解決時自己場上 MJ12 ≥ 12 張則 `turn_pages(對手, 12, by=擁有者)`。
- 目前 MJ12 共 12 種(MJ-001〜012)、同名限 1 張,必須全部擺齊。

### D6 前端與 NPC

- `fieldCardButtons` 加「攻擊」(快照 `field_cards[].attack` 與停用原因);對決舞台、記錄的攻方以 `attack_field_card` 的卡代替魔物。
- NPC:候選加入場上卡攻擊,由既有的模擬評估選擇。

## Risks / Trade-offs

- [風險] 「沒有攻擊魔物」的戰鬥影響面廣。→ D2 的盤點列在 tasks,並以 MJ-007 跑既有的攻防效果代表卡測試與自我對戰。
- [取捨] MJ-007 的反面不建立戰鬥,與「攻擊被無效」不同:不算攻擊過(之後的「攻撃していれば」類條件不成立)。
