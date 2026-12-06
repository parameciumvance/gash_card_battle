## ADDED Requirements

### Requirement: 兩用戰術的翻開頁
兩用戰術(game-engine「兩用戰術」)的翻開頁 SHALL 帶 `dual_mode: true`(公開);持有者視角另含 `condition_ok`(攻擊時的條件,與一般攻擊戰術相同)。玩家 SHALL 附上 `used_attack_pages`:本回合已用掉「攻擊每回合 1 次」的頁(公開,攻擊本來就公開)。非戰鬥使用的可否以 `used_spell_pages`(本回合已達次數的頁)判斷,不看 `used_nonbattle_pages`。

#### Scenario: 兩用戰術的頁
- **WHEN** 翻開的頁有 PR-026
- **THEN** 該頁帶 `dual_mode: true`;本回合以它攻擊後,`used_attack_pages` 含這一頁
