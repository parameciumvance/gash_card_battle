# effect-tree — 設計

## 檔案分工

程式在 `src/gash/engine/effects/`:

| 檔案 | 內容 |
|---|---|
| `tree.py` | 節點、條件、選項規格、查詢規格,以及直譯器 |
| `cards/` | 所有卡片的登記,依類別分檔:`events.py` / `mamodo.py` / `partners.py` / `spells.py`,各檔依卡號排序;排版規則見 `cards/__init__.py`。匯入順序即登記順序(依卡號),`reg.START_PHASE` 等表依此迭代 |
| `primitives.py` | 節點共用的狀態操作(加魔力、翻頁、待命、擲幣⋯) |
| `registry.py` | 引擎與卡片效果之間的掛鉤表 |

## 節點是資料

- 節點是 `@dataclass(frozen=True)`,子節點放在欄位(`then`、`steps`、`otherwise`)。整棵樹在註冊時建好,存在 `EFFECTS["<卡號>:<掛鉤>"]`。
- 不用閉包 / lambda 組合:停下時必須把閉包存進狀態,狀態就不再是純資料。
- 節點與函式名稱語意化、不含卡號;`source`(卡號)由註冊層寫入 `ctx["source"]`。
- 通用節點組不出來時才新增專屬節點,新節點要有單元測試。

## 停點與續體

- 停下(等玩家選擇、擲幣確認、待命)時,只存續體 `{"effect_id", "path", "ctx", "floor"}`(`Run.cont` 產生),不存閉包。
  - `effect_id` 為 `"<卡號>:<掛鉤>"`;`path` 是停點節點本身的位置(子節點索引的 list)。
  - `ctx` 可 JSON 序列化,至少含 `player`、`source`。
  - `floor` 是上溯的下界:一般為 0;脫離式的待命子樹為 `len(path)+1`,觸發時不上溯到祖先。
- 恢復後沿 `path` 由深往淺「上溯」:父節點是 `Sequence` 時執行之後的兄弟節點;父節點是 `RepeatWhile` 時重新判斷條件、繼續迴圈(season5-spells-2,S-166 / S-168 逐隻選擇擲幣、S-167 逐張選擇;迴圈的狀態記在 `battle.data`,body 每輪必須改變條件所看的狀態);上溯經過節點時呼叫其 `leave(ctx)`(`AsOpponent` 在此把 `player` 換回來)。
- pending 依專屬鍵分派,不只看「有沒有續體」,否則會跳過 M-012 / M-019 的確認 resolver:
  - `data["tree_choice"]`(常數 `tree.CHOICE_KEY`):由樹建立的選擇(`Choose`、`CoinWithPaidReflip` 的付費重擲詢問),引擎的 `_handle_choose` 只在 pending 含此鍵時交給 `tree.resume`,再由節點的 `resume_choice` 續行。
  - `data["tree_cont"]`(常數 `tree.CONT_KEY`):擲硬幣子階段結束、待命觸發時的 callback payload,經通用 resolver `effect_tree_resume` 交給節點的 `resume`。`CoinWithPaidReflip` 的子階段停點也用這個鍵。
- 目標以穩定的 slot UID 綁定,執行當下才重新查找;目標已離場時無效果、不發事件,也不改選別的目標。

## 決策種類

- `Choose` / `CoinWithPaidReflip` 的 `prompt` 就是 pending 與 `choice_required` 的 `kind`,也是前端 `choice.title.<kind>` 的 key。分派不看它(看 `tree_choice` 鍵),所以它只影響顯示與逾時預設(`rooms.default_command`)。
- 依「選的是什麼」命名,以 `pick_` 開頭(如 `pick_own_mamodo`、`pick_opponent_partner`);非選取型的詢問例外(`paid_reflip`)。不同卡的相同選擇共用同一種類,不寫卡片專屬的標題;卡片脈絡由前端對話框顯示來源卡(pending 的 `source`)提供。
- 不用節點或選項規格的類別自動產生:同一個選項規格可能用在意義不同的選擇,規格類別改名也不該改變 API 值。

## 擲幣

