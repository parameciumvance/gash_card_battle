# Tasks

## 1. 依規格的測試(先失敗)

- [x] 1.1 新增 `tests/test_ex077_umagon_jammer.py`:
  - Ex-077 只能由 S-086 疊放(從當前頁放出被拒絕);1 個行動棄掉留下ウマゴン。
  - 干擾:對手事件卡使 MP 減少後詢問(`jammer_negate`,選項含 skip),使用後 MP = 還原值 − 1、對手的費用照付;不使用維持;減少到 0 不詢問;同回合第二次不詢問;戰鬥中不詢問;被「不能使用魔物的效果」擋下時不詢問;對手可以 M-026 連鎖。
  - S-086:魔書有 M-046 與 Ex-077 時兩者都是選項、由使用者選;只有 Ex-077 時可用並疊上;非法選擇被拒絕(`choose.invalid`)且保留決策。

  驗證:修改程式前執行,記錄失敗的測試。
  結果:11 個中 9 個失敗;通過的 2 個是「減到 0 不詢問」「魔物效果被擋下不詢問」(修改前本來就不會詢問的對照)。戰鬥中不詢問沿用框架既有的 `in_battle=False` 與 M-065 的測試,沒有另寫。

## 2. 引擎

- [x] 2.1 `OwnBookCopiesNamed` / `CanStackFromBookNamed`,S-086 改用(design 2)。驗證:1.1 的 S-086 測試與既有 S-086 / Ex-083 / 疊放測試通過。
- [x] 2.2 Ex-077 的登記(design 1),從 `data/pending_cards.json` 移除 Ex-077,更新 `tests/test_season5_cards.py`(IMPLEMENTED、未開放卡房間測試只留 Ex-096)。驗證:1.1 的 Ex-077 測試通過。

## 3. 驗證

- [x] 3.1 `python -m pytest tests -m "not slow and not browser" -q` 全部通過;grep 斷言干擾對話框、M-065 / M-046 的瀏覽器測試並執行(`test_jammer_tag_ui.py` 等)。
  結果:快速組 2622 passed / 15 skipped;瀏覽器 `test_card_flavor_identity_ui`、`test_season4_e052_ui`、`test_jammer_tag_ui`、`test_pool_filters_ui`、`test_builder_card_info_ui`、`test_season4_stone_tablets_ui`、`test_pending_preview_ui`、`test_level3_ui`、`test_pool_tags_ui` 125 passed。

## 4. Reconciliation(docs/specification-guide.md §13)

- [x] 4.1 同步 delta spec 回主 spec(`card-effects`)。
- [x] 4.2 更新 `openspec/specs/card-effects/design.md`:Ex-077 的解讀(`Inferred`)、S-086 依卡名;「Ex-096 延後」一項改為只剩 Ex-096。
- [x] 4.3 更新 `openspec/capability-map.md` 的 card-effects 涵蓋範圍(加 Ex-077)。

## Workflow follow-up

- 歸檔:`openspec archive ex077-umagon-jammer -y`,提交(不含 todo.md),等使用者指示合併回 `dev`。
