## MODIFIED Requirements

### Requirement: NPC 座位的驅動
NPC 房中,每當等待輸入的玩家是 NPC(開局後、玩家指令被接受後、金手指套用後),系統 SHALL 讓 NPC 經與玩家相同的提交路徑連續送出指令,直到等待的不是 NPC 或對局結束;NPC 指令產生的事件 SHALL 與玩家指令一樣推送給房間所有連線。NPC 每次送出前 SHALL 稍候,讓玩家看清前一個行動:pass、同意進入戰鬥、不防禦等不改變盤面的指令等待較短,其他指令較長。等待期間局面有變化(如套用金手指)時,NPC SHALL 依新局面重新決定。NPC 思考期間,其他房間與同一房間的指令、推送和計時檢查 MUST NOT 因此停住;NPC SHALL 依思考開始時的局面複本思考,MUST NOT 在思考期間讀取正在變動的局面,依複本得到的決定 SHALL 與依原局面相同。同一房間 MUST 同時只有一個 NPC 驅動;驅動因故中斷時,系統 SHALL 自動恢復,MUST NOT 讓對局永久停在等待 NPC。

#### Scenario: 玩家行動後 NPC 接手
- **WHEN** NPC 房中玩家在非戰鬥行動權 pass
- **THEN** NPC 隨後送出指令,玩家的 WebSocket 收到 NPC 行動的推送

#### Scenario: 開局即輪到 NPC
- **WHEN** NPC 房開局時先攻玩家為 NPC
- **THEN** NPC 自動進行開始階段與行動,直到輪到玩家

#### Scenario: NPC 送出前稍候
- **WHEN** NPC 依序送出 pass 與宣告攻擊
- **THEN** 兩個指令送出前都有等待,pass 的等待較短

#### Scenario: 等待期間套用金手指
- **WHEN** NPC 等待送出時玩家套用金手指
- **THEN** NPC 依套用後的局面決定要送出的指令

#### Scenario: 同一決策點只送出一次
- **WHEN** 玩家指令被接受與伺服器的定期檢查幾乎同時觸發 NPC
- **THEN** NPC 對同一決策點只送出一個指令

#### Scenario: NPC 思考時其他房間照常
- **WHEN** 一間 NPC 房的 NPC 正在思考,另一間房的玩家送出指令
- **THEN** 那個指令不必等 NPC 思考完就被處理並推送

#### Scenario: 思考期間玩家改變局面
- **WHEN** NPC 依局面複本思考時,玩家在同一房間套用金手指
- **THEN** NPC 不送出依舊局面得到的決定,依新局面重新思考
