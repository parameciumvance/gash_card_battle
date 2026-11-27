# Tasks

## 1. 測試(依效果文,修正前失敗)

- [x] 1.1 `tests/test_season5_mamodo_c2a.py`:
  - **M-088**:
    - 使用條件:前一個自己的回合用這隻攻擊過,在自己的回合 / 對手的回合使用;沒攻擊過、攻擊的是別隻時拒絕(`ability.condition`)。攻擊被還原的情況靠快照還原紀錄,沒有另寫測試。
    - 防禦時詢問;用了費用 0、不用時保留、本回合 1 次;攻擊不適用;付不起原價時直接使用;魔物效果攻擊也記錄。
  - **M-091**:
    - 可用ゼオン的ザケル;
    - 下一場戰鬥ガッシュ・ベル的戰術攻擊不能保護;
    - ゼオン的ザケル攻擊仍可保護(魔物效果攻擊不適用,沿用 `spell_of` 的判斷,沒有另寫測試)。
  - **M-095**:
    - 先選自己 / 對手、再選 +1 / −1,由使用者選;自己攻擊 +1 / −1、對手攻擊 +1;
    - 非木屬性不變;不低於 0。
  - **M-107**:
    - 對手的 E-030 選不到被保護的搭檔(`event.condition`,另有沒有 M-107 的對照)、自己的效果棄自己的搭檔被擋;
    - 搭檔的捨て札效果、行動棄搭檔被拒(`ability.partner_no_discard`);P-039 不列入選項(搭檔干擾 P-046 同樣不提供,沒有另寫測試);
    - S-090 回合結束時不棄;魔物被棄掉時搭檔一起棄;下一回合恢復。
  - **Ex-082**:
    - 自己回合與對手回合用過非指令戰術時結束階段 +2;只用指令戰術、沒用戰術時不加;
    - 效果被擋時不加;雙方都成立時由回合玩家排序。
    - 被無效的戰術也算:紀錄在宣告時寫入(`_record_spell_attr`),沒有另寫無效化的整合測試。
  - **PR-017**:
    - 沒有シェリー時拒絕(`ability.condition`);
    - 保護戰術攻擊、魔物效果攻擊的魔物入墓;S-079 不受傷害也入墓;
    - 其他魔物的攻擊不適用(反擊的傷害 `cause` 不是攻擊,沿用 P-012 的判斷)。
  - **S-157**:
    - 魔物效果攻擊時傷害攻擊的魔物(可保護);
    - 戰術攻擊時沒有反擊傷害;
    - MJ-007 的攻擊、M-095 對反擊傷害的增減沒有另寫測試(MJ-007 沿用 `is_mamodo_effect_attack`;沒有「木」屬性的反擊戰術)。
  - 自我對戰(slow)。
- [x] 1.2 UI:新選項標籤與紀錄文字(`tests/test_season5_mamodo_c2a_ui.py`)。

## 2. 實作

- [x] 2.1 state:`attacked_slots_by_turn`、`noncommand_spell_turns`、`PARTNER_NO_DISCARD`;engine 在戰鬥開始與宣告戰術時記錄。
- [x] 2.2 M-088:`spell_free` 待命的 `side`、無上限;條件節點。
- [x] 2.3 M-091:`rule_spell_compat`;`no_protect_spell` 戰鬥待命列。
- [x] 2.4 M-095:`attr_damage_delta` modifier;攻擊與反擊傷害計算。
- [x] 2.5 M-107:搭檔棄掉的阻擋點與代價效果的拒絕。
- [x] 2.6 Ex-082:`end_phase(both_turns=True)`;`_end_phase_effects` 納入非回合玩家。
- [x] 2.7 PR-017:使用條件;modifier `protect_discard_self`(沒有受到傷害也入墓)。
- [x] 2.8 S-157:`AttackIsMamodoEffect`、`CounterDamageAttackingMamodo`。
- [x] 2.9 卡片登記、`pending_cards.json`、開放清單;前端選項標籤與紀錄文字(zh-TW / en / ja,zh-CN 由工具產生)。

## 3. 驗證與文件

- [x] 3.1 快速組、相關瀏覽器測試(grep 改到的前端函式與文字)、新的 slow 測試。
- [x] 3.2 `card-effects/design.md`:實作備註與行為決定(含 `Inferred` 項目);`game-engine/design.md` 結束階段的段落。
- [x] 3.3 使用者確認後歸檔。
