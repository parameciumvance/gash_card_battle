# Tasks

## 1. 依規則的測試(先失敗)

- [x] 1.1 新增 `tests/test_w_mamodo_rules.py`,依 delta 情境寫測試:
  - 棄掉底放出(負傷的底、搭檔繼承、健康狀態);
  - 兩方都在場上被拒絕;
  - 沒有底被拒絕(`play.no_base`);
  - W 魔物在場上時同名被拒絕;
  - W→W 替換與不對應的搭檔棄掉;
  - 石版状態的底;
  - 不繼承持續效果;
  - 兩方的戰術都能宣告;
  - 只能裝 1 張搭檔;
  - 算 1 體;
  - Ex-036 只在ウォンレイ的戰術時 +2000;
  - P-048 擋下(`play.own_discard_blocked`);
  - 用 E-012 從魔書放出(有底時可選、沒有時不列);
  - 底是 M-092 時,M-092 的待命排定。

  驗證:修改程式前執行,記錄失敗的測試。

## 2. 名稱判斷

- [x] 2.1 新增 `primitives.families`;逐一分類 `family(` 的呼叫處(判斷 / 記錄名稱 / 搭檔對應 / 維持單一名稱),在本檔下方記錄分類與理由,並依分類改寫。驗證:快速組通過(非 W 魔物的行為不變),1.1 的戰術、搭檔、同名測試通過。

## 3. 放出

- [x] 3.1 `w_base`、`play_block` 的 W 魔物分支(`no_base`、`same_name`、`own_discard_blocked`)、`_place_w_mamodo`;`_play_card` 與效果放出的選項、節點改走它。驗證:1.1 的放出、繼承、P-048、E-012、M-092 測試通過。

## 4. 以哪一方行動

- [x] 4.1 列出以攻擊 / 防禦魔物的家族判斷的條件,W 魔物改看戰術的所屬。驗證:1.1 的 Ex-036 測試通過。

## 5. NPC

- [x] 5.1 `npc/candidates` 的搭檔對應改用 `families`;新增 slow 的 NPC 自我對戰,魔書含 W 魔物與它的底、搭檔,斷言有放出 W 魔物、每局正常結束。4 張卡仍未開放,直接以魔書內容建局。驗證:`python -m pytest tests/test_w_mamodo_rules.py -m slow -q` 通過。

## 6. 文件

- [x] 6.1 更新文件:
  - `game-engine/design.md` 新增「W 魔物」一節(`families`、放出流程、分類結果);
  - `card-data/spec.md` 與 `design.md` 中「W魔物的對戰規則留給 W魔物的 change」的說明,改為指向 `game-engine`。

  驗證:檢視 diff。

## 7. 驗證

- [x] 7.1 執行下列測試與驗證,全數通過:
  - 快速組;
  - 所有 slow 測試(`family` 的改動影響廣);
  - 與放出、戰術可否相關的瀏覽器測試(`grep -ln "play_card\|spell_usable\|canPlay" tests/*_ui.py`);
  - `openspec validate season5-w-mamodo-rules`。

## `family(` 呼叫處的分類(任務 2.1)

做法:W 魔物的 `family()` 本來就回傳「A＆B」合併名稱。新增 `names_of`(拆成集合)、`families`(場上魔物的名稱集合)、`shares_name`(兩個名稱有無交集),記錄端不改,比對端改用它們。非 W 魔物的名稱不含「＆」,行為不變(快速組不需修改即全數通過)。

| 分類 | 位置 | 改法 |
|---|---|---|
| 判斷是不是某隻魔物 | engine:M-058 / M-038 類的戰術限制、E-043 其他魔物、P-031、S-155、記下名稱的比對(granted_fighting / granted_attack / guard_immune / Ex-061 / S-121 / P-012 / spell_compat_attr / spell_named);primitives:疊放家族、不能被選;tree:家族回復 | `shares_name` / `X in families` |
| 記下的名稱 vs 戰術所屬 | engine:限制的 `named`、spell_cost_zero、spell_bonus、redirect_damage、spell_free、待命消耗、M-005、damage_delta;`AttackStart.spell_of` / `by` | `names_of(記下的名稱) & names` |
| 搭檔對應 | engine:`partner_targets`、`play_block`、`_play_card` 指定對象;tree:棄牌區 / 魔書 / 本回合入墓的搭檔、離場時的搭檔;npc:放出候選;deck:構築提醒 | `card.related_mamodo in families` |
| 戰術使用者 | engine:`_spell_usable_by` | `card.related_mamodo in families` |
| 以哪一方行動 | tree:`OwnAttackBy`(P-003 / P-004)、`TotalPowerWhenBattlingWith`(Ex-036) | `acting_names`:W 魔物看攻防戰術的所屬 |
| 同名 | engine:`same_name_copies` | `shares_name` |
| 屬性戰術 / 擲幣使用者 | engine:P-052;primitives:P-045 | `shares_name` |
| 記錄名稱(不改) | tree:各 `data["mamodo"] = family(...)`、`ScheduleOnAttack` 的 `self_mamodo` / `target_mamodo`;engine:`AttackStart.family`、各 `fam = family(...)` | 記下合併名稱,比對端以 `names_of` 展開 |

## Workflow follow-up

- 歸檔前依規格指南 §13 reconciliation。
- 歸檔、提交、合併回 `dev` 等使用者指示。之後接著 `season5-w-mamodo-cards`。