- `Coin` 只在第一次執行時消耗 `game.rng`;恢復時不重擲。玩家合法要求的 M-012 / M-019 重擲照原流程消耗 RNG。
- 擲硬幣子階段沒有任何一方可用效果時,`flip_coins` 會同步呼叫 callback。為避免上溯與外層 `Sequence` 各續行一次,`Coin.run` 使用行程內、不進狀態的 in-flight 記號(`tree._flip`)判斷是同步完成還是停下。
- 擲幣者與效果擁有者分開記錄:擲幣者寫在 `data["flipper"]`,呼叫端的 `data["player"]` 不可被覆寫(E-020 曾因此把 MP 給錯人)。
- 付費重擲(E-011)的迴圈只在 `CoinWithPaidReflip` 節點內部,外層節點只續行一次。

## 待命

- `Standby` 是脫離式:排程後立即完成,外層照常續行;觸發時只解決 `then`,不上溯到祖先(續體的 `floor` 設為 `len(path)+1`)。
- `Standby.then` 只能同步完成,註冊時 `validate_tree` 檢查(`NegateNextDamageThisBattle` 也一樣)。原因是開始階段會一次觸發所有到期的待命,不是可恢復的流程;兩個會停下的 `then` 會互相覆寫 pending。
- 待命的時效(`Standby.data["expires"]`),移除由引擎處理(`engine._arm_next_battle_standbys`、`_end_battle`、回合結束的收尾):

| 值 | 移除時機 | 用於 |
|---|---|---|
| `"turn"`(預設) | 建立當回合結束 | 大多數「このターン中」 |
| `"next_start"` | 下回合開始階段觸發,該回合結束時移除 | E-001 |
| `"next_battle"` | 本回合下一場戰鬥開始時改為 `"battle"`;沒有戰鬥則回合結束時移除 | P-001、P-007、M-008、S-019、S-026(規則見 `card-effects/design.md`) |
| `"battle"` | 戰鬥結束 | P-006(「このバトル中」) |
| `"next_turn"` | 建立後的下一個回合結束時移除 | S-153(「次のターン中に」;`on_attack` 待命 `opponent_attack`,每場攻擊各解決一次、不移除) |

## 登記方式

- 會執行動作的效果以效果樹登記:`reg.event`、`reg.spell_rider(on_declare / on_damage / on_win / on_counter / on_lose / on_protected / on_defense_damaged / on_effects_end)`、`reg.spell_nonbattle`、`reg.activated`、`reg.on_play`、`reg.on_discard`、`reg.start_phase`、`reg.trigger`。後面幾種的 `ctx` 含 `self_slot`,觸發器另含 `event`。
- `reg.mp_gain_replacement(number, effect=)`(M-089):`gain_mp` 中執行的替代效果樹,ctx 含 `recipient`、`amount`;以 `ReplaceMpGainRecipient` 表示替代成立。會停下時一樣列入 `reg.SUSPENDING_CARDS`。
- `reg.end_phase_tree(number, effect=)`(M-092):`ScheduleEndPhaseTree` 排定的待命在結束階段解決的效果樹,樹尾接 `ContinueEndPhase` 回到結束階段,可以建立決策。這不是 `Standby.then`,不受「只能同步完成」的限制。
- `reg.trigger(number, event, when=, effect=)`:`when` 必填,是有 `test(game, ctx)` 的條件物件(`OpponentTurnedOwnBookBack`、`OpponentMamodoCardDiscarded`、`OpponentUsedEvent`、`DetachedFromSelf`)。引擎在執行前靠它知道哪些效果同時誘發;擲硬幣、選擇等解決的內容寫在 `effect`。`when` 與效果樹的 ctx 都由 `trigger_context` 產生。
- `reg.trigger` 的效果樹可以停下(`Choose` / `Coin`,P-041、M-099):登記時列入 `reg.SUSPENDING_CARDS`(與 `mp_gain_replacement`、`on_discard`、`keep_under_on_discard` 共用)。誘發發生在 `game.emit` 內,不能只存續體;引擎以快照重跑處理(`game-engine/design.md`「誘發效果的中途決策」)。
- 只回傳值的查詢不是效果,以不可變、可呼叫的規格物件登記,不經效果樹:`static_power`、`damage_immunity`、`spell_compat`、`spell_use_limit`、`activated(condition=)`、`damage_bonus`。
- `Choose` 預設在只有一個選項時自動解決;`auto_single=False` 時仍建立決策(M-011 / E-016 / E-017:檢視對手魔書要等使用者操作才結束;S-043 分裂的第二張:依實體操作一張一張由玩家選)。`AwaitBookReviewEnd` 是只有「結束檢視」一個選項的停點。`HasOptions` 也可當 `When` 的條件。
- 純資料以對應函式登記:`stack_on`、`max_copies`、`mamodo_attack`、`jammer`、`coin_reflip`。
  - `coin_reflip(coins=)`:`"self"`(M-012)、`"opponent"`(M-019)、`"either"`(M-103,兩種機會都列出、合計計次)。
  - `attack_spell_cost_down(number, names=, amount=, floor=)`(PR-015):攻擊時使用的這些名稱的戰術,在其他費用增減都算完後減少,結果不低於 floor;費用計算以 `spell_cost(..., attack=True)` 區分攻擊時使用。
