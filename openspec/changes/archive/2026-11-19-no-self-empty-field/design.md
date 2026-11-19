## Context

- 規則:官方規則書第 32 頁「自分自身で、自分の場の魔物がいない状態にすることはできません(効果の解決の中で一時的に魔物がいなくなるのはかまいません)」;atwiki pages/94「魔物がいなくなったとき」相同。pages/2077、2078 與相關卡頁(E-019、Ex-021、M-033、M-059、M-060、M-067)沒有更細的裁定。
- 適用範圍由使用者確認(2026-11-19,與日本玩家討論):
  - 判斷在使用效果的時點;待命效果依使用時的狀態(Ex-021 使用時場上只有 1 體不能選它;使用時 2 體、結束階段只剩它照樣棄掉)。「待命依使用時的狀態判斷」只用在這條規則,不當成通用原則。
  - 以負傷的唯一魔物保護可以(傷害來自對手的攻擊)。
  - E-019 不能棄掉唯一的魔物;以棄掉自己為代價的魔物效果在牠是唯一的魔物時不能使用;全部是石版状態不算沒有魔物。
- 引擎現況:
  - 已處理:M-062(`OwnMamodoToDiscardKeepingField`,棄掉唯一的魔物後必須放出)、石版回復(`_stone_recovery_resolver` 驗證捨棄後至少 1 體)、S-043(使用條件要求能放出)。
  - 未處理(實測場上只有它時可用,用完 0 體):E-019(`OwnMamodo(discard=True)`)、Ex-021(`OwnMamodo()`)、`reg.activated(mode="discard")` 的魔物(M-033、M-059、M-060、M-067 實測;M-064 已有「選別的魔物」條件,實際擋下;M-080《バトル乱入》)、干擾 `reg.jammer(discard_self=True)`(M-032、M-080《乱入》)、擲幣改正面 `reg.coin_set_heads`(M-034)。
  - 棄掉魔物槽時,`DETACH_KEEP_UNDER` 的疊放頂層(M-027 等)只棄頂層,下層留在場上。

## Goals / Non-Goals

**Goals:**
- 通用需求與三條魔物自棄路徑、E-019 / Ex-021 的選擇。
- 掃描測試涵蓋現有與之後的卡。

**Non-Goals:**
- W魔物以自己的魔物為代價出場(W魔物 change;出場後淨數不變)。
- PR-016(第 5 賽季未開放,「もどす → 放出」是解決途中暫時 0 體,開放時依本需求確認)。
- 「待命依使用時的狀態判斷」推廣到其他規則。

## Decisions

### D1 共用判斷

- primitives 新增 `empties_own_field(game, player, slot) -> bool`:`slot` 是自己場上唯一的魔物槽(石版状態也算),且棄掉它不會留下下層的卡(`DETACH_KEEP_UNDER` 的疊放頂層除外)。三條魔物自棄路徑與選擇節點共用。

### D2 魔物自棄

- 啟動效果:`ability_block` 在 `zone == "mamodo"` 且 `spec.mode == "discard"` 時,若 `empties_own_field` 回傳 `"last_mamodo"`(錯誤碼 `ability.last_mamodo`,四語「不能讓自己場上的魔物變成 0 體」)。順序放在 MP 之後、使用條件之前(性質同使用條件;放在時機檢查前會蓋掉「只能在戰鬥外使用」等更直接的原因)。依 `mode` 判斷,不列卡號:掃描時另外抓到 M-061《心の解放》,同樣適用。
- 干擾:候選產生處(`discard_self` 且 `zone == "mamodo"`)比照 P-048 跳過。
- 擲幣改正面:`primitives` 的候選(M-034)跳過會讓場上變 0 體的魔物。搭檔卡(P-039)不受影響。
- 只處理「棄掉這張魔物卡自己」;搭檔 / MJ12 的「このカードを捨て札にする→」不影響場上魔物。

### D3 E-019 / Ex-021

- `OwnMamodo` 加參數 `keep_field: bool`(名稱語意化):為 True 時排除 `empties_own_field` 的槽。E-019 `OwnMamodo(discard=True, keep_field=True)`;Ex-021 `OwnMamodo(keep_field=True)`,使用條件 `has_own_mamodo` 改為 `HasOptions(同一個選擇)`,沒有候選時 `event.condition`。
- Ex-021 的結束階段棄掉維持現狀(使用時已判斷,之後照常執行,交給魔物消失處理)。

### D4 掃描測試

- 比照 stone-tablet-state 的選項掃描:建立「場上只有 1 體」的盤面,列舉所有已登記的啟動效果、干擾、擲幣改正面與事件 / 非戰鬥戰術中選自己魔物棄掉的節點,確認在使用時不會讓場上變成 0 體;會暫時 0 體但同一個效果中放出的(M-062、S-043)列為允許清單並附理由。
- 「是否會棄掉」的判斷以實際執行為準:在複本上使用效果並走完決策,檢查場上魔物數,避免只檢查節點名稱而漏掉新卡。
- 干擾與擲幣改正面要特定時機才會出現,不走實際執行,改為直接檢查候選產生函式(`_jammer_holders`、`_set_heads_sources`),只看魔物卡。

### D5 前端

- 啟動效果的停用原因沿用快照的 `ability_block`。前端 `ABILITY_BLOCK_KEYS` 沒有另外對應的原因碼改為退回 `error.ability.<code>`:原本 `last_mamodo`,以及既有的 `petrified`、`own_discard_blocked`、`field_locked` 等都會顯示成空白。事件卡沿用 `condition_ok`(「不符合使用條件」)。

## Risks / Trade-offs

- [風險] 掃描用實際執行,決策分支多時組合爆炸。→ 每個決策取第一個合法選項(含 skip 時取非 skip),只看會不會讓場上變 0 體;必要時限制深度。
- [取捨] 干擾與擲幣改正面不顯示停用原因,只是不出現在詢問裡(與 P-048 相同)。
