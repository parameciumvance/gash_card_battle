## 1. 測試

- [x] 1.1 `tests/test_level2.py`:S-033 之後放出的對手魔物也 -2000(修正前失敗)、選不到的魔物不算;`tests/test_effect_tree.py`:節點建立一筆 `power_all`(修正前失敗)。

## 2. 實作

- [x] 2.1 `AddPowerToAllOpponentMamodo` 改為 `power_all`;`power_breakdown` 對「選び」的持續效果排除選不到的魔物。

## 3. 驗證與文件

- [x] 3.1 快速測試組(2426 passed);沒有涉及的瀏覽器測試(grep);`openspec validate fix-s033-later-mamodo --strict`。
- [x] 3.2 reconciliation:`card-effects/design.md` C1 段落的「すべて」原則補上 S-033。
- [x] 3.3 使用者確認。
