# Tasks

## 1. 新 scenario 的測試

- [x] 1.1 design 決定 3 的 17 個新 scenario,逐一找出涵蓋的既有測試(記錄測試名稱)。
  結果:已有 6 個——從棄牌區選卡(`test_choice_ui.py::test_discard_pick`)、PR-027 的日文身分行(`test_card_flavor_identity_ui.py`)、魔物名包在連結中(`test_scrape_ja_effects.py` 的多魔物戰術尾行參數)、M-106(`test_scrape_ja_effects.py`)、MJ-001(`test_seasons.py::test_season4_cards`)、Ex-096 被 M-032 回應(`test_ex096_field_discard_jammer.py::test_m032_negates_ex096`)。部分涵蓋 2 個:`battle_in` 的觀戰視角(`test_declared_attack_page_visible_to_all_viewers` 沒檢查 `book`)、M-103 不是代表卡(只檢查ガッシュ・ベル)。沒有的 9 個:S-043 不受事件卡張數限制、負傷優先於攻擊、`lang` 與日文字型、E-001 / S-040 / M-026 的實際資料、S-001「Zaker」、level2 的 `source`、特典カード的圖示。
- [x] 1.2 沒有涵蓋的補測試(資料類放對應的 `tests/test_*.py`,介面類放對應的瀏覽器測試檔)。行為不變,補的測試應直接通過;不通過時停下來,把規格與實作的差異列給使用者決定。驗證:新測試通過。
  結果:新增 `test_in_use_reveal.py::test_spectator_sees_declared_page_but_not_book_during_battle_in`、`test_nonbattle_ui.py::test_nonbattle_not_limited_by_event_count`、`test_sound_ui.py::test_injury_outranks_attack`、`test_language_ui.py::test_switch_sets_lang_attribute_and_japanese_font`、`test_build_cards_json.py::test_real_data_conversion_examples`、`test_i18n_languages.py::test_en_card_name_from_tts_list`、`test_deck.py::test_preset_deck_records_source`、`test_pool_filters_ui.py::test_promo_tile_uses_pr_icon`,並在 `test_w_mamodo_listed_under_both_families` 加上兩個家族都不以 M-103 為代表卡。全部直接通過,規格與實作一致。

## 2. 驗證

- [x] 2.1 `openspec validate spec-long-requirements --strict` 通過。
- [x] 2.2 複製 `openspec/` 到暫存目錄、歸檔這個 change 後,`openspec validate --specs --strict` 13 份全過;每個需求內文 ≤ 500 字。
  結果:13 passed;拆過的需求最長 494 字(atwiki 對應魔物)。其他規格有 1 個剛好 500 字(card-effects「限制效果的分類」),未超過,不在範圍內。
- [x] 2.3 快速組:`python -m pytest tests -m "not slow and not browser" -q`,加上 1.2 動到的瀏覽器測試檔。
  結果:快速組 2758 passed / 15 skipped;`test_nonbattle_ui.py`、`test_sound_ui.py`、`test_language_ui.py`、`test_pool_filters_ui.py` 96 passed。

## 3. Reconciliation(docs/specification-guide.md §13)

- [x] 3.1 同步 delta spec 回主 spec(`battle-api`、`battle-ui`、`card-data`、`deck-builder`、`game-engine`)。
- [x] 3.2 grep 被拆的 15 個需求名稱在 `openspec/`、`docs/` 的引用;引用的是移到子需求的規則時,改指子需求。
  結果:card-data「多魔物戰術」的兩個引用改指「多魔物戰術與專用指令的尾行」「魔物家族識別鍵的推導」(delta 加入 MODIFIED);`card-effects/design.md` 的 Ex-096 相關規格補「事件卡的干擾」。其他引用的內容仍在原需求,或經原需求的指引可找到,不改(例如 deck-builder「卡池賽季篩選」、online-room、npc-opponent 引用的「賽季定義」「狀態快照與資訊隱藏」)。
- [x] 3.2a deck-builder「卡池賽季篩選」的過時描述改為依 `selectable`(使用者決定一起改)。驗證:`test_pool_filters_ui.py::test_season_filter_is_cumulative` 已涵蓋新 scenario(第 1–5 賽季)。
- [x] 3.3 在受影響 capability 的 `design.md` 記下拆分(新子需求的名稱與原 scenario 留在原需求的原因),檢查 `openspec/capability-map.md`(涵蓋範圍不變,預期不用改)。
  結果:5 份 design.md 加「需求拆分(spec-long-requirements)」一節;capability map 不用改。
- [x] 3.4 歸檔後在 repo 上跑 `openspec validate --specs --strict`,13 份全過。
