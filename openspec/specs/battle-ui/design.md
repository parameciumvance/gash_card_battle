# battle-ui — 設計

目前只整理了網站名稱與圖示、背景紋路、首頁與設定頁、決策互動、卡片元件、借用效果入口、戰術的使用魔物與搭檔的裝備對象、場上魔書翻閱、魔書網格排版、更新內容、行動記錄抽屜、新房間清空記錄、事件動畫、對手行動聚焦展示、回合和時機指示、規則頁、意見回報與語言;其餘畫面設計以 `frontend/` 程式與測試為準。

## 網站名稱與圖示

- 名稱「Gash Card Battle Online」:`<title>` 寫在 `index.html`,頂欄與首頁標題取自 i18n 的 `app.title`;四種語言相同、不翻譯(專有名稱),`build_zh_cn.py` 不轉換。原本沿用原作卡牌遊戲的日文名稱,容易被誤認為官方商品,改為自己的名稱。
- 網頁圖示 `frontend/favicon.svg`:魔書紅圓角方塊、金色五圓紋,以 `<link rel="icon">` 引用。線寬以 16px 可辨識為準,比背景紋路 `emblem.svg` 粗很多,兩者顏色、底色也不同,各自一檔。只有 SVG:主流瀏覽器都支援;要支援舊版 Safari 或 iOS 主畫面圖示(`apple-touch-icon`)時再補 PNG。
- **標題字**:首頁 `.wordmark.large`、頂欄 `.wordmark.small`(排成一行),結構寫在 `index.html`;徽章直接用 `favicon.svg`,與網頁圖示永遠一致。GASH 魔書紅、CARD BATTLE 深藍、ONLINE 琥珀色,三行沿同一條中線置中。字距會在字尾多出一段空白,大字的字形左右留白也會放大,只置中外框會讓墨色偏右;各行以等於字距的左內距平衡,測試以 canvas 量的墨色邊界檢查三行中心一致。`app.title` 只作 `aria-label`。
  - 字型 Oswald(OFL)以 Google Fonts `text=` 取標題字母的子集,約 2.5KB,自架於 `frontend/fonts/`(附授權檔),不向第三方請求。改標題字的字母時要重新取子集。

## 背景紋路

- 魔書封面的五圓紋:`frontend/emblem.svg`,依封面比例自行繪製的線條(四角與中央五個圓,圓心是沙漏形的四個頂點與交點),不使用照片或卡圖。
- 淡色由 SVG 內的 `stroke-opacity` 控制,改深淺只改 SVG。
- 套用在 `body`(首頁、設定頁,`fixed` 置中)與 `#board`(對局盤面,置中於中線附近),都疊在原本的底色上。尺寸 `--emblem-size`(最大 560px,手機為 82vw)。

## 首頁與設定頁

- **結構**:首頁(`#landing`)只放入口按鈕,不放任何設定欄位。NPC 對戰、與朋友對戰、本機測試共用一個設定頁視圖(`#setup`),頂端是返回與標題,下面三個面板一次顯示一個(`openSetup(mode)`)。牌組構築與規則沒有設定,直接進入。
  - 用整頁而不是覆蓋層:手機上比較好操作,也和構築器一樣是獨立畫面。
- **自由調查時間**:本機測試模式(`mode=local`、`entry-local`、`isLocal()`)對玩家顯示的名稱,四種語言見 `ui.landing.local`;錯誤訊息 `error.room.not_local`、`error.room.not_joinable` 也用這個名稱。規格與程式中的「本機房」「本機測試模式」是技術名稱,沒有跟著改。
  - 改名與排序的理由:曾有玩家把原本的「本機測試模式」當成 NPC 對戰,替對手按了 pass 卻回報成 NPC 的行為。新名稱不像一種對戰模式;簡介開頭就寫「沒有電腦對手」;入口排在牌組構築之後,不再緊接在兩種對戰之後。依使用者決定。
- **返回進行中的對局**:`refreshResumeRooms()` 在每次 `show("landing")` 時掃描 `gash-room-*`,以記錄的 token(本機模式用玩家 0)並行請求 `/api/rooms/{code}/state`;失敗的移除記錄、`game_over` 的不列出,其餘在入口卡片上方列出(模式、對手、房號、回合或等待對手),點選走 `resumeRoom`。`resumeGen` 讓較早的查詢結果不覆蓋較新的。離開房間本來就不刪記錄,所以「離開」後可以返回。
- **標題回首頁**:頂欄 `#title`(`role="link"`、可聚焦,Enter / 空白鍵)呼叫 `goHome()`:在房間中走 `leaveRoom()`,否則網址換回 `/` 並顯示首頁。窄螢幕只隱藏標題文字、保留徽章。
- **與朋友對戰**:建立 / 加入合併成一個面板,上方兩段式切換,暱稱與牌組兩種模式共用,只有計時(建立)與房號(加入)不同。切換只改顯示,不清除已填的值。加入失敗時顯示錯誤並留在設定頁,可直接修正房號。
- **賽季選單**:與朋友對戰的建立模式、NPC、本機設定頁與牌桌頁的開桌設定各有一個(`season-*`,選項來自 `data/seasons.json` 的 `selectable`,缺省 `default`)。
  - 牌組選項記下名稱、賽季(預組取自 `GET /api/decks` 的 `season`,本機魔書由頁序計算)與是否不合法,`applySeasonLimits()` 依對應的賽季選單(`DECK_SEASON_SELECT`)決定禁用與「第 N 賽季起可用」標示;選中的變成不可用就回到 level1。NPC「隨機」只送所選賽季可用的候選。
  - 與朋友對戰的加入模式與牌桌頁不依賽季禁用,改為每個選項都標示賽季:賽季由房間或牌桌決定,牌桌頁同一個牌組欄位要用來加入各種賽季的桌子。牌桌頁改在按鈕上限制:魔書超出開桌賽季時空桌「入座」禁用、超出該桌賽季時「對戰」禁用,並在桌下說明。
  - 以房號加入不另設確認畫面:加入前沒有取得房間設定的流程,改以 `deck.season` 錯誤訊息告知房間賽季;多一次查詢仍要處理加入失敗,收益不大。牌桌頁本來就有列表,所以直接在桌面顯示賽季(短寫「第1季」)。
- **加入連結**:`?join=房號` 開啟加入模式並預填房號,由加入者選好暱稱與牌組再加入,不自動加入:加入後立即開局,沒有機會再換牌組。按返回時網址換回 `/`,重新整理不會再回到加入模式。
- **記住選擇**:localStorage `gash-setup` 存各模式的選單值(`npc: {deck, opp, level, season}`、`friend: {deck, timer, mode, season}`、`local: {deck0, deck1, season}`、`tables: {deck, timer, season}`),鍵與欄位的對應集中在 `SETUP_FIELDS`。`restoreSetup()` 先還原賽季、套用賽季限制,再還原牌組,記住的牌組超出賽季時自然回到缺省。
  - 在選單變更時就存,不是開始時才存:玩家可能選好牌組後先去構築器看一眼,回來時應保持原本的選擇。
  - `renderLanding()` 每次重新產生選單後還原;記住的值不是可選的選項(牌組已刪除或不合法)就維持缺省。
  - 加入連結打開的加入模式不覆蓋記住的建立 / 加入偏好;房號不記住,避免誤加入舊房。
  - 暱稱另存在 `gash-nick`,開始時才存;本機測試的兩個暱稱不存也不預填(兩個欄位共用一個記住的暱稱並不合理)。
- **免責聲明**:首頁入口下方的頁尾 `#landing-disclaimer`,小字低對比;只在首頁顯示,不佔用對局與手機畫面。README 開頭放同樣的中文聲明。
  - 兩句:①非官方、與原作者及 BANDAI 無關且未經授權(本專案沒有取得任何許可),免費不營利;②權利屬於雷句誠、BANDAI 及各權利人,權利人可透過意見回報聯絡。
  - 權利人寫「及各權利人」而不逐一列出(小學館、東映動畫、富士電視台等),避免遺漏或寫錯官方標示。
  - 日文是權利人會看的版本,用日文慣用說法,不逐字翻譯。
  - 「意見回報」以 `{feedback}` 帶入首頁入口名稱,各語言一致;依使用者決定不做成連結。
  - 措辭與使用者討論後定稿;若取得授權或改變性質,要同步修改,改動前先確認。
- **對戰中人數**:`#landing-foot` 最上方的 `#landing-online`,位在入口與免責聲明之間;人數來自 `GET /api/online`(計數規則見 `online-room/design.md`「對戰中人數」)。
  - 標籤寫「對戰中」不寫「在線」:首頁本身沒有連線,看首頁的人不會算到自己,寫「在線 0 人」會與看的人正在線上矛盾。依使用者決定。
  - 0 人顯示「目前沒有人對戰」,行首圓點由綠色改灰色,不隱藏這一行:如實告知目前沒有其他玩家,版面也不會因數字有無而跳動。這是 Agent 的選擇,確認狀態 `Inferred`。
  - 更新時機:`show()` 每次切換畫面都呼叫 `syncOnline()`。在首頁且頁面可見時立即抓取,之後每 30 秒一次;離開首頁或頁面隱藏(`visibilitychange`)時停止,回到頁面且仍在首頁時立即抓取。規則頁、意見回報等覆蓋層開在首頁上時照常更新。
  - 取得失敗時隱藏這一行,不留舊值也不當成 0;重新抓取期間保留上一次的值,避免每次回到首頁都先消失再出現。請求交錯時以 `onlineSeq` 只採用最後一次發出的結果。
  - 英文 `In battle now: {n}`:`t()` 不支援複數,用不必變化的句型。
- **垂直置中**:首頁用 auto margin 置中,不用 `justify-content: center`;內容比畫面高(手機)時才會從頂端排起可捲動,不會往上溢出被頂欄蓋住。
- **瀏覽器歷史**:全站只用 `replaceState`,進入設定頁不改網址;手機返回手勢會離開網頁。要支援返回手勢,需要連對局中的返回一起設計,尚未處理。

## 牌桌頁(game-tables)

- 首頁「牌桌」入口開啟牌桌頁(`#tables` 視圖);`syncTables` 只在牌桌頁且頁面可見時每 5 秒 `GET /api/tables`,與首頁的對戰中人數同樣做法。
- 牌桌畫成俯視的桌子(全用 CSS,不用圖檔):上下兩個座位夾著方桌(圓角矩形的木框 + 綠色絨布),桌面寫桌號、狀態、計時(短寫「60 秒」)與等待時間。座位有人時顯示暱稱(上方為開桌者),沒人時為虛線的「空位」;有人等待時空位發光,提示可以坐。結束後的桌面降低彩度。
- 暱稱沿用全站記憶(`gash-nick`);牌組與開桌計時記在 `gash-setup.tables`。開桌計時只有 30 / 60 / 120 秒。
- 入座回 409 `table.taken` 時,`#tables-confirm` 顯示實際的開桌者、計時與賽季,按「對戰」以 `expect: "waiting"` 再入座;`api()` 的錯誤帶 `detail` 才拿得到這些欄位。
- 入座後 `SESSION.table` 記桌號:等待畫面隱藏房號與加入連結(牌桌房不能用房號加入),顯示「離開」。
- 對局結束時,行動欄(本來是空的)放「再戰 / 離開」與對方的選擇、剩餘秒數(來自 `room.table`);收到 WebSocket 的 `table_moved` 時存下新房的 session,以 `resumeRoom` 進入新房(等待中或已開局),觀戰者改觀戰新房。

## 決策互動

- **不用蓋住畫面的對話框**:決策者的行動欄改為決策區塊(`choicePromptEl`):標題、來源卡、擲幣結果、提示句、按鈕(開啟魔書 / 棄牌區、純選項)。決策期間場面、魔書、棄牌區、作用中效果都可查閱。非決策者維持摘要。
  - 決策對話框(`#dialog-overlay`)只剩客戶端自己的前置選擇:指令戰術選使用者(`pickSlotThen`)與棄牌區清單(`showDiscard`)。
- **選擇狀態**:`render()` 開頭以 `pickState()` 算出全域 `PICK`(只對決策者),依選項的 `zone` 分成場上(`玩家:uid:mamodo|partner`)、魔書(`玩家:頁碼`)、棄牌區(`玩家:索引`)、按鈕、退回列出的卡。選項卡號等於魔物槽的搭檔(且不是魔物本身)時標在搭檔卡上。
- **在原位置選**:可選目標加 `.pickable`(金光,和可用卡的綠光區分);點了開放大檢視,`pickButtons(ctx)` 在既有行動按鈕前加「選擇」。不在場上的卡(魔書網格、棄牌區)用 `ctx.kind = "pick"`,目標不再可選時放大檢視自動關閉。空頁沒有卡面可放大,點了直接選。
  - 用放大檢視多一步:可以先看完整效果,選擇送出後無法撤回,避免誤觸。
