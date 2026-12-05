# Tasks

## 1. 測試先行(實作前執行,記錄失敗的測試)

- [x] 1.1 引擎:M-131 裝第 2 張(P-008 + P-009);同名不能裝(P-009 + P-033,`play.same_name`);第 3 張不能裝(不是可裝對象);兩張的效果各自計次;M-131 離場兩張一起棄掉;W魔物放出時繼承被棄掉的キャンチョメ的搭檔;以效果裝上搭檔(P-036 等)也適用上限。
- [x] 1.2 效果解讀:對手 E-030 不能棄掉 M-131 的任一張;M-131 受「魔物の効果を使えない」時保護失效;Ex-071 / P-067 限制兩張;PR-014、E-030 的選項兩張各自出現;E-027「1枚残して」以卡計。
- [x] 1.3 API:快照的 `partners` 清單(順序、持有者視角的效果欄位、對手視角只有 `card` / `owner`);沒有單一搭檔欄位;`use_field_ability` 有 2 張時沒有 `card` 被拒絕(`ability.partner_ambiguous`)、指定不在槽上的卡被拒絕、只有 1 張時可省略。
- [x] 1.4 掃描測試:`src/` 不使用 `.partner` / `.partner_owner` 相容屬性(state.py 除外)。
- [x] 1.5 NPC:候選指令含兩張搭檔各自的效果。
- [x] 1.6 瀏覽器:兩張搭檔都顯示、卡名可見、搭檔欄尺寸不變(桌面與手機);點第 2 張開啟它的選單,使用效果送出 `card`;決策選擇對象時兩張各自發光。

## 2. 實作

- [x] 2.1 state.py:`PartnerCard`、`partners`、相容屬性(design 1)。驗證:既有快速組不變。
- [x] 2.2 engine.py、primitives.py、tree.py 逐處改寫(design 2),在本檔記錄各檔的分類結果。驗證:1.1、1.2、1.4。
- [x] 2.3 registry 的搭檔上限與可裝對象(design 3);M-131 登記(design 7)。驗證:1.1、1.2。
- [x] 2.4 views.py 的 `partners` 與指令的 `card`(design 4)。驗證:1.3。
- [x] 2.5 NPC(candidates、evaluate、determinize)。驗證:1.5。
- [x] 2.6 前端:搭檔欄、行動選單、決策選項、指令、教學(design 5)。截圖確認桌面與手機。驗證:1.6。

## 3. 驗證

- [x] 3.1 快速組;grep 前端用到搭檔的函式與 `partner` 欄位,跑所有相關的瀏覽器測試檔;NPC 相關的 slow 測試。

## 4. Reconciliation(docs/specification-guide.md §13)

- [x] 4.1 同步 delta spec(`game-engine`、`card-effects`、`battle-api`、`battle-ui`)。
- [x] 4.2 更新 `game-engine/design.md`(搭檔清單與上限)、`card-effects/design.md`「行為決定與理由」(design 6 的解讀與確認狀態)、`battle-api` 與 `battle-ui` 的 design(快照與畫面)。
- [x] 4.3 檢查 `openspec/capability-map.md`(card-effects 的涵蓋範圍加上 M-131)。

## 記錄

### 測試先行的結果

- `tests/test_two_partners.py`(20 個):在登記 M-131 前執行,M-131 的 6 個(裝第 2 張、同名、可裝對象、以效果裝上、E-030、保護失效)失敗;以卡為單位的選項、指令的 `card`、快照清單依賴資料模型,與 2.1–2.5 一起寫成,完成後全過。
- `tests/test_two_partners_ui.py`(5 個):前端修改前 5 個全失敗,修改後全過。
- 既有測試:10 個因簽名(`discard_partner` 等多了 `card`)或快照欄位(`partner_ability_block` → `partners[i].ability_block`)而改;瀏覽器測試的假快照與等待條件改成 `partners`。行為斷言不變。

### 各檔的分類(design 2)

- **state.py**:`PartnerCard`、`partners`、`partner_cards`、`partner_of`;相容屬性只給測試。
- **engine.py**
  - 全部:`_discard_slot`、`same_name_copies`、`reveals_open_pages`、`_field_cards`、`_suspend_snapshot`、`_discard_return`(記整個清單)、結束階段 M-061 / S-090、干擾持有者的列舉、`partner_effect_block_sources` 的 `EFFECTS_LOCKED`。
  - 指定一張:`command_partner`(`_use_action_effect`、`_use_field_ability`)、`discard_attached_partner`、`PARTNER_LOCKED`(Ex-054)、journal 的 `discard_partner` 項目。
  - 上限:`partner_limit`、`has_partner_room`(`partner_targets`、放出的可否);W 放出的 `w_keep_*` 與 `pick_partner_to_keep`。
- **primitives.py**:全部:`stack_card`(W 上不對應的逐張棄)、`battle_phase_mp_lock`、`_set_heads_sources`;指定一張:`partner_discard_guarded`、`discard_partner`、`partner_discard_prevented`;選一張:`partner_value` / `partner_option` / `chosen_partner`;上限:`attach_partner_from_book`。
- **tree.py**:選一張:`OwnPartneredMamodo`、`OpponentPartneredMamodo`、`DiscardChosenPartner`、`BorrowPartner`、`GuardChosenPartnerThisGame`、`DiscardOtherPartners`(E-027)、`DiscardChosenFieldCard` / `OpponentDiscardableFieldCards`(場上卡選項 3 或 4 段);全部:`FieldPassiveNonMamodoCards`、計數、`SelfHasPartner(Named)`、`SelfHasNoPartner`、`LockOpponentFieldCards`、`PlayablePartnerInDiscard`;上限:`AttachOpponentPartnerToSelf`、`AttachPartnerFromDiscard`、`AttachablePartnerPagesInOwnBook`(`excluding_self` 改為卡號)。
- **views.py**:`partners` 清單(`_partner_view`),持續效果逐張。
- **npc**:候選指令帶 `card`;評估乘以張數;determinize 看全部搭檔。
- **前端**:`app.js`(搭檔欄、`slotPartner`、`partnerButtons`、`pickState` / `pickValue`)、`anim.js`(`slotZoneSelector`)、`style.css`(`two-partners`)、`tutorial.js`。

### 沒有實作的部分

- 疊放(變身)後對應的搭檔超過上限的選擇:目前的卡池不會發生(疊在 M-131 上的卡只對應一個名字),沒有實作,規格與 game-engine design 已註明。
- 以效果放出 W 魔物(E-012 從魔書、從棄牌區)時的保留選擇已實作(`PLACE_W`:`WKeepPartnerOptions` + `PlaceWMamodo`),E-012 有測試。

### 發現的既有問題(未修正,待使用者決定)

- Ex-094 的選項(`MamodoDiscardedThisTurn`)沒有 W 魔物的底判斷:場上有キャンチョメ時不列出 M-103(被同名擋下),場上沒有底時反而列出。E-012(`DeployableMamodoInOwnBook`)有正確處理。
