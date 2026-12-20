# game-engine — 設計

## 架構

- 純 Python、無 IO:`engine.submit(game, command)` 收指令、回傳事件列表。前端、API、測試都只透過指令與事件互動。
- 狀態(`engine/state.py`)維持純資料:不存閉包或函式,將來的 history / 重播才可行。
- 卡片效果經 `engine/effects/registry.py` 的掛鉤表接入:引擎在規則的各個時點查表呼叫,效果本身由 `card-effects` / `effect-tree` 持有。
- `engine/awaiting.py` 提供對狀態的純查詢:`awaited_player`(目前等誰輸入)與 `default_command`(安全預設指令)。規則不依賴它們;房間層的計時器、逾時代打與 NPC 共用(見 `online-room/design.md`)。

## 中途決策(pending)

- 等待玩家決策時建立 `PendingChoice`,期間只接受該玩家的 `choose` 指令。
- resolver 驗證失敗(拋出 `IllegalCommand`)時保留 pending 讓玩家重選,所以 resolver 必須先驗證、再改狀態。
- 引擎內建的決策種類保留給引擎使用,卡片效果不可重用(`tree.RESERVED_KINDS` 與 `reg.CHOICE_RESOLVERS` 的 key):`protect`、`damage_order`、`deploy_page`、`injure_instead_target`、`coin_confirm`、`opp_coin_redo`、`jammer_negate`、`spell_discount`。
- 由效果樹建立的決策如何分派回樹,見 `effect-tree/design.md`。
- **選項的位置**:目標為卡片的選項一律用 `primitives.slot_option` / `page_option` / `discard_option` 建立,帶 `zone`(`slot` / `book` / `discard`)、`player` 與定位欄位(`slot` uid / `page` / `index`),前端據此在畫面上的位置選擇。`value` 是指令值,與位置欄位無關;`extra` 附加欄位不可覆寫位置欄位。受傷順序(`damage_order`)的魔物項另外標上同樣的位置欄位,魔書項維持按鈕。新增選項來源時要用這些函式,`tests/test_choice_locations.py` 以 NPC 自我對戰掃描所有卡片選項都帶正確位置。
- `PendingChoice.data` 是私有的(續體、傷害佇列等內部資料),不送出;`PendingChoice.info` 是公開的決策脈絡,快照對所有視角附上。目前擲幣相關的詢問(M-012 `coin_confirm`、M-019 `opp_coin_redo`、E-011 `paid_reflip`)在 `info.results` 放目前各枚的結果(`primitives.coin_info`)。保護決策(`_protect_choice`)在 `info.damage` 放目前這一份傷害(`_damage_info`:`kind`、`player`、`amount`、魔物的 `slot` / `injured`、魔書的 `lethal`,判定同受傷時的判負條件 `pos + 2 × 傷害 > BOOK_SIZE`);多份傷害時只描述目前這一份。
- **先攻**:`new_game(first_player=None)` 時擲硬幣並發出 `coin_flipped(source="setup")`;指定時(自由調查時間固定玩家 1,`api/app._start_game` 在本機模式傳 0)不擲,改發 `first_player_set(player, reason="local")`。

## 戰鬥階段的行動權