- **魔書網格**:`showBookReview(p)` 同時用於查閱與選擇(`BOOK_VIEW` 記開啟中的是誰的魔書,`render()` 時依新狀態重繪)。自己的魔書有全部卡面;對手的魔書只有選項中的頁有卡面,其他頁是卡背——檢視對手魔書(M-011 / E-016 / E-017)時例外,見下。從網格選完自動關閉,回到場面。
- **選擇提示**:`pickHint(p, zone)`——目前的決策在該玩家魔書 / 棄牌區有目標時,網格標題下(`#book-review-hint`)與棄牌區對話框(notes、來源卡區塊)顯示決策的通用標題與來源卡名;單純查閱時不顯示。
- **自動開啟**(`autoOpenPick`,每批演出結束後):決策的可選目標都在同一本魔書或同一個棄牌區、場上沒有目標時自動開啟它;以 pending 的 kind、決策者、來源、選項為鍵,同一決策只自動開啟一次,關閉後由提示的按鈕再開。開啟要等這批事件的疊加演出(放卡、棄牌)播完:`Anim.overlaySettleMs` 估計長度,記成最早可開啟時間 `pickOpenNotBefore`;同一批經 HTTP 與 WS 各到一次時,第二次沒有新事件,也要等到那個時間,否則會蓋住第一次的演出。原本「不自動開啟以免蓋住場面」的決定已推翻:網格可關閉,而連續決策(M-025:棄牌區 → 魔書空頁)每步都要多按一次(使用者指定)。有場上目標的決策不自動開啟。
- **檢視對手魔書**:網格顯示對手所有未離開頁的卡面。挑卡決策期間,非候選頁的卡面取自即時的 `book_revealed`(`REVEALED`,只送給檢視者);沒有可選的卡時,引擎停在 `end_book_review`,它的選項附整本卡面,重新整理後也有。提示有「結束檢視」與開啟對手魔書的按鈕;檢視結束(選定或結束檢視)後不再提供卡面,網格隨之關閉。
  - 放大檢視的 z-index 在網格之上,網格中的卡才能放大選擇。
  - 開啟時(`BOOK_VIEW` 原本不是這位玩家)捲到 `pos` 所在的對頁;開啟期間 `render()` 重建網格前記下 `#book-review` 的 `scrollTop`、重建後還原,不打斷玩家正在看的位置。標題列 `#book-review-head` 為 sticky,捲到中段時標題與「關閉」仍在上緣。
- **退回**:沒有 `zone` 的卡片選項直接列在決策區塊中,點了即選,避免新的選項來源沒標位置時卡住。

## 卡片元件(`cardEl`)

- 文字卡面:卡圖、卡名、日文名、資訊列 `.cmeta`(傷害、A/D、中級 / 上級、干擾)、效果文、卡號 `.cnum`,以及魔力 / 費用的數值徽章 `.val-badge`。魔力與費用只以徽章呈現,資訊列不重複列出(card-value-badges-and-battle-stage)。
- 數值徽章與分色:`cardEl` 對有魔力的卡(魔物的魔力;戰術的魔力加值寫「+N」、特殊寫「特殊」)與有費用的戰術 / 事件一律產生徽章(缺卡圖也有)。`valueChange(base, current, lowerIsGood)` 比較卡面與呼叫端傳入的目前數值(場上魔物、翻開頁),不同時以 `val-good` / `val-bad`(對持有者有利 / 不利;費用低為有利)著色徽章;沒傳入時顯示卡面數值、中性色。
  - 魔力徽章在左下(卡名下方),字級、行高與底距和右下的卡號標籤相同(專案負責人要求魔力不小於卡號),內含 `.val-label`(「魔力」)與 `.val-num`:放大檢視顯示兩行,其他卡面以 CSS 隱藏標籤、只寫數值,避免小卡面上換行或蓋住卡名。
  - 費用徽章只寫數值、蓋住卡圖右上的費用格。`.card` 是 container query 容器(`container-type: inline-size`),徽章以 `100cqw`(卡片內容寬 = 卡圖寬)換算位置,各場合卡寬不同(盤面、卡池、頁位、金手指、放大檢視)也對齊;需要支援 container query 的瀏覽器。
  - 盤面以外的卡面在底部預留一列(`padding-bottom`):左下魔力徽章、右下卡號,不蓋住效果文;盤面、卡背與固定尺寸的卡維持原本內距;放大檢視一律為卡號預留,有魔力徽章時(`.has-power`)再加高為兩行徽章的高度。盤面卡片 `isolation: isolate`,卡內徽章不會浮到行動區上。常駐效果失效中以 `opts.badges` 的 `blocked-mark` 標在卡圖左下(左上是疊放張數)。
