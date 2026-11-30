# Design

依日文效果文;解讀已在 explore 時與使用者確認(2026-11-26),沒有明說的部分標 `Inferred`,寫進 `card-effects/design.md`「行為決定與理由」。

## M-088 ウォンレイ《攻守一体》

- **攻擊紀錄**:玩家狀態新增 `attacked_slots_by_turn: dict[int, list[int]]`。
  - 在戰鬥開始、`attacks_this_turn` 累加的地方,記下攻擊用的魔物槽 UID。戰術攻擊與魔物效果攻擊都記。
  - 只保留本回合與前兩回合,與 `spell_attrs_by_turn` 同樣修剪。
  - 攻擊被 M-065 等還原到行動之前時,紀錄隨狀態一起還原,不算攻擊過。
- **「直前の自分のターン」**:目前回合之前、最近一次自己的回合。
  - 在自己的回合使用:前兩回合(`turn_no - 2`)。
  - 在對手的回合使用:前一回合(`turn_no - 1`)。
  - 用同一個槽 UID 判定「この魔物」。離場後再放出是另一隻;疊放、變身不換 UID。
- **效果**:比照 PR-001 的 `spell_free` 待命,新增兩個欄位:
  - `side="defense"`:只在宣告防禦戰術時適用;攻防兩用的戰術拿來防禦也算(卡頁解說)。
  - 沒有費用上限(`max_cost=None`)。
  - 「この魔物の術」依宣告使用時 M-088 的名稱(ウォンレイ),同 PR-001。
- **使用時機**:依「できる」,在宣告符合條件的防禦戰術時詢問(同 PR-001 的 `_ask_spell_free`)。
  - 不使用時,待命保留到回合結束。
  - 付不起原價時直接使用,同 PR-001。
  - 「このターン中に1回」:用掉就移除待命。
- 費用 0 不包含追加費用,同 PR-001。

## M-091 ガッシュ・ベル

- **前半**:`reg.rule_spell_compat("M-091", check=CanUseSpellNamed(mamodo="ゼオン", name="ザケル"))`,同 M-029。
- **後半**:《秘められし力》,MP 2,非戰鬥時機。
  - 排定「下一場戰鬥」的待命 `no_protect_spell`,`data["mamodo"]` 為使用時這隻魔物的名稱(同 M-054 的 `own_slot`)。
  - `BATTLE_START_STANDBYS` 加一列,條件是 `a.spell_of(mamodo)`;套用與 S-060 的 `DisableProtection` 相同,禁止防禦方保護。
- 依使用者決定,「この魔物の術」照既有解讀(spell-ownership-literal),只指ガッシュ・ベル的戰術,ゼオン的ザケル不算。
  - 卡頁解說的搭配(ゼオンのザケル + 封住保護)因此不成立,記進 design.md。
- **「攻撃のダメージ」**:防禦方在戰鬥中受到的傷害只有攻擊的傷害,反擊傷害由攻擊方承受。所以「防禦方本場戰鬥不能保護」與效果文等價,沿用 S-060 的做法。魔物效果攻擊不適用。

## M-095 スギナ《植物操作》

- 戰鬥圖示,MP 1。
- 使用時由使用者分兩次選(「次の効果の1つを使う」之後每一項又是「1ふやすか1へらす」):
  - 先選「自分 / 相手」,再選「+1 / −1」;
  - 決策種類都沿用既有的 `pick_effect`(`EffectOptions`);
  - 新的選項標籤補進前端。
- 加一個本場戰鬥的 modifier:
  - kind 為 `attr_damage_delta`,`target_player` 為所選的一方;
  - data 為 `{"attr": "木", "amount": ±1}`,時效 `DUR_BATTLE`。
- 傷害計算時,那一方這場戰鬥的戰術是「木」屬性才加減:
  - 攻擊方的攻擊傷害,`_attack_damage_amount` 的合計(加在上限之前,結果不低於 0);
  - 防禦方的反擊傷害,`counter_book_damage` 與 S-157 的反擊傷害(共用 `counter_damage_amount`)。目前沒有「木」屬性的反擊戰術。
- 「術1つ」:一場戰鬥中一方只有一張戰術,所以就是那一張。
  - 那一方沒有使用「木」屬性的戰術時沒有效果。
  - 選項照字面四個都提供。
- 沒有傷害的防禦戰術 +1:效果文是「ダメージを1ふやす」,沒有傷害的術不造成傷害,不改變。`Inferred`

## M-107 レイラ《パートナーの絆》

- MP 1,非戰鬥時機。
- 加一個雙方的限制旗標:`PARTNER_NO_DISCARD`,時效 `DUR_TURN`,`target_player` 為雙方各一筆、`owner` 為使用者。
  - 這不是「使えない」類的限制,不屬於 E-036 可移除的分類。
