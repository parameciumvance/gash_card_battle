# Tasks

## 1. 測試先行(實作前執行,記錄失敗的測試)

- [x] 1.1 `tests/test_joint_spells.py` 規則:ティオ單獨可以用 PR-026 攻擊;PR-026 算ガッシュ・ベル與ティオ的術(P-001 的不可防禦待命適用);ウマゴン單獨不能用 PR-026;W 魔物(ガッシュ＆ティオ)可用且滿足 2 次條件。
- [x] 1.2 次數:兩隻都在時 2 次、第 3 次 `spell.used`;只有一隻時 1 次;每次宣告時判斷(第 1 次後另一隻離場則不能再用);攻擊每回合 1 次(`spell.attack_used`)但仍可非戰鬥使用。
- [x] 1.3 強化:非戰鬥使用(選使用的魔物、支付 MP1);對手回合被拒(`spell.timing`);選頁由使用者選(兩頁時 pending,非法頁被拒並保留 pending);下一場以那一頁攻擊時 +3000 / 傷害 +2;以別的戰術攻擊時失效;MP4 8 傷害的組合。
- [x] 1.4 jammer 使強化無效時次數還原(若有可回應非戰鬥戰術的干擾;沒有時記錄不適用)。
- [x] 1.5 API:`dual_mode`、`used_attack_pages`;NPC 候選含兩用戰術的 `use_book_card`。
- [x] 1.6 瀏覽器:兩用戰術的頁有攻擊與使用兩個按鈕,使用送出 `use_book_card`;攻擊過後攻擊停用、使用仍可用。

## 2. 實作

- [x] 2.1 `CardDef.joint_mamodo`、`spell_names`、使用者判定與直接比對 `related_mamodo` 的戰術判定(design 1)。驗證:1.1。
- [x] 2.2 `spell_self_use_limit`、`ATTACK_ONCE_PER_TURN`、`attacked_spell_pages`(design 2、3)。驗證:1.2。
- [x] 2.3 兩用戰術的非戰鬥使用與次數(design 3)。驗證:1.2、1.3、1.4。
- [x] 2.4 `spell_page_boost` 待命與 PR-026 / 027 登記(design 4)。驗證:1.3。
- [x] 2.5 快照、NPC(design 5)。驗證:1.5。
- [x] 2.6 前端按鈕、作用中效果的文字(i18n)。驗證:1.6。

## 3. 驗證

- [x] 3.1 快速組;grep 前端改到的函式(`pageButtons`、`nonbattleSpellUsable`、`spellUsable`)與作用中效果文字的瀏覽器測試並全部跑;NPC 相關 slow 測試。

## 4. Reconciliation(docs/specification-guide.md §13)

- [x] 4.1 同步 delta spec。
- [x] 4.2 更新 `game-engine/design.md`(多魔物戰術、次數、兩用戰術)、`card-effects/design.md`「行為決定與理由」(PR-026 / 027 的解讀與確認狀態)、`battle-api` / `battle-ui` design。
- [x] 4.3 `openspec/capability-map.md` 加上 PR-026 / 027。

## 記錄

- 1.1–1.3、1.5:`tests/test_joint_spells.py` 17 個,實作前 16 個失敗(「未列出的魔物不能用」本來就成立);實作後全過。
- 1.4:目前沒有能回應非戰鬥戰術、使其無效的干擾(非戰鬥戰術只有 M-065 回應 MP 減少,強化不減 MP),不適用;還原路徑仍記 `spell_page`,之後有這類干擾時次數會一起還原。
- 1.6:`tests/test_joint_spells_ui.py` 3 個,前端修改前全失敗,修改後全過。
- 3.1:快速組 2799 個;用到 `used_spell_pages` / `use_book_card` / `declare_attack` / 翻開頁行動 / 作用中效果文字的瀏覽器測試 28 檔 189 個;非瀏覽器全部(含 NPC 與自我對戰)3082 個,都通過。
- 作用中效果:強化的待命頁碼存在 `spell_page`,不經快照公開(選的頁可能尚未翻開),文字以戰術名稱顯示。
- NPC 的魔書推測(`determinize`)以魔物 `related_mamodo` 加權,沒有特別處理多魔物戰術(只影響推測權重)。
- 尚未開放清單:PR-026 / PR-027 移出;M-131 在 season6-two-partners 漏了移出(那時誤以為要等第 6 賽季開放),這裡一併移出。`tests/test_season6_cards.py` 的 `IMPLEMENTED` 記錄已實作的卡,並驗證第 6 賽季開放前構築以 `deck.season` 拒絕(修改前失敗)。