- 放大檢視的 `zoomDetails`:魔物的魔力、翻開頁 / 任意頁戰術的費用與卡面不同時列快照的 `power_breakdown` / `cost_breakdown`(沿用 `infoRow` 與 `breakdown.*`;卡面費用 `card` 與魔物魔力同為不帶正負號的基礎值),以及該卡的 `blocked_effects`(「〈卡名〉的效果被〈來源〉擋下」)。中級 / 上級以 `.cclass` 標籤併入資訊列(中級綠底、上級紅底),因為它和費用、A/D 一樣是卡片屬性;盤面隱藏資訊列,自然不顯示。干擾(ジャマー)效果圖示同樣以 `.cclass.ctag-jammer` 標籤(紫底)併入資訊列(jammer-tag,2026-11-07):依卡片資料的 `effect_icon` / `effect_icons` 判斷,不依引擎的逐卡登記,所以尚未開放的卡也有;多個效果圖示的卡(M-080)只標一次。標籤文字繁中「干擾」、日文「ジャマー」、英文「CUT-IN」——英文版卡面的圖示就印 CUT-IN,「Jammer」是音譯不好懂,英文的規則頁與效果文也統一稱 CUT-IN(使用者指出)。BATTLE / NO BATTLE 不加標籤。
- 卡號預設是右下角、深色底的小標籤(與頁位頁碼 `.pno` 同樣式),在底部預留列中;右上角留給卡圖的費用格與費用徽章(原本卡號在右上,蓋住費用格,改以徽章呈現費用後兩者重疊,專案負責人選擇移到右下)。放大檢視同樣是深色底標籤,在最底下的右側、14px,與左側的兩行魔力徽章同一列(專案負責人要求兩者一致);對戰盤面隱藏。魔書頁位放了卡時,P1 / P32 的頁碼只顯示「P1」「P32」(完整說明留在 `title` 與空頁)。
- 選項 `detail`:在費用格下方的卡圖右側加「詳情」按鈕,`stopPropagation` 後以 `zoom(num)` 開純展示檢視,不觸發放卡、選取。牌組編輯器的卡池與頁位使用;金手指視窗是 top layer 的 `<dialog>`,放大檢視蓋不上去,所以不用。
- 放大檢視疊放中的魔物(`stack` ≥ 2)時,`renderZoom` 在行動區上方加 `.zoom-stack`,列出疊在下方的卡(由上而下);點小卡以 `ZOOM = {num, ctx: null, back}` 改為純展示,`back` 存在時加「返回」按鈕(`keepOpen`,不關閉檢視)回到原魔物。疊放是公開資訊,雙方都可看。
- 頁位 `bookPageSlotEl` 的移除:只有牌組編輯器傳入 `actions.remove`。選中的有卡頁位顯示 `.slot-remove`「移除」按鈕,Delete / Backspace 同效;再點已選中的頁只取消選取,不移除(避免連點誤刪)。金手指不傳 `remove`,魔書不能有空頁。
- 篩選列 `renderCardPoolFilters`、卡池 `renderCardPool`、頁位 `bookPageSlotEl` 由牌組編輯器與金手指共用,差異以參數(`detail`)傳入,不在函式內判斷呼叫端。篩選的設計(類型多選、魔物與產品單選、彈出網格、事件規則)見 `deck-builder/design.md`;金手指是 `<dialog>`,篩選網格的 Esc 只收起網格(`stopPropagation`),不關閉視窗。
- 身分行與風味文(card-flavor-identity,2026-11-15):`opts.fullName`(放大檢視與詳情面板)時,效果文之後依實體卡順序加 `.cidentity` 與 `.cflavor`(每行 `.cflavor-line`,版本標記 `.cflavor-src`、本文 `.cflavor-text`);小卡面不加。
  - 身分行由 `cardIdentity(def)` 依 `cards.json` 的 `spell_no` / `partners` / `related_mamodo` 與介面字串 `card.identity.*` 組成(使用者決定的寫法:ja「〇〇第1の術」、zh-TW「〇〇第1咒語」、en「〇〇's 1st Spell」;指令戰術、魔物的搭檔、搭檔的魔物各一個樣板)。多魔物戰術(season6-card-data)沒有術號,用 `card.identity.joint` 列出 `joint_mamodo` 的每一隻魔物(ja「ガッシュ・ベル/ティオの術」、zh-TW「賈修・貝爾/蒂歐的咒語」、en「Spell of Zatch Bell / Tia」),照卡面寫法,使用者確認前的實作決定。專用指令(`command_mamodo`)用 `card.identity.dedicated_command`(「ビクトリーム専用コマンド」/「勝利V老大專用指令」/「Victoream-only Command」)。不存成文字,改譯名時自動跟著變。英文序數由 `spellOrdinal` 產生,其他語言直接用數字;所有語言的樣板參數相同(i18n 測試要求)。
  - 名字由 `localName(name_ja)` 查目前語言:同 `name_ja` 的卡名 → 去掉括號註記後的家族名(バルトロ、ロブノス 的戰術對應的是家族名,卡名都帶「（アーマー体）」之類)→ 文字檔的 `_names`(沒有卡的搭檔,如 ヘンリカ・アボット)→ 原文。載入文字檔時把底線開頭的保留鍵移出 `TEXT`,`_names` 存到 `TEXT_NAMES`。
  - 風味文斜體、較淡,上方以虛線與效果文 / 身分行分隔;版本標記用介面字串 `card.flavor_src.<src>`(含括號,如「【零食】」),粗體、不斜體。
- 石版状態(stone-tablet-state):場上卡面以 `stoneCoverEl` 覆蓋卡背、魔物頭像(`artCrop` + `MAMODO_ART`,卡圖無法載入時用卡名)與「石版狀態」字樣,不橫放(使用者決定:卡背但顯示小頭像)。放大檢視與詳情面板顯示正面,資訊列加 `.ctag-petrified` 標籤。結束階段的回復在行動列的決策提示中逐體選擇(`stoneRecoveryEl`),按「完成」一次送出;石版魔物不標成盤面可點選的目標。規則頁「傷害、負傷與保護」段落加入石版狀態的說明。

## 對決舞台的攻防卡面

- `renderBattleStage` 在攻擊方那一側放 `stageCards`(進入戰鬥確認時依 `battle_in.slot` / `spell`,之後依 `battle.attack_slot` / `attack_spell`),防禦方在有 `defense_slot` 時放;防禦宣告前的文字為「等待防禦宣告」,不防禦為「不防禦」,魔物效果防禦(M-039)以「防禦:玩家〔魔物〕」呈現。
- 卡面由 `cardEl` 產生,包在 `.stage-card[data-card]` 中,點擊以 `zoom(num)` 開純展示檢視(`stopPropagation`,不觸發盤面的其他點擊)。舞台在 `#board` 內,沿用 `#board .card` 的固定尺寸規則,只在 `.stage-cards` 上把 `--card-w` / `--card-h` / `--art-h` 換成較小的值(桌面 64×86、手機 50×70)。攻方卡面排在文字之前、防方在之後,左右對稱。
- 魔物效果攻擊的固定魔力來源卡由 `fixedPowerSource(breakdown, mamodo)` 判斷,與魔力對決對峙演出(`anim.js`)共用。對峙演出的防禦方以「有沒有防禦的魔物」判斷是否防禦(不是看有沒有戰術):魔物效果防禦(M-039)顯示魔物與「魔物效果防禦」,只有真的不防禦才顯示「不防禦」(過去誤判為不防禦,玩家回報)。被無效的一方在卡面上加 `.stage-negated`「無效」。
- 手機寬度時舞台會換行成攻擊方、「戰鬥中」、防禦方三排,比原本高;行動列固定在底部不受影響。

## 盤面佈局:第 4 欄與棄牌區格(board-side-zones)

- 場區第 4 欄(`.side-block`):魔物列旁 MP 托盤(`.mp-cell`)、搭檔列旁獨立卡區(`.field-cell` 內的 `.field-cards`);雙方點對稱,我方在右、對手在左,每一方的一角是魔書、另一角是 MP / 獨立卡區(使用者決定)。
- 雙方魔物 3 欄上下對齊(使用者要求):`.zone-body` 是 CSS grid「魔書|場區|第 4 欄」(對手鏡像),兩側 `1fr` 等寬,場區恆在正中。第 4 欄若接在場區內,雙方會錯開一欄。701~1199px 放不下兩側各一個魔書寬,魔書列移到外側(對手最上、我方最下),場區一列「空欄|3 欄|第 4 欄」;≤700px 魔書列同樣在外側,雙方第 4 欄都在右側(對角要多留一欄,手機格太小;使用者選擇)。規則書把 MJ12 放在 MP 置き場下方,獨立バルカン(第 12 賽季)也是,所以這一區是通用的「不裝在魔物上的場上卡片」,不叫 MJ 區。
- MP 托盤與魔物格同高,欄寬兩張卡加間距(`--side-w`;使用者:高度對齊、寬度拉長,不浪費橫向空間)。動畫照舊以 `.mp-tray` 找端點。
- 獨立卡區讀快照的 `field_cards`(依出場順序,每項 `{uid, card}`;沒有時為空,正式欄位由 MJ12 引擎 change 定義)。寬螢幕由左往右排開,放不下時以 CSS 等距壓疊(`--field-i` / `--field-n`),最新在右、最上層;窄螢幕 2 張以上改方形小圖示(只裁卡圖),2~4 張 2×2、5~6 張 2×3,超過 6 張最後一格「+N」開對話框列出全部。曾試過直向階梯疊(卡名移到上緣),手機格太小、6 張時退化成清單,改用小圖示(使用者選「依張數」)。壓疊時看不到其他張的完整卡名,使用者接受(點開看)。
- 棄牌區格(`.discard-pile`)取代原本魔書區的 MP 托盤位置(寬螢幕在魔書朝中線側,窄螢幕在魔書同列):常駐「棄牌區」標籤,最後進入棄牌區的卡(`discard` 最後一項)調暗 + 「×N」,格內的卡以覆寫尺寸變數縮小、不顯示魔力徽章;點擊開 `showDiscard`,決策目標在棄牌區時 `.pickable` 發光;棄牌飛卡的端點。與遊戲王 Master Duel 的墓地格相同。標題列的「棄牌區(N)」移除(使用者決定:棄牌區格已有張數與入口)。
- 尺寸:手機(≤700px)場區 4 欄等寬,格寬 min(92px, (100vw − 56px)/4);701~1199px 的寬螢幕(盤面 = 畫面 − 行動記錄 300px)格寬 clamp(64px, (100vw − 380px)/5, 120px)、第 4 欄一格寬。兩者都只覆寫 `.field-block` / `.side-block` 的尺寸變數(負傷卡的 `--injured-*` 要一併覆寫,因為 `:root` 上的值已算好),魔書維持原尺寸;卡名與魔力徽章字級隨卡寬等比例縮小。改動前 ≤900px 的寬螢幕會溢出,魔書列移到外側後一併解決。

## 玩家區不設標題列(header-cleanup)

- 盤面改版後,玩家區標題列的資訊都和盤面重複:MP(托盤自帶「MP N」)、魔書進度(頁位下方印頁碼)、「▶ 行動中」(區塊外框與行動欄的回合轉盤)、棄牌區(棄牌區格)。使用者要求拿掉,只剩名稱後再要求把雙方名稱整理到中線省一列(2026-11-08)。
- 名稱:`#battle-stage` 第一列 `#stage-head` =「我方(下方區)名稱|`#timing-track`|對手(上方區)名稱」,由 `renderStageName` 在 `renderPlayerZone` 時寫入(textContent)。左右依雙方魔書所在的角落(我方左下、對手右上);▼ / ▲ 指向所屬的區;行動方名稱與區塊外框同為綠色,名稱與區塊仍對得起來。窄螢幕時機指示佔滿一行,名稱在其上方同一列兩端。
- 「查閱魔書」改為書皮下緣的按鈕(`.book-review`,與上緣的「回到目前頁」同樣式、同條件 `bookBrowsable`)。書皮上下緣的按鈕凸出約 11px,魔書區的列距改為 14px,不與棄牌區格重疊。
- 「魔書耗盡」(規格要求)改疊在書皮中央(`.book-exhausted`);此時兩個頁位都是書末之後的空位,不會遮到卡片。
- 頂欄的對局狀態逐項評估後也拿掉(使用者同意):你是 X(中線「(你)」)、回合玩家(回合轉盤)、階段(時機指示、轉盤)、輪到 X 行動(外框、中線名稱、轉盤)、等待防禦宣告(對決舞台)。沒有其他地方顯示的「第 N 回合」與對局結束資訊移到中線(`#stage-mid` 內的 `#stage-turn`、`#stage-result`,`renderStageStatus`);終局時 `#stage-result` 取代時機指示。頂欄只剩標題、計時、連線狀態與按鈕。
- 不是決策者時的「對手決策中」與擲幣結果是既有規格要求(「操作與決策互動」「擲幣重擲詢問顯示目前結果」),原本只在頂欄;改在行動欄的 `.waiting-note`,觀戰者為「等待 {玩家} 決策」。
- 窄螢幕中線兩行:`#stage-mid` 用 `display: contents`,讓「第 N 回合」與兩端名稱同列,時機指示 / 終局資訊以 `order` 換到第二行。

## MJ12 的操作(mj12-cards)

- 翻開頁的 MJ12 與魔物、搭檔共用「放出」按鈕(`pageButtons`,依快照 `play_block`)。獨立卡區的卡以 `{kind: "field", p, uid}` 為放大檢視的實例上下文,`fieldCardButtons` 依快照 `field_cards[].ability` / `ability_block` 產生按鈕(標籤與停用原因同搭檔效果)。
- 決策選項 `zone: "field"` 對到 `PICK.field`(`玩家:uid`),獨立卡區的卡 / 小圖示以 `markPickable` 發光;對應不到時照舊直接列在決策提示中。
- 動畫:`card_played` 的 `zone: "field"` 飛到 `[data-field-uid]`(手機為小圖示,找不到時飛到獨立卡區);`card_discarded` 的 `zone: "field"` 從該卡飛向棄牌區格。卡號正則(`CARD_NO` 等)加入 `MJ-`。
- MJ-006 觸發時的事件 `field_card_effect` 有自己的行動記錄文字;MJ-002 / MJ-005 的作用中效果依 `side` 顯示攻擊或防禦,魔力明細項為 `breakdown.side_power`。

## 場上卡的效果攻擊(season5-mj12)

- 獨立卡區的卡有 `attack`(快照 `field_cards[].attack` / `attack_block`)時,`fieldCardButtons` 經 `fieldAttackButtons` 提供「攻擊」(`ui.field_attack`),停用原因:`used` → `ui.ability.used_turn`、`mp` → `mpReason`、其他 → `error.attack.<code>`、不能行動 → `nonbattleWaitReason`。
- 對決舞台:`battle_in.card` 時提示用 `ui.battle_in_hint_field`、卡圖用該卡;戰鬥中 `battle.attack_card` 代替攻擊魔物名(卡圖沿用明細的固定魔力來源)。記錄:`battle_in_check` / `battle_started` 帶 `card` 時用 `*_field`,另有 `field_attack_declared`、`field_attack_failed`。

## 作用中效果中的戰術名稱(season5-spells-basic)

- 依戰術名稱比對的持續效果(PR-010 `spell_named` 的 `data["name"]`、S-159 `spell_cost_zero_named` 的 `data["names"]`)由引擎以日文名稱完全相符比對;`effectText` 的 `{name}` 經 `localName` 換成該語言的卡名,多個名稱以 `ui.sep.list` 連接。原本 PR-010 直接顯示日文原名(使用者發現,2026-11-21)。

## 借用效果入口(E-010)

- 行動欄在可行動(非開始、非進入戰鬥確認、非防禦)時,若 `S.effects` 有自己未使用的 `borrow_partner`,加「借用效果:〈卡名〉」按鈕;按下開 `{kind: "borrowed", p}` 的放大檢視,`zoomActions` 以 `borrowedButtons` 提供「使用」,可用性沿用 `abilityUsableNow`(效果項附帶的 `ability`)再加搭檔效果失效判斷,時機不符時顯示原因。借用項目消失或已使用時檢視自動關閉。
- 入口不依附對手場上的卡:該搭檔離場後仍在。本機模式點對手的搭檔仍是對手自己的按鈕。
- `ability_used` 帶 `via` 時記錄為「{player} 以《E-010》使用《卡名》的效果」;作用中效果清單已使用時顯示 `effect.modifier.borrow_partner.used`。

## 場上魔書翻閱

- 狀態 `BOOK_BROWSE`:玩家 → `{start, pos}`,`start` 為檢視中的對頁起點(0 = 只有第 1 頁、2…30、32 = 只有第 32 頁),`pos` 為開始翻閱時的目前頁;沒有項目即在目前頁。只存在前端,重新整理後回到目前頁。引擎的 `pos` 一律是偶數且 ≥ 2,所以目前對頁一定落在同一套對頁上。
- 只有快照含 `book` 的一方可翻(`bookBrowsable`)。翻閱中的頁以 `browsedPageEl` 畫:已離開的頁為卡背,其餘為不帶 ctx 的卡面(點擊開純展示檢視)。例外:進行中「從魔書挑頁」決策的目標頁(`PICK.book`)以 `{kind: "pick", zone: "book"}` 發光可選,空頁目標點卡背即選;P-015 的任意頁戰術以 `{kind: "any_page"}` 提供「攻擊」。
- 事件卡與非戰鬥戰術在快照 `condition_ok` 為 false 時停用「使用」(`ui.condition`)。
- 開始階段:行動欄依翻閱的對頁決定翻幾張(`(browseStart(tp) ?? pos) - pos` 的一半),只顯示對應的一個按鈕;不在 0..`maxFlip` 時改顯示 `ui.flip_browse_hint`。能翻的張數與翻閱的上限都以第 32 頁為界,剩餘頁數不足時右鍵會先停用。
- 自動回到目前頁:重繪時 `pos` 與記錄不同就刪除項目。為了讓翻頁動畫量測到翻動前的目前對頁,`applyPayload` 在交給 `Anim.apply` 前,若批次含該玩家的 `pages_flipped` / `pages_turned`,先刪除項目並以前一個快照重繪一次。
- 鍵盤(`BOOK_KEYS`):← → / Home / Esc;目標為 `selfPlayer()`,本機模式為 `awaitedPlayer()`。焦點在輸入元件、帶修飾鍵,或放大檢視、決策 / 資訊 / 魔書網格 / 規則 / 匯入匯出視窗、金手指開著時不處理。
- 左右鍵半疊在書皮兩緣、「回到目前頁」在上緣,不改變魔書區尺寸。

## 戰術的使用魔物與搭檔的裝備對象

- 可使用戰術的魔物以快照的 `users` 為準(`spellUsers`),前端不自行判斷戰術相容;可選 = 未被封鎖且 MP 足以支付該魔物使用時的費用。
- 只有一隻可選時直接送出;兩隻以上時(攻防、非戰鬥戰術相同)進入前端的場上選擇。一律送出 `slot_uid`。
- 行動記錄:`book_card_used` 依卡片類型描述,戰術為「使用戰術」,事件帶 `mamodo` 時寫出使用的魔物(`log.spell_used_by`);事件卡維持「使用事件卡」。
- **前端的場上選擇** `LOCAL_PICK`:沿用引擎決策的畫面(`pickState` 在沒有引擎決策時由它建出 `PICK`,`local: true`),候選在場上發光、點開放大檢視按「選擇(費用)」,不可選者點開時停用並顯示原因;選擇期間放大檢視只顯示「選擇」;行動欄顯示提示與「取消」;收到新快照即清除。用場上選擇而不用對話框,是因為同名魔物(兩隻 M-024)在對話框中無法區分。
- 搭檔卡:候選為快照的 `targets`(`pickPartnerTarget`),流程同上;前端不自行比對搭檔與魔物的對應(家族由引擎判定,M-047 視為ガッシュ・ベル)。魔物與搭檔的「放出」依快照 `play_block` 停用,原因沿用 `error.play.*`。
- 任意頁的卡(`any_page_spells`,P-015 / M-037 / P-037 / Ex-037 / PR-006):行動欄只放一個按鈕開魔書網格,可用的頁發光;只有一張時為「從魔書使用〈卡名〉」,多張時為「從魔書使用(N 張可用)」(`ui.any_page_cards`)。原本 M-037 每頁一個按鈕,P-037 可用的卡很多時會塞滿行動列,season3-effects-4 改為一個按鈕。網格中放大檢視 ctx 為 `{kind: "any_page"}`,按鈕沿用翻開的頁(`pageButtons`:攻擊、事件卡、非戰鬥戰術);按下時先關網格(網格層級在上)再選使用魔物。場上魔書翻閱翻到該頁時同樣發光可用,是「翻閱只看不操作」的唯一例外。

## 魔書網格排版

查閱魔書(含挑頁)、牌組構築器(`deck-builder`)與金手指的魔書網格共用同一套排版,都在 `style.css`:
- **固定欄寬的 CSS grid**:`grid-template-columns: repeat(auto-fill, <對頁寬>)`,每欄一組對頁,各列上下對齊;不用 flex 換行(P1 單頁較窄,第一列會多塞一組,之後每列錯開)。
  - 構築器與金手指的對頁寬由 `--slot-w`(頁位寬:構築器 92px、手機 76px,金手指 100px)計算:`2 × --slot-w + 12px`。改頁位寬只改這個變數。
  - 查閱魔書的對頁寬由 `--review-card-w`(96px,`.review-cell` 與其中的卡片、卡背都用此寬)計算:`2 × --review-card-w + 15px`。
- **P1 與 P32 各佔一欄**:P1 `justify-self: end`、P32 `justify-self: start`,如實體魔書的右頁與左頁;17 個欄位依序排下,P32 落在最後一列的第一欄。
- **卡片等高**:查閱魔書的列預設拉伸,`.review-cell .card { flex: 1 }` 讓同一列的卡片等高(不固定卡高:各語言、各卡的自然高度約 160–255px,固定高度會截斷或大量留白);構築器與金手指 `.page-slot.filled` 以 `align-items: stretch` 讓卡片填滿頁位,同一對頁的兩張等高。

## 更新內容

- **資料**:`frontend/i18n/releases.<lang>.json` 的 `releases` 陣列,順序即顯示順序,第一個是最新一版。每一版 `version`、`date`、可選的 `title`、`items`(`kind` 為 `new` / `fix` / `change`,標籤 `release.kind.*`,條目以 `release.item` 組成「[分類] 文字」)。純文字,以 DOM 建構。
  - 與規則頁同一套語言模式:繁中為主要來源,簡中由 `tools/build_zh_cn.py` 轉換,英日另寫;`tests/test_i18n_languages.py` 檢查各語言的版本、日期、標題有無、條目數與分類一致,漏翻在一般 push 的測試就會失敗。
  - 不由 commit 訊息產生:commit 寫給開發者看,更新內容寫給玩家看;GitHub Release 只能放一種語言,不適合當來源。
- **載入**:`loadLanguage()` 與規則頁一起載入目前語言,失敗改用繁中,都失敗時 `RELEASES` 為 null(入口隱藏、不跳出)。
- **跳出**:掛在 `show("landing")`。`gash-release-seen` 不等於最新一版就以資訊面板(`showInfo`,kind `release-latest`)顯示最新一版,關閉鈕改為「確認」,按了才寫入;點遮罩關閉不寫入。`releasePopped` 讓同一次載入只跳一次(在首頁與設定頁之間來回時不重複)。
  - 是否跳出只比較是否等於最新一版;跳出哪些版本由 `popupReleases` 解析版本號決定:最新一版所屬版本線(主.次版號相同)中比已確認版本新的,由舊到新(功能版在上、維修版在下),已確認版本看不懂時整條版本線都列,不跨版本線(release-1.3.1,使用者要求維修版接在沒讀過的功能版之下)。
  - 記錄不存在(新訪客)時不跳出,直接寫入最新一版(endgame-clarity)。原本新玩家也會看到最新一版當作功能介紹,但新手回饋指出第一次進站先讀很長的更新紀錄沒有幫助(Confirmed,使用者採納);讀取失敗(無法儲存)時照舊視為未確認。
  - 經房號連結、觀戰、重連進入的畫面不經過 `show("landing")`,自然不跳出;`show()` 切到其他畫面時關閉開啟中的更新內容面板,對局中不會留著。
- **圖片**(release-images):每一版可加 `images`(`src` 為前端靜態檔、`alt` 依語言),`releaseBlock` 在標題下方以格線縮圖(`minmax(92px, 1fr)`,高 90px、`object-fit: contain`)顯示,下方 `figcaption` 寫說明;`onerror` 移除圖片只留說明。四語的圖片檔由 `release_shape` 一併比對,說明可不同。v1.3.0 用卡池篩選的產品圖(`frontend/products/`)放第 3 賽季新增的產品。
- **全部歷史**:首頁版本號旁的 `#release-open`(kind `release-history`),列出全部版本,只有「關閉」。版本號這一行 `#landing-version-line` 放在免責聲明 `#landing-disclaimer` 之外(同一個 `#landing-foot` 內),免責聲明本身不含按鈕或入口。
- **瀏覽器測試**:共用的 `browser` fixture(`tests/test_cheat_editor.py`)為每個 context 預設把 repo 中最新一版記為已確認(只在尚未記錄時寫入),否則首頁的跳出面板會擋住其他測試的操作;更新內容的測試以 route 換成固定資料,並自行設定或清除已確認的版本。

## 維護公告橫幅

- `#announcement` 在頂欄下方,所有畫面共用;body 是直向 flex,盤面 `#layout` 以 `flex: 1` 自動讓出高度。
- `refreshAnnouncement()` 在啟動時與每 `ANN_POLL_MS`(120 秒)查詢;失敗時維持目前顯示。訊息依 `LANG`,沒有時改用 `zh-TW`、再任一語言,以 `textContent` 呈現。
- 關閉時把 `id` 記在 `localStorage` 的 `gash-announcement-dismissed`(只記最後一則);新的 `id` 自然再顯示。

## 行動記錄抽屜(窄螢幕)

- 窄螢幕(≤700px)的 `#log-panel` 是 `#layout` 直欄的最後一個 flex 子項。收合時只靠 CSS 顯示 `#log` 的最後 4 條(`.ev:not(:nth-last-child(-n+4))` 隱藏),每條單行省略,高度固定,不會隨記錄內容擠動盤面;頁籤 `#log-title` 只顯示標題,點擊展開 / 收合。
- 展開時面板 `flex: 0 0 45vh`。`#log-panel.open` 與 `#log` 都要 `min-height: 0`:flex 子項的最小高度預設是內容高度,少了它面板會被記錄撐高、把盤面擠成 0 高並讓整頁捲動,`#log` 的 `scrollTop = scrollHeight` 也就沒有作用。
- 展開與新增記錄時把 `#log` 捲到最底,顯示最新的記錄。

## 新房間清空記錄

- 記錄以事件序號去重(`logSeq`,動畫為 `animSeq`):序號小於游標的事件視為已顯示。換房間時必須呼叫 `resetLog()` 清空 `#log` 並歸零兩個游標，否則新房間從 0 開始的事件全被略過。
- 所有進入房間的路徑都要呼叫:本機、NPC、加入、觀戰、接回(`resumeRoom`,牌桌再戰也走這裡)直接呼叫;房主的兩條路徑(好友房開房、牌桌第一個入座)都經過 `showWaiting`,在那裡呼叫。
- 理由：房主路徑原本漏掉，同一分頁打完一局再開房時，上一局的記錄殘留，新一局的記錄與動畫完全不出現(2026-10-30 回報)。

## 效果被限制時的記錄

- 效果依效果文「不發生」或「量變成 0」時,引擎發出說明原因的專用事件,行動記錄寫出原因,不沿用一般的「效果發動」:P-010 等「合計 1 次」限制為 `page_turn_restricted`,E-018 在上一個回合自己已用過減少對手 MP 的效果時為 `opp_mp_reduction_restricted`。
- 理由:E-018 原本只記「效果發動」,對手 MP 不變、畫面上只看得到使用者自付的「MP -2」,有玩家誤認為對手 MP 沒被扣的 bug(2026-10 回報)。這個限制仍算「使用了減少對手 MP 的效果」,照樣記入下一回合的判定。

## 事件動畫管線(`frontend/anim.js`)

```text
Anim.apply(events, prevState, renderFn, actor)   每批事件排隊,前一批播完才處理下一批
  量測(重繪前的位置)
  時間軸:依事件順序
    卡片聚焦 / 文字聚焦            ← 對手行動聚焦展示
    擲硬幣 / 魔力對決對峙 / 保護移動 / 傷害能量(阻塞式)← 動畫開啟時
  重繪
  疊加式動畫(翻頁、飛卡、MP、負傷、棄牌)← 動畫開啟時
```

飛卡的目標在飛入期間以 `fx-arriving` 隱藏。途中重繪會換掉元素(同一批更新經 HTTP 與 WS 各到一次、對手立即 pass 都會重繪),所以 `anim.js` 以 `arrivals` 記下飛入中的目標,`render()` 畫完雙方盤面後呼叫 `Anim.syncArrivals()` 重新隱藏,飛入結束才顯示。不延後重繪,因為疊加式動畫不阻塞盤面更新(fix-w-mamodo-stack-anim,使用者 2026-11-30 回報,`Confirmed`)。

- **棄牌**:`mamodo_discarded` 與 `card_discarded`(以事件的 `slot` / `page` 量起點,看不到的魔書頁用魔書)的卡,自原位置縮小飛向該玩家的「棄牌區」(`.discard-btn`),600ms。
- **CSS 自訂屬性**:演出元素的轉場時間用 `--fly-ms` 等自訂屬性時,一律以 `style.setProperty` 設定;`Object.assign(el.style, {"--x": …})` 不會生效,轉場會變成瞬移。
- 同一批事件從指令回應與 WebSocket 推送各到一次,以 `seq` 去重,先到的播放;兩條路徑都帶同一個 `actor`(見 `battle-api/design.md`)。
- 盤面在整批的聚焦與阻塞式演出播完後才重繪,呈現「先因後果」。
- **每批畫自己的狀態**(anim-batch-state):`applyPayload` 記下這批附帶的狀態,佇列以 `renderState(batchState)` 重繪(暫時把 `S` 換成那批的狀態,畫完換回最新)。對手很快決定時下一批在演出中就到,若畫最新狀態,下一批的演出會從已變化的盤面開始(使用者 2026-12-06 回報:對手的保護者先橫置再移動,自己保護時要等自己選擇所以正常)。修在共用重繪點而非只修保護演出,讓棄牌、飛卡等起點也正確(使用者選擇)。兩批之間使用者操作觸發的重繪仍畫最新狀態;自動 pass 送出前以最新狀態的鍵確認,不受中間狀態影響。
- **保底上限**:阻塞演出以 `blockingLimit(ev)` 決定逾時——擲硬幣 1.5 秒;對峙為演出長度 + 1 秒;傷害能量為能量 + 兩段保護者動作 + 1 秒;保護移動為兩段保護者動作 + 1 秒。不能用固定值:演出超過上限時盤面會提早重繪,與演出疊在一起。
- **快 / 落後**:對峙、能量、保護的長度都依演出設定的聚焦速度「快」或排隊落後(`pending >= 2`)縮短。
- **魔力對決對峙**(`showdown`):全畫面暗背景(點擊跳過)、中央上下兩組「魔物+戰術」(以 `cardEl` 繪製),依 `topPlayerIndex()` 從各自那一側滑入,中間 VS。
  - 時段依總長 T(標準 2.5 秒、快 1.2 秒)比例:滑入 20% → 合計滾動 30% → 勝方衝撞 / 敗方震動 12% → 結果大字 38%。
  - 卡來自 `showdown` 事件的 `attack_mamodo` / `attack_spell` / `defense_mamodo` / `defense_spell`,不依賴前一個快照。
  - 不防禦時防禦方只放「不防禦」虛線框(沒有特定的魔物);魔物效果攻擊的戰術位置放明細 `fixed` 項的來源卡。
  - 結果文字:攻擊成功 / 防禦成功(同值加小字「同值・防禦方勝」)/ 攻擊無效;被無效的一方蓋「無效」戳記。
- **傷害能量**:`damage_dealt`、`mamodo_injured`、因傷害的 `mamodo_discarded` 各插一段阻塞演出,發光球自畫面中央飛向該方 `.book-cover` 或該魔物槽,命中爆光。起點固定在中央,因為傷害來源不一定在場上。傷害音效隨這一格,文字聚焦另起一格。戰鬥傷害通常要先等保護決策,能量多半在決策後那一批。
- **保護**(`protected`,事件帶 `target` / `target_slot` / `target_player`):保護者在 `player` 的場上,對象在 `target_player` 的場上(P-027 以對手的魔物保護時兩者不同,保護者從對手場上移到受方魔書前,再回到對手的原位)。保護決策的選項依各自的 `player` 在對應的場上發光,不需另外處理。
  - 複製保護者的盤面元素,放進只負責移動的 `.fx-guard-wrap`(以中心定位;卡保留自己的 class,負傷者維持橫置),移到對象正前方並朝中央偏移;原元素暫時隱藏。
  - 接著打在它身上的能量改打在複製品。命中後:負傷則原地轉成橫置再回原位;送墓則原地淡出。
  - 回到原位後複製品留著,重繪後才移除(`clearGuardLeftovers`),避免露出重繪前的舊樣子。沒有能量時在重繪前回原位。
  - 複製品不在 `#board` 底下,盤面卡片的尺寸與隱藏規則也套到 `.fx-guard`。

## 檢視對手頁面對話框(E-014 / M-018)

- `applyPayload` 在 `Anim.apply` 回傳的 promise 完成後(聚焦、阻塞演出、重繪都結束),從這批新事件挑出含 `cards` 的 `pages_peeked`,以 `showPeek` 經資訊對話框(`showInfo("peek", …)`)顯示,按鈕文字為「確定」。
- 只對即時批次(`actor` 不為 null):開局、金手指同步、重連的 welcome 都沒有行動者;`fetchMissedEvents` 補回的事件只進記錄,不經動畫管線,因此重新整理後不會重跳。
- 是否跳出只看事件是否帶 `cards`:伺服器已依視角過濾(本機全視角原樣回傳),前端不比對 viewer。被檢視方與觀戰者收到的事件沒有 `cards`,只留記錄。
- 檢視不是決策,對局不等待對話框;卡片可點開放大檢視(`#zoom-overlay` 疊在 `#info-overlay` 之上)。
- 同一列的卡等高(`.peek-item .card { flex: 1 }`):效果文長短不同時,魔力徽章與卡號仍對齊在底部(使用者指出,mj12-cards 期間修正)。

## 對手行動聚焦展示

- **分類表集中在 `anim.js`**:
  - `CARD_EVENTS`:卡片聚焦的事件,以及要展示的卡號。
  - `TEXT_EVENTS`:文字聚焦的事件。
  - 未列入的事件不聚焦,只進行動記錄。新增事件時在這裡補上。
- **時間軸**:
  - `turn_started` 一律插入一格回合開始橫幅(不論 `actor`,只看聚焦設定與追趕),自成一格;開局的第 1 回合也會顯示。
  - 卡片事件開新的一格;之後的文字事件併入為結果行。
  - 擲硬幣 / 魔力對決會結束目前這格,之後的文字另起一格。
  - 說明文字沿用行動記錄的 `logLine(ev)`,卡圖、卡名、效果文取自 `CARDS` / `ZH`。
- **要不要聚焦**:
  - `actor` 不是自己:卡片與文字事件都聚焦。
  - `actor` 是自己:只取不利結果(`unfavorable`)。
  - `actor` 為 null(金手指、開局):不聚焦。
  - 本機模式與觀戰視為沒有自己(`selfPlayer()` 為 null)。
  - MP 增減只在 `reason` 為卡號(效果造成)時列出,支付費用不列。
- **效果來源卡格**(effect-visibility):`effectSource(ev)` 依 `SOURCE_FIELD` 從事件取來源卡號(`source` / `card` / 卡號格式的 `reason`)。來源卡與目前卡片格的卡不同時另起卡片格(標題「效果生效」,`effect_blocked` 為「效果被擋下」),不經 `actor` 的不利過濾;相同時併入。常駐效果、待命 / ステイ與戰鬥後附加效果的事件本來就帶來源,所以不需要新的「效果發動」事件;P-013 因自己的行動觸發時原本只是一行併在別格的文字,玩家沒發現。`Anim.timeline` 匯出供測試直接驗證分格。
- **誘發的效果**(simultaneous-trigger-order):`trigger_resolving` 另起卡片格並記在 `announced`,同一張卡之後的結果不再另起,所以擲硬幣之前就看得到來源卡,而且只聚焦一次。
  - 含 `trigger_resolving` 的批次,效果造成的 `pages_turned` 與 `mp_changed` 放進所屬格的 `step.fx`(沒有格子時自成 `fx` 格),聚焦後以 `playOverlays` 播放並等 `flowMs`;重繪後不再播。此時盤面還沒重繪,特效只依賴魔書與 MP 的位置。其他批次照舊在重繪後播放。
  - 順序決策的 `info.cause` 由 `triggerCauseText` 寫成「誘發原因」。
- **停留時間**:標準 2000ms(只有 pass 的格 1000ms),快為一半。
  - 排隊 ≥ 2 批時自動用快。
  - ≥ 5 批時跳過該批聚焦(最後一批仍播)。
  - 分頁在背景時不聚焦。
- **遮罩**:`#spotlight` 蓋住盤面,點擊即結束目前這格,也避免按到尚未重繪的過時按鈕。`data-ms` 記錄這格的停留時間(測試用)。
- `Anim.idle()`:目前排隊的播放全部結束時完成,測試用來等開局橫幅播完。

## 演出設定

- 存於 localStorage:`gash-spotlight`(normal / fast / off,缺省 normal)、`gash-motion`(on / off / system,缺省 system)。
- `motionOff()`:設定優先,system 時依 `prefers-reduced-motion`。
- CSS 動畫只看 `html.motion-off`(由 `applyMotionClass()` 在啟動、設定變更、系統偏好變更時切換),不直接用 media query,遊戲內的「開」才能蓋過系統偏好。
- 聚焦不屬於動畫:動畫關時仍顯示,只因 `motion-off` 而沒有淡入。
- 瀏覽器測試的 fixture 預設 `gash-spotlight=off`(本機模式雙方都會聚焦,遮罩會擋住操作);聚焦的測試另外開啟。
- `gash-sound`(on / off,缺省 on):音效開關,見「音效」。

## 音效(`frontend/sound.js`)

- **Web Audio 即時合成**:每個音效是幾個短音(波形、起訖頻率、音量包絡)與帶通噪音的組合,播放時才建立節點;不使用音檔,沒有授權與下載量的負擔。主增益固定約 0.25,不提供音量調整,要靜音用設定關掉。
- **啟用**:瀏覽器要求使用者互動後才能出聲,第一次 `pointerdown` / `keydown` 時建立並 `resume()` `AudioContext`;之前(例如重新整理後直接回到對局)的音效靜默略過。
- **對照表**:`CUES` 把事件對到音效種類,`PRIORITY` 由重到輕排列,`pick(events, me)` 在一組事件中取最重要的一個。與 `anim.js` 的聚焦分類各自獨立:聚焦只展示對手行動與對自己不利的結果,音效則自己的行動也響。`mp_changed`、`turn_started`、待命與修正等不響(太頻繁,回合開始由「輪到你」涵蓋)。
- **時間點**(在 `Anim.run` 內,跟著畫面):
  - 時間軸每一格記錄它包含的事件(`step.events`),該格出現時播放;擲硬幣與魔力對決在阻塞演出開始時播放。
  - 沒有被任何一格或演出用掉的事件,在重繪時合為一個時間點播放。
  - `actor` 為 null 的批次(開局、金手指、重連的全量快照)不播放。
  - 音效不看聚焦與動畫設定,只看 `pref("sound")`。
- **輪到你**:重繪後比較 `awaitedPlayer(prevState)` 與 `awaitedPlayer(S)`,從別人變成自己時播放 `your_turn`;同一批已有行動音效時延後 350ms。只在有自己的視角(`selfPlayer()` 不為 null)播放,本機模式與觀戰不播。
- **測試**:`Sfx.played` 記錄每次決定播放的音效名稱(音效開啟時才記,不論瀏覽器是否允許出聲),瀏覽器測試以它驗證,不量測實際聲音。

## 回合與時機指示

- **單一來源**:`currentTiming()`(start / nonbattle / battle_in / defense / effects / end / over)與 `awaitedPlayer()` 由快照推得,區塊標示、時機指示、回合轉盤、行動欄提示共用。
  - 結束階段沒有自己的 `phase` 值:引擎在結束處理期間 `phase` 仍為 battle,只有魔物消失處理等待選頁時停下,以 `pending.kind == "deploy_page"` 判斷為 end。
  - `awaitedPlayer()` 與伺服器的 `awaited_player` 同一規則。
- **魔物位置**:盤面依快照魔物槽的 `column` 排列(魔物離場後那一欄留空,其他魔物不移動);沒有 `column` 時退回清單順序。
- **區塊**:「行動中」依 `awaitedPlayer()`;輪到可操作的一方時行動欄加 `mine`。回合玩家不再在區塊名稱旁標示,改由回合轉盤表示。
- **回合轉盤**(`renderTurnDial`,行動欄左端,取代摘要文字):
  - 行動欄拆成常駐的 `#turn-cluster` 與每次重建的 `#action-main`;轉盤不隨 `renderActionBar` 重建,旋轉才有動畫。
  - 橢圓(寬螢幕約 132×70、手機約 88×48,使用者要求降低高度)。`.dial-ring` 外圈與順時鐘箭頭固定(SVG 以 `preserveAspectRatio="none"` 隨橢圓拉伸、`non-scaling-stroke` 維持線寬;箭頭分左右兩段弧,避開標籤會停留的上、下、左下、右上);`.dial-center` 依 `data-phase` 顯示綠底「非戰鬥」/ 紅底「戰鬥中」/「開始階段」/「結束階段」。
  - 「回合玩家」標籤沿橢圓邊緣移動:`--dial-angle` 以 `@property` 登記為角度才能轉場,位置用 `sin()`/`cos()` 計算。標籤維持正向,三角箭頭只朝上或朝下(`.dial-tab.up`,回合玩家在上方時朝上),傾斜時也不歪(使用者指定)。需要支援 `@property` 與 CSS 三角函數的瀏覽器。
  - 角度:回合玩家在下方 0°、上方 180°;非戰鬥中(或結束階段)`consecutive_passes >= 1` 加 45°。戰鬥中不加(宣告攻擊時次數已歸零)。角度累計保存:目標為目前 − 45° 時反向轉回,其餘一律順時鐘前進到等值角度,所以換人時從 45° 繼續轉到 180°。第一次繪製或換房時不做動畫,動畫關閉時不做 transition。
  - 右側「行動玩家」三角箭頭指向 `awaitedPlayer()` 所在的一側;傾斜時下方以小字提示再 pass 就換誰的回合(依觀看者稱呼對手 / 你 / 玩家名)。不用滑鼠提示,觸控也看得到。
  - 「行動玩家」與提示所在的 `.turn-side` 固定寬度(寬螢幕 170px、窄螢幕 84px),提示在欄內換行。原本只有最大寬度,提示出現、消失或長短改變時欄寬跟著變,把 `#action-main` 的選項按鈕左右推動(使用者 2026-11-01 回報,`action-bar-stable`)。
  - 原摘要 `actionSummary()` 作為 `#turn-cluster` 的 `aria-label`。
  - 位置的決定經過:中線正中央上下緊貼魔物欄、會蓋到卡;中線右端太小、文字被蓋、英日文出框;使用者確認改為放大放在行動欄(Confirmed)。
- **時機指示**:`#timing-track` 在中線(`#battle-stage`)內、對決內容之上。窄螢幕時只顯示當下所在的一層,維持單行:不在戰鬥中時收起「戰鬥中」的子步驟;在戰鬥中時收起外層的開始、戰鬥階段與結束,只留「非戰鬥中 ⇄ 戰鬥中:開始確認 → 防禦 → 效果」。步驟文字不斷行,更窄的螢幕上只在步驟之間換行。`#battle-stage` 設 `flex-shrink: 0`,盤面比視窗高時不被壓扁。
- **行動欄**:
  - 行動欄底色深,行動選項用淺色按鈕(主要選項淺橘)做出對比;「展開提示」為虛線外框、透明底,和選項區分;三角箭頭用亮金色。只限行動欄,放大檢視與對話框的按鈕不變。
  - Pass 與同意進入戰鬥按鈕內兩行,下行小字附註(`ui.pass_note.*`、`ui.allow_battle_note`):Pass 依時機與是否回合玩家選「不進行自己回合行動 / 不進行對手回合行動 / 不使用戰鬥中效果」;「不防禦」沒有附註。
  - 詳細提示只對可操作的一方,條目依時機與是否回合玩家取自 `HINTS`(內容對應規則書「戰鬥階段可做的事」),展開狀態存 `gash-action-hints`,缺省收起。
- **可用卡發光**:`markUsable` 對可操作的一方的場上魔物、搭檔與翻開頁,以 `zoomActions(ctx)` 的按鈕判斷,有任一啟用即加 `usable`。發光與放大檢視按鈕同一套判斷,前端判斷不精確的地方兩者一起錯,修一處即可:
  - 搭檔卡:對應魔物須在場上且未裝搭檔。
  - 事件卡:依「自己的回合 / 對手的回合」圖示與是否回合玩家。
  - 魔物卡不判斷場上是否已滿:M-007 / M-010 / M-027 可疊放,前端無從得知,以伺服器為準。

## 停用按鈕的原因(disabled-reasons)

- 放大檢視的停用按鈕一律附原因(`.zoom-reason`,在按鈕旁;觸控沒有 hover)。新手回饋:賈修的效果在非戰鬥時灰掉卻沒有說明。
- 啟動效果:`abilityUsableNow(p, ab, used, block)` 先看快照的 `ability_block`(`ABILITY_BLOCK_KEYS` 對應文字,MP 帶數值),再看時機(`waitReason`:等待決策 → 開始階段 → 戰鬥中未到效果步驟 → 不是自己的行動),最後退回規格判斷(沒有 `ability_block` 時)。卡的固定限制(只能戰鬥中等)優先於時機,玩家先知道卡的用法。
- MP 不足統一用 `ui.spell.mp`(「MP 不足(目前 m,需要 n)」,`mpReason`),效果、魔物效果攻擊 / 防禦、事件卡與戰術一致。
- 翻開頁:`pageButtons` 沒有任何按鈕、不是防禦步驟的防方時,以 `idlePageButton` 加主要動作的停用按鈕(放出 / 使用 / 攻擊 / 防禦,原因見 change design D4)。原本「不可行動時無按鈕」,點開也看不出為什麼不能用;使用者選擇顯示停用按鈕(Confirmed)。發光只看啟用的按鈕,盤面不變。

## 卡片行動選單(card-action-menu)

- 新手回饋:每次「點卡 → 全畫面放大檢視 → 按動作」打斷操作。explore 比較其他卡牌遊戲後,使用者選擇點卡時在卡旁跳出動作選單(點一下的意義固定為「叫出這張卡能做的事」,不依模式改變),寬螢幕的詳情面板另做(Confirmed)。
- 單一入口:`cardEl` 的點擊呼叫 `openCardMenu(el, num, ctx)`,按鈕與放大檢視同一套(`pickButtons` + `zoomActions`),最後加「詳情」;沒有按鈕時直接 `zoom`。卡片元素記下 `_ctxKey`(ctx 的 JSON),`render()` 結束時 `refreshCardMenu` 依它找回錨點並重算,找不到或沒有按鈕就關閉。
- 位置:`position: fixed`,卡片下方置中,放不下改上方,四邊夾在畫面內 8px;z-index 57(魔書網格 55 之上、放大檢視開啟時關閉選單)。點選單外(點另一張有 ctx 的卡除外)、Esc(capture,不傳給魔書網格等)、視窗縮放、執行行動、開放大檢視時關閉。
- 棄牌區視窗:可選的卡改帶 ctx 走選單,視窗保持開著;`choosePick` 送出後一併關閉決策對話框(與魔書網格相同)。原本棄牌區沒有關閉方式,靠「點任何卡就關閉」;改為保持開著後,`showDialog` 加 `dismissable`(棄牌區用):點空白、Esc(放大檢視未開時)或「關閉」按鈕關閉。決策對話框不加,避免誤關。使用者抽查時發現點空白不會關閉。
- 停用原因以小字寫在選單按鈕下方(寬螢幕有詳情面板後仍保留);預估合計魔力等明細在放大檢視與寬螢幕的詳情面板。

## 寬螢幕的卡片詳情面板(card-detail-panel)

- 右欄 `#log-panel` 上方的 `#detail-panel`(`flex: 0 0 45%`,內部捲動),下方為行動記錄;`max-width: 700px` 時隱藏。固定高度而不是有卡才展開:懸停會頻繁換卡,記錄不該被推動(使用者選擇,Confirmed)。
- 顯示 `DETAIL_HOVER ?? DETAIL`。`cardEl` 的點擊先 `setDetail(num, ctx)` 再開行動選單;懸停以 `#board` 與 `#log` 上的 `mouseover` / `mouseout` 委派,取最近帶 `_num` 的元素(卡片、`linkCardNames` 的卡名 span);卡背沒有 `_num`,不改變面板。浮層蓋住盤面時事件到不了,不需特別處理。
- 內容:不帶 ctx 的 `cardEl`(點了直接放大檢視)、`zoomDetails(num, ctx)` 與疊放清單(`stackListEl`,與放大檢視共用,點了的看法由呼叫端決定)。`render()` 結束時重繪;`zoomActions(ctx)` 回 `gone` 時把 ctx 清為 null,只留卡面。`leaveRoom` 清空。
- 卡旁行動選單的停用原因保留(explore 決定:原因就在按鈕旁最直接,面板也有明細)。

## 長按看詳情(card-long-press)

- 使用者回饋:有行動的卡點一下先出選單,手機(沒有詳情面板)看詳情要點兩下。比較其他卡牌遊戲(Hearthstone、Legends of Runeterra、MTG Arena、Master Duel 普遍「點一下操作、長按看詳情」)後採長按,點一下與選單的「詳情」不變(Confirmed)。
- `bindLongPress(el, num, ctx)`(`cardEl` 中,構築器的卡除外):非滑鼠的 `pointerdown` 起算 450ms,`pointermove` 超過 10px、`pointerup` / `pointercancel` / `pointerleave` 取消;觸發時關閉選單、`setDetail` 並 `zoom`。放開後的 click 以捕獲階段 `stopImmediatePropagation` 吞掉(另設的 `onclick` 也不觸發),標記在下一次 `pointerdown` 重設。
- `contextmenu` 一律 `preventDefault`;來自滑鼠時直接放大(右鍵),觸控交給計時避免開兩次。`.card` 設 `user-select: none` 與 `-webkit-touch-callout: none`(iOS 專用,Chromium 測不到,需實機確認)。

## 放大檢視的關閉(zoom-close)

- 新手回饋(v1.3.0):放大檢視沒有明顯的關閉鈕,Esc 也關不掉;原本只能點背景,畫面上沒有任何提示,手機上卡面幾乎滿版,背景也不好點。
- `#zoom-close`(44×44)貼著卡面右上角的外側:寬螢幕在卡面右側、與上緣對齊,寬度 ≤420px 改在卡面右上角的正上方(卡面固定 300px,右側放不下)。不放在卡面裡,因為戰術卡卡圖右上角是費用。最初放在畫面右上角,使用者回饋寬螢幕離卡面太遠(Confirmed)。
- `#zoom-frame`(`position: relative`)包住 `#zoom-card` 與 `#zoom-close`,按鈕以 frame 為基準定位。不能放進 `#zoom-card`:它有 `overflow-y: auto`,超出卡面的按鈕會被裁掉、點不到(測試以 `elementFromPoint` 檢查);`renderZoom` 也會清空它。四語的 `aria-label` / `title` 在 `renderZoom` 以 `t("ui.close")` 設定。點擊冒泡到 overlay 的 `closeZoom`。
- Esc:document keydown 的 capture 監聽,放大檢視開著時 `closeZoom` 並 `stopImmediatePropagation`。一定要攔下:`#dialog-overlay`(棄牌區視窗)的 Esc 在 bubble 階段只檢查「放大檢視是否關閉」,capture 已經關掉放大檢視,不攔就會連視窗一起關;魔書翻閱的 Esc(回到目前頁)同理。卡片行動選單的 Esc 監聽也在 capture,兩者不會同時開著。

## 戰術的預估合計魔力(spell-power-preview)

- `zoomDetails` 對自己的攻防戰術列出 `users[].power_breakdown`:一隻可用魔物一段「預估合計魔力 N」,兩隻以上各一段「《魔物》的預估合計魔力 N」,條目沿用 `breakdown.*`(戰術自身確定的宣告時加成也以既有的 `breakdown.spell_bonus` / `breakdown.defense_self` 顯示);段落後註明「不含擲硬幣與戰鬥中的效果」(consequence-preview 起;原為「不含宣告時與戰鬥中的效果」)。新手回饋希望宣告前就能估算合計魔力。
- `pickSpellUser` 的魔物附註有預估時為「合計 N・費用 M」(`ui.spell_user_note`)。

## 開始階段的翻頁提醒(flip-hint)

- 新手回饋:開始階段初見只有「不翻頁」,要先按魔書的箭頭才出現「翻 N 張」。使用者決定維持依翻閱位置選張數的做法,只加提醒。
- 停在目前頁、`maxFlips(pos) > 0` 時,「不翻頁」以 `addBtn` 的兩行附註寫「按魔書的 › 往後翻閱,選擇翻幾張(最多 N 張)」;翻了會落敗的加註(consequence-preview)優先。
- `renderBookBlock` 的「›」:開始階段、回合玩家且自己能操作、沒有 pending、翻閱位置未達上限時加 `.flip-glow`(金色外框與光暈脈動;`html.motion-off` 時靜態)。翻閱到上限或不能翻頁時自然不發光。最初用頁面的琥珀色,深色書皮上不明顯,改為亮金色。
- `maxFlips(pos)`(`min(3, floor((32 - pos) / 2))`)抽成共用函式,行動欄與發光判斷一致。

## 進入戰鬥確認的用語(battle-in-options)

- 用語依規則原文(atwiki 規則頁「④バトル・インの確認」):步驟是「バトル・インの確認」(回合玩家問「バトル・インしていいですか?」),「バトル・イン」是回合玩家使用攻擊效果進入戰鬥;非回合玩家插入行動時確認無效。原本的「戰鬥開始確認 / バトル開始の確認 / BATTLE start check」與「迎戰 / 受けて立つ / Accept」都不是規則用語(「迎戰」是使用者早期翻譯バトル・イン的用詞)。
- 三個用語分開(使用者採用):步驟「進入戰鬥確認 / バトル・インの確認 / Battle-in check」;非回合玩家的按鈕「同意進入戰鬥 / バトル・インを認める / Allow battle-in」(他是同意對方進入戰鬥,不是自己進入戰鬥);進入戰鬥「進入戰鬥 / バトル・イン / Battle in」(行動記錄「進入戰鬥!…」)。
- 新手回饋「迎戰」之後才選防禦而混淆:附註改為「接著宣告防禦;或插入行動使確認無效」(使用者要求同意進入戰鬥的選項也提醒可以插入行動),對決舞台的提示說明可以同意進入戰鬥、下一步宣告防禦,或用其他行動讓確認無效。
- 不提供「進入戰鬥,不防禦」:進入戰鬥後到防禦步驟之間,引擎還要處理攻擊的宣告時效果(擲硬幣的「不能防禦」、加魔力、攻方的選擇、防方的ジャマー),不能完全合併成一步;曾實作預先決定不防禦,使用者決定不加只合併一半的選項。

## 自動 pass(auto-pass)

- 使用者回饋:非回合玩家能用的行動不多,卻在回合玩家每個行動之後、進入戰鬥確認、防禦步驟、效果步驟輪流時都被詢問,只能一直按 pass。新手回饋也希望一眼看出有沒有能做的事。
- 快照 `idle.auto` 存在(沒有其他可用行動)時,`scheduleAutoPass` 以 `event_count` 與指令為鍵建立倒數(同鍵不重建),等 `Anim.idle()` 後開始;100ms 一個 tick 累計 3 秒(`AUTO_PASS_MS`;使用者試過後由 2 秒改為 3 秒),`ZOOM` 或 `CARD_MENU` 開著時歸零(查看卡片時暫停、關閉後重新倒數 3 秒,使用者決定)。送出前再確認鍵相同、沒有送出中的指令(`SENDING`)、開關仍開;玩家自己回應後狀態前進、鍵不同,倒數自然失效,不會重複送出。
- 開關在行動欄(回應按鈕旁),對局中的玩家(含本機模式)一直顯示,觀戰者不顯示;`localStorage` 的 `gash-auto-pass`,所有模式預設開啟(使用者決定,知悉資訊外洩)。窄螢幕也顯示完整的句子,縮小為 11px、可換行(最初只顯示「自動」,使用者回饋看不出意思;13px 的完整句子會超出畫面)。倒數中顯示「即將自動 pass…」。
- `idle.has_actions` 時行動欄提示「有可以使用的效果或行動」,不列出內容(使用者決定)。
- 參考遊戲王 Master Duel 的「發動確認」(Auto / ON / OFF):有沒有能發動的卡由系統判斷,停頓同樣會透露資訊,交給玩家設定。這裡只做開關,關閉就等於每個時機都詢問。
- 瀏覽器測試預設關閉(`conftest` 的 `AUTO_PASS_OFF_SCRIPT`,只在尚未設定時寫入),否則既有測試的回應會被自動送出;自動 pass 的測試自行開啟。

## 頂欄的換行(topbar-wrap)

- 使用者回報(日文、寬度約 800px):回合、階段、等待狀態被壓成一字一行的直排,「CARD BATTLE」拆成兩行,按鈕被推出畫面。原因是 `#topbar` 只有 ≤700px 才換行,按鈕 `flex-shrink: 0` 不讓寬度,可縮小的文字欄位被壓到 min-content;按鈕陸續增加(演出、語言、作用中效果、金手指、棄權)後,約 700–1300px 已經塞不下。
- `#topbar` 一律 `flex-wrap: wrap`(`row-gap` 6px);≥701px 時文字欄位(`#topbar > span`)與 `#title` `white-space: nowrap; flex-shrink: 0`,放不下時整個項目換到下一行。手機版(≤700px)維持原規則(只留徽章、可換行),不加 nowrap,避免單一欄位比畫面寬。
- 中等寬度頂欄變兩行(第一行標題與狀態,第二行按鈕);若覺得太佔空間,再考慮把次要按鈕收進選單(使用者選了改動最小的做法)。
- 測試(`tests/test_topbar_wrap_ui.py`)以 Range 的行框數判定單行:垂直範圍重疊的行框算同一行(標題字大小不同、同一基線)。

## 後果預告(consequence-preview)

- 新手回饋(評論 8–10):資訊透明度進步了,下一步是「按下去會發生什麼」。使用者決定只提示會離場或可能敗北的後果(Confirmed)。
- **保護**:`pickWarning(ctx)` 以 `pickValue` 找到決策選項,選項有 `leaves` 時回傳「⚠ 保護後這隻魔物會被棄掉({原因})」;原因 `injured` 為「已負傷」,卡號為「{卡名} {卡號}」。`pickButtons` 把它放在「選擇」按鈕的 `warning`,卡片行動選單(`.card-menu-warning`)與放大檢視(`.zoom-warning`)畫在按鈕上方,詳情面板(`.detail-warning`)畫在卡面下方。警告不取代「選擇」:卡片行動選單本來就要再按一次「選擇」,已經是確認點,不另加確認步驟(Confirmed)。
- **翻頁**:開始階段的翻頁按鈕依 `flip_end_loses[張數]` 加附註「⚠ 翻頁後,本回合結束時將因無頁可翻而落敗」(`addBtn` 的兩行附註,`.flip-loses` 以危險色顯示)。
- 不保護會使魔書耗盡的提示原本就有(「保護決策顯示傷害」),不重複。

## 指令送出中(command-busy)

- `send()` 期間 `SENDING` > 0,`<body>` 加 `sending`:CSS 對行動欄、決策對話框、放大檢視的按鈕與 `.pickable` 設 `pointer-events: none`。以 CSS 一處涵蓋,不逐一改 `disabled`(入口多、每次重繪重建,漏改就失效);鍵盤等 CSS 擋不到的途徑由 `send()` 開頭的檢查擋下。新手回饋:回應前畫面不變,以為沒按到又按一次,第二次被拒並跳錯誤。
- 「處理中…」(`.sending-note`,`ui.sending`)在送出 200 毫秒後才放進行動欄,避免快速回應時閃現;行動欄重建時若已過延遲則保留。回應或錯誤時(含連線失敗)一律解除。
- 只包對局指令;金手指有自己的 `CHEAT.busy`,建房、牌桌選擇不變。

## 終局(endgame-clarity)

- **魔書進度**:`pos > book_size` 時區塊標題的魔書進度整段換成「魔書耗盡」(`ui.book_exhausted`),不接在「魔書」之後,避免「魔書 魔書耗盡」。
- **勝負原因**:`endReasonText(winner, reason)` 以 `ui.reason.*` 的 `{player}` 帶入敗方(`1 - winner`)的 `pname`;頂欄、行動記錄、結算面板共用。原本「對手魔書無法再翻頁」是勝方視角,敗方與觀戰者看到時讀不通(新手回饋)。
- **最後一對頁警示**:`renderActionBar` 在 `iControl(turn_player)` 且快照 `end_flip_loses` 時放 `.end-flip-warning`(佔滿一行,紅底);觀戰者與對手不顯示。Pass 的附註在「非戰鬥、輪到回合玩家、`consecutive_passes === 1`」時換成 `ui.pass_note.end_flip_loses`(此時 pass 就結束戰鬥階段)。對手 pass 結束回合使自己落敗的情況,由警示本身說明。
- **結算面板**:用資訊對話框(`showInfo`,kind `result`),狀態更新時由 `renderTopbar` 重繪(牌桌對方的選擇會變)。
  - 時機:`applyPayload` 在演出與飛卡特效結束後呼叫 `maybeShowResult`;`RESULT_SEEN` 記住已自動跳出的房號,同一局只跳一次,接回已結束的房間也會跳出。只在對局畫面顯示:`show()` 切到其他畫面時關閉,`maybeShowResult` 在對局畫面隱藏時不跳出(牌桌對方離開、自己成為開桌者進入等待畫面時,舊的終局快照還在)。
  - 關閉後頂欄勝負文字旁出現 `.result-reopen`「結算」重新開啟。
  - 內容只用快照:勝利 / 落敗(玩家視角)或「{玩家} 獲勝」(本機、觀戰)、原因、回合數、雙方剩餘頁數(`book_size - pos`,下限 0)與場上魔物數、NPC 牌組。「關鍵戰鬥」不做:要挑出關鍵的一場需另訂標準,行動記錄已可點開每場魔力勝負(Confirmed,使用者同意)。
  - 按鈕:`LAST_SETUP` 記住這次載入中最後一次 `startNpcWith` / `startLocalWith` 的開局 payload(只在記憶體),模式相同且是玩家(NPC 視角 0、本機 all)時提供「再戰」/「再來一場」,以同一個 payload 開新房(NPC 隨機牌組送的是候選清單,伺服器重新抽選);沒有就只有「返回首頁」(`leaveRoom`)。牌桌改放既有的 `tableChoiceEl`,動作列不再顯示。朋友對戰的再戰需要雙方同意與新房流程,不在範圍內(Confirmed)。

## 分頁的對局身分(fix-session-identity)

- 身分(房號、座位、token)寫入 `sessionStorage["gash-session"]`(分頁各自一份、重新整理後仍在)與 `localStorage["gash-room-<房號>"]`(瀏覽器記得的房間);`loadSession(code)` 先用分頁身分(同一房時),否則用 `localStorage`。`leaveRoom` 清除分頁身分。
- 原因:v1.3.0 只存 `localStorage`,同一個瀏覽器另一個分頁加入同一房會蓋掉,重新整理後身分變成對方(使用者回報)。限制:同一個瀏覽器兩方都在時,首頁返回 / 新分頁接回的是最後寫入的一方。
- 測試:多分頁時背景分頁的 requestAnimationFrame 暫停,`wait_for_function` 用 `polling=100`。

## 接回對局的連線失敗與心跳(fix-reconnect)

- `roomGone(err)`:只有 `room.not_found` / `room.bad_token` 代表房間不在或身分無效。`api()` 收到非 JSON(代理錯誤頁)拋出不帶錯誤碼的錯誤;`fetch` 失敗原樣拋出,兩者都不刪身分。原本任何錯誤都刪身分回首頁:網路不穩或 Cloudflare 502 / 524 時,玩家回不了仍在進行的對局,牌桌也一直顯示他的名字(使用者回報)。
- `resumeRoom` 非 `roomGone` 的錯誤:顯示 `#reconnect-overlay` 並依 `RECONNECT_DELAYS_MS`(2、4、8、15、30 秒,之後 30 秒)重試;「回首頁」停止重試、保留身分。`refreshResumeRooms` 同樣只在 `roomGone` 時移除記錄。
- WebSocket 心跳:`onopen` 起每 25 秒送 `"ping"`,`onclose` 停止;伺服器接收迴圈本來就忽略內容。部署經 Cloudflare Tunnel,閒置的 WebSocket 約 100 秒會被切斷。
- 測試可用 `window.__reconnectDelays`、`window.__wsHeartbeatMs` 縮短時間。

## 棄權與對手沒有回應(forfeit-and-absence)

- 頂欄「棄權」(`#forfeit`,離開房間旁):玩家視角、對局中、非自由調查時間才顯示;以決策對話框確認(可取消),經 `roomAction("forfeit")` 送出。
- `R.unresponsive[對手]` 時行動欄最上方 `.absence-prompt`:「結束對局(判對手落敗)」「繼續等」,與輪到誰無關都顯示。
- WebSocket 以 4404(房間已關閉)或 4401(房間不存在 / 身分無效)關閉時不重連,移除記錄、`leaveRoom`、提示;4401 原本會無限重連。
- 勝負原因 `ui.reason.forfeit` / `ui.reason.absent` 點名敗方(`endReasonText`)。

## 規則頁

- **內容**:`frontend/i18n/rules.<lang>.json`,依語言分檔,結構為 `sections[{id, title, blocks}]`。block 有五種:段落 `p`、條列 `list`、範例卡 `figure`、圖示對照 `icons`、賽季表 `seasons`。渲染一律用 DOM,不拼 HTML。
- **與規則的關係**:規則頁是依本遊戲實作寫給玩家讀的說明,權威仍是 `game-engine` 規格。
  - 規格或卡池改動時(新增機制、改變流程),要同步更新規則頁。
  - 測試檢查每種語言的內容都不出現卡池外的機制(石版、W / VS / S / H 魔物、MJ12、巴爾肯、飛行,依語言的稱呼,見 `tests/test_i18n_languages.py` 的 `ABSENT`)。卡池擴充到這些機制時,要從禁止清單移除並補上說明。
  - 繁中、英文、日文三種撰寫的內容檔段落 id、順序與 block 種類一致;改一種語言的段落結構時,其他語言要一起改。簡中 `rules.zh-CN.json` 由 `tools/build_zh_cn.py` 自繁中產生,改了繁中要重跑。
- **連結**:`RULE_LINKS`(`app.js`)把時機指示的步驟與行動欄提示對應到段落 id;測試檢查每一步、每一條提示都有連結,且指到存在的段落。`openRules(sectionId)` 開啟覆蓋層並捲動到段落,目錄依內容區頂端的段落標示。
- **卡面圖示**:
  - 卡圖是另外安裝的外部資源,repo 不放任何由卡圖衍生的圖檔。
  - `ART_BOXES` 記錄範例卡(M-001、S-001、S-026、M-026)上各圖示的像素框(以 465×679 卡圖為準),範例卡的框線標記與圖示對照的 CSS 裁切共用它;換卡圖版本時只需調整這裡。
  - 每張範例卡先以 `Image` 探測,載入失敗時改用文字標籤並提示卡圖未安裝。
- **賽季表**(`renderRuleSeasons`):
  - 由 `data/seasons.json` 與卡片資料產生,不寫在內容檔:補卡或調整範圍時只改定義檔,四種語言一起更新。內容檔只放說明文字與表頭、註記的標籤(`seasons` 物件,比照 `figure`)。
  - 範圍從 001 開始累積到該賽季的上限;該賽季沒有的前綴顯示「—」。前綴欄順序固定為 M、S、P、E、PR、Ex,定義檔出現新前綴時接在後面。
  - 「新增產品」:一個產品的賽季是收錄卡中最晚的卡的賽季(`cardSeason`),順序依 `pool-filters.json`。虛擬產品 Ex 卡與特典カード跨賽季,不列(範圍由 Ex、PR 欄表示);再收錄產品本來就不在 `pool-filters.json`。不直接用 `products` 的排序號當賽季,因為那是呈現用的分組。
  - 只列 `selectable` 的賽季(season4-card-data,2026-11-07):第 4 賽季的定義先加入、效果分批實作期間還不能選,表上若出現這一列,會和「目前不能選」的註明矛盾;開放時把 4 加入 `selectable` 就會出現。不採用「列出但標示尚未開放」:這一列的範圍與產品對還不能用的玩家沒有幫助。
  - `special` 的卡都在表下註明,同一賽季的卡併成一句(以 `ui.sep.list` 分隔):屬於可選賽季的(Ex-100、Ex-101 → 3)用 `note_selectable` 只寫所屬賽季,因為它們的卡號不在該賽季的 Ex 範圍內,表格本身看不出來;屬於不可選賽季的(Ex-000、Ex-099 → 4)用 `note` 另註目前不能選。英文的 `note` 因為一句列多張卡,改成「Season {n} cards (not selectable yet): {card}.」。
  - 入口:四個設定頁的賽季選單旁的「?」與構築器的賽季標示,都 `openRules("seasons")`。
- **用語**:卡片圖示一律用卡面上的稱呼(「攻(A)」「防(D)」「BATTLE」「NO BATTLE」「CUT-IN」;中文說明依序為非戰鬥、戰鬥、干擾,ジャマー的中文用「干擾」(使用者指定,2026-11-07),效果文的「ジャマー効果」譯為「干擾效果」),行動欄提示也一樣。「攻(A)」「防(D)」在攻防用的戰術與事件卡、非戰鬥戰術上意思不同,規則頁的「卡面圖示」一節說明。

## 意見回報

- **設定**:`app.js` 開頭的 `FEEDBACK`(`formUrl`、`contextEntry`、`issuesUrl`)。表單網址公開無妨,所以放前端常數、不放伺服器設定;`formUrl` 空白時只顯示 GitHub 管道。
- **環境資訊**:`feedbackContext()` 產生給開發者看的一行文字,不翻譯,格式 `lang=…; mode=…; room=…; turn=…; phase=…; ua=…`(沒有對局時只有 `lang`、`ua`;`ua` 放最後,因為它本身含「; 」)。
  - 帶房號:有房號才能對照伺服器記錄,而且加入連結本身就含房號。
  - 不帶 token、暱稱、牌組內容。
  - 以 Google 表單預填網址帶入(`?usp=pp_url&<contextEntry>=…`);對話框另外顯示同一份文字並可複製,給用 GitHub 的人貼上。
- **對話框**:沿用資訊對話框(`showInfo("feedback", …)`),純展示,不影響對局;外部連結開新分頁。
- **GitHub Issue Forms**:`.github/ISSUE_TEMPLATE/` 的問題回報、卡片效果不符、建議三種範本都有 `environment` 欄位;`config.yml` 以 `contact_links` 連到表單。
- **表單**:不要用檔案上傳題(需要 Google 登入)。換表單或改欄位時,要同步 `FEEDBACK` 與 `config.yml`。
- 遊戲內直接送出、附對局記錄(方案 B)尚未實作,見根目錄的 `todo.md`。

## 語言

- **語言清單**:`frontend/i18n/languages.json`(`[{code, name}]`,順序即選單順序,`name` 是各語言自己的稱呼)。每種語言有三個檔:介面字典 `i18n/<lang>.json`、規則頁 `i18n/rules.<lang>.json`、卡片文字 `data/cards.<lang>.json`。新增語言只要補這三個檔並登記到清單。
- **偵測**:localStorage `gash-lang` 有值且在清單中就用它;否則依 `navigator.languages` 逐一比對,取第一個能對應者;都不符合為 `en`。
  - 簡中別名(`zh-cn`、`zh-sg`、`zh-my`、以 `zh-hans` 開頭)→ `zh-CN`(`isSimplifiedChinese()`)。
  - 其他依主語言(`-` 前)比對清單,所以 `zh-HK`、`zh-Hant-*` 與只有 `zh` 都落在排在前面的 `zh-TW`(使用者決定預設繁中)。
  - 不預設中文:看不懂中文的人第一眼就要能用。
- **載入**:`loadLanguage()` 在 `boot()` 中與卡片數值、預組、meta 平行載入;字典或卡片文字載入失敗時整組退回 `zh-TW`,規則頁另外退回。`<html lang>` 設為目前語言,CSS 以 `body:lang(ja), [lang="ja"]` 換日文字型(避免漢字以中文字形顯示);中、英模式下的日文原名小字也標 `lang="ja"`。
- **切換**:頂欄 `#lang-toggle`(「🌐 + 目前語言稱呼」,所有畫面都在)開啟資訊對話框列出語言;選擇後寫入 `gash-lang` 並 `location.reload()`。
  - 重新載入走既有的接回路徑:對局(`?room=`)、觀戰、構築器、加入連結都回到原處,行動記錄由伺服器補回全部事件後以新語言重建;設定頁不在網址中,會回到首頁。
  - 不就地重繪:每個已渲染的元件(行動記錄、對話框、聚焦展示、構築器)都要能重建才行,容易漏;重新載入一次就全部正確,接回路徑也有測試。
  - 語言只存在瀏覽器,伺服器不知道玩家的語言;同房玩家與觀戰者各自使用自己的語言。
- **卡片文字**:全域 `TEXT` 是目前語言的卡片文字。`cname()` 對魔物以 `ui.card_with_attr` 加上效果名區分同名魔物(中、日「名稱《效果名》」,英「Name (Effect)」);放大檢視用 `cname()`,盤面小卡只顯示卡名(版面有限)。卡名下方的日文原名小字只在非日文時顯示。
- **錯誤碼**:`api()` 失敗時,字典有 `error.<code>` 就用它,否則用伺服器的 `message`。字典裡的錯誤訊息是每個錯誤碼一條通用訊息,不帶伺服器訊息中的動態參數(卡號、頁數);錯誤 `detail` 的欄位會當成字串參數傳入,目前只有 `error.deck.season` 用到 `{season}`。`tests/test_i18n_languages.py` 掃描伺服器程式中的錯誤碼(`IllegalCommand`、`DeckError`、`RoomError`、`_npc_http_error`、`"code": …`),要求四種語言的字典都有;新增錯誤碼時補繁中、英文、日文三種撰寫的訊息,再執行 `tools/build_zh_cn.py` 產生簡中。
- **日文用語**:「バトルしていないとき」「バトル以外」統一為「非バトル」(介面字典與規則頁;卡片效果文不動),與「バトル中」對稱,也放得進回合轉盤的中心(使用者指定)。
- **預組名稱**:`GET /api/decks` 回傳 `name_key` 時,前端以目前字典解析(`presetName()`),字典沒有才用伺服器的 `name`。
- **標點與分隔**:清單分隔、卡片資訊分隔、頂欄分隔、括號與「玩家:標題」也走字典(`ui.sep.*`、`ui.paren`、`ui.choice_title`、`ui.you_suffix`),英文用半形與空白。
- **用語**:中文一律稱「魔書」「戰術」「戰術卡」(專案負責人指定),畫面文字、卡片中譯、README、規格與設計文件、程式註解與伺服器訊息都相同;歸檔的 change 是歷史紀錄,保留當時的「魔本」「術」。「術語」「技術」等一般詞不受影響。日文採規則書用語(スタートフェイズ、ターンプレイヤー、魔書、戰術、パートナー、捨て札、負傷状態、かばう、スタンバイ、ステイ、ジャマー、表 / 裏);英文對齊卡圖與 TTS 卡表(START PHASE、turn player、Spell Book、SPELL、MAMODO、Partner、Event、Power、Injured、PROTECT、STANDBY、STAY、Discard Pile、heads / tails)。卡面圖示各語言都用卡面上的稱呼:「攻(A)」「防(D)」(英文 A (Attack) / D (Defense))、BATTLE、NO BATTLE、CUT-IN。
- **魔物效果攻擊 / 防禦**:不用戰術卡、以魔物的效果攻擊或防禦(M-027、M-046、M-039 等「合計魔力Xで攻撃 / 防御する」)一律稱「魔物效果攻擊」「魔物效果防禦」(英文 MAMODO-effect attack / defense,日文「魔物の効果で攻撃 / 防御」),不用「無戰術攻擊」「直接攻擊」等說法(專案負責人決定;它是「魔物の効果」,受相關限制、每回合 1 次)。
  - 英文標籤較長,手機版時機指示用較短的英文標籤(No BATTLE、BATTLE:、Check)維持單行;頂欄按鈕不換行。
- **簡體中文**:三個檔都由 `tools/build_zh_cn.py` 自繁中產生,不手動編輯(轉換規則見 `card-data/design.md`)。選單上繁中稱「繁體中文」、簡中稱「简体中文」:有兩種中文時必須區分。
- **翻譯狀態**:日文與英文是初版翻譯,尚未經母語者校對;簡體中文是自動轉換,尚未校對。測試只保證條目、參數、段落與涵蓋一致,不檢查品質。

## 自由調查時間的輔助提示

- **金手指的目前頁**:面板上方 `#cheat-current` 摘要雙方目前翻開的頁;網格以 `cheatMark` 標記目前翻開的兩頁(`cheat-open`,框線與「目前」)與已離開魔書的頁(`cheat-gone`)。資料取自快照的 `pos` / `consumed_pages`,不取自草稿:提示代表目前的對局狀態,草稿裡換了卡也不會變。`debug-state` 不必擴充。
- **保護決策的傷害**:`choicePromptEl` 讀 `pending.info.damage`,以 `protectDamageText` 在標題下加一行(魔書傷害值,會耗盡時加註;魔物將負傷或將進入棄牌區)。資訊來自公開脈絡,對手與觀戰者也看得到。
- **先攻**:本機模式固定玩家 1 先攻,記錄 `first_player_set` 寫「自由調查時間:玩家 1 先攻」。

## 卡名的括號(card-name-quotes)

- 卡名與戰術名用「」(en 用 “ ”),《》只用於效果名(`ui.card_with_attr`、《格闘》)與魔書名(`builder.new_from_deck`),場上的某一隻魔物用〔〕。原因:魔物卡名帶效果名,以《》括住會出現《布拉葛《嘲笑》》;卡片效果文本身也是「卡名」《效果名》的寫法(使用者 2026-11-11 決定)。
- 範本括卡名一律寫在翻譯檔(`{card}`、`{spell}`、`{source}`);app.js 要括卡名時用 `t("ui.quoted_card", { card })`,不可直接寫《${…}》。守門測試在 `tests/test_i18n_languages.py`。

## 翻閱按鈕的發光、目前頁顏色與手機提示開關(ui-hint-polish)

- 開始階段的 ‹ › 依方向發光:合法翻閱位置為 `[pos, pos + 2 × maxFlips(pos)]`,`‹` 在 `at > pos`、`›` 在 `at < pos + 2 × maxFlips` 時發光(使用者 2026-11-11:往該方向有合法範圍就發光,翻閱超過上限時 ‹ 也發光)。
- 顏色分工:可選目標一律金色光暈(`--glow`);魔書網格中目前翻開的頁用藍色(`--accent-blue`)外框與「目前」標籤。
- 窄螢幕的行動欄以 flex `order` 把提示開關與提示清單排到最後,開關緊接在清單上方;桌機 DOM 順序不變。
- 擲硬幣子階段依規則「沒有可用效果不詢問」,與戰鬥階段的自動 pass 開關分開(使用者確認維持)。

## 返回進行中的對局的關閉(close-rooms)

- 每一項是一列:左側返回按鈕(`.resume-item`,`data-code`),右側「關閉」(`.resume-close`)。動作由 `resumeCloseAction` 依房間資訊決定:自由調查、NPC、等待中的朋友房呼叫 close(不確認,使用者決定);等待中的牌桌呼叫牌桌的離開;對局中的朋友房與牌桌在同一列換成說明與「棄權並移除 / 取消」,確定後呼叫既有的 forfeit。確認中的區塊(`.resume-actions.confirming`)一律獨佔一行、排在該項下方:否則依說明文字長短(中文短、日文長)可能擠進同一行,把返回按鈕壓窄、文字斷行。
- 成功或伺服器回應房間已不存在時移除 `gash-room-<房號>` 並重新整理清單;其他錯誤以 toast 顯示並保留記錄。
- 同一個瀏覽器拿過朋友房雙方座位(兩個分頁對打)時,`gash-room-<房號>` 另記 `seats`(座位 → token),不被後加入的分頁覆蓋;清單分座位列出、標示身分,返回與關閉都用該座位。原本只記一份,分頁 A 離開後從首頁關閉會用到 B 的 token,讓 B 判負(使用者回報)。

## 從魔書任意頁使用的入口時機(any-page-defense)

- 行動欄的「從魔書使用」入口原本只在回合玩家、非戰鬥中顯示。使用者回報對手回合用 P-015 後防禦時找不到其他頁的ビライツ:引擎與卡片選單都允許,只是沒有入口。盤點後 P-025 的ジオルク、P-037 / Ex-037 的防 / 攻防圖示事件卡在對手回合的非戰鬥中與插入行動時也一樣,使用者決定改成通用規則。
- 通用規則:開始階段以外,`any_page_spells` 中 `anyPageButtons` 有未停用按鈕的卡才算可用,有就放一顆入口按鈕(數量只計這些)。入口與網格卡片選單同一判斷,不會出現點進去無按鈕可按、或選單能用卻沒入口的情形;以後新增同類卡片也不必再補時機。
- 代價:回合玩家其他頁的卡全都停用(如 MP 不足)時不再顯示入口;魔書網格仍可從魔書區開啟查看。


## 確認進入戰鬥時插入的行動(nonbattle-spell-insert)

- 翻開頁的非戰鬥戰術「使用」原本另外要求 `inNonBattle()`,把確認進入戰鬥時的插入行動擋掉(引擎與詳細提示都允許)。改為與事件卡、放卡相同只看 `canActNow`;受影響的是攻防圖示的 PR-009、S-072、S-140,P-025 從其他頁使用ジオルク也跟著有入口。
- 行動欄的 E-010 借用入口抽成 `addBorrowBtn`,`battle_in` 分支也放;引擎同時放行插入借用效果(game-engine)。E-010 是攻擊圖示、借用只到該回合,一般情況下插入方不會有借用中的效果,這是為了規則一致。

## 只翻開一頁時的顯示(turn-back-to-page-one)

- 回翻可以到第 1 頁(`pos = 0`)。魔書區與魔書網格原本就把第 0 頁畫成空位、網格以 `Math.max(pos, 1)` 捲動,不必改;金手指的目前頁摘要原本一律寫「第 pos、pos+1 頁」,只翻開一頁(第 1 頁或第 32 頁)時改用 `ui.cheat.current_page`,不寫出第 0 / 33 頁。

## 首頁的教學入口(tutorial)

- 首頁的教學入口排在與朋友對戰之後、牌組構築之前(使用者指定)。入口直接開始,不經設定頁。尚未完成時醒目提示(`.entry.todo`:發光、緩慢脈動、「第一次玩?從這裡開始」標籤),讓新手不必靠排在第一個也看得到;完成後(`gash-tutorial-done`)改為一般樣式並標示「已完成」。教學本身見 `tutorial` 的 design。

## 需求拆分(spec-long-requirements)

需求內文超過 500 字會讓 `openspec validate --specs --strict` 失敗,2026-12-05 拆分如下,行為不變:「操作與決策互動」→「決策選項的呈現位置」;「非對戰術使用入口」→「非對戰術的使用限制」;「音效」→「音效與畫面同步」;「語言選擇」→「切換語言」;「身分行的寫法」→「多魔物戰術與專用指令的身分行」。原需求保留名稱與全部 scenario,移出的規則成為子需求,原處以「見「…」」指引;部分原 scenario 驗證的是子需求的規則,因 OpenSpec 的 MODIFIED 不能移走 scenario 而留在原需求,之後改到這些規則時再搬到子需求。

## 兩張搭檔(season6-two-partners)

- 搭檔欄依 `slot.partners` 逐張建立盤面卡片(`partnerEl(p, slot, pc)`),放大檢視 / 行動選單的 ctx 為 `{kind: "partner", p, uid, card}`;`slotPartner(slot, card)` 找那一張,`partnerButtons` 的指令一律帶 `card`。
- 2 張時搭檔欄加 `two-partners`:欄位尺寸不變,兩張縮為 0.8 倍沿對角線錯開(先裝的在左上、後裝的在右下且在上層),卡名移到卡圖上方,兩張的卡名都不被蓋住。桌面與手機都以截圖確認。
- 決策選項:`zone: "slot"` 且卡號是那隻魔物的搭檔,或 `zone: "partner"` 帶 `slot` 時,對應到 `玩家:uid:partner:卡號`,在原位置發光。
- 動畫以 `data-card` 區分同一欄的兩張(`slotZoneSelector`)。

## 兩用戰術的按鈕(season6-joint-spells)

- `pageButtons`:翻開頁 `dual_mode` 時同時出「非戰鬥使用」(`ui.use_nonbattle`,`nonbattleSpellUsable`)與「攻擊」(`spellUsable`);攻擊也是使用,所以不用一般戰術的「使用」標籤(使用者回饋 2026-12-06)。兩用戰術的非戰鬥使用以 `used_spell_pages` 判斷次數;攻擊另看 `used_attack_pages`,停用原因沿用錯誤碼文字 `error.spell.attack_used`。

## 多個魔物效果攻擊的按鈕(season6-granted-abilities)

- 每個 `mamodo_attacks` 項目一顆按鈕,送出帶 `ability`。魔物本身的沿用 `ui.mamodo_attack`;賦予的用 `ui.mamodo_attack_named`:效果名稱以 `abilityNameIn` 從來源卡在顯示語言的效果文取出(「●《〇〇》」,英文為「• Name:」),附來源卡名;取不到名稱時退回 `ui.mamodo_attack_from`(只有來源卡名)。
- 名稱不另存資料:各語言的效果文本來就有,且是直譯(效果名依代理版);`test_every_granting_card_has_ability_name` 檢查所有「以下の『魔物の効果』を持つ」的卡在四種語言都取得到。
- 使用者回饋(2026-12-06):賦予的效果有名稱,應該顯示。
- 舞台與記錄(使用者回饋 2026-12-06:戰鬥舞台也要顯示效果名稱):引擎在 `battle_in`、`battle_in_check` / `battle_started` 事件與戰鬥資料(`attack_granted_by`)帶賦予的卡號,只在賦予的攻擊時才有(魔物本身的攻擊與既有戰鬥資料不變);固定魔力的明細來源改為賦予的卡。舞台的戰術格改放 `grantedAttackCell`:「魔物效果攻擊」(`ui.stage_granted_attack`)、效果名稱(`ui.stage_granted_name`)與來源卡小圖示(`sourceCardIcon`,卡圖上方裁切,點擊放大),與縮小卡同尺寸;有 `attack_granted_by` 時不以明細的固定魔力來源補卡面,標籤與提示維持一般的魔物效果攻擊文字。使用者回饋(2026-12-06):來源卡放進對決卡面不對、寫在標籤太長,改為戰術格放文字加小圖示。記錄附效果名稱(`log.*_mamodo_named`),名稱以 `grantedAbilityName` 取得。


## 追加費用只列出非 0 的增加量(season6-spells-basic)

- `choiceLabel` 的 `extra_cost`:魔力與傷害都有時沿用 `choice.extra_cost`;只有一項時用 `choice.extra_cost_power` / `choice.extra_cost_damage`。原因是 S-183 每 1 費用只加傷害,原寫法會出現「魔力 +0」;S-097 原本的「傷害 +0」一併消失。
- 非反擊的防禦由引擎把追加的傷害設為 0(card-effects「非反擊防禦不提供增加傷害的選項」),前端照選項的數值顯示,不另外判斷攻防。
- S-204 的效果選項沿用 `damage_plus_one`,新增 `power_plus_2000`(「魔力 +2000」)。

## 選任意張卡的決策(season6-mamodo-a)

- M-118 逐張選:已選的卡從選項移除,結束選擇的按鈕寫出已選張數(`pick_done`)。還沒選任何一張時引擎把結束選項標為 `pick_none`,`choosePick` 看到它就先以 `showDialog` 確認(使用者要求的防呆,2026-12-20)。確認只在前端:引擎照常接受,NPC 與逾時代打不受影響。
- M-110 的停用原因由快照的作用中效果(`free_event_lock`)與該頁的費用推得,不另加快照欄位。

## 某類效果不能使用的停用原因(season6-mamodo-b)

- 事件卡與非戰鬥戰術頁用快照的 `effect_lock`:一張卡含哪類效果只有引擎知道(由效果樹推導),前端無法像 M-110 那樣從作用中效果推得。文字沿用引擎的錯誤字串(`error.event.*_locked` 等);啟動效果走既有的 `ability_block`。