- 擋下的地方:
  - **選來棄掉的對象**:`partner_discard_guarded`(M-049 的判斷)也回傳 True,所以被保護的搭檔不列入 E-030 等的選項;沒有其他對象時那張卡不能使用。
  - **效果棄搭檔**:`discard_partner`(效果樹節點都經過它),加上直接呼叫 `discard_attached_partner` 的效果路徑(`DiscardChosenFieldCard`,P-047、M-087 選到搭檔時)。被擋下時不棄,發 `partner_discard_prevented` 事件。
  - **以棄掉搭檔為代價**:
    - 搭檔的「このカードを捨て札にする→」效果(`activated mode="discard"`,zone 為 partner);
    - 搭檔干擾的棄掉自己(不提供使用);
    - P-039 的「改成正面」(不列入擲硬幣子階段的選項);
    - 以 1 個行動棄搭檔(`ACTION_DISCARD`)。
    - 這些都不能使用,錯誤碼 `ability.partner_no_discard`。
  - **S-090 回合結束時棄掉**:發生在這回合的收尾、modifier 到期之前,仍在「このターン中」,所以擋下。`Inferred`
  - **不擋**:
    - 魔物被棄掉時一起棄掉(效果文括號明寫);
    - 放回魔書(不是捨て札)。
- 使用者自己的搭檔也一樣(「自分と相手」)。

## Ex-082 レイラ(石版魔物)《微かな笑み》

- **紀錄**:玩家狀態新增 `noncommand_spell_turns: set[int]`(只保留近兩回合)。
  - 在 `_record_spell_attr` 時,戰術不是指令戰術(`is_command_spell`)就記本回合。
  - 宣告時就記,所以之後被無效也算用過(2078「無効にされていても使ったという事実は残る」)。
- **結束階段**:`reg.end_phase("Ex-082", when=UsedNonCommandSpellThisTurn(), effect=GainMp(amount=2), both_turns=True)`。
  - 原本 `_end_phase_effects` 只看回合玩家的 `END_PHASE` 卡,`both_turns` 的卡也納入非回合玩家的。
  - 項目的物件改為 `(持有者, 魔物槽)`;已解決的紀錄 key 加上回合(`end_phase:{卡}:{槽}:{回合}`),記在持有者身上。
  - 一律由回合玩家排序(規則頁「エンドフェイズ」)。
  - 解決時 `GainMp` 的對象是卡的持有者。
- 「このカードが場にある→」:被「使えない」擋下(含 Ex-049 的石版魔物限制)時不生效;石版状態的魔物不算在場上的效果,`_field_cards` 已排除。

## PR-017 ブラゴ《運命の狂詩曲》

- MP 2,非戰鬥時機。
- 使用條件:這隻魔物裝著「シェリー」(搭檔名稱完全相符),錯誤碼 `ability.condition`。只在使用時檢查。
- **效果**:加一個本回合的 modifier。
  - kind 為新的 `protect_discard_self`(和 P-012 的 `protect_discard` 分開,效果列表才能顯示那隻魔物);
  - `target_slot` 為這隻魔物;
  - `DUR_TURN`。時效依使用者決定為這回合,`Inferred`。
- **`_maybe_discard_protector` 的判定**:
  - `protect_discard_self` 比對攻擊的魔物槽,不比對家族名稱。
  - 「この魔物による攻撃」:戰術攻擊與魔物效果攻擊都算。
  - 只在 `cause == "battle_attack"` 時適用,反擊不算攻擊。
- **沒有受到傷害也棄**:PR-017 寫「『かばった』魔物は捨て札になる」,沒有 P-012 的「ダメージを受けた」(卡頁解說)。所以 S-079 的不受傷害也照樣棄掉。
  - 做法:`_handle_choose` 的保護分支,在 guard 分支也呼叫 PR-017 的判定;P-012 照舊只在受到傷害後。

## S-157 ジオ・ラ・ゼルド

- 防禦戰術、反擊,傷害 1,費用 1,+6000。
- `reg.spell_rider("S-157", counter=True, on_counter=When(AttackIsMamodoEffect(), then=CounterDamageAttackingMamodo(), otherwise=EndBattleWithoutCounter()))`。
- **`CounterDamageAttackingMamodo`**:對攻擊方攻擊用的魔物造成反擊傷害,`cause="battle_counter"`,走一般保護流程。
  - 傷害量和 `counter_book_damage` 一樣:卡的傷害 + `own_damage_bonus` + 這隻魔物の術的加值 + M-095。
  - 攻擊的魔物已離場時沒有傷害,直接結束戰鬥。
- 新的 `counter_damage_attacking_mamodo`(engine)由節點 `CounterDamageAttackingMamodo` 呼叫;條件節點 `AttackIsMamodoEffect`。
- 「魔物の効果」攻擊沿用 `is_mamodo_effect_attack`:不是戰術、也不是場上卡的攻擊。MJ-007 不算。

## 開放與測試

- `data/pending_cards.json` 移除這 7 張;`tests/test_season5_cards.py` 的開放清單同步更新。
- 新測試 `tests/test_season5_mamodo_c2a.py`:每張卡依效果文,涵蓋可選效果的用 / 不用、使用條件不成立的精確錯誤碼、選項由正確的玩家選、被擋時的行為。
- 新增 slow 的自我對戰。
- UI 測試(`tests/test_season5_mamodo_c2a_ui.py`):新選項標籤、效果列表文字(`effect.standby.spell_free.defense`、`no_protect_spell`、`attr_damage_delta`、`protect_discard_self`、`partner_no_discard`)與紀錄文字 `log.partner_discard_prevented`;錯誤碼 `ability.partner_no_discard` 補翻譯。
- 既有測試的調整:
  - `test_season5_cards.py` 的開放清單,以及拒絕未開放卡的參數(M-088 / Ex-082 → M-089 / Ex-077);
  - `test_s057_target_scope.py` 的名單加上 S-157(反擊、指定攻擊的魔物)。