- 規則出處:atwiki 規則頁(https://w.atwiki.jp/zatchbell/pages/94.html)「かわりばんこのルール」:「1つのバトルが終了し、非バトルに戻るとまずターンプレイヤーがアクションすることができます」;使用者已對照規則確認。
- `_end_battle` 在戰鬥結束(非判負)時把行動權設為回合玩家並歸零連續 pass,不沿用戰鬥中最後行動者的輪替。
- 「バトルフェイズの一番最初」(PR-005):`GameState.battle_phase_acted` 在進入戰鬥階段時設為 False,非戰鬥中的行動指令(`_do_action`)成功執行後設為 True;單純 pass 不算行動。宣告攻擊也經過 `_do_action`,所以戰鬥中一定已經是 True。

## 戰鬥開始與待命表

- `_start_battle` 在進入戰鬥確認通過時呼叫:先依攻擊來源準備(`_prepare_spell_attack` / `_prepare_mamodo_attack`:再驗證、付費、記錄頁與 P-015 任意頁待命),得到 `AttackStart`(BattleState 初始參數、`battle.data`、`battle_started` 欄位、`is_spell`、攻擊戰術的名稱集合 `spell_names`、是否選擇 M-008 減費);之後共用建立戰鬥、啟用「下一場戰鬥」待命、發出 `battle_started`、消耗待命、戰術的宣告時效果。
- 戰鬥開始時消耗的待命由 `BATTLE_START_STANDBYS` 表驅動,依表的順序消耗,每個發 `standby_resolved`:

| 待命 | 適用條件 | 套用 |
|---|---|---|
| `spell_bonus`(M-008、P-007) | 戰術;`mamodo` 為 None 或是「mamodo の術」(`AttackStart.spell_of`);可選者須選擇使用 | 攻擊戰術魔力加值 |
| `attack_undefendable`(S-019、S-026、P-001、M-054) | `mamodo` 為 None;或是「mamodo の術」(M-054 記這隻魔物的名稱) | 攻擊不可被防禦 |
| `battle_lock`(P-042) | 「mamodo の術」或 mamodo 的魔物效果攻擊(`AttackStart.by`) | 本場戰鬥對手的限制(`flags`) |
| `no_protect`(E-013) | 都適用 | 本場使用者的對手不能保護(魔書與魔物的傷害) |
| `injure_instead`(S-057) | 有沒有指定對象之傷害的戰術(`AttackStart.untargeted_damage`,`engine.spell_has_untargeted_damage`) | 獲勝時該傷害改為傷害對手魔物;自行處理傷害的戰術由 `AttackBookDamage` 改變(S-069) |
| `redirect_damage`(P-022) | 「mamodo の術」 | 傷害改給指定的對手魔物 |

- 效果文寫「術」的待命只適用於戰術攻擊;魔物效果攻擊(M-027)不消耗它們,留到下一場戰鬥。
- 套用函式的簽名是 `(game, battle, sb)`。`AttackStart` 另帶攻擊的魔物 `slot_uid` 與家族 `family`;`spell_names` 只在戰術攻擊時有值,是戰術的對應魔物與攻擊的魔物的名稱(card-effects「『〇〇の術』的判定」),供「術」的待命判斷。
- **攻擊時要做決策的待命**(M-055 / P-043):待命種類 `on_attack`,由 `reg.on_attack(number, when=..., effect=...)` 登記條件與效果樹。戰鬥開始時(套用完上表後)條件成立者標記 `armed`;`_attack_declare_continue` 先逐一執行標記的效果樹(可建立決策),樹尾的 `ContinueAttackDeclaration` 回到 `_attack_declare_continue`,全部完成才進入 `_ask_injure_target` 與宣告時效果。攻擊已被無效(M-055 反面)時不再執行剩下的。條件不成立的待命照 `next_battle` 的規則在戰鬥結束時移除。M-055 正面時設定 `injure_instead` / `injure_target`,所以之後不再詢問對象。
- **新增作用於下一場戰鬥的待命**:在表加一列,寫明對戰術攻擊與魔物效果攻擊是否適用;`tests/test_battle_start_characterization.py` 以期望檔鎖定兩種攻擊在各待命下的事件序列,刻意改變行為時以 `GOLDEN_UPDATE=1` 重新產生並說明。

## 攻防效果的宣告時確定

- 規則出處:atwiki 規則頁(https://w.atwiki.jp/zatchbell/pages/94.html)「バトル ②防御 ※重要」:攻撃や防御の効果で対象を選ぶとき・コインを投げるときは宣言時、効果は宣言時に確定。效果文明寫其他時機時依效果文(S-004 / S-014 / S-037「ダメージをあたえたとき、コインを投げて」、S-039、S-078 在造成傷害時;S-021「効果の使用の最後に」)。
- 攻擊的宣告時點是 `_start_battle`(同意進入戰鬥確認之後、防禦宣告之前)。改為傷害對手魔物的攻擊(S-058、S-057 待命)先由 `_ask_injure_target` 選對象,選完才執行 `on_declare`(擲幣等),避免兩個決策同時出現。
- 宣告時的結果存在 `battle.data`(`injure_target`、`declared_targets`、`RememberInBattle` 的鍵),結算時讀取;`on_declare` 與 `on_win` 是兩次獨立的效果樹執行,不共用 ctx。戰鬥結束時 `battle` 清空,結果一起消失。
- 宣告時選定的對象在結算前不在時,那份效果沒有作用;攻擊被無效時,`on_win` 不執行,宣告時確定的效果一起失效。
- **防禦戰術的效果於「効果の使用」的最後解決**(規則頁「バトル」②防御「防御の効果はここではまだ解決しません」、「攻撃や防御の無効化」「攻撃や防御のタイミングで使われた効果は無効になります」):戰術掛鉤 `on_effects_end`(與 `on_win`、`on_counter` 同類)。防禦的 `on_declare` 在宣告時擲幣 / 選對象,結果以 `RememberInBattle` 記在 `battle.data`(擲幣正面用 `defense_coin_heads`,與攻擊方的 `coin_heads` 分開,S-069 可能雙方同時使用);`_resolve_showdown` 開頭(雙方 pass 之後、魔力勝負計算前)在防禦戰術沒被無效時執行它的 `on_effects_end`。這些效果不是【スタンバイ】:不放進 `state.standby`,所以不會成為「待命中的效果」(P-034 / E-036 等)的對象,也不出現在作用中效果列表。S-021、S-025、S-027、S-069(防禦)、S-079、S-095、S-106 都用這個寫法;新的防禦戰術比照。
- **「このバトル中…使えない」從宣告時生效**(S-117 / S-131):`RestrictInBattle` 加上 `DUR_BATTLE` 的限制,`data["lift_side"]` 記下來源戰術是攻擊或防禦。`engine.restriction_live` 在那一方已被無效時視為不生效,`restricted`、`slot_restricted`、`_restrictions` 與快照的作用中效果列表都經過它;不在各個「使無效」的地方移除,避免遺漏。
- **戰鬥戰術的使用條件**(S-146):`SpellRider.declare_condition`(條件規格,ctx 含 `slot`、`side`)與 `once_per_turn`(依 `PlayerState.spell_names_by_turn` 的同名戰術)在 `_validate_spell_declaration` 檢查,宣告與進入戰鬥確認時都會走到;錯誤碼 `spell.condition` / `spell.used`。`spell_names_by_turn` 與 Ex-043 的屬性記錄同時寫入,只保留本回合與前一回合。
- **魔物效果攻防規格的查詢**:攻擊經 `engine.mamodo_attack_specs`(一隻魔物的全部魔物效果攻擊,依序為卡號登記的、S-113 的 `granted_fighting`、各張卡賦予的 `granted_attack`),`mamodo_attack_spec(ability=)` 取指定的或第一個;防禦經 `mamodo_defense_spec`(卡號登記的優先,否則 S-113)。規格含使用次數的鍵 `key`(攻擊的 `ability` 同值,也是指令指定用的識別)與來源 `source`;賦予的 `key` 為 `fighting:<來源>:<slot>` / `granted_attack:<來源>:<slot>`(攻防共用前者)。詳見「一隻魔物的多個魔物效果攻擊」。
- **不能被對手選擇**(S-121):`primitives.selectable_opponent_slots(game, chooser)` 排除受 `unselectable` modifier(`data["mamodo"]` 為家族)保護的魔物。新的「由效果選對手魔物」的規格或節點都要用它,不要直接讀對手的 `slots`。依家族的不受傷害是 `no_damage` modifier 的 `target_slot` 為 None、`data["mamodo"]` 為家族。
- **非戰鬥戰術的使用魔物**:handler 收 `user_slot`(效果 ctx 的 `user_slot`,S-136);`reg.spell_no_user` 的戰術在沒有可用的對應魔物時 `user` 為 None(S-140),仍檢查整個玩家的「術を使えない」。
- **搭檔效果的「使えない」**:一律經 `engine.partner_effect_block_sources(game, player, slot)` / `partner_effects_blocked`:整個玩家的 `NO_PARTNER_EFFECTS`,加上綁在魔物上的 `EFFECTS_LOCKED`(Ex-071,同時擋這隻魔物的魔物效果、不擋戰術)。常駐效果、啟動效果、干擾、擲幣改正面、P-020 的 MP 鎖、P-031 的家族禁止都經過它;新的搭檔效果判斷不要直接讀 `NO_PARTNER_EFFECTS`。
- **戰鬥階段減少的 MP**(Ex-101):`Game.emit` 在戰鬥階段的 `mp_changed`(delta 為負)時累加到 `PlayerState.battle_phase_mp_lost[turn_no]`(只保留本回合);干擾還原快照時一起還原。
- **「このカードを捨て札にする→」的限制**(S-144,`NO_DISCARD_COST_EFFECTS`):`ability_block` 擋 `mode="discard"`、`_jammer_holders` 擋 `discard_self`、`primitives._set_heads_sources` 擋全部(登記的都是棄掉自己)。
- 防禦的追加費用記在 `battle.data["defense_extra_cost"]`,供改變效果的追加(Ex-063,`SpellRider.extra_cost_effect` 決定選項文字)讀取。
- 攻擊方的宣告時效果不延後:「この攻撃を防御できない」本來要在防禦宣告前作用;其餘(傷害 +N、不能保護、記下對象)要到攻擊成功才用到,攻擊被無效即不發生。魔力加成在魔力勝負時計算,被無效時 `_negate` 使合計魔力歸零。

## 擲硬幣子階段

- 規則出處:官方規則書(https://ul.h3z.jp/7UgUhNx9.pdf)第 47 頁 Q&A「コインを振りなおしたり、オモテにする効果はいつ、どう使うの?」:コインを全部振った直後に使い、結果を変更できる;アクションを使わず使用でき、効果を使用する権利が移りかわることもない;ジャマー効果ではなく、ジャマー効果などで無効にできない。
- 雙方都想使用時的順序規則書沒有明定;擲幣者先、之後輪替,是專案決定(見 `card-effects/design.md`「擲硬幣子階段的使用順序」)。第 45 頁「効果の競合」、第 47 頁「同時に発生したとき」是同時發生的效果由回合玩家決定**解決**順序,不適用於這裡的**使用**順序。
- 實作在 `effects/primitives.py` 的 `flip_coins`:輪到誰(`coin_turn`)與連續不使用的次數(`coin_passes`)存在擲幣資料中,兩個決策種類 `coin_confirm`(擲幣者)、`opp_coin_redo`(擲幣者的對手)。子階段不經行動流程,不改 `action_player` / `consecutive_passes`,也不提供ジャマー的回應。

## 魔力勝負明細

- 合計魔力由逐項明細推得,只有一份計算:`power_breakdown`(魔物魔力)與 `side_breakdown`(一方合計)回傳 `(total, items)`,`slot_power` / `_side_total` 只取 total。所以明細與合計不可能對不上。
- 每一項為 `{"kind", "source", "amount"}`,各項 amount 加總恆等於 total。「魔力設為某值」(P-011 / M-035)、「不低於 0」、「無效化」都寫成明確的調整項,數值為被補上或扣掉的量:

```text
mamodo / static / modifier / partnered / per_mamodo / power_set / mamodo_floor   ← 魔物魔力
spell / defense_self / spell_bonus / static_spell / spell_named / spell_floor   ← 戰術魔力
fixed                     ← 固定合計魔力(魔物效果攻擊 M-027、魔物效果防禦 M-039、S-087)
static_total              ← 場上效果對合計魔力的加成(Ex-036;S-087 的固定合計不加)
negated                                                                ← 無效化(合計歸 0)
```

- 戰鬥中戰術魔力的加減一律經 `primitives.add_spell_power` 記進 `battle.data["<side>_spell_power"]`(每筆含來源卡);無效化的來源記在 `battle.data["<side>_negated_by"]`;魔物效果攻擊的魔物記在 `attack_fixed_source`。新增會改變戰術魔力的效果時,也要經這個函式,明細才會有來源。
- `showdown` 事件附 `attacker`、`attacker_breakdown`、`defender_breakdown`;快照的 `battle` 附同樣的即時明細。
- `showdown` 事件另附對峙的卡:`attack_mamodo` / `defense_mamodo`(魔物槽最上面的卡)、`attack_spell` / `defense_spell`;不防禦時防禦兩欄為 None,魔物效果攻擊時 `attack_spell` 為 None。前端的對峙演出只靠事件本身,不依賴快照時序。
- `card_discarded` 對場上的卡(搭檔、疊放頂層)附 `slot`,魔書的卡附 `page`,供前端從原位置播放棄牌演出。
- `protected` 事件附 `target`(`book` / `slot`)、`target_slot`(被保護的魔物槽)與 `target_player`(原本傷害對象的持有者),供保護演出知道保護者要移到哪裡。事件的 `player` 是保護者的持有者。

- 常駐效果的提供者以 `_field_cards(game, player, table)` 列出(魔物頂層與搭檔;同卡號多張各列一次,被「使えない」擋下的不列)。`STATIC_POWER` 同卡號多張在場時各自計入,不再只取第一張。
- 「魔力設為某值」:持續效果 `power_set`(`data["value"]` 固定值,或 `copy_player` / `copy_slot` 複製對象),取最後建立、仍有效的一個;複製以遞迴 `power_breakdown` 取對象當下的魔力,帶走過的魔物集合,繞回時取那隻不計設定的魔力(`_raw=True`)。對象離場時跳過該設定。

## 1 個行動、ジャマー與「使えない」

- 規則出處:官方規則書(https://ul.h3z.jp/7UgUhNx9.pdf,印刷頁碼)第 42 頁「『無効にする』と『使えない』」;atwiki 規則頁「1アクションを使って」與「ジャマー効果は相手が直前でおこなったアクションを取り消し、無効にする」。
- `use_action_effect`:非戰鬥中的一般行動(進入戰鬥確認中也可插入),依 `reg.ACTION_DISCARD` 棄掉疊放上層或搭檔,之後照常交出行動權;不是效果,不檢查效果限制。
- 魔物效果防禦:`declare_defense` 帶 `mode: "mamodo"`,依 `reg.MAMODO_DEFENSE` 付費,`battle.data["defense_fixed_power"]`;`_defended` 統一判斷防方有沒有防禦。不是戰術,所以「術による防御を無効」(P-017)無效不了。
- 「無効にする」只對已使用的效果;ジャマー只在動作之後詢問,常駐效果不觸發。
- ジャマー的種類(`reg.jammer(..., on=)`):`mamodo_effect`(M-026)、`event`(M-032 / Ex-034)、`mp_reduced`(M-065,對手的行動使持有者的 MP 實際減少)。持有者可以是魔物或搭檔(`_jammer_holder` 看 `slot.top` 與 `slot.partner`,搭檔受 `NO_PARTNER_EFFECTS`);`per_turn` 為 None 時不限次數。對手的每個行動(事件卡、魔物 / 搭檔的啟動效果、借用的搭檔效果、非戰鬥戰術)開始前,對手有任何可能回應的ジャマー時存快照(`_jammer_snapshot`),解決後 `_queue_action_jammer` 排定:該行動對應的種類,加上 `mp_reduced`(只在 batch 中有對手的 `mp_changed` 負值時);所有可用的持有者在同一個決策中同時列出(`_offered_jammers`,選項值為ジャマー卡號)。戰術獲勝時的效果不是行動,不詢問。
- 擲硬幣的ジャマー(M-065):選擇使用後擲幣(擲硬幣子階段照常),快照暫存在 `game.jammer_coin`;正面時還原,再以擲幣資料中的 `journal` 補回擲硬幣子階段的消耗(重擲的次數與 MP、改成正面時棄掉的卡),否則還原會把這些消耗一起退回。
- 重新解決的ジャマー(Ex-034,`redo_cost`):還原到事件卡解決前、棄掉 Ex-034,對手 MP ≥ 3 時支付並重新執行事件卡的 handler(不再存快照、不再詢問ジャマー,發 `effect_redone`);不足時事件卡無效、對手 MP 設為 0。
- 使用ジャマー是使用者自己的行動(官方規則書第 39 頁,印刷頁碼):非戰鬥中用完後 `_jammer_action_taken` 把行動權換給對手、連續 pass 歸零;不使用時不變。原本 M-026 / M-032 用完後行動權留在使用者身上,season3-effects-5 抽查時使用者指出(Ex-034),確認規則書後一併修正。
- 「直後」(Ex-025):`GameState.action_seq` 在每個非 `choose` 的指令後 +1;行動者在這個行動中以效果使自己增加的 MP(`mp_changed` 正值,翻頁不算)記在 `PlayerState.last_effect_mp_gain`。紀錄放在 `PlayerState`,ジャマー還原時一起還原。「使えない」是事先作用的限制,`mamodo_effect_block` / `restricted(NO_PARTNER_EFFECTS)` 也用來讓常駐效果失效。
- `card_effect_blocked(game, player, slot, number)`:常駐效果的共用判斷(搭檔看 `NO_PARTNER_EFFECTS`,魔物看 `mamodo_effect_block`),各常駐登記的消費端與 `Game._collect_triggers`、`run_on_play` 呼叫它;不在 registry 包裝,因為 `STATIC_POWER` 的 fn 收的是被加成的魔物,只有消費端知道來源魔物。專用規則另有 `RULE_ON_PLAY` / `RULE_SPELL_COMPAT`,不經過它。

## 結束階段的效果、事件卡上限與不能攻擊

- 規則出處:規則頁「エンドフェイズ」:「１、効果の解決」(結束階段的常駐效果與待命,「複数の効果が重なっているときには、ターンプレイヤーが解決の順番を決めることができます」,之後是魔物消失處理)→「２、ページをめくる」。
- **phase `end`**(end-phase-state):`_end_phase` 一開始設 `st.phase = END`,下一回合開始(`_start_next_turn`)才設 `START`。原本結束階段不改 phase(最初的結束階段完全自動),後來加了會停下的決策後,這些決策中 `phase` 仍是 `battle`,使以 `phase == BATTLE` 判斷「バトルフェイズ中」的規則在結束階段也成立(P-020、PR-012、P-049、M-086、Ex-054、Ex-101)。現在這些判斷比較 `BATTLE` 即可,結束階段自然不成立;流程判斷(`_submit`、`awaiting`、NPC)在結束階段一定先遇到 pending,不受影響。
- `_end_phase` → `_resolve_end_phase_effects`:收集 M-047 的 `scheduled_detach`、E-041 的 `end_phase_turn_opponent`、E-042 的 `end_phase_discard`;2 個以上時建立決策 `end_phase_order`(回合玩家,選項值為收集順序的索引,每次重新收集),只剩 1 個直接解決;全部解決後才 `_continue_end_phase`(魔物消失處理 → 強制翻頁 → E-038 → S-090 的搭檔 → 時效到期)。E-038 在強制翻頁之後是既有的偏差(todo)。
- 強制翻頁無頁可翻(endgame-clarity):`pos + 2 > BOOK_SIZE`(已翻開最後一頁)時直接 `_game_over(book_out)`,不改 `pos`、`mp`,不發 `pages_flipped`。原本先翻頁、MP +2、發事件後才以 `book_exhausted()` 判負,勝負相同但記錄像是翻頁成功又輸了(新手回饋)。M-030 的 `skip_end_flip` 待命在這之前消耗,照舊可以避免。`end_flip_loses(game, player)` 以同一條件(加上未結束、是回合玩家、沒有自己的 `skip_end_flip`)供快照使用。
- 啟動效果的使用可否(disabled-reasons):`ability_block(game, player, zone, slot, number, in_battle=)` 依指令原本的順序回傳第一個不符合的代碼(搭檔效果失效 → 魔物效果被封鎖 → 時機 → 自己的回合 → 本回合已用 → 一場限 1 次 → MP → 使用條件);`_use_field_ability` / `_use_borrowed_effect` 共用,以 `_ABILITY_ERRORS` 對回錯誤碼與訊息(值寫成 `IllegalCommand(...)`,錯誤碼掃描測試才找得到)。
- 事件卡上限:`events_used_this_turn` 與 `event_limit`(持續效果 `event_limit` 可提高)。
- 不能攻擊:限制旗標 `no_attack`,`_declare_attack` 對戰術與魔物效果攻擊都檢查(`attack.restricted`);不在可移除的分類中。
- E-038 的 MP 增加(`end_phase_mp` 待命)也在結束階段效果中解決(強制翻頁之前),與其他效果一起由回合玩家排序。
- 場上卡的結束階段效果(PR-011):`reg.end_phase(number, effect=, when=)`;回合玩家場上的這類卡在 `when` 成立時列為 `end_phase_field`(物件為 `(持有者, 魔物槽)`),同一張卡每次結束階段只解決一次(持有者的 `used_abilities` 鍵 `"end_phase:{卡號}:{slot uid}:{回合}"`),一樣在強制翻頁之前。
- `both_turns=True`(Ex-082,`reg.END_PHASE_BOTH_TURNS`):效果文的時點是「このターンのエンドフェイズ」、沒有限定自己的回合,非回合玩家場上的這類卡也列入,一樣由回合玩家排序(season5-mamodo-c2a)。PR-011 寫「自分のエンドフェイズ」,維持只在持有者的回合。
- 「このターンのエンドフェイズに」的待命(E-038 / E-041 / E-042 / Ex-021 / M-061)依建立的回合收集(`created_turn == turn_no`),不看擁有者是否為回合玩家:M-061 在對手的回合也能使用。M-061 的 `end_phase_discard_partners` 棄掉雙方全部的搭檔,對手受 M-049 / M-066 保護的除外。
- 擁有者的下一個開始階段(M-067):待命 data `own_start` 只在擁有者的開始階段解決,回合結束時的待命清理也不移除它(其他 `start_phase` 待命在下一個開始階段解決,且最多保留到下一回合結束)。

## 魔物效果攻擊 / 防禦的使用次數與ジャマー

- 規則出處:規則頁「１つの効果は、１ターンに１回だけ使うことができます」;官方規則書第 42 頁「無効にする」包括「バトル中に使われた攻撃や防御や術を取り消す」。
- 「1 つの效果」以卡號計(`used_abilities` 的鍵是 `zone:卡號`):官方規則書第 20 頁在「このカードを捨て札にする→」明寫「捨て札にしたあとに、新たに同じカードナンバーのカードを場に出したとしても、そのカードの効果を使うことはできません」;「使用を宣言する→」「MPを○へらす→」只寫「1つの効果は、1ターンに1回」,同樣以卡號計是推論,使用者 2026-10-31 確認三種一致。規則頁「效果」一節也寫明相同編號的卡算同一個效果。
- 使用紀錄沿用 `used_abilities`,鍵 `"mamodo_attack:{卡號}"` / `"mamodo_defense:{卡號}"`(與啟動效果 `"mamodo:{卡號}"` 分開;M-039 的兩個效果各自計算),付費時記錄。效果文明示次數時以 `reg.mamodo_attack(per_turn=)` 登記(M-068 為 2);第 2 次以後記為 `"…#2"`,`uses_this_turn` 計數,快照在用滿時才標示 `"turn"`。快照的魔物槽附 `ability_used` / `partner_ability_used` / `mamodo_attack_used` / `mamodo_defense_used`(`"turn"` / `"game"` / false),前端據此停用按鈕。
- 戰鬥中不能使用干擾(season4-events-b,規則頁「バトル中には…アイコンが付いた効果しか使えません」):`_jammer_holders` 在戰鬥中略過 `in_battle` 不為 True 的干擾,目前所有干擾都是 False,所以下面的魔物效果攻防無效化流程只保留給效果文明寫戰鬥中可用的干擾。
- 戰鬥中可用的干擾對魔物效果攻擊 / 防禦:`_offer_battle_jammer` 以 `game.jammer = {"battle_side", "negate", ...}` 詢問(不存快照),使用時設定 `attack_negated` / `defense_negated` 與 `<side>_negated_by`;連鎖時另一方可再詢問並反轉。詢問結束後 `_battle_jammer_done` 續行(魔物效果攻擊:`_attack_declare_continue`;魔物效果防禦:`_enter_effects_step`)。不採快照還原,因為魔物效果攻擊本身就是開始戰鬥。

## 保護者

- `_eligible_protectors(game, item, ctx)` 回傳(持有者, 魔物)。一般是受方自己的其他魔物;傷害原因是對手的攻擊、對象是自己魔書時,另加 `protect_with_opponent` 持續效果指定、仍在場的對手魔物(P-027)。
- 建立保護決策只有 `_protect_choice` 一處(傷害流程與受傷順序決策共用)。選項的 `player` 是保護者的持有者;`choose` 驗證時依選項找出持有者,傷害打在持有者的魔物上(負傷,已負傷入墓)。決策者仍是受方。
- 不採用「把對手的魔物暫時視為自己的魔物」:會牽動場面計數與其他效果。
- 可保護者的檢查順序:先排除不能保護的魔物(`reg.CANNOT_PROTECT`,M-051,任何效果都不能讓它保護);有 `protect_anyway`(M-042 指定這隻、E-031 指定整個玩家)的魔物一律可保護;其餘受「かばうことができない」限制——戰鬥資料的 `no_protect`(被限制的玩家清單;E-013 的待命、S-035 類)使魔書與魔物的傷害都不能保護,`protect_only`(P-026)/ `only_mamodo`(E-043)只留選定的魔物。P-027 指定的對手魔物也是「かばう」,套用受方的同一套檢查(受方的 `protect_anyway` 對它有效;M-042 指定的是持有者自己的魔物,它被對手指定時不適用)。`no_protect_slot`(P-043)排除選定的魔物(`protect_anyway` 優先)。
- 強制保護(Ex-047):`_protect_choice` 先找受方生效中的 `forced_protector`,指定的魔物在候選內時建立只有它的保護決策並立即以 `_handle_choose` 解決(發 `protect_forced`),不等受方回應;不在候選內(傷害對象就是它、已離場、受限制)時照一般流程詢問。
- 保護的後果預告(consequence-preview):`_protect_choice` 建立決策後,`_mark_protect_outcomes` 在副本上以 `_handle_choose` 實際結算各保護選項,確定離場的選項標 `leaves` / `leave_reason`(見 battle-api design「後果預告」)。副本以 `Game.previewing` 標記,副本裡不再計算;強制保護不詢問,不計算。`_discard_slot` 可帶 `source`,`mamodo_discarded` 事件因此帶上造成離場的效果卡(P-012 的 `_maybe_discard_protector` 傳入)。

## 場上魔物的欄位

- `MamodoSlot.column`(0–2,由左至右)只表示位置,不影響任何規則;`slots` 清單順序的既有語意(預設選擇、NPC 候選等)不變。
- 魔物登場一律經 `state.place_slot(slots, slot)`,放到最左邊的空欄;疊放、負傷、恢復、搭檔都不改欄位;離場後那一欄留空。新增登場路徑時要用它。
- 測試或金手指直接建立、沒有欄位的魔物槽,`slot_columns` 依清單順序補最左空欄(只在快照輸出時計算,不寫回)。
- 位置記在伺服器而不只在前端:重新整理、重連、對手與觀戰的畫面都要一致。

## 場上卡片的持有者(M-058)

- `PartnerCard.owner` 記錄借來的搭檔的持有者(None 為魔物槽的玩家)。搭檔被棄掉一律經 `engine.discard_attached_partner(game, batch, player, slot, card, ...)`:進持有者的捨て札、從 `slot.partners` 移除那一張;`card_discarded` 的 `player` 維持魔物槽的玩家(前端從原位置播放),`owner` 為持有者。新增棄掉搭檔的路徑時要用它,不可直接 `to_discard`。
- 不在 `to_discard` 依卡號查持有者:雙方可以有同號的卡,卡號不足以區分。
- 快照與ジャマー還原複製整個魔物槽,持有者一起還原。疊放繼承搭檔時持有者一起繼承。
- 把借來的卡放回魔書的效果尚未實作(PR-016 等);實作時依持有者放回對方的魔書。

## 大會規則

- 出處:atwiki「ルール」pages/87「大会ルール」記載公式大會與公認大會在 ADV ルール之外再加兩條,其中與對局有關的是「先攻の1ターン目はスタートフェイズにページをめくってもMPを増やせない」(pages/94 的開始階段說明也提到);另一條 PR 卡限 1 張見 `card-data` design「大會規則的 PR 卡限制」。
- 不設開關,所有模式一律適用,當作基本規則(使用者決定,2026-11-01):不提供房間選項,也不另開 capability。
- 「先攻の1ターン目」以 `turn_no == 1` 判定:第 1 回合的回合玩家就是先攻玩家(自由調查時間固定玩家 1 先攻也一樣)。只影響開始階段的主動翻頁:頁照翻,`pages_flipped.mp_gained` 為 0,`start_phase_mp_gain`(P-035)也記 0。開局準備的 +2、第 1 回合結束階段的強制翻頁 +2(規則只寫スタートフェイズ)不受影響。

## 獨立卡區與 MJ12(mj12-cards)

- `PlayerState.field_cards: list[FieldCard(uid, card)]`:不裝在魔物上的場上卡片,依出場順序;uid 與魔物槽共用 `next_uid`。之後的獨立バルカン(第 12 賽季)也放這裡,所以名稱不叫 MJ。
- 放出走 `play_card`(今のページ、1 個行動):`play_block` 對 MJ12 只檢查同名(依 `name_ja`);事件 `card_played` 帶 `zone: "field"`、`field_uid`。戰鬥中只接受帶戰鬥圖示的效果,所以 MJ12 不能在戰鬥中放出(與魔物、搭檔相同)。
- 效果走 `use_field_ability`(`zone: "field"`、`field_uid`):`ability_block(zone="field")` 不檢查魔物 / 搭檔的「使えない」;已使用記為 `field:<卡號>`。「このカードを捨て札にする」先 `discard_field_card`(事件 `card_discarded`,`zone: "field"`)再解決;效果樹的 `self_slot` 為 None。
- 不經ジャマー快照:目前沒有ジャマー回應 MJ12 的效果(M-026 只回應魔物效果;MJ-006 是場にある效果,不能被無效)。
- MJ-002 / MJ-005 的 modifier `side_power`(`data.side`):`side_breakdown` 的三條路徑(戰術、魔物效果攻擊、魔物效果防禦)都加,明細項 `side_power`。
- MJ-006(`reg.mp_counter`):掛在 `reduce_opponent_mp` 實際減少之後,以及 E-004 的歸零;以層級參數實作「たがいに1回ずつ」(level 0 → 1 → 2 停)。事件 `field_card_effect`(行動記錄)。

## 戰鬥中使用魔書的事件卡與效果編號(season4-events-b)

- 有戰鬥圖示的事件卡(E-053):`STEP_EFFECTS` 輪到的玩家送 `use_book_card` 時,`_battle_icon_event` 確認那頁是有戰鬥圖示的事件卡,再交給 `_use_book_card`;之後的輪替比照 `use_field_ability`(pass 計數歸零,有 pending 時以 `pending_flip` 等決策解決後再換)。`_use_book_card` 對這類卡在 `STEP_EFFECTS` 以外一律 `event.timing`;`_battle_in_response` 在作廢進入戰鬥確認之前先拒絕,因為 `submit` 不會還原失敗指令已改的狀態。沒有圖示的事件卡在戰鬥中照舊 `battle.invalid`。
- 效果中途造成傷害再續行(`DamageOwnMamodoThen`):傷害 ctx 帶 `after: "effect_tree_resume"` 與續體,`_finish_damage` 在傷害流程(含保護選擇)結束時續行效果樹;同步結束時在 `run` 之中就已續行,所以 `run` 一律回傳 False。
- 效果編號:`GameState.use_seq` 配發、`current_use` 是解決中的編號(`tree._in_use` 設定並還原外層);`run_effect` 與 `resume` 都經過它,ctx 的 `use_id` 隨續體保存。`add_modifier` / `schedule_standby` 記在 `Modifier.use_id` / `Standby.use_id`,不放進 `data`。效果樹以外(引擎直接建立)的紀錄沒有編號。`SeparateEffects` 讓「●」列出的獨立效果各自配發編號,各步只能同步完成。
- 提升魔力的判斷(Ex-070):`engine.POWER_UP_MODIFIERS` / `POWER_UP_STANDBYS` 依種類判斷;效果樹的 `Standby` 看觸發時要解決的子樹有沒有標 `raises_power` 且 amount > 0 的節點(`tree.standby_raises_power`)。新增加魔力的持續效果 / 待命種類或節點時要一併登記,否則 Ex-070 取除不了。

## 被無效的效果與 E-052(season4-e052)

- 使用紀錄(`engine.usage_record`):`{card, kind, mp, returns, undo}`。
  - 事件卡、啟動效果、借用的搭檔效果、非戰鬥戰術:交給 `_queue_action_jammer(..., usage=)`,存在 `game.jammer["usage"]`。
  - 攻擊與防禦:存在 `battle.data["attack_usage"]` / `["defense_usage"]`。
  - 自己的干擾:連鎖時的詢問資料帶 `usage`。
  - `returns` 以 `_discard_return` 在棄掉之前記下原位。
- 記錄時機:
  - 干擾無效化成立後(還原快照之後)`record_negated`。快照還原會換掉 `players`,所以一定要在還原之後記。
  - 連鎖用的快照是在記錄之前取的,所以連鎖成功時,原先被無效的那筆自然消失。
  - 戰鬥:`_end_battle` 依 `battle.data["<side>_negated_owner"]` 只記對手造成的無效。`NegateAttack`、`NegateOpponentSpell` 與戰鬥中的干擾都會設定這個值。
- `PlayerState.negated_this_turn` 在回合結束清空。紀錄的 `id` 用 `next_uid` 配發,當作 E-052 的選項值。
- 還原(`undo_negated_effect`):
  - 退回 MP 的事件 `mp_changed` 帶 `reason: "refund"`,`_record_action` 不把它算成效果使 MP 增加(Ex-025)。
  - 回場的魔物用原 uid;原欄位空著時放回原欄。
  - 不發 `card_played`,所以「場に出たとき」不觸發。
- 戰術名稱 / 屬性紀錄改為清單(可重複),還原時只移除一筆。`_mark_used` 回傳實際記入的 key(第 2 次以後是 `key#n`)。

## 石版魔物與不能放回棄牌區的卡(season4-stone-tablets)

- `CardDef.stone_tablet`;`engine.is_stone_tablet(game, slot)` 看最上層的卡。
- Ex-049 的旗標 `NO_STONE_TABLET_EFFECTS` 在 `_mamodo_effect_blocks` 依當下判斷(`mamodo_restricted`),所以啟動效果、魔物效果攻防與 `card_effect_blocked` 都經過它。分類為 `mamodo_effects`。
- Ex-069 是玩家層級 modifier `power_stone_tablet`,`power_breakdown` 的明細項為 `stone_tablet`;列在 `POWER_UP_MODIFIERS`。
- M-085:`reg.BLOCK_DISCARD_RETURN` 與 `engine.discard_return_blocked(game, player)`(看對手場上未被「使えない」擋下的卡)。目前在 `PlayablePartnerInDiscard`、`PartnerDiscardedThisTurn`、`DiscardedCardsToReturn`、`DiscardedMamodoToReturn`、`OpponentDiscardedPartner` 與 E-052 的 `_return_cost_card` 檢查。新增「從棄牌區放回場上或魔書」的效果時要一併檢查。

## MP 增加的限制、干擾的費用與效果再用(season4-mamodo-a)

- MP 增加集中在 `_allowed_mp_gain`:`gain_mp`、開始階段翻頁、結束階段強制翻頁都經過它。P-044 的旗標 `NO_MP_GAIN` 擋下全部;M-076(`reg.START_PHASE_MP_CAP`)依 `PlayerState.start_phase_mp_total`(本回合開始階段已增加的合計,翻頁與效果)限制。被擋下時發 `mp_gain_prevented`。E-052 的退回直接加 MP,不經過它。
- P-035 原本用只記翻頁的 `start_phase_mp_gain`,專案負責人決定依字面改為與 M-076 一致,共用 `start_phase_mp_total`(舊欄位移除)。
- 干擾的使用 key 由 `jammer_key(number, zone)` 產生:同一張卡也有啟動效果時加 `:jammer`(M-080 兩個效果分開計次)。一般干擾依 `spec["zone"]` 棄掉魔物或搭檔;只有魔物的干擾提供 M-026 的連鎖。`reg.jammer(opponent_turn=True)` 只在持有者的對手是回合玩家時提供。
- 魔物效果攻擊的條件 `reg.mamodo_attack(condition=)`(`attack.condition`);快照的 `mamodo_attack` 不送 `condition`。
- Ex-061 的待命 `reuse_ability`(`data["mamodo"]` 為家族):魔物效果攻擊 / 防禦已用滿次數時才消耗,費用 0。
- M-071(`reg.ATTACK_LOST_MP`)在魔力勝負判定當下決定是否發生,排入勝負後處理的佇列解決(步驟 `attack_lost_mp`,見「勝負後處理的佇列」)。M-072 在 `flip_coins` 與 `_reflip_one` 擲出時依 `reg.COIN_THROWN_MP` 增加 MP。
- P-045(`reg.coin_set_heads(spell_user=)`):擲硬幣子階段由 `_coin_spell_user_family` 從效果的續體 ctx(非戰鬥戰術的 `user_slot`;攻防戰術依 `side` 取戰鬥的使用魔物)判斷使用戰術的家族。

## 雙方都不能選擇、不能棄掉自己的魔物、翻頁與魔書的限制(season4-mamodo-b)

- 不能被選擇集中在 `primitives.unselectable_by(game, chooser, owner, slot)`:S-121 的 `unselectable` modifier(只對對手)與 `reg.UNSELECTABLE`(雙方)。`selectable_opponent_slots` 與新的 `selectable_own_slots` 都經過它;自己選魔物的選項規格(`OwnMamodo`、`OwnOtherMamodo`、`OwnPartneredMamodo`、`OwnInjuredMamodo`、`ReturnableOwnMamodo`)與 `has_own_mamodo` / `has_own_injured_mamodo` 改用 `selectable_own_slots`。
- 常駐效果的表(`reg.LAST_PAGE_LOCK`、`BLOCK_DISCARDED_NAMES`、`BOOK_HIDDEN`、`BLOCK_OWN_MAMODO_DISCARD`、`BLOCK_TURN_BACK`、`BLOCK_EFFECT_PAGE_TURN`)以 `_field_cards` 查(被「使えない」擋下的不算)。
- Ex-051:`last_page_lock_sources` 併入 `partner_effect_block_sources` 與事件卡的 `event.restricted`。
- Ex-053:`name_deploy_blocked` 在 `play_block`(`discarded_name`)與效果放出的選項規格(`AttachablePartnerPagesInOwnBook`、`DeployableMamodoInOwnBook`、`PlayablePartnerInDiscard`、`PartnerDiscardedThisTurn`、`OpponentDiscardedPartner`、`OwnBookPartnerNamed`、`OwnBookCopiesOf`、`CanStackFromBook`)與結束階段強制放出的候選(`_mamodo_gone_processing`)檢查。新增放出路徑時要一併檢查。
- Ex-054:`PARTNER_LOCKED`(`data["card"]`)與 `FIELD_LOCKED`(`data["field_uid"]`);`restriction_live` 依 `data["phase"] == "battle"` 只在戰鬥階段作用。
- M-079:`book_hidden(game, owner)`、`views_opponent_book(card)`(效果文 regex);事件卡、戰術宣告、非戰鬥戰術、啟動效果(`book_hidden`)、`reveals_open_pages`、`RevealOpponentBook`、`OpponentBookCards` 都檢查。
- P-048:`own_mamodo_discard_blocked`;檢查點為啟動效果(`own_discard_blocked`)、干擾 `discard_self`、擲幣改正面(魔物)、1 個行動棄掉疊放上層、`DiscardChosenMamodo`、`DiscardOwnMamodoByNumber`、W 魔物放出(`w_place_block`)、石版回復的捨棄(`_ask_stone_recovery` 的 `can_discard` 與 `_stone_recovery_resolver`)。
  - 排定之後才棄牌的效果在使用 / 放出時判斷(p048-schedule-check,見「行為決定與理由」):Ex-021 / E-042 的使用條件 `OwnDiscardAllowed(min_own)`;放出時排定離場的卡登記在 `reg.SCHEDULES_OWN_DISCARD`(M-047),`engine.schedule_own_discard_blocked` 在 `play_block`(`own_discard_blocked`)與 `stack_base`(回傳 None,所有疊放途徑都不是候選)檢查。`end_phase_discard` 與 `scheduled_detach` 解決時不檢查 P-048。新增排定棄掉自己魔物的效果時,要在使用條件或放出時檢查。
- PR-012 / P-049:`primitives._page_lock`,在 `turn_pages` / `turn_back_pages` 擋下並發 `page_turn_restricted`。
- M-075:`_lock_after_own_spell` 在攻擊、防禦、非戰鬥戰術使用時建立 `MAMODO_EFFECTS_LOCKED`(`DUR_NEXT_TURN`,對象是自己這隻魔物)。

## 今のページ以外的卡的限制(season4-ex060)

- `outside_page_locked(game, player)`:對手場上有未被擋下的 `reg.OUTSIDE_PAGE_LOCK`(Ex-060)。
- 選自己魔書頁的選項規格一律經 `own_book_pages(game, player)`(受限時只回傳翻開的兩頁):`OwnEarlierPages`、`OwnBookPartnerNamed`、`OwnBookEvents`、`AttachablePartnerPagesInOwnBook`、`DeployableMamodoInOwnBook`、`OwnBookCopiesOf`、`CanStackFromBook`。新增選自己魔書頁的規格時要一併使用;棄掉自己魔書其他頁的卡的效果(之後的 M-073)也要檢查 `outside_page_locked`。
- 使用其他頁卡片的效果:`uses_other_pages(number)` 走卡片效果樹,找允許從其他頁使用的待命節點;`other_pages_blocked` 在啟動效果(`ability_block` 的 `other_pages`)、事件卡、非戰鬥戰術與戰術宣告檢查(`*.other_pages`)。`_spell_any_page_standby` 在受限時不回傳待命。

## 以效果結束戰鬥階段與被翻頁的紀錄(season4-mamodo-c)

- M-077:`EndThisBattlePhase` 排 `end_battle_phase` 與 `skip_end_flip`(`data["this_turn"]`)待命;`_after_command` 在沒有待決事項與待詢問的干擾時呼叫 `_end_battle_phase_by_effect` 進入結束階段。干擾無效時快照還原,待命消失。`_skips_end_flip`:擁有者是回合玩家(M-030)或 `this_turn`(M-077)。
- M-084:`turn_pages(..., by=)` 記錄效果的使用者;`by` 是對手時累加 `PlayerState.pages_turned_by_opponent`(結束時歸零)。新增翻對手魔書的效果時要傳 `by`。
- M-073:`ScheduleAnyPageUse` 的 `defense_only`、`discard_after_battle`;`_consume_any_page` 記在 `battle.data["discard_after_battle"]`,`_end_battle` 棄掉仍在魔書的那張卡(`book_page_reachable` 檢查 Ex-060)。

## 石版状態(stone-tablet-state)

- 規則依官方規則書第 33 頁(13 條)、第 31 頁(結束階段第 1 步的「石版魔物の回復」)、第 32 頁(不能自己讓場上變成 0 體)。
- `MamodoSlot.petrified` 與 `injured` 互斥:進入石版時清掉負傷,回復時直接是健康(使用者確認)。不改成單一狀態欄位,`injured` 的使用點太多。
- 限制的落點:戰術的使用魔物(`_spell_usable_by`)、魔物效果與搭檔效果的「使えない」(`_mamodo_effect_blocks`、`partner_effect_block_sources`)、保護候選、裝搭檔的對象。
- 選擇:`selectable_opponent_slots` / `selectable_own_slots` 預設排除石版;`discard=True`(選來棄掉)時不排除。指定「石版状態」的效果(E-060)直接取石版的魔物槽。掃描測試確認效果樹中所有 Choose 的選項來源只有棄掉用的會列出石版魔物。
- 計數:`active_slots` 是效果計算魔物數量時用的(石版不算);場上上限、魔物消失處理、勝利條件、不能讓場上變成 0 體用全部的魔物槽。全部都是石版状態時不算沒有魔物(使用者決定,2026-11-16)。
- 結束階段的回復是 `_end_phase_effects` 的一項(`stone_recovery`),可與其他結束階段效果排序;決策一次提交每體的處理(`{uid: recover / discard / keep}`)。付 MP 用 `pay_mp`,不是效果讓 MP 減少。逾時代打全部不處理;NPC 的候選為依魔力由高到低回復付得起的數量或全部不處理,由模擬評估選擇。

## 場上卡的效果攻擊與指定回合的待命(season5-mj12)

- 場上卡的效果攻擊(MJ-007):`reg.field_attack(number, mp_cost, power, damage, declare=)`,`declare` 為宣告時的效果樹(`<卡號>:field_attack`)。指令 `declare_attack mode="field"`、`field_uid`;`battle_in` 帶 `field_attack`、`card`;中斷紀錄 `interrupted_attack` 帶 `field_attack`、`field_uid`。
- 宣告驗證 `field_attack_block`(快照共用):沒有規格、Ex-054 `field_card_locked`、每回合 1 次(`field_attack:<卡號>`)、MP;回合玩家與 `NO_ATTACK` 由 `_declare_attack` 先檢查。
- 戰鬥開始 `_start_field_attack`:付費、記使用次數、發 `field_attack_declared`,再以 `run_effect` 解決宣告時的效果樹;`tree.BeginFieldAttack` 呼叫 `begin_field_attack` 建立戰鬥(`attack_slot=None`、`battle.data["attack_field_card"]`),`tree.FieldAttackFailed` 呼叫 `field_attack_failed`(不建立戰鬥,行動權回回合玩家)。擲幣在戰鬥建立前,「下一場戰鬥」的待命不會被沒發生的攻擊消耗;反面不算攻擊過。
- `_start_battle` 拆出 `_begin_battle`(建立戰鬥、待命、宣告時效果),三種攻擊共用。
- 「魔物效果攻擊」改以 `is_mamodo_effect_attack(battle)` 判斷(`attack_spell` 與 `attack_field_card` 都沒有);盤點結果:`attack_spell is None` 只在傷害加值的 M-005 類對象判斷要排除場上卡(已改),其餘是「是否戰術攻擊」;`attack_slot` 的使用處在 None 時因找不到魔物槽而略過。M-026 只在 `battle_in.mamodo_attack` 時詢問,不受影響。
- 指定回合的結束階段待命(P-054):`data["end_turn"]` 為到期回合,`_end_phase_effects` 依它收集(不看建立回合);回合收尾的待命清除對 `end_turn` 大於目前回合的保留。

## 不能自己讓場上變成 0 體(no-self-empty-field)

- 規則依官方規則書第 32 頁;判斷時點與適用範圍由使用者確認(2026-11-19)。
- 共用判斷 `primitives.empties_own_field(game, player, slot)`:唯一的魔物槽(石版也算)且棄掉時不留下下層卡(`DETACH_KEEP_UNDER`)。檢查點:啟動效果 `ability_block` 的 `last_mamodo`(依 `mode="discard"`,放在 MP 之後、使用條件之前)、干擾候選(`_jammer_holders` 的 `discard_self`)、擲幣改正面(`_set_heads_sources`)、`OwnMamodo(keep_field=True)`(E-019、Ex-021)。新增「棄掉自己場上魔物」的選擇時要用 `keep_field`,新增以棄掉自己為代價的魔物效果時用既有的 `mode="discard"` / `discard_self` 就會被擋。
- 不另外擋:待命之後才執行的棄掉(依使用時判斷,交給魔物消失處理)、保護受到的傷害、同一個效果中暫時 0 體後放出的(M-062、S-043)。石版回復的捨棄在 `_stone_recovery_resolver` 驗證(P-048 也在那裡擋下)。
- 掃描測試(`tests/test_no_self_empty_field.py`):事件卡、非戰鬥戰術與魔物啟動效果在複本上實際執行並走過所有決策分支,檢查解決後不會 0 體(含排定棄掉唯一魔物的 `end_phase_discard` 待命);干擾與擲幣改正面直接檢查候選函式。

## 進入戰鬥確認時插入的行動(nonbattle-spell-insert)

- `_battle_in_response` 接受的插入行動原本是 `play_card` / `use_field_ability` / `use_book_card` / `use_action_effect`,漏了 `use_borrowed_effect`;E-010 借用的搭檔效果同樣是使用效果的 1 個行動,改為一併放行(使用者 2026-11-13 決定)。非戰鬥戰術經 `use_book_card` 原本就可插入,補測試記錄。

## 效果處理模型(effect-resolution-model)

術語見 `openspec/glossary.md`。規則出處(官方規則書,印刷頁碼):
- 第 38 頁:效果使用後立即解決;常駐效果在指定的情況發生時當下解決。
- 第 39 頁:ジャマー在動作之後使用。
- 第 40 頁:「効果の割り込み」廢止。
- 第 45 頁:スタンバイ、ステイ、効果の競合。
- 第 47 頁:改變擲幣結果的效果。

一個效果在解決途中造成事件時的處理:

```text
預定事件 ──▶ 替代 ──▶ 防止(不發生:記錄 *_prevented)
   │
   ▼
事件提交(改變狀態、game.emit)
   │
   ▼
誘發:收集(_collect_triggers)→ 逐一解決(_resolve_triggered,必要時問回合玩家順序)
   │   需要決策時中止指令,回答後從快照重跑(見「誘發效果的中途決策(trigger-suspend-replay)」)
   ▼
原本的效果繼續;整個指令處理完後才詢問ジャマー、處理 M-077 的結束戰鬥階段(_after_command)
```

各類效果在引擎中的落點:
- **誘發**:
  - `reg.TRIGGERS` 在 `game.emit` 內同步處理,分成收集與解決。`_collect_triggers` 以登記的 `when` 與 `card_effect_blocked` 判斷哪些卡誘發,回傳 `Triggered(number, player, resolve)`,順序是事件 × 登記順序 × 玩家 0、1 × 魔物槽。
  - `_resolve_triggered` 逐一解決:剩下 2 種以上卡號時,`_ask_trigger_order` 以決策 `effect_order` 問回合玩家(選項值為卡號),否則取第一個。途中新誘發的效果在內層的 `emit` 解決完才返回,所以巢狀的各組各自排序。
  - 給畫面的資訊:順序決策的 `info.cause` 是使這組效果誘發的事件;每個效果解決前發出 `trigger_resolving`,排在它的擲硬幣與決策之前。
  - 一件事有多個事件,或入墓的卡自己也有效果時,用 `game.emit_together(batch, events, own_effects)`:先發出全部事件,再一起收集。`_discard_slot`(`mamodo_discarded`)與 `_detach_top`(`card_discarded`、`stack_detached`)用它,並以 `_own_discard_effects` 加入 `ON_DISCARD`、`KEEP_UNDER_ON_DISCARD`。
  - 巢狀超過 `MAX_TRIGGER_DEPTH`(20,安全值,不是規則)時拋出 `RuntimeError`,不略過。
  - 決策(含順序)與擲硬幣以快照重跑處理。
  - 出場時效果(`run_on_play`)與各規則時點的掛鉤(`BATTLE_START_STANDBYS`、結束階段的收集等)由引擎在固定時點呼叫。
- **防止**:在各基本操作內查詢,事件提交前判斷,包括:
  - `gain_mp` / `_allowed_mp_gain`(P-044、M-076、M-102 的上限);
  - 傷害免疫 `DAMAGE_IMMUNITY`;
  - `partner_discard_guarded` / `partner_discard_prevented`;
  - `keep_under_on_discard`;
  - `mp_guard`(P-020)。
  被防止時發出 `*_prevented` 事件,不發出原本的事件。
- **替代**:只有 MP 增加有共通的替代階段(season5-mamodo-c2b):
  - `gain_mp` 先執行 `_replace_mp_gain`。戰鬥階段中(`in_battle_phase`:phase 為 `battle`;結束階段是 `end`),接受者的對手場上的 `reg.MP_GAIN_REPLACEMENT`(M-089)依魔物槽順序執行替代效果樹,`_settle_nested_choices` 處理擲硬幣子階段。
  - 成立時改成持有者增加(`by` 也改為持有者),發出 `mp_gain_replaced`,再讓新接受者的對手判斷;超過 100 次拋出 `RuntimeError`。
  - 之後才套用 P-020 與 `_allowed_mp_gain`(先決定接受者再套用限制,使用者 2026-11-27 選定)。
  - M-055 以攻擊時的待命改變那個戰術的傷害對象。其他事件類型沒有共通的替代階段。
- **擲硬幣子階段**:效果樹的 `Coin` 節點可以暫停,等改變硬幣的效果(第 47 頁);`flip_coins` 只在有可用的改變方式時才暫停。
- **ジャマー**:對手的行動前存快照,行動解決後詢問,使用時還原(見「1 個行動、ジャマー與「使えない」」)。這是事後撤銷,不是介入。

## 誘發效果的中途決策(trigger-suspend-replay)

Python 的呼叫堆疊不能存進 state,所以誘發效果要決策時,不在原地停住,而是中止整個指令,回答後重跑:

- **快照**:`engine._suspend_snapshot` 於指令開始前存 `{state, jammer, jammer_coin, events_len}`。雙方的魔書、場上與棄牌區符合任一項時才存,其他對局不存,也不錄亂數:
  - 有 `reg.SUSPENDING_CARDS` 的卡;
  - 有 2 種以上 `reg.orderable_cards()` 的卡(可能要問順序)。
  快照先以 `pickle` 存成位元組,真的中止時才由 `_load_snapshot` 還原成物件:NPC 試算時每個指令都存,幾乎都用不到,`deepcopy` 會使思考時間變成約 2 倍。
- **順序決策**:`_ask_trigger_order` 直接從 `replay_answers` 取答案並驗證,不經 `_handle_choose`;既有的 `_effect_order_resolver` 只處理攻擊失敗時的效果(選項值 `attack_lost_mp`、`lose`、`counter`)。
- **中止點**:`Game._settle_nested_choices`。觸發器的 handler 執行後,`st.pending` 換成了新的物件時:
  - 重跑中有錄下的答案(`game.replay_answers`)→ 以 `_handle_choose` 套用,再檢查;
  - 沒有答案 → 拋出 `TriggerSuspended`。
  建立 pending 的地方都不用改。擲硬幣子階段的 pending 在重跑時,`Coin.run` 已結束、`_INFLIGHT` 沒有它的 token,resolver 走一般的 `resume`。
- **中止**:`_run_replayable` 捕捉例外,保留執行到一半的盤面,記錄 `game.suspended = {snapshot, command, answers, tape, published}`,回傳已產生的事件。`_submit` 由外部傳入 `batch`,中止時才拿得到。
- **回答**:`_answer_suspended` 先存一份中止時的盤面,就地還原快照(`GameState.__dict__.update`,外部持有的 `game.state` 參照照常可用),帶著 `answers + [這次的答案]` 重跑原本的指令。
  - 被拒絕(`IllegalCommand`)時,恢復中止時的盤面與事件,保留決策。
  - 重跑完成時,依原本的指令 `_record_action`(用完整的事件)。
  - 回傳 `published` 之後的事件。
- **一致性**:
  - 亂數由 `TapeRng` 錄製與回放,不存 RNG 狀態,以免 NPC 的副本知道之後的擲幣結果;
  - `game.events` 截回快照時的長度再重新附加,序號與內容不變;
  - 重跑後答案或錄下的亂數沒用完,就拋出 `RuntimeError`,不默默繼續。
- **物件換新**:回答後 `GameState` 底下的物件(魔物槽等)換成快照的副本,和干擾還原(`_restore_effect_state`)一樣。測試持有舊的魔物槽要以 UID 重新查找。
- **副本**:
  - `npc/settle.clone` 與 `determinize.build` 一併複製 `suspended`;determinize 對快照套用同一份對手魔書替換。
  - 保護的後果預告在副本上直接 `_handle_choose`,遇到 `TriggerSuspended` 時看停下之前的事件,保護的魔物已經離場就算數,否則視為無法判定。
- 金手指在中止期間被拒絕(`local-test-mode`「效果解決途中不能使用金手指」)。

## 事件卡的干擾與場上卡被棄掉的偵測(ex096-field-discard-jammer)

- **偵測 `field_discard`**:`_queue_action_jammer` 在行動開始時記下 `game.events` 的位置(`field_events`);`_offer_jammer_if_ready` 在對手的選擇都完成、第一次可以詢問時,以 `field_discards(events, player)` 判斷持有者場上的卡是否被棄掉,記成 offer 的 `discarded`,並在 `ons` 加上 `field_discard`。
  - 一筆算 1 張:`slot`(`mamodo_discarded`,一疊算 1 張)、`partner`(含隨魔物離場的 `attached`)、`field`(獨立卡區)、`layers`(疊放上層單獨離場,`card_discarded` zone `mamodo`;同一隻魔物在這次行動中分離的上層合起來 1 張,E-057 分離多張也是)。
  - 不算:reason 在 `FIELD_DISCARD_DAMAGE_REASONS`(目前只有 `damage`,傷害流程與 S-031 的「捨て札になる」都用它)的,以及隨傷害入墓的魔物離場的搭檔;zone `book`(魔本破壊)。
  - `mp_reduced` 仍以行動 handler 結束時的 batch 判斷(既有行為)。
  - 有快照時一律排定詢問(`ons` 可能為空,等 `field_discard` 的判斷),沒有可用的干擾就清掉。
- **魔書中的事件卡干擾**:`_jammer_holders(..., offer)` 在場上的之後列出 `_book_jammer_holders`:可使用的頁為翻開的頁,以及 `spell_any_page` 待命允許的頁(P-037 / Ex-037);以 `event_use_block`(從 `_use_book_card` 抽出,一般使用共用)判斷條件,費用為 `event_cost`(含待命的增減),spec 的 `zone` 為 `"book"`、附 `page` / `any_page`。戰鬥中不列出。field_discard 有 2 張以上時,以 `_keep_options_on`(把 `game.state` 暫時換成 offer 的快照)檢查有合法的留下選項才列出。一般的 `use_book_card` 對 `reg.JAMMER` 中的事件卡回 `event.jammer_only`。
- **使用**(`_event_jammer_use`):對手可能以 `on="event"` 的干擾回應時,先以目前(還原前)狀態加上 Ex-096 的費用、張數與任意頁待命的消耗做連鎖快照;還原到對手行動之前,再支付費用、計入張數、消耗待命,發 `book_card_used` 與 `effect_negated`,記錄對手被無效的效果。2 張以上時設 `pick_field_card_to_keep` 決策(`ex096_keep_options`),選完以 `_discard_rest` 依原本的方式(整隻 `whole=True`、搭檔、獨立卡區、上層依原順序再分離)由 Ex-096 棄掉其餘的卡(`reason="effect"`、`source`)。
- **連鎖**:連鎖的 offer 帶 `field_keep`(Ex-096 剛解決的基準狀態、`discarded`)。M-032 / P-046 照一般路徑還原到連鎖快照;M-090 走擲幣路徑。Ex-034 付得起時 `_redo_field_keep`:還原到基準狀態,在那之上棄掉 Ex-034、支付 +3,重新詢問留下的卡(重新解決不再詢問干擾);付不起時照 `_redo_event` 還原到連鎖快照、MP 變 0。NPC 的 `determinize` 對 `field_keep` 的基準狀態一併替換對手魔書。

## 行為決定與理由

### 同時誘發的順序

**相關規格:** `game-engine` › 需求「同時誘發的順序」

**決定:** 同一件事使 2 種以上卡號的效果誘發時,由回合玩家逐一選下一個要解決的卡號;只剩一種卡號時不詢問。「同一件事」包含魔物入墓時場上卡片的效果與入墓的卡自己的效果。

**理由:** 規則書第 45 頁「効果の競合」以「解決する順番によって結果が変わる」為條件,第 47 頁 Q&A 沒有這個條件,同時發生就由回合玩家決定。同卡號的效果相同,視為順序不影響結果,不詢問;卡號不同就問,不逐卡判斷結果會不會不同(所以只排定結束階段處理的 M-092 也列入)。玩家看到的「入墓」是一件事,不因引擎分成幾個事件而有固定的先後。

**依據:**
- 官方規則書第 45 頁「効果の競合」、第 47 頁 Q&A
- 使用者 2026-12-19 選定

**確認狀態:** `Project Decision`

### 誘發的效果在誘發當下判斷一次

**相關規格:** `game-engine` › 需求「同時誘發的順序」「常駐效果的當下解決」

**決定:** 誘發條件與「使えない」只在事情發生當下判斷;收集到的效果之後都會解決,輪到時來源已離場或受限也一樣。解決途中新誘發的效果先解決完,再回到剩下的。

**理由:** 時點型效果本來就以該時點當下是否受限判斷(「常駐效果的「使えない」判斷時點」)。場上的卡與入墓的卡因此用同一條規則。新誘發的先解決,由第 38 頁「すぐに」推得。來源中途離場的情況,目前沒有找到會遇到的卡,也沒有查到裁定。

**依據:**
- 官方規則書第 38 頁
- 2026-12-19 explore(simultaneous-trigger-order)
- 使用者 2026-12-20 確認

**確認狀態:** `Confirmed`

### 攻擊失敗時的效果的順序

**相關規格:** `game-engine` › 需求「攻擊失敗時的效果」

**決定:** M-071、攻擊戰術「魔力勝負に負けたとき」的效果(S-185)與【カウンター】同時發生,由回合玩家逐一選順序。是否發生在魔力勝負判定當下判斷一次,之後來源離場仍解決。「魔力勝負の勝敗にかかわらず」的傷害(S-100)不參與排序。

**理由:** 三者都以同一次魔力勝負的結果為條件。S-100 的傷害是戰鬥中攻擊本身的解決,時機不同。

**依據:**
- 官方規則書第 47 頁 Q&A
- 使用者 2026-12-20 確認

**確認狀態:** `Confirmed`

### 「ダメージをあたえたとき」與入墓誘發不算同時

**相關規格:** `game-engine` › 需求「勝負後處理的佇列」「常駐效果的當下解決」

**決定:** 戰鬥傷害使魔物入墓時,入墓誘發的效果(如 P-013)在入墓當下先解決,之後才解決攻擊戰術「ダメージをあたえたとき」的效果(如 S-133),不詢問順序。

**理由:** 使用者認為兩者不算同時發生。沒有查到裁定。

**依據:**
- 使用者 2026-12-20 決定

**確認狀態:** `Project Decision`

### 常駐效果的誘發當下解決

**相關規格:** `game-engine` › 需求「常駐效果的當下解決」「誘發效果的中途決策」

**決定:** 常駐效果在指定的情況發生時當下解決,包括它的決策與擲硬幣;觸發它的效果在它解決後才繼續。P-041、M-099 原本延後到行動解決後,已改為當下解決(trigger-suspend-replay)。

**理由:** 規則書第 38 頁「指定された状況がおきれば、すぐにその効果が解決されます」;第 40 頁廢止的只是玩家主動使用的效果的介入。原本延後是因為誘發在 `game.emit` 內不能暫停,不是規則的解讀。

**依據:**
- 官方規則書第 38、40 頁
- 使用者 2026-11-27 確認

**確認狀態:** `Confirmed`

### 干擾無效時,途中誘發的效果一起還原

**相關規格:** `game-engine` › 需求「誘發效果的中途決策」 › 情境「用ジャマー無效時一起還原」

**決定:** 以干擾無效一個行動時,還原到它解決前的狀態;途中誘發而已解決的效果(P-041 的傷害、M-099 的翻頁)也一起還原。

**理由:** 規則書第 39 頁「効果が無効にされると、効果が解決される前の状態にもどります」。「解決される前の状態」指整個盤面,沒有規則或裁定說要保留誘發效果的結果。另一種讀法是:誘發的效果本身不能被干擾,所以只還原被無效效果自己的結果。atwiki「わかりにくいルール」只提到回翻會「巻き戻す」,沒有說明途中誘發的效果。

**依據:**
- 官方規則書第 39 頁
- atwiki pages/2078「ジャマー」
- 使用者 2026-11-28 選定

**確認狀態:** `Project Decision`

### P-048 在產生棄牌的動作時判斷

**相關規格:** `game-engine` › 需求「不能棄掉自己的魔物」「結束階段的石版魔物回復」;`card-effects` › 需求「P-048 作用中不能使用的排定棄牌卡」

**決定:** P-048「相手は、相手自身の場の魔物を捨て札にできない」擋的是產生棄牌的動作:立即棄牌的(費用、效果、1 個行動、W 魔物放出、石版回復的捨棄)當下擋下;排定之後才棄牌的(Ex-021、E-042 的結束階段待命,M-047 放出時排定的定時離場)在使用 / 放出時擋下,整張不能使用或放出;已排定的棄牌照常執行,之後才出場的 P-048 不擋。E-042 只在會選到自己的魔物(自己場上 2 體以上)時擋,擋下時整張不能用,不是只跳過自己的部分。

**理由:** 和「不能自己讓場上變成 0 體」的判斷時點一致(使用時判斷,已排定的照效果文執行)。照字面,石版回復的「捨て札にできます」與 P-048 的「捨て札にできない」是同一個動作;規則頁的「魔物消失處理」明寫「他のカードの効果にかかわらず」,石版回復沒有這句。M-047 的「(『捨て札にならない』ときにも捨て札にする)」只涵蓋「捨て札にならない」,但定時離場不是在 P-048 出場後才被擋,而是 P-048 在場時就不能放出 M-047。E-042 的「選ぶ → 捨て札にする」是一個整體,和 Ex-021 的「両方を使う」同類,只擋一半等於部分使用。原本的解讀「P-048 不擋卡片規則的強制離場」(`Inferred`)與結束階段才跳過的實作因此改寫。

**依據:**
- atwiki pages/94「石版状態の魔物の回復」「魔物消失処理」
- 使用者 2026-11-29 決定標準(擋排定、不擋已排定的棄牌)與 E-042 整張不能用(p048-schedule-check)

**確認狀態:** `Confirmed`

### 事件卡干擾的使用範圍與偵測時點(Ex-096)

**相關規格:** `game-engine` › 需求「ジャマー的使用時機與對應動作」 › 情境「選擇完成後才詢問」「排定的棄牌不詢問」「事件卡的ジャマー不能主動使用」「事件卡的ジャマー受事件卡的限制」

**決定:** 帶干擾圖示的事件卡從持有者魔書可使用的頁(翻開的頁、P-037 / Ex-037 待命允許的頁)提供,使用時符合一般事件卡的條件並計入張數,不能主動使用。「自己場上的卡被棄掉」在對手的行動(含選擇)結束後以這次行動的事件判斷,只算當下實際棄掉的;排定之後才執行的棄牌不詢問。對手的行動範圍同 M-065(事件卡、魔物效果、搭檔效果、非戰鬥戰術)。

**理由:** Ex-096 是事件卡,使用它就是使用事件卡;任意頁依 P-037「イベントカード1枚を使うことができる」字面。干擾回應的是「相手が直前に使った」效果,排定的棄牌在結束階段執行,不是剛完成的行動(和 M-065 只看實際減少一致)。有選擇的行動(M-087)要等選擇完成才知道棄掉了什麼。

**依據:**
- Ex-096 日文效果文;atwiki Ex-096 卡頁(pages/412)
- 使用者 2026-11-29 確認(Q1 只算立即的棄牌、可從任意頁使用)

**確認狀態:** `Confirmed`(對手行動的範圍沿用 M-065:`Inferred`)

## W 魔物(season5-w-mamodo-rules)

- 規則出處:官方規則書第 36 頁「W魔物カード」;atwiki pages/2078(W→W 替換時不對應的搭檔棄掉、不繼承效果)。
- **名稱**:W 魔物的 `family()` 是兩個名稱以「＆」相連的合併字串(card-data「W魔物的標記」)。
  - `primitives.names_of` 拆成集合,`families(game, slot)` 是場上魔物的名稱集合,`shares_name` 判斷兩個名稱有沒有交集。
  - 記錄名稱的地方(`data["mamodo"]` 等)照舊記 `family()`,比對端一律展開。
  - 非 W 魔物的名稱不含「＆」,行為不變。各呼叫處的分類記在 archive 的 tasks。
- **放出**:`w_base` 找底(`families` 與 `w_names` 有交集的自己場上魔物;0 隻 `no_base`,2 隻以上 `same_name`),`w_place_block` 再檢查 P-048(`own_discard_blocked`)。場上已滿不擋,因為底會被棄掉。
  - `place_w_mamodo`:先取下對應的搭檔,以 `_discard_slot(..., whole=True)` 整疊棄掉底(規則處理;`ON_DISCARD` 照常,M-092 會誘發),W 魔物放到新的槽(新 UID,沿用底的欄位與位置),再裝回搭檔。不對應的搭檔隨底入墓。`card_played` 事件帶 `w_base`。
  - 從翻開的頁(`_play_card`)、E-012 等從魔書(`DeployableMamodoInOwnBook` / `DeployMamodoFromBook`)、Ex-094 等從棄牌區(`DeployMamodoFromDiscard`)放出都走這裡;選項規格中 W 魔物要有底(`w_place_block`),場上已滿也列出(E-012 的 `DeployableMamodoInOwnBook`、Ex-094 的 `MamodoDiscardedThisTurn`;後者原本漏了,fix-ex094-w-mamodo 修正)。
- **不繼承**:新的槽沒有負傷、石版状態;綁在底的 UID 上的持續效果與限制自然不適用。
- **疊放在 W 魔物上**(fix-w-mamodo-stack-anim):4 條疊放路徑(`_play_card`、`StackFromBookOnto`、`DeployMamodoFromBook`、`DeployMamodoFromDiscard`)共用 `primitives.stack_card`。疊上卡、發出 `card_played` 後,原本的最上層是 W 魔物而搭檔不對應新的 `families` 時,以 `discard_attached_partner(reason="w_stack")` 棄掉,再執行 `run_on_play`。
  - 只在原本的最上層是 W 魔物時判斷;其他疊放名稱不變,以效果裝上的不對應搭檔不受影響。
  - 依據:atwiki pages/132「W魔物カード」Q4,使用者 2026-11-30 決定修正(`Confirmed`)。這是規則處理,不檢查「不會被棄掉」的效果,同放出 W 魔物時棄掉不對應的搭檔(`Inferred`)。
  - 疊放後放出 W 魔物另一個名稱的魔物、之後又移除最上層時,沒有規則依據,不處理。
- **以哪一方行動**:`primitives.acting_names(game, battle, slot)`。W 魔物以戰術攻防時只有那張戰術所屬的一方,魔物效果的攻防兩方都算。`AttackStart.spell_of` / `by` 本來就看戰術的所屬;以攻防魔物本身判斷的 `OwnAttackBy`(P-003 / P-004)、`TotalPowerWhenBattlingWith`(Ex-036)改用它。

## 需求拆分(spec-long-requirements)

需求內文超過 500 字會讓 `openspec validate --specs --strict` 失敗,2026-12-05 拆分如下,行為不變:「ジャマー的使用時機與對應動作」→「事件卡的干擾」(Ex-096)。原需求保留名稱與全部 scenario,移出的規則成為子需求,原處以「見「…」」指引;部分原 scenario 驗證的是子需求的規則,因 OpenSpec 的 MODIFIED 不能移走 scenario 而留在原需求,之後改到這些規則時再搬到子需求。

## 搭檔清單與可裝張數(season6-two-partners)

- `MamodoSlot.partners: list[PartnerCard]`(`card`、`owner`),依裝上的順序。`src/` 一律用清單(`partners`、`partner_cards`、`partner_of(card)`);`partner` / `partner_owner` 屬性只給測試建立局面,`tests/test_two_partners.py` 掃描 `src/` 確保沒有用到,避免某處只看第 1 張。
- 可裝張數:`registry.MAX_PARTNERS`(`reg.max_partners(number, n)`,預設 1,M-131 為 2),看最上層的卡;`engine.partner_limit` / `has_partner_room` 取代「沒有搭檔」的判斷(`partner_targets`、效果的裝上)。上限是規則文字,不受「使えない」影響。
- 用到搭檔的地方分三類:全部(離場一起棄、保護與限制、場上卡清單、常駐效果、NPC 評估)逐張處理;選一張(「パートナー1枚を選ぶ」、E-027)以 (魔物槽, 卡號) 為選項;指定一張(`use_field_ability` / `use_action_effect` 的 `card`、Ex-054 綁定的那張 `PARTNER_LOCKED`、PR-014 的 `partner_guard`)以卡號比對。同一隻魔物的兩張不會同名,所以 (魔物槽, 卡號) 可唯一指出一張。
- 選項值:`primitives.partner_value` 在只裝 1 張時為魔物槽 UID(既有的寫法),2 張時為 `"{uid}:{卡號}"`;場上卡的選項(`field_partner_value`)為 `"{玩家}:partner:{uid}"`,2 張時加 `":{卡號}"`。`chosen_partner` 解回 (slot, 卡號)。
- 指令:`command_partner` 取 `card`;只有 1 張時可省略,2 張而沒有指定時拒絕(`<prefix>.partner_ambiguous`),不自動挑第一張。
- W 放出的保留選擇:`w_keep_choice_needed` 在對應的搭檔超過 W 魔物的上限時,以決策 `pick_partner_to_keep`(`reg.CHOICE_RESOLVERS`)由持有者選,選完以 `keep_partner` 重新執行 `_play_card`。E-027 的同名決策走效果樹(有 CHOICE_KEY),不衝突。以效果放出 W 魔物(`DeployMamodoFromBook` / `DeployMamodoFromDiscard`)時走效果樹的 `PLACE_W`(`Choose(WKeepPartnerOptions)` 再 `PlaceWMamodo`),同一個決策種類。疊放後對應的搭檔超過上限,目前的卡池不會發生,沒有實作選擇,出現這種卡時再處理。
- 費用棄掉的還原(`_discard_return`)與ジャマー的快照都記整個清單。

## 多魔物戰術、戰術卡自身的次數與兩用戰術(season6-joint-spells)

- **所屬與使用者**:`CardDef.joint_mamodo`;`primitives.spell_names` 對多魔物戰術回傳全部名稱,是「〇〇の術」判定的單點。使用者判定 `_spell_usable_by` 以 `spell_names & families(slot)` 有交集判斷;直接比對戰術 `related_mamodo` 的地方(M-037 任意頁、PR-010、PR-004 的 `NamedSpellPowerBonus`、Ex-056 / Ex-057 / M-029 的戰術相容)都改用 `spell_names`。搭檔與魔物的 `related_mamodo` 比對不受影響。`acting_names` 取戰術所屬與 W 魔物名稱的交集。
- **次數**:`spell_use_limit` 取場上卡給的上限(`SPELL_USE_LIMIT`,M-024)與卡片自身的上限(`SPELL_SELF_USE_LIMIT`,`reg.spell_self_use_limit`)的最大值,每次宣告時以當時的場面計算。自身上限是規則文字,不受「使えない」影響;S-210 / S-216 之後共用。
- **兩用戰術**:`reg.spell_dual_mode` 把非戰鬥用法登記進 `SPELL_NONBATTLE` 並加入 `SPELL_DUAL_MODE`;`engine.nonbattle_usable(card)` 取代 `effect_icon == "nonbattle"` 的判斷(非戰鬥使用、NPC 候選)。非戰鬥使用時記在 `spell_page_uses`(與攻擊共用次數,jammer 還原以 `spell_page` 減回),也照樣加進 `used_nonbattle_pages`(只作紀錄,兩用戰術的可否不看它)。時機沿用 A 的非戰鬥戰術只能在自己回合的檢查。
- **攻擊每回合 1 次**:`reg.attack_once_per_turn` / `ATTACK_ONCE_PER_TURN`;`PlayerState.attacked_spell_pages` 在攻擊準備(`_prepare_spell_attack`)時記錄、回合結束清空,宣告時 `attack_used_this_turn` 檢查(`spell.attack_used`)。
- **限頁的下一場戰鬥加成**:待命 `spell_page_boost`(`data.spell_page`、`power`、`damage`、`name`),`BATTLE_START_STANDBYS` 中只在戰術攻擊且 `attack_page` 相同時套用(與 PR-006 共用 `_apply_attack_spell_boost`)。頁碼不用 `page` 鍵,因為 `page` 在快照的公開欄位白名單中,選的頁可能尚未翻開。

## 一隻魔物的多個魔物效果攻擊(season6-granted-abilities)

- **清單**:`mamodo_attack_specs` 回傳全部;賦予的 `granted_attack` 依來源卡號各取第一筆(同一張卡是同一效果、不疊加,不同卡的是不同效果,M-114 FAQ Q2 / Q3)。對象以 `data["mamodo"]`(家族)或 `data["stone_tablet"]`(石版魔物,`is_stone_tablet` 以最上層的卡判斷)比對,都以當下的場面判斷;費用 `data["mp_cost"]`(預設 0)。
- **指令**:`declare_attack` 的選填 `ability`;省略且有兩個以上時 `attack.ability_required`,不在清單中時 `attack.no_mamodo_attack`。`battle_in`、`interrupted_attack` 記下 `ability`,戰鬥準備再驗證同一個;NPC 的重新宣告帶回它。Ex-061 的再用仍以魔物計,套用在所選的效果上。
- **快照**:魔物槽的 `mamodo_attacks` 清單取代 `mamodo_attack` / `mamodo_attack_used`(每項的 `used` 為原本的原因代碼),不留舊欄位以免兩處不一致。

## 戰鬥中的效果傷害與攻擊失敗時的效果(season6-spells-advanced)

- **`battle_effect`**:戰鬥中由效果造成、不是攻擊也不是反擊的傷害(S-185 對自己的フェイン、S-191 對自己的魔書)。`_finish_damage` 與 `battle_counter` 同樣走 `_finish_battle_damage`,但那裡只對 `battle_attack` 排入 `on_damage`、`on_protected`、`on_defense_damaged`,保護者入墓、P-027、S-079、M-031 的免疫也只看攻擊(與反擊),所以處理完只推進勝負後的處理。節點以 `tree._battle_effect_damage` 共用。
- **`on_lose`**(攻擊戰術):防禦方獲勝、攻擊沒被無效時解決。與 M-071、【カウンター】同時發生時,依規則書第 47 頁由回合玩家選順序(見「勝負後處理的佇列」)。使用者先選了固定先處理反擊,後改為照規則書詢問(2026-12-06);M-071 於 attack-lost-effect-order 納入。
- **S-181 是【カウンター】**:效果文以自家規則補上【カウンター】(card-data「自家規則的卡片資料覆寫」),`counter=True`。防禦方的 `on_effects_end` 是同步的、不能停下等保護選擇,所以無效在那裡處理並記下 `damage_attacker`,對攻擊魔物的傷害由 `on_counter` 的 `CounterDamageAttackingMamodo`(`battle_counter`,M-031 依防禦方合計魔力判斷免疫)。曾另設 `on_defense_win`,後又讓 `on_counter` 不限【カウンター】;使用者認為不該多一個概念,改為補效果文(2026-12-06)。
- **整場遊戲的待命**:`data["expires"] == "game"` 的待命不在回合結束時清除(PR-023 / PR-024 的 `thunder_book_flip`)。觸發點在 `_apply_damage_item` 的魔書分支,實際翻頁且沒有因此敗北之後(`_thunder_book_flip`):傷害來源是「雷」屬性的戰術卡時,消耗擁有者為受方對手的全部這種待命,各以 `turn_pages` 翻 `leaves` 張。
- **`protect_discard_battle`**:S-218 正面時的持續效果(DUR_BATTLE,`data["spell"]`);`_maybe_discard_protector` 在保護這張戰術的傷害時,不論是否受到傷害都棄掉保護者。
- **第 2 次費用 0**:`reg.second_use_free` / `SECOND_USE_FREE`;`_spell_cost_items` 最後在同頁本回合已用 1 次時加 `cost_zero` 明細(與 S-159 同為最終費用)。
- **對魔物的反擊傷害不看傷害量**:`counter_damage_attacking_mamodo`(S-157、S-219)只要攻擊用的魔物在場就造成傷害,不經 `counter_damage_amount`。魔物受到傷害與傷害量無關,傷害欄與加值只影響魔書。原本(season5-mamodo-c2a)沿用魔書反擊的「合計為 0 就不造成傷害」,對魔物沒有意義,這次移除(使用者確認,2026-12-06)。

## 勝負後處理的佇列(battle-resolution-queue)

- **佇列**:`battle.data["steps"]`,每一步是純資料的 dict(`{"step": ...}`),快照與重跑照常可用。`_resolve_showdown` 依勝負排入(`_start_battle_steps`),`_next_battle_step` 取出最前面一步執行,佇列空了才 `_end_battle`。
  - 攻擊方獲勝(含 S-100):`on_win`(有登記時)、`attack_damage`(`no_book_damage` 或 `reg.on_win_handles_damage` 時沒有)。`attack_damage` 是原本的預設分支:負傷代替(`_injure_instead_of_damage`)或 `attack_book_damage`。
  - 攻擊失敗時的 M-071 為步驟 `attack_lost_mp`,記下卡號、MP 數與持有者,來源離場後仍可執行。S-100 輸了勝負時它排在 `on_win` / `attack_damage` 之前,不詢問。
  - 防禦方獲勝:一個步驟 `attack_lost`,內含同時發生的效果(固定順序為 `attack_lost_mp`、`on_lose`(攻擊沒被無效時)、`counter`(`_has_counter`:【カウンター】且防禦沒被無效))與 `showdown` 事件(`cause`)。`_next_attack_lost_effect` 在剩 2 個以上時建立 `effect_order`(選項值 `attack_lost_mp`、`lose`、`counter`,`info.cause` 為 `showdown`),`_effect_order_resolver` 把選中的排到最前面、其餘留在 `attack_lost`;剩 1 個時直接執行。`counter` 執行 `on_counter`,沒有時為 `counter_book_damage`。
  - 步驟帶 `announce` 時解決前先發 `trigger_resolving`:M-071 一律帶,`on_lose` 與 `counter` 只在詢問過順序時帶(只有一個時是戰術平常的解決,不多停一格)。
  - M-071 不以 `reg.trigger` 登記:【カウンター】與 `on_lose` 含傷害與保護,要在多次指令之間接續,不能放進 `emit` 的同步解決;三者要排順序就得在同一個佇列。
  - 戰鬥傷害處理完(`_finish_battle_damage`,三種原因都是):`battle_attack` 時把 `on_protected`(被保護過)、`on_damage`(有造成傷害)、`on_defense_damaged`(有造成傷害、防禦戰術帶它且沒被無效)依此順序排到佇列最前面,步驟記下 `source` / `player` / `amount`;之後 `_battle_step_done`。
- **一步完成的訊號只有兩種**:效果樹完成(rider 掛鉤以 `run_effect(..., done="battle_step_done")` 執行,effect-tree「效果樹的完成回呼」),或交出去的戰鬥傷害處理完(`_finish_battle_damage`)。引擎的傷害函式(`attack_book_damage`、`_injure_instead_of_damage`、`counter_book_damage`、`counter_damage_attacking_mamodo`)回傳是否開始了傷害;沒有開始(傷害 0、沒有對象)時由呼叫端直接 `_battle_step_done`。
- **`_end_battle`** 只負責收尾,是結束戰鬥的唯一入口:遊戲已結束或戰鬥已不在時不做事(不重複結束、不在敗北後執行「バトル後」的效果)。
- **`on_damage` 等的結束時機**:原本 `_finish_battle_damage` 執行 `on_damage` 後不看等待中的決定就結束戰鬥,S-039 / S-078 / S-206 的選擇與 S-004 / S-014 / S-037 的擲幣在 `battle_ended` 之後才進行;改為佇列的一步後,效果解決完才結束戰鬥(規則書第 47 頁,使用者同意,2026-12-12)。
- **經過**:season6-spells-advanced 先以 `deferred_effect`(延到 `_end_battle` 開頭)處理 S-185 與【カウンター】的順序,並以 `_run_on_lose` 的保險(`lose_open`)補「效果樹沒走到出口」的情況;保險只涵蓋同步返回,`on_win` / `on_counter` 也沒有。battle-resolution-queue explore(2026-12-12)時使用者決定改成佇列加效果樹的完成回呼,兩者都移除。

## 放出條件與費用 0 的事件卡(season6-mamodo-a)

- **放出條件**:`reg.play_requires_mamodo(number, count)`(M-126)由 `deploy_requirement_unmet(game, player, number, extra)` 判斷,以 `active_slots` 計數。所有放出魔物的路徑共用:`play_block`(指令、快照與 E-044)、`DeployableMamodoInOwnBook`(從魔書放出的效果)、棄牌區的兩個選項規格、`_mamodo_gone_processing`(結束階段的強制放出)、`play_mamodo_from_book`(防禦性)。新增放出魔物的路徑時也要接上。
  - `extra` 只給 Ex-046 判斷「放出第 1 隻後有沒有第 2 隻可放」;W 魔物放出時棄掉底下的魔物,數量不變,所以第 1 隻是 W 魔物時不加。
- **第 1 頁**:`deck.first_page_blocked(card)` 由登記推導(放出條件、疊放、W 魔物),`validate_deck` 與 `/api/meta` 的 `first_page_blocked` 共用;前端只比對清單。疊放與 W 魔物原本沒有檢查,使用者同意一起修(2026-12-20)。
- **費用 0 的事件卡**(M-110):`event_use_block` 算出最終費用(`event_cost`,含 M-111 → M-101 → M-098)後判斷,一般使用、任意頁使用與事件卡的干擾(Ex-096)都經過這裡。
- `reg.opponent_event_cost(..., own_battle_phase=True)`(M-111)只在持有者的戰鬥階段計入。

## 「〇〇効果を使えない」與常駐效果的使用條件(season6-mamodo-b)

- **使用條件**:`reg.in_play_when(number, fn)` 登記常駐效果自己的「この効果は…のとき使える」,由 `_field_cards` 檢查;以 `_field_cards` 查詢的登記表自動適用。不經過它的常駐效果(觸發器、開始階段等)要用時另外接。
- **效果類別**:`reg.EFFECT_LOCK` 記錄卡號擋哪一類(`reduce_mp` / `turn_book` / `turn_back`)。一個效果含哪幾類由 `tree.restricted_parts(effect_id)` 從節點推導(`_restricted_part`),不逐卡列清單。新增會減對手 MP、翻對手魔書或回翻自己魔書的節點時要歸類,`test_all_nodes_classified` 會抓漏。
- **兩層**:
  - 使用時由 `locked_effect_category` 判斷,接在 `event_use_block`、`ability_block`、非戰鬥戰術的使用檢查與 `_collect_triggers`。`Choose(EffectOptions)` 裡的不算,由選項條件 `EffectUsable` 逐項排除。
  - 解決時由原語 `effect_locked` 擋下並發出 `effect_blocked`(`turn_pages`、`turn_back_pages`、`reduce_opponent_mp`、MJ-006 的反減)。
- **待命**:`turn_pages(..., standby=True)` 表示已使用的效果在解決,不再受 M-116 限制。攻防戰術排定的待命在排定時判斷,S-153 把結果存在待命的 `turn_lock`,觸發時以 ctx 的 `standby_turn_lock` 傳入。
- **從魔書放出**(M-120):`deploy_from_book_blocked(game, ctx)` 使各「從自己魔書放出」的選項規格回傳空清單,沒有對象的卡自然不符使用條件。新增這類選項規格時也要接上;`ctx["as_opponent"]`(對手的效果使他放出)不擋。