- 【ステイ】的無視效果以修正表示,不是限制:`ProtectAnyway`(`protect_anyway`,M-042 / E-031 / M-105)、`IgnoreSpellBlock`(`ignore_spell_block`,M-105;M-038 是常駐的 `reg.ignore_spell_block`)。
- 不能主動宣告、由引擎在特定流程中詢問的魔物效果(`jammer`、`coin_reflip`)不登記為 `activated`:登記了快照就會給 `ability`,前端會顯示一個按了必被拒絕的「使用」按鈕,NPC 也會把它列為候選。
- 登記是原子操作:先完成全部檢查才寫入;同卡同掛鉤重複登記一律拒絕。
- **勝負後的掛鉤**(`reg.RESOLUTION_HOOKS`:`on_win`、`on_counter`、`on_lose`、`on_damage`、`on_protected`、`on_defense_damaged`)一律以效果樹登記;handler 多一個 `done` 參數,引擎以 `done="battle_step_done"` 執行,效果樹完成時推進勝負後處理的佇列(`game-engine/design.md`「勝負後處理的佇列」)。效果樹不必自己結束戰鬥,沒有傷害的分支省略或用 `Nothing`。
- **完成回呼**:`run_effect(..., done=)` 把鍵名存進 `ctx["done"]`(隨續體保存)。根節點同步完成(`run` 回傳 True)或 `_ascend` 越過根節點(`floor == 0`)時,把完成時的 ctx 放進 `Run.completed`;`run_effect` / `resume` 在 `_in_use` 結束(效果編號還原)後由 `_finish_run` 呼叫一次。Standby 的脫離式子樹 `floor > 0`,不觸發。
- **戰鬥出口節點 `BattleExit`**:開始戰鬥傷害、把這一步的完成交給傷害流程的節點(`AttackBookDamage`、`CounterBookDamage`、`CounterDamageAttackingMamodo`、`DamageOpponentBookAndAllMamodo`、`DamageOwnBookWithThisSpell`、`DamageOwnSlotInBattle`、`InjureOpponentMamodoInstead`)。開始傷害時回傳 False(效果樹不再續行、不算完成),沒有對象時回傳 True。`validate_tree(root, hook)` 檢查它只出現在 `BATTLE_EXIT_HOOKS`(`on_win`、`on_counter`、`on_lose`),且不在祖先 `Sequence` 的非末步、`RepeatWhile` 或待命的子樹中。原因是 `effect` 的傷害節點(`DamageChosenOpponentMamodo` 等)不結束戰鬥,不是出口。
- `on_win` 含 `BattleExit` 時由效果樹處理攻擊的傷害(`reg.on_win_handles_damage`,登記時算好存在 `reg.ON_WIN_DAMAGE`),取代原本手寫的 `on_win_owns_damage` 旗標(battle-resolution-queue,2026-12-12)。獲勝時沒有魔書傷害、`on_win` 也沒有出口的卡用 `no_book_damage=True`(S-146、S-179、S-189 由原本的 `FinishAttackWithoutDamage` 改來)。
- `registry.py` 仍接受舊的 `@reg.xxx` 裝飾器,只剩測試使用;新卡一律用效果樹。

## 已知限制

- `Standby.then` 只能同步完成(見「待命」)。目前沒有卡需要會停下的 `then`(E-001 在使用時就選擇魔物,見 `card-effects/design.md`);將來要支援,需先把開始階段改成可恢復的流程。
- 續體的 `path` 依賴樹的形狀。房間狀態目前只存在單一行程的記憶體(`online-room`),樹只在啟動時建立一次,所以不會遇到樹版本不一致;若日後要持久化對局,需處理樹版本。
