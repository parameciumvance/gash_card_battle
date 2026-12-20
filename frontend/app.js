/* Gash Card Battle Online — 前端
 * 模式:本機(local, 全視角雙 token)/ 線上(online, 單 token + WS)/ NPC 對戰(npc, 同線上,對手由伺服器驅動)
 * / 觀戰(spectator)。
 * 規則裁決與資訊過濾全在後端;前端渲染視角化快照、送指令、渲染事件 log。 */

"use strict";

let DICT = {};        // i18n 字典(目前語言)
let CARDS = {};       // 卡片數值資料(decks.js 的驗證也依賴)
let SEASONS = { selectable: [1, 2, 3], default: 3, seasons: {}, special: {} };   // data/seasons.json
let PENDING = new Set();   // 資料已收錄、效果尚未實作的卡號(data/pending_cards.json):卡池不顯示、構築規則拒絕

// 已開放的卡(卡池、篩選選項用)
function openCards() { return Object.values(CARDS).filter((c) => !PENDING.has(c.number)); }
// 卡池可列出的卡(deck-builder「卡池的尚未開放卡片」):構築器含尚未開放的卡(顯示但不可選),金手指只有開放的卡
function poolCards(withPending) { return withPending ? Object.values(CARDS) : openCards(); }
let TEXT = {};        // 卡片文字(目前語言的 data/cards.<lang>.json;底線開頭的保留鍵已移出)
let TEXT_NAMES = {};  // 沒有對應卡片的名字的譯名(文字檔的 _names,如只出現在魔物卡上的搭檔)
let PRESETS = [];     // 探索得到的預組清單 [{id, name}]
let META = { assets: null, version: null };  // /api/meta:卡圖安裝狀態、版本號
let RULES = null;     // 規則頁內容(i18n/rules.<lang>.json)
let RELEASES = null;  // 更新內容(i18n/releases.<lang>.json 的 releases,最新的在前);載入失敗為 null

// 窄螢幕(手機直向)偵測:佈局由 CSS 切換,JS 僅供 log 抽屜等行為分支
const NARROW_MQ = window.matchMedia("(max-width: 700px)");
function isNarrow() { return NARROW_MQ.matches; }
NARROW_MQ.addEventListener("change", () => {
  document.getElementById("log-panel").classList.remove("open");
  if (S) render();
});
const DEFAULT_PRESET = "level1";  // 缺省預組 id(與後端一致)
// 意見回報管道。formUrl 空白時只顯示 GitHub;contextEntry 是表單「環境資訊」欄位的 entry id(預填用)
const FEEDBACK = {
  formUrl: "https://docs.google.com/forms/d/e/1FAIpQLSdPa_q5eS3ONbpkIF30uVFrR_AZblxFrdF4pGOLnU-chfkfGQ/viewform",
  contextEntry: "entry.1381931511",
  issuesUrl: "https://github.com/parameciumvance/gash_card_battle/issues/new/choose",
};
let S = null;         // 最新遊戲狀態快照(視角化)
let R = null;         // 房間 meta {code, mode, you, deadline, ...}
let SESSION = null;   // {code, mode, viewer, tokens:{playerIndex→token} 或 {me:token}}
let ws = null;
let wsWanted = false;
let logSeq = 0;
let animSeq = 0;      // 動畫事件游標:HTTP 回應與 WS 推送重複投遞同批事件時只演一次
let clockDrift = 0;   // Date.now()/1000 - server_time

// ---------------------------------------------------------------- i18n

function t(key, params = {}) {
  let s = DICT[key];
  if (s === undefined) return key;
  return s.replace(/\{(\w+)\}/g, (_, k) => (params[k] !== undefined ? params[k] : `{${k}}`));
}

// 語言:清單在 i18n/languages.json(順序即選單順序);選擇記在 localStorage,切換時重新載入頁面
const LANG_KEY = "gash-lang";
const FALLBACK_LANG = "zh-TW";
let LANGS = [{ code: FALLBACK_LANG, name: "繁體中文" }];
let LANG = FALLBACK_LANG;

// 簡體中文的瀏覽器語言;其他 zh(含只有 zh)依主語言落在清單中排在前面的繁中
function isSimplifiedChinese(pref) {
  const tag = pref.toLowerCase();
  return ["zh-cn", "zh-sg", "zh-my"].includes(tag) || tag.startsWith("zh-hans");
}

// 玩家選過的語言優先;未選過時依瀏覽器偏好語言,取第一個能對應(簡中別名,或主語言相同)者,都不符合為英文
function detectLang() {
  const codes = LANGS.map((l) => l.code);
  let saved = null;
  try { saved = localStorage.getItem(LANG_KEY); } catch (_) { /* 無法存取時依瀏覽器 */ }
  if (codes.includes(saved)) return saved;
  const primary = (code) => code.toLowerCase().split("-")[0];
  for (const pref of navigator.languages || [navigator.language || ""]) {
    if (isSimplifiedChinese(pref) && codes.includes("zh-CN")) return "zh-CN";
    const hit = codes.find((c) => primary(c) === primary(pref));
    if (hit) return hit;
  }
  return codes.includes("en") ? "en" : FALLBACK_LANG;
}

function setLang(code) {
  try { localStorage.setItem(LANG_KEY, code); } catch (_) { /* 只在本次生效 */ }
  location.reload();   // 走既有的接回路徑:對局、觀戰、構築器、加入連結都回到原處,行動記錄以新語言重建
}

function renderLangInfo() {
  const row = document.createElement("div");
  row.className = "prefs-options";
  for (const l of LANGS) {
    const btn = document.createElement("button");
    btn.textContent = l.name;
    btn.lang = l.code;
    btn.dataset.lang = l.code;
    btn.setAttribute("aria-pressed", String(l.code === LANG));
    btn.onclick = () => { if (l.code === LANG) closeInfo(); else setLang(l.code); };
    row.appendChild(btn);
  }
  showInfo("lang", t("ui.lang.title"), [row]);
}

function pname(p) {
  if (R && R.npc && R.npc.seat === p) return t(`ui.npc.name.${R.npc.level}`);
  const custom = R && R.names && R.names[p];
  return custom || t("ui.player", { n: p + 1 });
}

// 預組名稱:name_key 依目前語言解析,字典沒有時用伺服器給的 name
function presetName(p) {
  return p.name_key && DICT[p.name_key] !== undefined ? t(p.name_key) : p.name;
}

// NPC 使用的牌組(對局結束後才由房間 meta 公開):預組名稱 / 本機儲存牌組名稱 / 「自訂牌組」
function npcDeckName(deck) {
  if (deck.preset) {
    const preset = PRESETS.find((p) => p.id === deck.preset);
    return preset ? presetName(preset) : deck.preset;
  }
  const key = JSON.stringify(deck.pages);
  const saved = DeckStore.list().find((d) => JSON.stringify(d.pages) === key);
  return saved ? saved.name : t("ui.npc.custom_deck");
}

// 暱稱記憶(localStorage);清理與後端一致(去空白、限長 16)
function loadNick() { return localStorage.getItem("gash-nick") || ""; }
function saveNick(v) {
  const clean = (v || "").trim().slice(0, 16);
  if (clean) localStorage.setItem("gash-nick", clean);
  return clean || null;
}

// 卡名:同名魔物以效果名區分(格式依語言,ui.card_with_attr)
function cname(num) {
  const z = TEXT[num];
  if (!z) return num;
  return z.attr && CARDS[num] && CARDS[num].type === "mamodo"
    ? t("ui.card_with_attr", { name: z.name, attr: z.attr }) : z.name;
}

// 效果賦予的「魔物の効果」名稱:取賦予卡效果文中「●《名稱》」(英文為「• Name:」),依顯示語言;
// 取不到時 null(battle-ui「多個魔物效果攻擊的按鈕」)
function grantedAbilityName(num) {
  return TEXT[num] ? abilityNameIn(TEXT[num].effect) : null;
}

function abilityNameIn(effect) {
  const m = effect && effect.match(/[●•]\s*(?:《([^》]+)》|([^:：]+)[:：])/);
  return m ? (m[1] || m[2]).trim() : null;
}

// ---------------------------------------------------------------- 演出設定(存於瀏覽器)

const PREFS = { spotlight: ["normal", "fast", "off"], motion: ["on", "off", "system"], sound: ["on", "off"] };

function pref(name) {
  let value = null;
  try { value = localStorage.getItem(`gash-${name}`); } catch (_) { /* 無法存取時用缺省 */ }
  return PREFS[name].includes(value) ? value : PREFS[name][name === "motion" ? 2 : 0];
}

function setPref(name, value) {
  try { localStorage.setItem(`gash-${name}`, value); } catch (_) { /* 仍於本次生效 */ }
}

function spotlightMode() { return pref("spotlight"); }   // normal | fast | off

// 動畫關閉:玩家設定優先,未設定(跟隨系統)時依 prefers-reduced-motion
function motionOff() {
  const m = pref("motion");
  if (m !== "system") return m === "off";
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function applyMotionClass() {
  document.documentElement.classList.toggle("motion-off", motionOff());
}
window.matchMedia("(prefers-reduced-motion: reduce)").addEventListener("change", applyMotionClass);

function renderPrefsInfo() {
  const group = (name) => {
    const sec = document.createElement("div");
    sec.className = "info-section";
    const h = document.createElement("h4");
    h.textContent = t(`ui.prefs.${name}`);
    const row = document.createElement("div");
    row.className = "prefs-options";
    for (const value of PREFS[name]) {
      const btn = document.createElement("button");
      btn.textContent = t(`ui.prefs.${name}.${value}`);
      btn.setAttribute("aria-pressed", String(pref(name) === value));
      btn.onclick = () => { setPref(name, value); applyMotionClass(); renderPrefsInfo(); };
      row.appendChild(btn);
    }
    sec.append(h, row);
    return sec;
  };
  showInfo("prefs", t("ui.prefs.title"), [group("spotlight"), group("motion"), group("sound")]);
}

// ---------------------------------------------------------------- session / 身分

function myViewer() { return SESSION ? SESSION.viewer : null; }   // 0|1|"all"|"spectator"
// 聚焦展示用的「自己」:本機(全視角)與觀戰沒有自己的一方 → null(雙方都聚焦)
function selfPlayer() { const v = myViewer(); return v === 0 || v === 1 ? v : null; }
function isLocal() { return SESSION && SESSION.mode === "local"; }
function isNpc() { return SESSION && SESSION.mode === "npc"; }
function iControl(p) {
  const v = myViewer();
  return v === "all" || v === p;
}

function tokenFor(command) {
  if (isLocal()) return SESSION.tokens[command.player];
  return SESSION.tokens.me;
}

// 對局身分:這個分頁的身分存在 sessionStorage(每個分頁各自一份,重新整理後仍在),重新整理時優先使用;
// localStorage 的 gash-room-<房號> 是瀏覽器記得的房間(首頁「返回進行中的對局」、新分頁開房間連結),
// 同一個瀏覽器的另一個分頁加入同一房時會被蓋掉,所以不能當作這個分頁的身分
const TAB_SESSION_KEY = "gash-session";

function saveSession() {
  const raw = JSON.stringify(SESSION);
  try { sessionStorage.setItem(TAB_SESSION_KEY, raw); } catch (_) { /* 無法儲存:退回瀏覽器記得的身分 */ }
  if (SESSION.mode === "tutorial") return;   // 教學不列在「返回進行中的對局」(tutorial「教學的離開與完成」)
  // 朋友房另外記下這個瀏覽器拿過的每個座位(seats:座位 → token),同一個瀏覽器的兩個分頁對打時不互相覆蓋;
  // 首頁「返回進行中的對局」依此分座位列出(close-rooms)
  const key = `gash-room-${SESSION.code}`;
  let seats;
  if (SESSION.mode === "online" && (SESSION.viewer === 0 || SESSION.viewer === 1)) {
    seats = {};
    try {
      const prev = JSON.parse(localStorage.getItem(key) || "null");
      if (prev && prev.code === SESSION.code) Object.assign(seats, rememberedSeatTokens(prev));
    } catch (_) { /* 舊記錄讀不到:只記這一個 */ }
    seats[SESSION.viewer] = SESSION.tokens.me;
  }
  localStorage.setItem(key, seats ? JSON.stringify({ ...SESSION, seats }) : raw);
}

// 記錄中的座位 → token(舊格式沒有 seats 時,以記錄本身的座位)
function rememberedSeatTokens(record) {
  if (record.seats) return { ...record.seats };
  if ((record.viewer === 0 || record.viewer === 1) && record.tokens && record.tokens.me) return { [record.viewer]: record.tokens.me };
  return {};
}

// 瀏覽器記得的這一房的身分:朋友房拿過兩個座位時各一份(依座位排序),其他情況就是記錄本身
function rememberedSessions(code) {
  const record = JSON.parse(localStorage.getItem(`gash-room-${code}`) || "null");
  if (!record) return [];
  const seats = record.mode === "online" ? rememberedSeatTokens(record) : {};
  if (Object.keys(seats).length < 2) return [record];
  return Object.keys(seats).sort().map((v) => {
    const { seats: _all, ...base } = record;
    return { ...base, viewer: Number(v), tokens: { me: seats[v] } };
  });
}

// 從瀏覽器記錄移除一個座位(其他座位保留;沒有剩下的座位時整筆移除)
function forgetRememberedSeat(code, viewer) {
  const key = `gash-room-${code}`;
  try {
    const record = JSON.parse(localStorage.getItem(key) || "null");
    const seats = record && record.mode === "online" ? rememberedSeatTokens(record) : {};
    delete seats[viewer];
    const left = Object.keys(seats);
    if (!record || viewer === null || viewer === undefined || !left.length) { localStorage.removeItem(key); return; }
    const v = Number(left[0]);
    const { seats: _all, ...base } = record;
    localStorage.setItem(key, JSON.stringify(left.length > 1 ? { ...base, seats }
      : { ...base, viewer: v, tokens: { me: seats[v] }, seats }));
  } catch (_) { /* 忽略 */ }
}

function loadSession(code) {
  try {
    const tab = JSON.parse(sessionStorage.getItem(TAB_SESSION_KEY) || "null");
    if (tab && tab.code === code.toUpperCase()) return tab;
  } catch (_) { /* 讀不到:用瀏覽器記得的 */ }
  const raw = localStorage.getItem(`gash-room-${code}`);
  return raw ? JSON.parse(raw) : null;
}

// ---------------------------------------------------------------- API

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  let body;
  try {
    body = await res.json();
  } catch (_) {   // 不是伺服器的回應格式(例如代理的錯誤頁):不帶錯誤碼,不會被當成房間不存在
    const err = new Error(`HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  if (!res.ok) {
    // 依錯誤碼以目前語言顯示;字典沒有該錯誤碼時用伺服器原文
    const code = body.detail && body.detail.code;
    const msg = code && DICT[`error.${code}`] !== undefined ? t(`error.${code}`, body.detail)
      : body.detail && body.detail.message ? body.detail.message : JSON.stringify(body);
    const err = new Error(msg);
    err.code = code;
    err.detail = body.detail || null;
    throw err;
  }
  return body;
}

// 指令送出中(battle-ui「指令送出中」):body.sending 由 CSS 擋住對局操作入口;超過 SENDING_NOTE_MS 才顯示「處理中…」
const SENDING_NOTE_MS = 200;
let SENDING = 0;
let sendingNoteTimer = null;

function setSending(on) {
  SENDING = Math.max(0, SENDING + (on ? 1 : -1));
  document.body.classList.toggle("sending", SENDING > 0);
  clearTimeout(sendingNoteTimer);
  sendingNoteTimer = null;
  if (SENDING > 0) sendingNoteTimer = setTimeout(() => { sendingNoteTimer = null; renderSendingNote(); }, SENDING_NOTE_MS);
  else renderSendingNote();
}

function renderSendingNote() {
  const bar = document.getElementById("action-main");
  let note = bar.querySelector(".sending-note");
  if (SENDING > 0 && !note) {
    note = document.createElement("span");
    note.className = "sending-note";
    note.textContent = t("ui.sending");
    bar.prepend(note);
  } else if (SENDING === 0 && note) {
    note.remove();
  }
}

// 房間層級的操作(棄權、對手沒有回應時的選擇):與指令相同的回應格式
async function roomAction(path, body = {}) {
  try {
    applyPayload(await api(`/api/rooms/${SESSION.code}/${path}`, {
      method: "POST", headers: { "Content-Type": "application/json", "X-Player-Token": SESSION.tokens.me },
      body: JSON.stringify(body),
    }));
  } catch (err) {
    toast(t("ui.error", { msg: err.message }));
  }
}

async function send(command) {
  if (SENDING) return;   // 送出中不再送(鍵盤等 CSS 擋不到的途徑)
  if (!tutorialAllows(command)) return;   // 教學的鎖定步驟:不是要求的操作就不送出
  setSending(true);
  try {
    const body = await api(`/api/rooms/${SESSION.code}/commands`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Player-Token": tokenFor(command) },
      body: JSON.stringify({ command }),
    });
    setSending(false);
    applyPayload(body);
  } catch (err) {
    setSending(false);
    toast(t("ui.error", { msg: err.message }));
  }
}

// 以指定的快照重繪盤面,畫完把全域 S 換回最新(動畫佇列中較早的一批用)
function renderState(state) {
  if (!state || state === S) { render(); return; }
  const latest = S;
  S = state;
  try { render(); } finally { S = latest; }
}

function applyPayload(body) {
  const prevS = S;
  if (body.state) { S = body.state; LOCAL_PICK = null; }   // 新快照:前端的場上選擇作廢
  if (body.room) { R = body.room; clockDrift = Date.now() / 1000 - R.server_time; }
  if (body.events) appendLog(body.events);
  if (R && R.started && SESSION && S) show("layout");  // 對手加入 → 離開等待畫面
  // 統一動畫管線:量測 → 阻塞演出 → 重繪 → 疊加特效(reduced-motion 直接重繪)
  // 同批事件經 HTTP 回應與 WS 推送各到一次,以 seq 游標去重,只演第一次
  const fresh = (body.events || []).filter((ev) => ev.seq >= animSeq);
  for (const ev of fresh) animSeq = Math.max(animSeq, ev.seq + 1);
  // 翻閱中的魔書被翻動:先以前一個快照把魔書區畫回目前頁,翻頁動畫才從正確的位置開始
  const flipped = fresh.filter((ev) => (ev.type === "pages_flipped" || ev.type === "pages_turned")
    && ev.count && BOOK_BROWSE[ev.player]);
  if (flipped.length && prevS) {
    for (const ev of flipped) delete BOOK_BROWSE[ev.player];
    const next = S;
    S = prevS;
    render();
    S = next;
  }
  tutorialUpdate(fresh);
  // 這批演完時畫這批的盤面:下一批可能在演出中就到了(對手很快決定),先畫最新的會讓下一批的演出
  // 從已變化的盤面開始(battle-ui「依批次的盤面重繪」);最後一批畫的就是最新狀態
  const batchState = S;
  const played = Anim.apply(fresh, prevS, () => renderState(batchState), body.actor);
  // 檢視對手頁面(E-014 / M-018):只對即時批次(有行動者)在演出結束後跳出;
  // 伺服器已依視角過濾,帶 cards 的就是自己檢視的
  const live = body.actor !== null && body.actor !== undefined;
  const peeks = live ? fresh.filter((ev) => ev.type === "pages_peeked" && ev.cards) : [];
  if (peeks.length) played.then(() => showPeek(peeks));
  // 檢視對手魔書(M-011 / E-016 / E-017):記下整本內容,挑卡時網格以它補上非候選頁
  const reveals = live ? fresh.filter((ev) => ev.type === "book_revealed" && ev.cards) : [];
  for (const ev of reveals) {
    REVEALED[ev.player] = { turn: S.turn_no, cards: new Map(ev.cards.map((c) => [c.page, c.card])) };
  }
  // 等飛卡、棄牌等特效播完,網格才不會蓋住演出。同一批經 HTTP 與 WS 各到一次時,第二次沒有新事件,
  // 仍要等第一次的特效:記下最早可開啟的時間,之後的觸發都等到那時
  const settle = Anim.overlaySettleMs(fresh);
  played.then(() => {
    pickOpenNotBefore = Math.max(pickOpenNotBefore, performance.now() + settle);
    setTimeout(autoOpenPick, Math.max(0, pickOpenNotBefore - performance.now()));
    setTimeout(maybeShowResult, settle);
  });
}

// 決策開始時,可選的目標都在同一本魔書或同一個棄牌區(場上沒有目標)就自動開啟它;
// 每個決策只自動開啟一次,關閉後由決策提示的按鈕再開(可關閉查閱場面)
let autoOpenedPick = null;
let pickOpenNotBefore = 0;   // 疊加演出播完的時間;自動開啟不早於此
function autoOpenPick() {
  const wait = pickOpenNotBefore - performance.now();
  if (wait > 0) { setTimeout(autoOpenPick, wait); return; }
  if (!PICK || PICK.local || !S || !S.pending) return;
  const key = JSON.stringify([S.pending.kind, S.pending.player, S.pending.source, S.pending.options]);
  if (key === autoOpenedPick) return;
  autoOpenedPick = key;
  if (PICK.slot.size || PICK.books.size + PICK.discards.size !== 1) return;
  if (PICK.books.size) showBookReview([...PICK.books][0]);
  else showDiscard([...PICK.discards][0]);
}

// 被檢視的對手魔書:玩家 → {turn, cards: Map(頁 → 卡號)}。只在檢視的那個回合、挑卡決策期間有效
const REVEALED = {};
function revealedBook(p) {
  // 等待結束檢視的決策附整本卡面(只送給檢視者),重新整理後也有
  const pd = S && S.pending;
  const end = pd && pd.kind === "end_book_review" && iControl(pd.player) && (pd.options || [])[0];
  if (end && end.player === p && end.cards) return new Map(end.cards.map((c) => [c.page, c.card]));
  // 挑卡決策期間以 book_revealed 的內容補上非候選頁;決策結束(檢視結束)後不再提供,網格隨之關閉
  const r = REVEALED[p];
  return r && S && r.turn === S.turn_no && bookTargets(p).length ? r.cards : null;
}

// 選擇提示:目前的決策在 p 的魔書(zone="book")或棄牌區(zone="discard")有目標時,
// 回傳 {title: 決策的通用標題, source: 來源卡號};只是查閱時為 null
function pickHint(p, zone) {
  if (!PICK || PICK.local || !S.pending) return null;
  const has = zone === "book" ? PICK.books.has(p) : PICK.discards.has(p);
  if (!has) return null;
  const key = `choice.title.${S.pending.kind}`;
  return { title: DICT[key] ? t(key) : S.pending.kind, source: S.pending.source || null };
}

function bookTargets(p) {
  return PICK ? [...PICK.book.keys()].filter((k) => k.startsWith(`${p}:`)) : [];
}

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 2600);
}

// ---------------------------------------------------------------- WebSocket

function wsToken() {
  return isLocal() ? Object.values(SESSION.tokens)[0] : SESSION.tokens.me;
}

function openWS() {
  wsWanted = true;
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/api/rooms/${SESSION.code}/ws?token=${wsToken()}`);
  const socket = ws;
  let heartbeat = null;
  ws.onopen = () => {
    setConn(true);
    // 心跳:沒有傳輸的 WebSocket 會被代理當成閒置切斷(Cloudflare 約 100 秒);伺服器忽略收到的內容
    heartbeat = setInterval(() => {
      if (socket.readyState === WebSocket.OPEN) socket.send("ping");
    }, window.__wsHeartbeatMs || 25000);
  };
  ws.onmessage = (msg) => {
    const body = JSON.parse(msg.data);
    if (body.type === "welcome") {
      applyPayload(body);       // 全量狀態;log 以 seq 去重補齊
      fetchMissedEvents();
    } else if (body.type === "update") {
      applyPayload(body);
    } else if (body.type === "table_moved") {
      moveToTableRoom(body);    // 牌桌再戰 / 換人:改連同一桌的新房間
    }
  };
  ws.onclose = (ev) => {
    clearInterval(heartbeat);
    setConn(false);
    if (ev.code === 4404 || ev.code === 4401) {   // 房間已關閉 / 不存在:不再重連,回首頁並移除記錄
      if (socket !== ws || !SESSION) return;
      const code = SESSION.code;
      try { localStorage.removeItem(`gash-room-${code}`); } catch (_) { /* 忽略 */ }
      toast(t(ev.code === 4404 ? "ui.error.room_closed" : "ui.error.room_gone"));
      leaveRoom();
      return;
    }
    if (wsWanted) setTimeout(openWS, 1500);
  };
  ws.onerror = () => ws.close();
}

async function fetchMissedEvents() {
  try {
    const body = await api(`/api/rooms/${SESSION.code}/events?since=${logSeq}`,
      { headers: { "X-Player-Token": wsToken() } });
    appendLog(body.events);
  } catch (_) { /* 房間可能未開局 */ }
}

function setConn(ok) {
  const el = document.getElementById("conn-status");
  if (!SESSION || SESSION.mode === "local") { el.textContent = ""; return; }
  el.textContent = ok ? t("ui.conn.online") : t("ui.conn.reconnecting");
  el.className = ok ? "ok" : "bad";
}

// ---------------------------------------------------------------- 入口流程

function show(sectionId) {
  if (sectionId !== "layout") closeCheat();
  if (sectionId !== "layout" && INFO && INFO.kind === "result") closeInfo();   // 結算面板只屬於對局畫面
  for (const id of ["landing", "setup", "tables", "waiting", "layout", "builder"]) {
    document.getElementById(id).classList.toggle("hidden", id !== sectionId);
  }
  if (sectionId === "landing") { maybeShowRelease(); refreshResumeRooms(); }
  else if (INFO && INFO.kind.startsWith("release")) closeInfo();   // 更新內容只在首頁顯示
  syncOnline();   // 對戰中人數:進入首頁時抓取,離開時停止
  syncTables();   // 牌桌列表:在牌桌頁時每 5 秒更新
}

// ---------------------------------------------------------------- 牌組選單與 payload

// 選項記下名稱(data-label)、賽季(data-season)與是否不合法(data-invalid),由 applySeasonLimits 決定標示與禁用
function deckOptions(sel) {
  sel.innerHTML = "";
  const add = (value, label, season, invalid) => {
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent = label;
    opt.dataset.label = label;
    opt.dataset.season = season === null || season === undefined ? "" : String(season);
    opt.dataset.invalid = invalid ? "1" : "";
    opt.disabled = invalid;  // 不合法牌組不可選入對戰
    sel.appendChild(opt);
  };
  for (const p of PRESETS) add(`preset:${p.id}`, presetName(p), p.season, false);   // value 帶 preset: 前綴
  for (const d of DeckStore.list()) {
    add(d.id, d.name + (d.valid ? "" : t("ui.deck.invalid_suffix")), deckSeason(d.pages), !d.valid);
  }
}

// ---------------------------------------------------------------- 賽季(setup 頁的賽季選單限制牌組選單)

const DECK_SELECTS = ["deck-local-0", "deck-local-1", "deck-npc", "deck-npc-opp", "deck-friend", "deck-tables"];
// 牌組選單 → 限制它的賽季選單;與朋友對戰的加入模式與牌桌頁不依賽季禁用(賽季由房間 / 牌桌決定)
const DECK_SEASON_SELECT = {
  "deck-local-0": "season-local", "deck-local-1": "season-local",
  "deck-npc": "season-npc", "deck-npc-opp": "season-npc", "deck-friend": "season-friend",
};

function selectedSeason(id) {
  return Number(document.getElementById(id).value) || SEASONS.default;
}

function deckSeasonLimit(deckId) {
  const seasonId = DECK_SEASON_SELECT[deckId];
  if (!seasonId || (deckId === "deck-friend" && friendMode === "join")) return null;
  return selectedSeason(seasonId);
}

function optionSeason(opt) {
  return opt && opt.dataset.season ? Number(opt.dataset.season) : null;
}

// 有限制時:超出賽季的魔書禁用並標示「第 N 賽季起」,選中的變成不可用就回到缺省;沒有限制時每個選項都標示賽季
function applySeasonLimits() {
  for (const id of DECK_SELECTS) {
    const sel = document.getElementById(id);
    const limit = deckSeasonLimit(id);
    for (const opt of sel.options) {
      if (opt.dataset.label === undefined) continue;     // NPC 的「隨機」
      const season = optionSeason(opt);
      const beyond = limit !== null && season !== null && season > limit;
      opt.disabled = opt.dataset.invalid === "1" || beyond;
      const tag = season !== null && Number.isFinite(season) && (beyond || limit === null);
      opt.textContent = opt.dataset.label + (tag ? t("ui.deck.season_suffix", { n: season }) : "");
    }
    const current = sel.selectedOptions[0];
    if (current && current.disabled) sel.value = `preset:${DEFAULT_PRESET}`;
  }
}

function renderSeasonSelect(id) {
  const label = document.getElementById(`${id}-label`);
  label.textContent = t("ui.season.label");
  const help = document.createElement("button");   // 開啟規則頁的賽季段落(各賽季的卡號範圍與產品)
  help.type = "button";
  help.className = "season-help";
  help.textContent = "?";
  help.title = help.ariaLabel = t("ui.season.help");
  help.onclick = (e) => { e.preventDefault(); openRules("seasons"); };
  label.appendChild(help);
  const sel = document.getElementById(id);
  sel.innerHTML = "";
  for (const n of SEASONS.selectable) {
    const opt = document.createElement("option");
    opt.value = String(n);
    opt.textContent = t("ui.season.n", { n });
    sel.appendChild(opt);
  }
  sel.value = String(SEASONS.default);
}

function deckPayload(selectId) {
  const value = document.getElementById(selectId).value;
  if (value.startsWith("preset:")) return { preset: value.slice(7) };
  const deck = DeckStore.get(value);
  return deck ? { pages: deck.pages } : { preset: DEFAULT_PRESET };
}

function nameVal(id) {
  const v = document.getElementById(id).value.trim().slice(0, 16);
  return v || null;
}

// 這次載入中最後一次以設定頁開局的設定(NPC 對戰、本機測試),結算面板的再戰沿用;重新整理後沒有
let LAST_SETUP = null;

async function startLocal() {
  return startLocalWith({ mode: "local", season: selectedSeason("season-local"),
    decks: [deckPayload("deck-local-0"), deckPayload("deck-local-1")],
    names: [nameVal("name-local-0"), nameVal("name-local-1")] });
}

async function startLocalWith(payload) {
  const body = await api("/api/rooms", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  LAST_SETUP = payload;
  SESSION = { code: body.code, mode: "local", viewer: "all",
              tokens: { 0: body.player_tokens[0], 1: body.player_tokens[1] } };
  saveSession();
  history.replaceState(null, "", `/?room=${body.code}`);
  resetLog();
  applyPayload(body);
  show("layout");
}

const NPC_RANDOM_DECK = "npc:random";

// 「隨機」:所選賽季可用的預組與本機儲存的合法牌組都是候選
function npcDeckCandidates(season) {
  return PRESETS.filter((p) => !(p.season > season)).map((p) => ({ preset: p.id }))
    .concat(DeckStore.validList().filter((d) => !(deckSeason(d.pages) > season)).map((d) => ({ pages: d.pages })));
}

async function startNpc() {
  const season = selectedSeason("season-npc");
  const payload = { mode: "npc", season, deck: deckPayload("deck-npc"),
    npc_level: document.getElementById("npc-level").value,
    name: saveNick(document.getElementById("name-npc").value) };
  if (document.getElementById("deck-npc-opp").value === NPC_RANDOM_DECK) {
    payload.npc_decks = npcDeckCandidates(season);
  } else {
    payload.npc_deck = deckPayload("deck-npc-opp");
  }
  return startNpcWith(payload);
}

async function startNpcWith(payload) {
  try {
    const body = await api("/api/rooms", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    LAST_SETUP = payload;
    SESSION = { code: body.code, mode: "npc", viewer: 0, tokens: { me: body.player_token } };
    saveSession();
    history.replaceState(null, "", `/?room=${body.code}`);
    resetLog();
    applyPayload(body);
    show("layout");
    openWS();   // NPC 的行動經 WS 推送
  } catch (err) {
    toast(t("ui.error", { msg: err.message }));
  }
}

async function createRoom() {
  const timer = document.getElementById("timer-select").value;
  const body = await api("/api/rooms", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mode: "online", timer_seconds: timer ? Number(timer) : null,
      season: selectedSeason("season-friend"),
      deck: deckPayload("deck-friend"), name: saveNick(document.getElementById("name-friend").value) }),
  });
  SESSION = { code: body.code, mode: "online", viewer: 0,
              tokens: { me: body.player_token } };
  saveSession();
  history.replaceState(null, "", `/?room=${body.code}`);
  R = body.room;
  showWaiting(body);
  openWS();  // 對手加入時會收到 update → 進入對局
}

function showWaiting(body) {
  resetLog();   // 新房間的記錄與序號從零開始(同一分頁打過的上一局不殘留)
  show("waiting");
  document.getElementById("waiting-title").textContent = t("ui.waiting_opponent");
  document.getElementById("waiting-code").textContent = SESSION.code;
  const joinUrl = `${location.origin}/?join=${SESSION.code}`;
  const specUrl = `${location.origin}${body.spectate_url || R.spectate_url || ""}`;
  document.getElementById("share-join").value = joinUrl;
  document.getElementById("share-spec").value = specUrl;
  const table = SESSION.table;                          // 牌桌房:不能用房號加入;可離開空出桌子
  document.getElementById("share-join-row").classList.toggle("hidden", !!table);
  document.getElementById("waiting-code").classList.toggle("hidden", !!table);
  if (table) document.getElementById("waiting-title").textContent = t("ui.tables.waiting", { n: table });
  const leave = document.getElementById("waiting-leave");
  leave.classList.toggle("hidden", !table);
  leave.textContent = t("ui.tables.leave");
  leave.onclick = leaveTableWaiting;
}

async function joinRoom(code) {
  try {
    const body = await api(`/api/rooms/${code}/join`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ deck: deckPayload("deck-friend"),
                             name: saveNick(document.getElementById("name-friend").value) }),
    });
    SESSION = { code: code.toUpperCase(), mode: "online", viewer: 1,
                tokens: { me: body.player_token } };
    saveSession();
    history.replaceState(null, "", `/?room=${SESSION.code}`);
    resetLog();
    applyPayload(body);
    show("layout");
    openWS();
  } catch (err) {
    toast(t("ui.error", { msg: err.message }));   // 留在設定頁,可修正房號再加入
  }
}

function enterSpectate(code, token) {
  SESSION = { code: code.toUpperCase(), mode: "spectate", viewer: "spectator",
              tokens: { me: token } };
  history.replaceState(null, "", `/?room=${SESSION.code}`);
  resetLog();
  show("layout");
  openWS();
}

// 伺服器明確回應房間不存在或身分無效:只有這兩種才刪除瀏覽器記得的身分(網路或代理錯誤不算)
function roomGone(err) {
  return !!err && (err.code === "room.not_found" || err.code === "room.bad_token");
}

// 接回失敗時的重試間隔(毫秒);之後固定用最後一個
const RECONNECT_DELAYS_MS = window.__reconnectDelays || [2000, 4000, 8000, 15000, 30000];
let reconnectTimer = null;
let reconnectAttempt = 0;

function showReconnect(code) {
  const overlay = document.getElementById("reconnect-overlay");
  document.getElementById("reconnect-text").textContent = t("ui.reconnect.retrying");
  const home = document.getElementById("reconnect-home");
  home.textContent = t("ui.reconnect.home");
  home.onclick = () => {   // 停止重試、回首頁;身分保留,之後可從首頁返回
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
    overlay.classList.add("hidden");
    SESSION = null;
    history.replaceState(null, "", "/");
    show("landing");
  };
  overlay.classList.remove("hidden");
  const delay = RECONNECT_DELAYS_MS[Math.min(reconnectAttempt, RECONNECT_DELAYS_MS.length - 1)];
  reconnectAttempt += 1;
  clearTimeout(reconnectTimer);
  reconnectTimer = setTimeout(() => { reconnectTimer = null; resumeRoom(code); }, delay);
}

async function resumeRoom(code) {
  const saved = loadSession(code);
  if (!saved) { show("landing"); return; }
  SESSION = saved;
  resetLog();
  try {
    const body = await api(`/api/rooms/${code}/state`,
      { headers: { "X-Player-Token": wsToken() } });
    R = body.room;
    if (SESSION.mode === "local") {
      applyPayload(body);
      await fetchMissedEvents();
      show("layout");
    } else if (!R.started) {
      showWaiting(body);
      openWS();
    } else {
      show("layout");
      openWS();
    }
    reconnectAttempt = 0;
    document.getElementById("reconnect-overlay").classList.add("hidden");
  } catch (err) {
    if (!roomGone(err)) { showReconnect(code); return; }
    reconnectAttempt = 0;
    document.getElementById("reconnect-overlay").classList.add("hidden");
    localStorage.removeItem(`gash-room-${code}`);
    toast(t("ui.error.room_gone"));
    history.replaceState(null, "", "/");
    show("landing");
  }
}

// ---------------------------------------------------------------- 返回進行中的對局
// 瀏覽器記得的房間(gash-room-<房號>)中,伺服器上仍在、尚未結束的列在首頁;不存在的移除記錄
let resumeGen = 0;
async function refreshResumeRooms() {
  const gen = ++resumeGen;
  const box = document.getElementById("landing-resume");
  const codes = [];
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key && key.startsWith("gash-room-")) codes.push(key.slice("gash-room-".length));
    }
  } catch (_) { /* 無法讀取:不顯示 */ }
  // 每個記得的身分一項:同一個瀏覽器拿過朋友房的雙方座位時分座位列出,返回與關閉都以該座位進行
  const entries = [];
  for (const code of codes) {
    try { for (const saved of rememberedSessions(code)) entries.push({ code, saved }); } catch (_) { /* 記錄損壞:略過 */ }
  }
  const multi = new Set(entries.map((e) => e.code).filter((c, i, all) => all.indexOf(c) !== i));
  const found = await Promise.all(entries.map(async ({ code, saved }) => {
    if (!saved || !saved.tokens) return null;
    const token = saved.mode === "local" ? Object.values(saved.tokens)[0] : saved.tokens.me;
    try {
      const body = await api(`/api/rooms/${code}/state`, { headers: { "X-Player-Token": token } });
      if (body.state && body.state.phase === "game_over") return null;
      return { code, saved, body, seated: multi.has(code) };
    } catch (err) {
      if (roomGone(err)) forgetRememberedSeat(code, multi.has(code) ? saved.viewer : null);   // 網路或代理錯誤時保留記錄,這次不列出
      return null;
    }
  }));
  if (gen !== resumeGen) return;                      // 期間又進了一次首頁:以後來的為準
  const items = found.filter(Boolean);
  box.classList.toggle("hidden", !items.length);
  box.querySelector(".resume-title").textContent = t("ui.resume.title");
  box.querySelector(".resume-list").replaceChildren(...items.map(({ code, saved, body, seated }) => {
    const row = document.createElement("div");
    row.className = "resume-row";
    const btn = document.createElement("button");
    btn.className = "resume-item";
    btn.dataset.code = code;
    if (seated) btn.dataset.viewer = saved.viewer;
    const room = body.room || {};
    const names = room.names || [];
    const me = saved.viewer === 0 || saved.viewer === 1 ? saved.viewer : null;
    const opp = me === null ? null : names[1 - me] || t(saved.mode === "npc" ? "ui.resume.npc" : "ui.resume.opponent");
    const status = room.started && body.state ? t("ui.turn", { n: body.state.turn_no }) : t("ui.resume.waiting");
    const parts = [t(`ui.landing.${saved.mode === "online" ? "friend" : saved.mode}`)];
    if (opp && saved.mode !== "local") parts.push(t("ui.resume.vs", { name: opp }));
    if (seated) parts.push(t("ui.resume.seat", { player: names[me] || t("ui.player", { n: me + 1 }) }));
    parts.push(t("ui.resume.code", { code }), status);
    btn.textContent = parts.join(t("ui.sep.bar"));
    btn.onclick = () => {
      // 以這一項的座位接回:先設成這個分頁的身分(loadSession 優先使用)
      if (seated) { try { sessionStorage.setItem(TAB_SESSION_KEY, JSON.stringify(saved)); } catch (_) { /* 退回瀏覽器記得的 */ } }
      history.replaceState(null, "", `/?room=${code}`);
      resumeRoom(code);
    };
    row.append(btn, resumeCloseControls(code, saved, room, seated));
    return row;
  }));
}

// 「返回進行中的對局」的關閉(battle-ui「返回進行中的對局」;online-room「關閉房間」):
// 自由調查、NPC、等待對手的朋友房直接關閉房間;等待中的牌桌離開牌桌;對局中的朋友房與牌桌先確認,確定後棄權
function resumeCloseAction(saved, room) {
  const table = room.table;
  if (table) return table.state === "waiting" ? "leave_table" : "forfeit";
  if (room.mode === "online" && room.started) return "forfeit";
  return "close";
}

function resumeCloseControls(code, saved, room, seated = false) {
  const box = document.createElement("div");
  box.className = "resume-actions";
  const token = saved.mode === "local" ? Object.values(saved.tokens)[0] : saved.tokens.me;
  const action = resumeCloseAction(saved, room);
  const run = async () => {
    try {
      const headers = { "X-Player-Token": token };
      if (action === "close") await api(`/api/rooms/${code}/close`, { method: "POST", headers });
      else if (action === "leave_table") await api(`/api/tables/${room.table.number}/leave`, { method: "POST", headers });
      else await api(`/api/rooms/${code}/forfeit`, { method: "POST", headers });
    } catch (err) {
      if (!roomGone(err)) { toast(err.message); return; }   // 房間已不存在:照樣移除記錄
    }
    forgetRememberedSeat(code, seated ? saved.viewer : null);   // 分座位列出時只移除這個座位
    refreshResumeRooms();
  };
  const closeBtn = document.createElement("button");
  closeBtn.className = "resume-close";
  closeBtn.textContent = t("ui.resume.close");
  closeBtn.title = closeBtn.ariaLabel = t("ui.resume.close_label", { code });
  closeBtn.onclick = () => {
    if (action !== "forfeit") { run(); return; }
    // 對局中:頁面內確認(棄權後對手獲勝)
    const note = document.createElement("span");
    note.className = "resume-confirm-note";
    note.textContent = t("ui.resume.forfeit_note");
    const yes = document.createElement("button");
    yes.className = "resume-confirm";
    yes.textContent = t("ui.resume.forfeit_confirm");
    yes.onclick = run;
    const no = document.createElement("button");
    no.className = "resume-cancel";
    no.textContent = t("ui.resume.cancel");
    no.onclick = () => { box.classList.remove("confirming"); box.replaceChildren(closeBtn); };
    box.classList.add("confirming");
    box.replaceChildren(note, yes, no);
    yes.focus();
  };
  box.appendChild(closeBtn);
  return box;
}

// 頂欄標題字:回到首頁(在房間中等同離開房間,對局仍可從首頁返回)
function goHome() {
  if (isTutorial()) { leaveTutorial(); return; }
  if (SESSION) { leaveRoom(); return; }
  history.replaceState(null, "", "/");
  renderLanding();
  show("landing");
}

function leaveRoom() {
  DETAIL = null;
  DETAIL_HOVER = null;
  try { sessionStorage.removeItem(TAB_SESSION_KEY); } catch (_) { /* 忽略 */ }
  closeCheat();
  closeInfo();
  wsWanted = false;
  if (ws) ws.close();
  SESSION = null; S = null; R = null;
  history.replaceState(null, "", "/");
  show("landing");
  renderTopbar();
}

function resetLog() {
  logSeq = 0;
  animSeq = 0;
  document.getElementById("log").innerHTML = "";
}

// ---------------------------------------------------------------- 卡片元件

// 卡圖一律是 WebP;卡片元件、聚焦展示(anim.js)、規則頁共用
function artUrl(num) { return `/static/assets/cards/${num}.webp`; }

// 名字(日文)→ 目前語言的譯名:同名卡的卡名,沒有卡的名字查 TEXT_NAMES,都沒有時用原文
let NAME_INDEX = null;
function localName(nameJa) {
  if (!NAME_INDEX || NAME_INDEX.text !== TEXT) {
    const map = {};
    for (const z of Object.values(TEXT)) if (z.name_ja && !(z.name_ja in map)) map[z.name_ja] = z.name;
    for (const z of Object.values(TEXT)) {   // 家族名(「バルトロ（アーマー体）」→「バルトロ」):沒有同名卡時用去掉括號註記的卡名
      const base = familyLabel(z.name_ja || "");
      if (base && !(base in map)) map[base] = familyLabel(z.name);
    }
    NAME_INDEX = { text: TEXT, map };
  }
  return NAME_INDEX.map[nameJa] || TEXT_NAMES[nameJa] || nameJa;
}

// 英文序數(1st、2nd、3rd、11th…);其他語言直接用數字,未公開的編號為 X
function spellOrdinal(n) {
  if (LANG !== "en") return String(n);
  if (n === "X") return "Xth";
  const v = n % 100;
  const suffix = v >= 11 && v <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th");
  return `${n}${suffix}`;
}

// 卡面的身分行(battle-ui「身分行的寫法」):戰術「〇〇第N の術」、多魔物戰術、指令戰術、魔物的搭檔、搭檔的魔物
function cardIdentity(def) {
  if (def.type === "spell") {
    if (def.command_mamodo) return t("card.identity.dedicated_command", { name: localName(def.command_mamodo) });   // 專用指令(S-213)
    if (def.related_mamodo === COMMAND_MAMODO) return t("card.identity.command");
    if (def.joint_mamodo) {                    // 多魔物戰術(PR-026「ガッシュ・ベル/ティオの術」):沒有術號
      return t("card.identity.joint", { names: def.joint_mamodo.map(localName).join(t("card.identity.joint_sep")) });
    }
    if (def.spell_no === undefined) return null;
    return t("card.identity.spell", { mamodo: localName(def.related_mamodo), n: spellOrdinal(def.spell_no) });
  }
  if (def.type === "mamodo" && def.partners && def.partners.length) {
    return t("card.identity.mamodo", { names: def.partners.map(localName).join(t("card.identity.sep")) });
  }
  if (def.type === "partner" && def.related_mamodo) {
    return t("card.identity.partner", { name: localName(def.related_mamodo) });
  }
  return null;
}

// 風味文:逐行,帶版本標記的行在行首標出商品名(card-data「卡片風味文」)
function flavorEl(lines) {
  const box = document.createElement("div");
  box.className = "cflavor";
  for (const line of lines) {
    const row = document.createElement("div");
    row.className = "cflavor-line";
    if (line.src) {
      const src = document.createElement("span");
      src.className = "cflavor-src";
      src.textContent = t(`card.flavor_src.${line.src}`);
      row.appendChild(src);
    }
    const text = document.createElement("span");
    text.className = "cflavor-text";
    text.textContent = line.text;
    row.appendChild(text);
    box.appendChild(row);
  }
  return box;
}

// 魔物頭像:卡圖插圖區的裁切(與構築器魔物篩選同一套);卡圖無法載入時以名稱代替
function mamodoAvatarEl(num) {
  const holder = el("span", "stone-avatar", cname(num));
  probeArt(num).then((ok) => { if (ok) holder.replaceChildren(artCrop(num, MAMODO_ART, "stone-avatar-crop")); });
  return holder;
}

// 石版状態的卡面覆蓋:卡背、魔物頭像與「石版状態」字樣(battle-ui「石版状態的魔物呈現」)
function stoneCoverEl(num) {
  const cover = el("div", "stone-cover");
  cover.append(mamodoAvatarEl(num), el("span", "stone-label", t("card.state.petrified")));
  return cover;
}

function cardEl(num, opts = {}) {
  const def = CARDS[num] || {};
  const z = TEXT[num] || { name: num };
  const el = document.createElement("div");
  el.className = `card type-${def.type || "mamodo"}` + (opts.small ? " small" : "") +
    (opts.injured ? " injured" : "");

  const art = document.createElement("img");
  art.className = "art";
  art.src = artUrl(num);
  art.onerror = () => {  // 缺圖以卡背佔位(onerror 先清空避免佔位圖也缺時迴圈)
    art.onerror = () => art.remove();
    art.classList.add("placeholder");
    art.src = "/static/back.jpg";
  };
  el.appendChild(art);

  const cn = document.createElement("div");
  cn.className = "cname";
  cn.textContent = opts.fullName ? cname(num) : z.name;   // 放大檢視以效果名區分同名魔物
  el.appendChild(cn);

  if (LANG !== "ja") {   // 日文原名小字;日文時與卡名重複,不顯示
    const ja = document.createElement("div");
    ja.className = "cname-ja";
    ja.lang = "ja";
    ja.textContent = z.name_ja || "";
    el.appendChild(ja);
  }

  const meta = document.createElement("div");
  meta.className = "cmeta";
  const bits = [];   // 魔力與費用只以徽章呈現(見下),資訊列不重複
  const cost = valueChange(def.cost, opts.cost, true);
  const power = def.power && valueChange(def.power.base, opts.power, false);
  // 魔力徽章的數值:魔物(與固定魔力的戰術)為魔力,戰術為魔力加值「+N」或「特殊」
  const powerText = power ? String(power.value)
    : def.power && def.power.bonus !== undefined ? `+${def.power.bonus}`
    : def.power && def.power.special ? t("ui.power_special") : null;
  if (def.damage) bits.push(t("ui.damage", { n: def.damage }));
  else if (def.damage_variable) bits.push(t("ui.damage", { n: "?" }));   // 卡面「ダメージ?」:傷害依效果決定
  if (def.ad) bits.push(def.ad);
  bits.forEach((b, i) => meta.append(...(i ? [t("ui.sep.meta"), b] : [b])));
  if (def.class === "intermediate" || def.class === "superior") {   // 中級 / 上級:限制可放的頁數
    const cls = document.createElement("span");
    cls.className = `cclass cclass-${def.class}`;
    cls.textContent = t(`card.class.${def.class}`);
    meta.appendChild(cls);
  }
  // 干擾(ジャマー)效果圖示:依卡片資料,多個效果圖示的卡(M-080)也只標一次(battle-ui「資訊列的干擾標籤」)
  if ((def.effect_icons || [def.effect_icon]).includes("jammer")) {
    const tag = document.createElement("span");
    tag.className = "cclass ctag-jammer";
    tag.textContent = t("card.icon.jammer");
    meta.appendChild(tag);
  }
  // 場上這隻魔物目前是石版状態(放大檢視與詳情面板;battle-ui「石版状態的魔物呈現」)
  if (opts.stoneState) {
    const tag = document.createElement("span");
    tag.className = "cclass ctag-petrified";
    tag.textContent = t("card.state.petrified");
    meta.appendChild(tag);
  }
  // 石版魔物(battle-ui「資訊列的石版標籤」)
  if (def.stone_tablet) {
    const tag = document.createElement("span");
    tag.className = "cclass ctag-stone";
    tag.textContent = t("card.tag.stone_tablet");
    meta.appendChild(tag);
  }
  el.appendChild(meta);

  const eff = document.createElement("div");
  eff.className = "ceffect";
  eff.textContent = z.effect || "";
  el.appendChild(eff);

  if (opts.fullName) {   // 放大檢視與詳情面板:比照實體卡,效果文下方先身分行、再風味文
    const idText = cardIdentity(def);
    if (idText) {
      const idEl = document.createElement("div");
      idEl.className = "cidentity";
      idEl.textContent = idText;
      el.appendChild(idEl);
    }
    if (z.flavor && z.flavor.length) el.appendChild(flavorEl(z.flavor));
  }

  // 魔力與費用一律以角落徽章呈現(所有卡面;缺卡圖時也是);傳入目前數值時與卡面不同依有利 / 不利著色
  if (cost) {    // 費用:只寫數值,蓋在卡圖原本的費用格上
    const vb = document.createElement("span");
    vb.className = "val-badge val-cost" + (cost.cls ? ` ${cost.cls}` : "");
    vb.textContent = String(cost.value);
    el.appendChild(vb);
  }
  if (powerText) {   // 魔力:卡名下方(左下角);標籤只在放大檢視顯示(兩行),小卡面只寫數值
    const vb = document.createElement("span");
    vb.className = "val-badge val-power" + (power && power.cls ? ` ${power.cls}` : "");
    const label = document.createElement("span");
    label.className = "val-label";
    label.textContent = t("ui.power_label");
    const num = document.createElement("span");
    num.className = "val-num";
    num.textContent = powerText;
    vb.append(label, num);
    el.appendChild(vb);
    el.classList.add("has-power");   // 放大檢視為兩行徽章預留底部空間
  }

  const numEl = document.createElement("div");
  numEl.className = "cnum";
  numEl.textContent = num;
  el.appendChild(numEl);   // 卡號放在徽章之後:放大檢視以它為詳情內容的最後一項

  if (opts.petrified) el.appendChild(stoneCoverEl(num));   // 石版状態:卡背加魔物頭像

  if (opts.badges) {
    for (const b of opts.badges) {
      const bd = document.createElement("span");
      bd.className = `badge ${b.cls}`;
      bd.textContent = b.text;
      el.appendChild(bd);
    }
  }

  if (opts.detail) {   // 牌組編輯器:詳情按鈕開純展示放大檢視,不觸發放卡 / 選取 / 拖拉
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "card-detail";
    btn.textContent = "i";
    btn.title = t("builder.detail");
    btn.setAttribute("aria-label", t("builder.detail"));
    btn.draggable = false;
    btn.onclick = (ev) => { ev.stopPropagation(); zoom(num); };
    btn.onkeydown = (ev) => ev.stopPropagation();   // Enter / Space 只觸發按鈕,不傳到卡片或頁位
    btn.onmousedown = (ev) => ev.stopPropagation();
    el.appendChild(btn);
  }

  if (opts.zoomCtx) el._ctxKey = JSON.stringify(opts.zoomCtx);   // 重繪後以此找回卡片行動選單的錨點
  el._num = num;   // 詳情面板的懸停以此取得卡號(卡背沒有)
  el.onclick = () => { setDetail(num, opts.zoomCtx); openCardMenu(el, num, opts.zoomCtx); };
  if (!opts.detail) bindLongPress(el, num, opts.zoomCtx);
  return el;
}

// 長按(觸控)或右鍵(滑鼠)直接開放大檢視,略過行動選單;移動超過門檻視為捲動而取消,
// 長按後放開的 click 被吞掉(另外設定的 onclick 也不觸發),不出瀏覽器的長按選單
const LONG_PRESS_MS = 450;
const LONG_PRESS_MOVE = 10;
function bindLongPress(el, num, ctx) {
  let timer = null, start = null, pointer = null;
  const cancel = () => { clearTimeout(timer); timer = null; };
  const open = () => { closeCardMenu(); setDetail(num, ctx); zoom(num, ctx); };
  el.addEventListener("pointerdown", (ev) => {
    pointer = ev.pointerType;
    el._longPressed = false;
    cancel();
    if (ev.pointerType === "mouse") return;
    start = [ev.clientX, ev.clientY];
    timer = setTimeout(() => { timer = null; el._longPressed = true; open(); }, LONG_PRESS_MS);
  });
  el.addEventListener("pointermove", (ev) => {
    if (timer && Math.hypot(ev.clientX - start[0], ev.clientY - start[1]) > LONG_PRESS_MOVE) cancel();
  });
  for (const type of ["pointerup", "pointercancel", "pointerleave"]) el.addEventListener(type, cancel);
  el.addEventListener("click", (ev) => {
    if (!el._longPressed) return;
    el._longPressed = false;
    ev.stopImmediatePropagation();
  }, true);
  el.addEventListener("contextmenu", (ev) => {
    ev.preventDefault();
    if ((ev.pointerType || pointer) === "mouse") open();
  });
}

// ---------------------------------------------------------------- 卡片行動選單

// 點卡時在卡旁列出這張卡現在的行動(與放大檢視同一套按鈕)與「詳情」;沒有行動的卡直接開放大檢視
let CARD_MENU = null;   // { num, ctx, key }

function cardMenuButtons(ctx) {
  const r = zoomActions(ctx);
  if (r.gone) return null;
  return PICK && PICK.local ? pickButtons(ctx) : [...pickButtons(ctx), ...(r.buttons || [])];
}

function openCardMenu(el, num, ctx) {
  const buttons = ctx ? cardMenuButtons(ctx) : null;
  if (!buttons || !buttons.length) { zoom(num, ctx); return; }
  CARD_MENU = { num, ctx, key: JSON.stringify(ctx) };
  renderCardMenu(el, buttons);
}

function renderCardMenu(anchor, buttons) {
  let menu = document.getElementById("card-menu");
  if (!menu) {
    menu = document.createElement("div");
    menu.id = "card-menu";
    document.body.appendChild(menu);
  }
  const { num, ctx } = CARD_MENU;
  menu.replaceChildren();
  for (const b of [...buttons, { label: t("ui.details"), details: true }]) {
    const row = document.createElement("div");
    row.className = "card-menu-item";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = b.label;
    if (b.primary) btn.classList.add("primary");
    if (b.disabled) {
      btn.disabled = true;
      if (b.reason) {
        const why = document.createElement("span");
        why.className = "card-menu-reason";
        why.textContent = b.reason;
        row.append(btn, why);
      }
    } else {
      btn.onclick = () => { closeCardMenu(); if (b.details) zoom(num, ctx); else b.onclick(); };
    }
    if (!row.contains(btn)) row.prepend(btn);
    if (b.warning) menu.appendChild(warningEl(b.warning, "card-menu-warning"));
    menu.appendChild(row);
  }
  menu.classList.remove("hidden");
  placeCardMenu(menu, anchor);
}

// 貼著卡片下方置中;下方放不下改在上方;左右與上下都夾在畫面內 8px
function placeCardMenu(menu, anchor) {
  const r = anchor.getBoundingClientRect();
  const w = menu.offsetWidth, h = menu.offsetHeight, gap = 6, m = 8;
  let top = r.bottom + gap;
  if (top + h > innerHeight - m) top = r.top - h - gap;
  top = Math.max(m, Math.min(top, innerHeight - h - m));
  const left = Math.max(m, Math.min(r.left + r.width / 2 - w / 2, innerWidth - w - m));
  menu.style.left = `${left}px`;
  menu.style.top = `${top}px`;
}

// 疊放中的魔物疊在下方的卡(由上而下);放大檢視與詳情面板共用,onpick 決定點了之後怎麼看
function stackListEl(slot, onpick) {
  const box = document.createElement("div");
  box.className = "zoom-stack";
  box.onclick = (ev) => ev.stopPropagation();
  const head = document.createElement("div");
  head.className = "zoom-stack-title";
  head.textContent = t("ui.stack_under");
  const row = document.createElement("div");
  row.className = "zoom-stack-cards";
  for (const num of slot.stack.slice(0, -1).reverse()) {
    const el = cardEl(num, { small: true });
    el.dataset.card = num;
    el.onclick = (ev) => { ev.stopPropagation(); onpick(num); };
    row.appendChild(el);
  }
  box.append(head, row);
  return box;
}

// ---------------------------------------------------------------- 寬螢幕的卡片詳情面板

// 右欄上方:顯示懸停中(DETAIL_HOVER)或選定(DETAIL)的卡的卡面與放大檢視的明細,沒有行動按鈕;窄螢幕由 CSS 隱藏
let DETAIL = null;         // { num, ctx }
let DETAIL_HOVER = null;

function setDetail(num, ctx) {
  DETAIL = { num, ctx: ctx || null };
  renderDetailPanel();
}

function renderDetailPanel() {
  const panel = document.getElementById("detail-panel");
  const shown = DETAIL_HOVER || DETAIL;
  if (shown && shown.ctx && S && zoomActions(shown.ctx).gone) shown.ctx = null;   // 離開原位置:只留卡面
  if (!shown || !S) {
    const hint = document.createElement("div");
    hint.className = "detail-hint";
    hint.textContent = t("ui.detail.placeholder");
    panel.replaceChildren(hint);
    return;
  }
  const { num, ctx } = shown;
  const opts = { fullName: true };
  const ps = ctx ? S.players[ctx.p] : null;
  const slot = ctx && (ctx.kind === "slot" || ctx.kind === "partner") ? ps.slots.find((x) => x.uid === ctx.uid) : null;
  if (ctx && ctx.kind === "slot" && slot && slot.top === num) opts.power = slot.power;
  if (ctx && ctx.kind === "slot" && slot && slot.top === num && slot.petrified) opts.stoneState = true;
  const entry = ctx && ctx.kind === "page" ? ps.open_pages.find((e) => e.page === ctx.page)
    : ctx && ctx.kind === "any_page" ? (ps.any_page_spells || []).find((e) => e.page === ctx.page) : null;
  if (entry) opts.cost = entry.cost;
  const card = cardEl(num, opts);   // 不帶 ctx:點了開放大檢視
  const parts = [card];
  const warning = ctx ? pickWarning(ctx) : null;
  if (warning) parts.push(warningEl(warning, "detail-warning"));
  const details = ctx ? zoomDetails(num, ctx) : null;
  if (details) parts.push(details);
  if (ctx && ctx.kind === "slot" && slot && slot.stack && slot.stack.length > 1) parts.push(stackListEl(slot, (n) => zoom(n)));
  panel.replaceChildren(...parts);
}

// 懸停:盤面與行動記錄中帶卡號的元素(卡片、卡名);卡背沒有卡號,不改變面板
for (const id of ["board", "log"]) {
  const root = document.getElementById(id);
  root.addEventListener("mouseover", (ev) => {
    const el = ev.target.closest("*");
    let node = el;
    while (node && node !== root && node._num === undefined) node = node.parentElement;
    const num = node && node !== root ? node._num : undefined;
    if (num === undefined || (DETAIL_HOVER && DETAIL_HOVER.el === node)) return;
    const key = node._ctxKey;
    DETAIL_HOVER = { num, ctx: key ? JSON.parse(key) : null, el: node };
    renderDetailPanel();
  });
  root.addEventListener("mouseout", (ev) => {
    if (!DETAIL_HOVER || DETAIL_HOVER.el.contains(ev.relatedTarget)) return;
    if (!DETAIL_HOVER.el.contains(ev.target)) return;
    DETAIL_HOVER = null;
    renderDetailPanel();
  });
}

function closeCardMenu() {
  CARD_MENU = null;
  const menu = document.getElementById("card-menu");
  if (menu) menu.classList.add("hidden");
}

// 狀態更新後依新狀態重算;卡片離場、找不到錨點或已沒有行動時關閉
function refreshCardMenu() {
  if (!CARD_MENU) return;
  const buttons = cardMenuButtons(CARD_MENU.ctx);
  const anchor = [...document.querySelectorAll(".card")].find((el) => el._ctxKey === CARD_MENU.key);
  if (!buttons || !buttons.length || !anchor) { closeCardMenu(); return; }
  renderCardMenu(anchor, buttons);
}

// 點選單以外關閉(點另一張有 ctx 的卡由它自己換選單);Esc 只關選單,不傳給其他視窗
document.addEventListener("click", (ev) => {
  if (!CARD_MENU || ev.target.closest("#card-menu")) return;
  const card = ev.target.closest(".card");
  if (card && card._ctxKey) return;
  closeCardMenu();
}, true);
document.addEventListener("keydown", (ev) => {
  if (CARD_MENU && ev.key === "Escape") { ev.stopImmediatePropagation(); ev.preventDefault(); closeCardMenu(); }
}, true);
addEventListener("resize", closeCardMenu);

// 把元素內文字中出現的卡名包成可點 span(開純展示檢視)。
// 以 splitText 做 DOM 分割,不拼 HTML;找不到片段即跳過(退回純文字)。
function linkCardNames(root, nums) {
  for (const num of nums) {
    const name = cname(num);
    if (!name) continue;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (node.parentElement.closest(".card-ref")) continue;
      const idx = node.data.indexOf(name);
      if (idx < 0) continue;
      const target = node.splitText(idx);
      target.splitText(name.length);
      const span = document.createElement("span");
      span.className = "card-ref";
      span.textContent = name;
      span.onclick = (ev) => { ev.stopPropagation(); zoom(num); };
      span._num = num;   // 詳情面板的懸停
      target.replaceWith(span);
      break;  // 每卡只包首次出現
    }
  }
}

// 事件中引用的卡號(值符合卡號格式且存在於卡片庫者)
function cardRefs(ev) {
  const out = new Set();
  for (const v of Object.values(ev)) {
    if (typeof v === "string" && /^(?:[EMPS]|PR|Ex|MJ)-\d{3}$/.test(v) && CARDS[v]) out.add(v);
  }
  return [...out];
}

function cardBackEl(page, consumed = false) {
  const el = document.createElement("div");
  el.className = "card back" + (consumed ? " consumed" : "");
  return el;
}

// 放大檢視 = 卡片實例面板:完整資訊 + 該實例此刻可用的行動按鈕(統一操作入口)
let ZOOM = null;  // {num, ctx};ctx 無值 = 純展示(卡池/記錄/檢閱等)

// 卡面數值與目前數值:{value, cls};cls 為 val-good / val-bad(對持有者有利 / 不利)或 null。卡面沒有此數值時 null。
// lowerIsGood:費用低於卡面為有利;魔力相反
function valueChange(base, current, lowerIsGood) {
  if (base === null || base === undefined) return null;
  const value = current !== undefined && current !== null ? current : base;
  if (value === base) return { value, cls: null };
  return { value, cls: (value < base) === lowerIsGood ? "val-good" : "val-bad" };
}

function zoom(num, ctx) {
  closeCardMenu();
  ZOOM = { num, ctx: ctx || null };
  renderZoom();
}

function closeZoom() {
  ZOOM = null;
  document.getElementById("zoom-overlay").classList.add("hidden");
}

// 依實例上下文自當前快照取行動按鈕;實例已不存在 → {gone: true}
function zoomActions(ctx) {
  const ps = S && S.players[ctx.p];
  if (!ps) return { gone: true };
  if (ctx.kind === "slot") {
    const slot = ps.slots.find((s) => s.uid === ctx.uid);
    return slot ? { buttons: slotButtons(ctx.p, slot) } : { gone: true };
  }
  if (ctx.kind === "partner") {
    const slot = ps.slots.find((s) => s.uid === ctx.uid);
    const pc = slot && slotPartner(slot, ctx.card);
    return pc ? { buttons: partnerButtons(ctx.p, slot, pc) } : { gone: true };
  }
  if (ctx.kind === "field") {   // 獨立卡區(MJ12)
    const fc = (ps.field_cards || []).find((f) => f.uid === ctx.uid);
    return fc ? { buttons: fieldCardButtons(ctx.p, fc) } : { gone: true };
  }
  if (ctx.kind === "any_page") {
    const entry = (ps.any_page_spells || []).find((e) => e.page === ctx.page);
    return entry ? { buttons: anyPageButtons(ctx.p, entry) } : { gone: true };
  }
  if (ctx.kind === "borrowed") {
    const borrow = borrowedEffect(ctx.p);
    return borrow ? { buttons: borrowedButtons(ctx.p, borrow) } : { gone: true };
  }
  if (ctx.kind === "page") {
    const entry = ps.open_pages.find((e) => e.page === ctx.page && e.card);
    return entry ? { buttons: pageButtons(ctx.p, entry) } : { gone: true };
  }
  if (ctx.kind === "pick") return pickValue(ctx) !== undefined ? { buttons: [] } : { gone: true };   // 魔書網格、棄牌區中的目標
  return { buttons: [] };
}

// 放大檢視的數值明細與失效中的效果:數值與卡面不同時列明細(格式同魔力勝負明細);沒有可列的內容時 null
function zoomDetails(num, ctx) {
  const ps = S && S.players[ctx.p];
  if (!ps) return null;
  const def = CARDS[num] || {};
  const sections = [];
  const breakdown = (title, items) => infoSection(title, items.map((i) => infoRow(
    t(`breakdown.${i.kind}`, { card: i.source ? cname(i.source) : "" }), i.source ? [i.source] : [],
    BREAKDOWN_BASE.has(i.kind) ? String(i.amount) : signed(i.amount), "info-amount")), "");
  const slot = ctx.kind === "slot" || ctx.kind === "partner" ? ps.slots.find((x) => x.uid === ctx.uid) : null;
  if (ctx.kind === "slot" && slot && slot.top === num && def.power && slot.power !== def.power.base
      && slot.power_breakdown) {
    sections.push(breakdown(t("ui.zoom.power_detail", { n: slot.power }), slot.power_breakdown));
  }
  const entry = ctx.kind === "page" ? ps.open_pages.find((e) => e.page === ctx.page)
    : ctx.kind === "any_page" ? (ps.any_page_spells || []).find((e) => e.page === ctx.page) : null;
  if (entry && entry.cost_breakdown && entry.cost !== def.cost) {
    sections.push(breakdown(t("ui.zoom.cost_detail", { n: entry.cost }), entry.cost_breakdown));
  }
  // 攻防戰術的預估合計魔力(宣告時,不含宣告時與戰鬥中的效果):可用魔物一隻時一段,兩隻以上各一段
  const previews = entry && iControl(ctx.p) ? (entry.users || []).filter((u) => u.power !== undefined) : [];
  for (const u of previews) {
    const user = ps.slots.find((x) => x.uid === u.slot_uid);
    sections.push(breakdown(previews.length === 1 ? t("ui.zoom.power_preview", { n: u.power })
      : t("ui.zoom.power_preview_of", { card: user ? cname(user.top) : "", n: u.power }), u.power_breakdown));
  }
  if (previews.length) {
    const note = document.createElement("div");
    note.className = "info-empty";
    note.textContent = t("ui.zoom.power_preview_note");
    sections.push(note);
  }
  const blocked = slot ? (slot.blocked_effects || []).filter((b) => b.card === num) : [];
  if (blocked.length) {
    sections.push(infoSection(t("ui.effect_blocked.title"), blocked.map((b) => infoRow(
      t("ui.effect_blocked.item", { card: cname(b.card), by: b.by.map((n) => t("ui.quoted_card", { card: cname(n) })).join(t("ui.sep.list")) }),
      [b.card, ...b.by], "", "")), ""));
  }
  if (!sections.length) return null;
  const box = document.createElement("div");
  box.className = "zoom-details";
  box.onclick = (ev) => ev.stopPropagation();
  box.append(...sections);
  return box;
}

function renderZoom() {
  if (!ZOOM) return;
  const overlay = document.getElementById("zoom-overlay");
  const holder = document.getElementById("zoom-card");
  const actions = document.getElementById("zoom-actions");
  const close = document.getElementById("zoom-close");
  close.setAttribute("aria-label", t("ui.close"));
  close.title = t("ui.close");
  holder.innerHTML = "";
  actions.innerHTML = "";

  const opts = {};
  let buttons = [];
  if (ZOOM.ctx) {
    const r = zoomActions(ZOOM.ctx);
    if (r.gone) { closeZoom(); return; }  // 卡片已離場(狀態更新)→ 自動關閉
    buttons = PICK && PICK.local ? pickButtons(ZOOM.ctx) : [...pickButtons(ZOOM.ctx), ...r.buttons];
    if (ZOOM.ctx.kind === "page") {
      const entry = S.players[ZOOM.ctx.p].open_pages.find((e) => e.page === ZOOM.ctx.page);
      if (entry) opts.cost = entry.cost;
    }
    if (ZOOM.ctx.kind === "any_page") {
      const entry = (S.players[ZOOM.ctx.p].any_page_spells || []).find((e) => e.page === ZOOM.ctx.page);
      if (entry) opts.cost = entry.cost;
    }
    if (ZOOM.ctx.kind === "slot") {
      const zs = S.players[ZOOM.ctx.p].slots.find((x) => x.uid === ZOOM.ctx.uid);
      if (zs && zs.top === ZOOM.num) opts.power = zs.power;
      if (zs && zs.top === ZOOM.num && zs.petrified) opts.stoneState = true;
    }
  }

  opts.fullName = true;
  const card = cardEl(ZOOM.num, opts);
  card.onclick = (ev) => ev.stopPropagation();  // 點卡面不關閉、不重開
  holder.appendChild(card);

  // 疊放中的魔物:列出疊在下方的卡(由上而下),點了改為純展示並可返回
  const slot = ZOOM.ctx && ZOOM.ctx.kind === "slot"
    ? S.players[ZOOM.ctx.p].slots.find((x) => x.uid === ZOOM.ctx.uid) : null;
  if (slot && slot.stack && slot.stack.length > 1) {
    const back = { num: ZOOM.num, ctx: ZOOM.ctx };
    actions.appendChild(stackListEl(slot, (num) => { ZOOM = { num, ctx: null, back }; renderZoom(); }));
  }
  const details = ZOOM.ctx && ZOOM.num ? zoomDetails(ZOOM.num, ZOOM.ctx) : null;
  if (details) actions.appendChild(details);
  if (ZOOM.back) {
    const prev = ZOOM.back;
    buttons = [...buttons, { label: t("ui.back"), onclick: () => zoom(prev.num, prev.ctx), keepOpen: true }];
  }

  for (const b of buttons) {
    const row = document.createElement("div");
    row.className = "zoom-action";
    row.onclick = (ev) => ev.stopPropagation();
    const btn = document.createElement("button");
    btn.textContent = b.label;
    if (b.primary) btn.classList.add("primary");
    if (b.disabled) {
      btn.disabled = true;
      if (b.reason) {  // 禁用原因直接呈現(觸控無 hover title)
        const why = document.createElement("span");
        why.className = "zoom-reason";
        why.textContent = b.reason;
        row.appendChild(why);
      }
    } else {
      btn.onclick = (ev) => { ev.stopPropagation(); if (!b.keepOpen) closeZoom(); b.onclick(); };
    }
    row.prepend(btn);
    if (b.warning) actions.appendChild(warningEl(b.warning, "zoom-warning"));
    actions.appendChild(row);
  }
  overlay.classList.remove("hidden");
}

document.getElementById("zoom-overlay").onclick = closeZoom;   // 點背景關閉;「×」的點擊冒泡到這裡
// Esc 只關最上層的放大檢視:capture 階段攔下,底下的棄牌區視窗、魔書翻閱都收不到這次按鍵
document.addEventListener("keydown", (ev) => {
  if (ev.key !== "Escape" || document.getElementById("zoom-overlay").classList.contains("hidden")) return;
  ev.preventDefault();
  ev.stopImmediatePropagation();
  closeZoom();
}, true);

// ---------------------------------------------------------------- 合法操作判斷

function inNonBattle() { return S.phase === "battle" && !S.battle && !S.battle_in && !S.pending; }

// 目前的時機(時機指示、行動欄摘要與提示共用):start / nonbattle / battle_in / defense / effects / end / over。
// 結束階段(phase "end")只在等待決策時停下:效果排序、石版魔物回復、魔物消失處理的選頁等
function currentTiming() {
  if (S.phase === "game_over") return "over";
  if (S.phase === "end") return "end";
  if (S.phase === "start") return "start";
  if (S.battle_in) return "battle_in";
  if (S.battle) return S.battle.step === "defense" ? "defense" : "effects";
  return "nonbattle";
}

// 目前等待輸入的玩家(與伺服器的 awaited_player 相同規則,由快照推得;預設為目前快照)
function awaitedPlayer(st = S) {
  if (st.phase === "game_over") return null;
  if (st.pending) return st.pending.player;
  if (st.phase === "start") return st.turn_player;
  if (st.battle) return st.battle.step === "defense" ? 1 - st.battle.attacker : st.battle.effect_turn;
  if (st.battle_in) return 1 - st.battle_in.attacker;
  return st.action_player;
}

function canActNow(p) {
  if (!iControl(p)) return false;
  if (S.pending) return false;
  if (S.battle_in) return p === 1 - S.battle_in.attacker;
  if (S.battle) return false;
  return S.phase === "battle" && S.action_player === p;
}

const COMMAND_MAMODO = "コマンド";
function isCommandSpell(def) { return def.type === "spell" && def.related_mamodo === COMMAND_MAMODO; }

// 與引擎 _spell_usable_by 的家族及 M-023/M-029 相容性保持一致。
// 可使用此戰術的魔物:以快照的 users 為準(引擎的相容判定),前端不自行判斷相容規則。
// selectable = 未被 E-024 封鎖且 MP 足以支付該魔物使用時的費用
function spellUsers(p, entry) {
  const mp = S.players[p].mp;
  return (entry.users || []).map((u) => {
    const reason = u.locked ? t("ui.spell.locked") : u.cost > mp ? t("ui.spell.mp", { mp, cost: u.cost }) : null;
    return { ...u, selectable: !reason, reason };
  });
}

// 至少一隻可選才可用;沒有可使用的魔物、或都不可選時回傳第一個原因
function spellUsersCheck(p, entry) {
  const users = spellUsers(p, entry);
  if (!users.length) return { ok: false, reason: t("ui.spell.no_mamodo") };
  if (!users.some((u) => u.selectable)) return { ok: false, reason: users[0].reason };
  return { ok: true };
}

function nonbattleSpellUsable(p, entry) {
  const def = CARDS[entry.card];
  const ps = S.players[p];
  if ((def.ad === "A" && p !== S.turn_player) || (def.ad === "D" && p === S.turn_player)) {
    return { ok: false, reason: t(def.ad === "A" ? "ui.spell.own_turn" : "ui.spell.other_turn") };
  }
  // 以頁計,同名的另一頁仍可用;兩用戰術(PR-026)與攻擊共用次數,看已達次數的頁
  const used = entry.dual_mode ? ps.used_spell_pages : ps.used_nonbattle_pages;
  if ((used || []).includes(entry.page)) return { ok: false, reason: t("ui.used") };
  if (entry.effect_lock) return { ok: false, reason: t(`error.spell.${entry.effect_lock}_locked`) };   // M-115〜M-117
  if (entry.condition_ok === false) return { ok: false, reason: t("ui.condition") };   // 例如選不到對象
  return spellUsersCheck(p, entry);
}

function spellUsable(p, entry, forAttack) {
  const def = CARDS[entry.card];
  const ps = S.players[p];
  if (def.type !== "spell" || def.effect_icon === "nonbattle") return { ok: false };
  const icon = forAttack ? ["A", "AD"] : ["D", "AD"];
  if (!icon.includes(def.ad)) return { ok: false };
  if ((ps.used_spell_pages || []).includes(entry.page)) return { ok: false, reason: t("ui.used") };
  if (forAttack && (ps.used_attack_pages || []).includes(entry.page)) {   // 攻擊每回合 1 次(PR-026)
    return { ok: false, reason: t("error.spell.attack_used") };
  }
  // 攻擊時要選對手魔物的戰術(S-058 等)選不到對象:不能宣告
  if (forAttack && entry.condition_ok === false) return { ok: false, reason: t("ui.condition") };
  return { ...spellUsersCheck(p, entry), isCommand: isCommandSpell(def) };
}

// 選擇戰術的使用魔物(攻防、非戰鬥相同):可選的只有一隻 → 直接;兩隻以上 → 場上選擇。一律送出 slot_uid
function pickSpellUser(p, entry, cb) {
  const users = spellUsers(p, entry);
  const ok = users.filter((u) => u.selectable);
  if (!ok.length) return;
  if (ok.length === 1) { cb(ok[0].slot_uid); return; }
  const title = isCommandSpell(CARDS[entry.card]) ? t("ui.pick_command_user") : t("ui.pick_spell_user");
  startLocalPick({
    player: p, title, source: entry.card, onpick: cb,
    options: new Map(users.map((u) => [u.slot_uid,
      { selectable: u.selectable, reason: u.reason,
        note: u.power === undefined ? t("ui.cost", { n: u.cost }) : t("ui.spell_user_note", { power: u.power, cost: u.cost }) }])),
  });
}

// 搭檔卡的裝備對象:對應(頂層魔物的對應魔物相同)且尚未裝搭檔的自己魔物
// 搭檔卡的裝備對象:快照的 targets(引擎依家族判定,M-047 視為ガッシュ・ベル),UI 不自行比對對應
function pickPartnerTarget(p, entry, cb) {
  const free = entry.targets || [];
  if (free.length <= 1) { if (free.length) cb(free[0]); return; }
  startLocalPick({
    player: p, title: t("choice.title.pick_mamodo_for_partner"), source: entry.card, onpick: cb,
    options: new Map(free.map((uid) => [uid, { selectable: true }])),
  });
}

// ---------------------------------------------------------------- 渲染

function topPlayerIndex() {
  const v = myViewer();
  if (v === 0) return 1;
  if (v === 1) return 0;
  return 1;  // 本機/觀戰:玩家2在上
}

function render() {
  renderTopbar();
  if (!S) return;
  PICK = pickState();
  renderPlayerZone(document.getElementById("zone-top"), topPlayerIndex(), true);
  renderPlayerZone(document.getElementById("zone-bottom"), 1 - topPlayerIndex(), false);
  Anim.syncArrivals();      // 飛入中的目標卡重繪後仍隱藏,飛入結束才顯示
  renderTimingTrack();
  renderBattleStage();
  renderTurnDial();
  renderActionBar();
  if (BOOK_VIEW !== null) showBookReview(BOOK_VIEW);   // 開啟中的魔書網格依新狀態重繪(決策結束時不再可選)
  if (ZOOM) renderZoom();  // 開啟中的檢視隨狀態刷新(實例消失則自動關閉)
  refreshCardMenu();
  renderDetailPanel();
  renderTutorial();
}

// log 抽屜頁籤(窄螢幕):點擊展開/收合;收合時由 CSS 只顯示最新 4 條
function updateLogTab() {
  document.getElementById("log-title").textContent = t("ui.log");
}
document.getElementById("log-title").onclick = () => {
  if (!isNarrow()) return;
  const panel = document.getElementById("log-panel");
  panel.classList.toggle("open");
  if (panel.classList.contains("open")) {
    const holder = document.getElementById("log");
    holder.scrollTop = holder.scrollHeight;
  }
  updateLogTab();
};

// ---------------------------------------------------------------- 金手指(本機測試模式與 NPC 對戰)

let CHEAT = null;
let cheatGeneration = 0;

function canCheat() { return (isLocal() || isNpc()) && ["all", 0, 1].includes(myViewer()); }
function cheatCurrent(editor) { return CHEAT === editor && SESSION === editor.session && canCheat(); }
function cheatEditable() { return CHEAT && CHEAT.players && !CHEAT.busy && cheatCurrent(CHEAT); }

function showCheatError(msg) {
  const el = document.getElementById("cheat-error");
  el.textContent = msg;
  el.classList.toggle("hidden", !msg);
}

function closeCheat() {
  CHEAT = null;
  const panel = document.getElementById("cheat-panel");
  if (panel.open) panel.close();
}

function openCheat() {
  if (!canCheat() || CHEAT) return;
  CHEAT = { session: SESSION, generation: ++cheatGeneration, players: null,
    active: 0, selected: [null, null], ...newPoolFilters(), busy: false, applied: false };
  showCheatError("");
  document.getElementById("cheat-panel").showModal();
  renderCheatFields();
  cheatRefresh();
}

function renderCheatFields() {
  const editor = CHEAT;
  if (!editor) return;
  const holder = document.getElementById("cheat-players");
  holder.replaceChildren();
  for (let i = 0; i < 2; i++) {
    const button = document.createElement("button");
    button.textContent = pname(i);
    button.setAttribute("aria-pressed", String(editor.active === i));
    button.onclick = () => {
      if (!cheatEditable()) return;
      editor.active = i;
      renderCheatFields();
    };
    holder.appendChild(button);
  }
  // 雙方目前翻開的頁(依對局狀態,不受草稿修改影響)
  // 第 1 頁(回翻到 pos 0)與第 32 頁的對頁只有一頁,不寫出不存在的頁碼
  document.getElementById("cheat-current").textContent = [0, 1].map((p) => {
    const ps = S.players[p];
    const open = [ps.pos, ps.pos + 1].filter((pg) => pg >= 1 && pg <= ps.book_size);
    return open.length === 1 ? t("ui.cheat.current_page", { player: pname(p), n: open[0] })
      : t("ui.cheat.current_pages", { player: pname(p), a: ps.pos, b: ps.pos + 1 });
  }).join(t("ui.sep.bar"));
  const mp = document.getElementById("cheat-mp");
  document.getElementById("cheat-mp-label").textContent = t("ui.cheat.mp_label", { player: pname(editor.active) });
  mp.value = editor.players ? editor.players[editor.active].mp : "";
  mp.oninput = () => {
    if (cheatEditable()) {
      editor.players[editor.active].mp = mp.value;
      cheatMutated();
    }
  };
  renderCardPoolFilters(document.getElementById("cheat-filters"), editor, renderCheatPool);
  renderCheatPool();
  renderCheatBook();
  setCheatBusy(editor.busy);
}

function renderCheatPool() {
  if (!CHEAT) return;
  renderCardPool(document.getElementById("cheat-pool-grid"), CHEAT, (num) => {
    if (!cheatEditable()) return;
    const i = CHEAT.selected[CHEAT.active];
    if (i === null) { showCheatError(t("ui.cheat.select_page")); return; }
    CHEAT.players[CHEAT.active].book[i] = num;
    cheatMutated();
    renderCheatBook();
  });
}

function renderCheatBook() {
  const editor = CHEAT;
  const grid = document.getElementById("cheat-book-grid");
  const selected = editor.selected[editor.active];
  document.getElementById("cheat-selection").textContent = selected === null
    ? t("ui.cheat.select_page") : t("ui.cheat.selected_page", { n: selected + 1 });
  if (!editor.players) { grid.replaceChildren(); return; }
  const player = editor.active;
  const pages = editor.players[player].book;
  const ps = S.players[player];
  renderBookGrid(grid, (i) => cheatMark(i + 1, ps, bookPageSlotEl(i, pages, selected, {
    scope: `cheat-${editor.generation}-${player}`,
    enabled: () => cheatEditable() && CHEAT === editor && editor.active === player,
    select: (index) => {
      editor.selected[player] = editor.selected[player] === index ? null : index;
      showCheatError("");
      renderCheatBook();
    },
    swap: (from, to) => {
      [pages[from], pages[to]] = [pages[to], pages[from]];
      editor.selected[player] = null;
      cheatMutated();
      renderCheatBook();
    },
  })));
}

// 金手指網格:目前翻開的兩頁與已離開魔書的頁
function cheatMark(page, ps, el) {
  if (page === ps.pos || page === ps.pos + 1) {
    el.classList.add("cheat-open");
    el.appendChild(Object.assign(document.createElement("span"), { className: "cheat-tag", textContent: t("ui.cheat.open_tag") }));
  } else if ((ps.consumed_pages || []).includes(page)) {
    el.classList.add("cheat-gone");
    el.appendChild(Object.assign(document.createElement("span"), { className: "cheat-tag", textContent: t("ui.cheat.gone_tag") }));
  }
  return el;
}

function cheatMutated() {
  CHEAT.applied = false;
  showCheatError("");
  document.getElementById("cheat-status").textContent = "";
}

function setCheatBusy(busy) {
  if (!CHEAT) return;
  CHEAT.busy = busy;
  const disabled = busy || !CHEAT.players;
  document.getElementById("cheat-editor").disabled = disabled;
  document.getElementById("cheat-editor").inert = disabled;
  document.getElementById("cheat-apply").disabled = disabled;
  document.getElementById("cheat-refresh").disabled = busy;
  document.getElementById("cheat-status").textContent = busy ? t("ui.cheat.loading")
    : CHEAT.applied ? t("ui.cheat.applied") : "";
}

async function cheatRefresh() {
  const editor = CHEAT;
  if (!editor || editor.busy || !cheatCurrent(editor)) return;
  editor.applied = false;
  setCheatBusy(true);
  showCheatError("");
  try {
    const data = await api(`/api/rooms/${editor.session.code}/debug-state`, {
      headers: { "X-Player-Token": Object.values(editor.session.tokens)[0] },
    });
    if (!cheatCurrent(editor)) return;
    editor.players = data.players.map((p) => ({ book: [...p.book], mp: p.mp }));
    editor.selected = [null, null];
    renderCheatFields();
  } catch (err) {
    if (cheatCurrent(editor)) showCheatError(err.message);
  } finally {
    if (cheatCurrent(editor)) setCheatBusy(false);
  }
}

async function cheatApply() {
  if (!cheatEditable()) return;
  const editor = CHEAT;
  for (let i = 0; i < 2; i++) {
    const book = editor.players[i].book;
    if (!Array.isArray(book) || book.length !== BOOK_SIZE || book.some((num) => !CARDS[num])) {
      showCheatError(t("ui.cheat.bad_book", { player: pname(i) }));
      return;
    }
  }
  const players = editor.players.map((p) => ({ book: [...p.book], mp: parseInt(p.mp, 10) || 0 }));
  const headers = { "X-Player-Token": Object.values(editor.session.tokens)[0] };
  const base = `/api/rooms/${editor.session.code}`;
  editor.applied = false;
  setCheatBusy(true);
  showCheatError("");
  try {
    const data = await api(`${base}/debug-state`, {
      method: "POST", headers: { ...headers, "Content-Type": "application/json" },
      body: JSON.stringify({ players }),
    });
    if (cheatCurrent(editor)) {
      editor.players = data.players.map((p) => ({ book: [...p.book], mp: p.mp }));
      editor.applied = true;
      renderCheatFields();
    }
    // 本機模式沒有持續 WS，明確讀回盤面及事件；關閉編輯器也仍同步同一房間。
    if (SESSION !== editor.session) return;
    try {
      const [state, events] = await Promise.all([
        api(`${base}/state`, { headers }),
        api(`${base}/events?since=${logSeq}`, { headers }),
      ]);
      if (SESSION === editor.session) applyPayload({ ...state, events: events.events });
    } catch (err) {
      if (cheatCurrent(editor)) showCheatError(t("ui.cheat.sync_failed", { msg: err.message }));
    }
  } catch (err) {
    if (cheatCurrent(editor)) showCheatError(err.message);
  } finally {
    if (cheatCurrent(editor)) setCheatBusy(false);
  }
}

document.getElementById("cheat-toggle").onclick = openCheat;
document.getElementById("cheat-refresh").onclick = cheatRefresh;
document.getElementById("cheat-apply").onclick = cheatApply;
document.getElementById("cheat-cancel").onclick = closeCheat;
document.getElementById("cheat-close").onclick = closeCheat;
document.getElementById("cheat-panel").addEventListener("cancel", (ev) => {
  ev.preventDefault();
  closeCheat();
});

function renderTopbar() {
  document.getElementById("title").setAttribute("aria-label", `${t("app.title")} — ${t("ui.resume.home")}`);
  document.getElementById("title").title = t("ui.resume.home");
  updateLogTab();
  const leave = document.getElementById("leave-room");
  leave.textContent = t("ui.leave");
  leave.classList.toggle("hidden", !SESSION);
  const forfeitBtn = document.getElementById("forfeit");   // 棄權:對局中的玩家(自由調查時間除外)
  forfeitBtn.textContent = t("ui.forfeit");
  forfeitBtn.classList.toggle("hidden", !(SESSION && S && S.phase !== "game_over" && !["local", "tutorial"].includes(SESSION.mode)
    && (myViewer() === 0 || myViewer() === 1)));
  document.getElementById("rules-toggle").textContent = t("ui.rules.toggle");
  document.getElementById("feedback-toggle").textContent = t("ui.feedback.toggle");
  const current = LANGS.find((l) => l.code === LANG);
  document.getElementById("lang-toggle").textContent = `🌐 ${current ? current.name : LANG}`;
  document.getElementById("lang-toggle").title = t("ui.lang.title");
  const prefsToggle = document.getElementById("prefs-toggle");
  prefsToggle.textContent = t("ui.prefs.toggle");
  const effectsToggle = document.getElementById("effects-toggle");
  effectsToggle.classList.toggle("hidden", !(SESSION && S));
  effectsToggle.textContent = t("ui.effects.toggle", { n: S && S.effects ? S.effects.length : 0 });
  if (INFO && INFO.kind === "effects") renderEffectsInfo();   // 開啟中的清單隨狀態刷新
  if (INFO && INFO.kind === "result") renderResultInfo();
  const cheatToggle = document.getElementById("cheat-toggle");
  cheatToggle.textContent = t("ui.cheat.toggle");
  cheatToggle.classList.toggle("hidden", !canCheat());
  if (CHEAT && !cheatCurrent(CHEAT)) closeCheat();
  for (const key of ["cancel", "close", "help", "pool_title", "book_title"]) {
    document.getElementById("cheat-" + key.replace("_", "-")).textContent = t("ui.cheat." + key);
  }
  document.getElementById("cheat-title").textContent = t("ui.cheat.title");
  document.getElementById("cheat-refresh").textContent = t("ui.cheat.refresh");
  document.getElementById("cheat-apply").textContent = t("ui.cheat.apply");
  if (S) renderStageStatus();   // 回合數、觀戰中、終局資訊在中線(header-cleanup);頂欄只剩標題與按鈕
}

// 中線的狀態:「(觀戰中・)第 N 回合」接在時機指示前;終局時時機指示換成勝負、原因、NPC 牌組與重新開啟結算
function renderStageStatus() {
  const turn = document.getElementById("stage-turn");
  const result = document.getElementById("stage-result");
  const over = S.phase === "game_over";
  turn.textContent = (myViewer() === "spectator" ? t("ui.spectating") + t("ui.sep.meta") : "")
    + t("ui.turn", { n: S.turn_no });
  result.classList.toggle("hidden", !over);
  if (!over) { result.replaceChildren(); return; }
  result.textContent = t("ui.winner", { player: pname(S.winner) }) +
    t("ui.paren", { text: endReasonText(S.winner, S.end_reason) }) +
    (R && R.npc && R.npc.deck ? t("ui.sep.bar") + t("ui.npc.deck_reveal", { deck: npcDeckName(R.npc.deck) }) : "");
  if (SESSION && RESULT_SEEN === SESSION.code && !(INFO && INFO.kind === "result")) {   // 關閉結算面板後可重新開啟
    const reopen = document.createElement("button");
    reopen.className = "result-reopen";
    reopen.textContent = t("ui.result.reopen");
    reopen.onclick = showResult;
    result.appendChild(reopen);
  }
}

/* 鏡像牌桌:上方(對手)由上而下=魔書→搭檔→魔物;下方(我方)=魔物→搭檔→魔書。
 * 搭檔槽固定在該魔物的魔書側(對手在上、我方在下),由 mamodo-column 內的排列方向實現。 */
function renderPlayerZone(zone, p, isTop) {
  zone.innerHTML = "";
  zone.dataset.player = p;
  const ps = S.players[p];
  const active = awaitedPlayer() === p;               // 行動權:等待輸入的一方
  zone.classList.toggle("active", active);

  // 玩家區沒有標題列:名稱在中線(renderStageNames),行動方看外框,MP、頁碼、查閱魔書、棄牌區都在盤面上(header-cleanup)
  renderStageName(p, isTop, active);

  // 魔書區、場區(魔物列+搭檔列)、第 4 欄(MP 托盤+獨立卡區)以 CSS grid 依螢幕寬度排列:
  // 雙方的魔物 3 欄恆置中對齊;魔書區與第 4 欄的位置見 style.css 的 .zone-body
  const body = document.createElement("div");
  body.className = "zone-body";
  body.appendChild(renderBookBlock(p, ps));
  body.appendChild(renderFieldBlock(p, ps, isTop));
  body.appendChild(renderSideBlock(p, ps, isTop));
  zone.appendChild(body);
}

// 中線的玩家名稱:我方(下方區)在左、對手(上方區)在右,與雙方魔書所在的角落一致;▼ / ▲ 指向所屬的區
function renderStageName(p, isTop, active) {
  const el = document.querySelector(`#stage-head .stage-name.${isTop ? "top" : "bottom"}`);
  if (!el) return;
  el.dataset.player = p;
  el.classList.toggle("active", active);
  el.textContent = (isTop ? "▲ " : "▼ ") + pname(p)        // 暱稱以 textContent 呈現(防注入)
    + (iControl(p) && myViewer() !== "all" ? t("ui.you_suffix") : "");
}

const FIELD_COLUMNS = 3;

// 魔物列與搭檔列:各固定 3 欄同寬,垂直配對靠同索引對齊;搭檔朝己方外側
function renderFieldBlock(p, ps, isTop) {
  const block = document.createElement("div");
  block.className = "field-block";
  const mamodoRow = document.createElement("div");
  mamodoRow.className = "field-row mamodo-row";
  const partnerRow = document.createElement("div");
  partnerRow.className = "field-row partner-row";
  // 依快照的欄位排列(魔物離場後那一欄留空,其他魔物不移動);沒有欄位時退回清單順序
  const byColumn = [];
  ps.slots.forEach((s, i) => { byColumn[Number.isInteger(s.column) ? s.column : i] = s; });
  for (let i = 0; i < Math.max(FIELD_COLUMNS, byColumn.length); i++) {
    const slot = byColumn[i];
    const mamodoCell = document.createElement("div");
    mamodoCell.className = "mcell mamodo-cell";
    const partnerCell = document.createElement("div");
    partnerCell.className = "mcell partner-cell";
    if (slot) {
      const m = slotEl(p, slot);
      m.dataset.slotUid = slot.uid;
      m.dataset.zoneKind = "mamodo";
      if (slot.stack && slot.stack.length > 1) {
        const st = document.createElement("span");
        st.className = "stack-badge";
        st.textContent = `×${slot.stack.length}`;
        m.appendChild(st);
      }
      if (slot.injured) {                      // 虛線直框在下、橫卡在上,交叉成十字
        const frame = document.createElement("div");
        frame.className = "injured-frame";
        mamodoCell.appendChild(frame);
      }
      mamodoCell.appendChild(m);
      const partners = slot.partners || [];
      if (partners.length > 1) partnerCell.classList.add("two-partners");   // M-131:錯開重疊(battle-ui「兩張搭檔的顯示」)
      for (const pc of partners) {
        const pt = partnerEl(p, slot, pc);
        pt.dataset.slotUid = slot.uid;
        pt.dataset.zoneKind = "partner";
        pt.dataset.card = pc.card;
        if (pc.owner != null && pc.owner !== p) {   // M-058 借來的對手的搭檔
          const tag = document.createElement("span");
          tag.className = "borrowed-badge";
          tag.textContent = t("ui.slot.borrowed");
          tag.title = t("ui.slot.borrowed_title");
          pt.appendChild(tag);
        }
        partnerCell.appendChild(pt);
      }
      if (!partners.length) {
        partnerCell.appendChild(emptyFrame(t("ui.slot.empty_partner"), true));
      }
    } else {
      mamodoCell.appendChild(emptyFrame(t("ui.slot.empty_mamodo"), false));
      partnerCell.appendChild(emptyFrame(t("ui.slot.empty_partner"), true));
    }
    mamodoRow.appendChild(mamodoCell);
    partnerRow.appendChild(partnerCell);
  }
  if (isTop) { block.appendChild(partnerRow); block.appendChild(mamodoRow); }
  else { block.appendChild(mamodoRow); block.appendChild(partnerRow); }
  return block;
}

// 第 4 欄:魔物列旁 MP 托盤、搭檔列旁獨立卡區(與場區同樣的列高與列距,上下對齊)
function renderSideBlock(p, ps, isTop) {
  const block = document.createElement("div");
  block.className = "side-block";
  const mpCell = document.createElement("div");
  mpCell.className = "mcell side-cell mp-cell";
  mpCell.appendChild(mpTrayEl(p, ps.mp));
  const fieldCell = document.createElement("div");
  fieldCell.className = "mcell side-cell field-cell";
  fieldCell.appendChild(fieldCardsEl(p, ps));
  if (isTop) block.append(fieldCell, mpCell);
  else block.append(mpCell, fieldCell);
  return block;
}

// 獨立卡區:不裝在魔物上的場上卡片(MJ12 等,快照 field_cards 依出場順序)
// 寬螢幕由左往右排開,放不下時等距壓疊(最新在右、最上層);窄螢幕 2 張以上改方形小圖示(2×2 / 2×3,超過 6 張「+N」)
const FIELD_ICON_MAX = 6;
function fieldCardsEl(p, ps) {
  const zone = document.createElement("div");
  zone.className = "field-cards";
  zone.dataset.fieldCards = p;
  const cards = ps.field_cards || [];
  if (!cards.length) {
    zone.classList.add("empty");
    zone.textContent = t("ui.slot.empty_field");
    return zone;
  }
  const fieldCard = (entry) => {
    const ctx = { kind: "field", p, uid: entry.uid };
    const el = markPickable(markUsable(cardEl(entry.card, { zoomCtx: ctx }), ctx), ctx);
    el.dataset.fieldUid = entry.uid;
    el.dataset.card = entry.card;
    return el;
  };
  if (cards.length > 1 && isNarrow()) {
    const grid = document.createElement("div");
    grid.className = "field-icons";
    zone.dataset.grid = cards.length <= 4 ? "2x2" : "2x3";
    const shown = cards.length > FIELD_ICON_MAX ? cards.slice(0, FIELD_ICON_MAX - 1) : cards;
    for (const entry of shown) {
      const ctx = { kind: "field", p, uid: entry.uid };
      const icon = document.createElement("div");
      icon.className = "field-icon";
      icon.dataset.fieldUid = entry.uid;
      icon.dataset.card = entry.card;
      icon.title = cname(entry.card);
      const img = document.createElement("img");
      img.src = artUrl(entry.card);
      img.alt = cname(entry.card);
      img.onerror = () => { img.onerror = null; img.src = "/static/back.jpg"; };
      icon.appendChild(img);
      icon.onclick = () => { setDetail(entry.card, ctx); openCardMenu(icon, entry.card, ctx); };
      bindLongPress(icon, entry.card, ctx);
      grid.appendChild(markPickable(markUsable(icon, ctx), ctx));
    }
    if (shown.length < cards.length) {
      const more = document.createElement("button");
      more.type = "button";
      more.className = "field-icon field-more";
      more.textContent = `+${cards.length - shown.length}`;
      more.onclick = () => showFieldCards(p);
      grid.appendChild(more);
    }
    zone.appendChild(grid);
    return zone;
  }
  cards.forEach((entry, i) => {
    const el = fieldCard(entry);
    el.style.zIndex = String(i + 1);
    el.style.setProperty("--field-i", i);
    zone.appendChild(el);
  });
  zone.style.setProperty("--field-n", cards.length);
  return zone;
}

function showFieldCards(p) {
  const cards = S.players[p].field_cards || [];
  showDialog(pname(p) + t("ui.sep.meta") + t("ui.field_cards", { n: cards.length }),
    cards.map((entry) => ({ cardNum: entry.card, ctx: { kind: "field", p, uid: entry.uid }, keepOpen: true })),
    null, [], { dismissable: true });
}

// 棄牌區格:最後進入棄牌區的卡(調暗)與張數;點擊開棄牌區視窗;決策目標在棄牌區時發光
function discardPileEl(p, ps) {
  const pile = document.createElement("div");
  pile.className = "discard-pile";
  pile.dataset.discardPile = p;
  pile.setAttribute("role", "button");
  pile.tabIndex = 0;
  pile.setAttribute("aria-label", t("ui.discard", { n: ps.discard.length }));
  pile.title = t("ui.discard", { n: ps.discard.length });
  const label = document.createElement("span");   // 「棄牌區」標籤常駐(有卡時在張數上方)
  label.className = "discard-label";
  label.textContent = t("ui.slot.empty_discard");
  if (!ps.discard.length) {
    pile.classList.add("empty");
    pile.appendChild(label);
  } else {
    const last = ps.discard[ps.discard.length - 1];
    const card = cardEl(last);
    card.onclick = null;                        // 整格同一個入口:開棄牌區視窗
    card.dataset.card = last;
    pile.appendChild(card);
    const info = document.createElement("div");
    info.className = "discard-info";
    const count = document.createElement("span");
    count.className = "discard-count";
    count.textContent = `×${ps.discard.length}`;
    info.append(label, count);
    pile.appendChild(info);
  }
  if (PICK && PICK.discards.has(p)) pile.classList.add("pickable");
  pile.onclick = () => showDiscard(p);
  pile.onkeydown = (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); showDiscard(p); } };
  return pile;
}

function emptyFrame(label, small) {
  const el = document.createElement("div");
  el.className = "empty-frame" + (small ? " small" : "");
  el.textContent = label;
  return el;
}

// ---------------------------------------------------------------- 場上魔書翻閱
// 玩家 → {start, pos}:start 為正在檢視的對頁起點(0 = 只有第 1 頁、32 = 只有第 32 頁),
// pos 為開始翻閱時的目前頁;沒有項目 = 在目前頁。只存在前端,重新整理後回到目前頁
const BOOK_BROWSE = {};

// 只有快照含持有者完整魔書的一方可翻閱(自己的魔書;本機模式雙方)
function bookBrowsable(p) { return !!(S && S.players[p] && S.players[p].book); }

// 正在檢視的對頁起點;在目前頁時 null。自己的魔書被翻動(目前頁改變)時自動回到目前頁
function browseStart(p) {
  const b = BOOK_BROWSE[p];
  if (b && b.pos !== S.players[p].pos) delete BOOK_BROWSE[p];
  return BOOK_BROWSE[p] ? BOOK_BROWSE[p].start : null;
}

// delta:+1 / -1 切換一個對頁;0 回到目前頁
function browseBook(p, delta) {
  if (!bookBrowsable(p)) return;
  const ps = S.players[p];
  if (delta === 0) {
    delete BOOK_BROWSE[p];
  } else {
    const cur = browseStart(p) ?? Math.min(ps.pos, 32);
    const start = Math.max(0, Math.min(32, cur + 2 * delta));
    if (start === ps.pos) delete BOOK_BROWSE[p];
    else BOOK_BROWSE[p] = { start, pos: ps.pos };
  }
  render();
}

// 鍵盤:← → 切換對頁、Home / Esc 回到目前頁。線上 / NPC 對戰控制自己的魔書,本機模式控制行動中的一方;
// 打字中或任何視窗開著時不處理(Esc 照舊由視窗處理)
const BOOK_KEYS = { ArrowLeft: -1, ArrowRight: 1, Home: 0, Escape: 0 };
const BLOCKING_OVERLAYS = ["zoom-overlay", "dialog-overlay", "info-overlay", "book-review-overlay",
  "rules-overlay", "io-overlay"];
document.addEventListener("keydown", (ev) => {
  if (!(ev.key in BOOK_KEYS) || ev.defaultPrevented || ev.ctrlKey || ev.altKey || ev.metaKey) return;
  const el = document.activeElement;
  if (el && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName))) return;
  if (!S || document.getElementById("layout").classList.contains("hidden")) return;
  if (BLOCKING_OVERLAYS.some((id) => !document.getElementById(id).classList.contains("hidden"))) return;
  if (document.getElementById("cheat-panel").open) return;
  const target = selfPlayer() ?? (isLocal() ? awaitedPlayer() : null);
  if (target === null || !bookBrowsable(target)) return;
  ev.preventDefault();
  browseBook(target, BOOK_KEYS[ev.key]);
});

// 翻閱中的頁:唯讀卡面(點擊只開純展示放大檢視);已離開魔書的頁為卡背
// 例外:進行中的「從魔書挑頁」決策的目標頁(與魔書網格相同:發光、點開按「選擇」;空頁點卡背即選),
// 以及待命允許從魔書任意頁使用的戰術頁(P-015,放大檢視提供「攻擊」)
function browsedPageEl(p, ps, pg) {
  const target = PICK && PICK.book.get(`${p}:${pg}`);
  if ((ps.consumed_pages || []).includes(pg)) {
    const back = cardBackEl(pg, true);
    if (target) {
      back.classList.add("pickable");
      back.onclick = () => choosePick(target.value);
    }
    return back;
  }
  const usable = (ps.any_page_spells || []).some((e) => e.page === pg);
  const zoomCtx = target ? { kind: "pick", zone: "book", p, page: pg }
    : usable ? { kind: "any_page", p, page: pg } : undefined;
  const el = cardEl(ps.book[pg - 1], { zoomCtx });
  if (target || usable) el.classList.add("pickable");
  el.dataset.card = ps.book[pg - 1];
  return el;
}

// 開始階段最多能翻的張數(大會規則上限 3 張,不超過魔書最後一頁)
function maxFlips(pos) {
  return Math.min(3, Math.floor((32 - pos) / 2));
}

function bookNavButton(cls, label, text, disabled, onclick) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = `book-nav ${cls}`;
  btn.textContent = text;
  btn.title = label;
  btn.setAttribute("aria-label", label);
  btn.disabled = disabled;
  btn.onclick = (ev) => { ev.stopPropagation(); onclick(); };
  return btn;
}

// 魔書區:對頁兩個頁位(目前頁 pos, pos+1,或翻閱中的對頁)。卡片仍在=卡面(對手視角=卡背+頁碼);
// 卡片已離開頁面(上場/使用)=卡背圖;超出書末=空位,尺寸不變
function renderBookBlock(p, ps) {
  const block = document.createElement("div");
  block.className = "book-block";
  block.dataset.bookBlock = p;
  const cover = document.createElement("div");
  cover.className = "book-cover";
  cover.dataset.book = p;
  const spine = document.createElement("div");
  spine.className = "book-spine";
  const pages = document.createElement("div");
  pages.className = "book-pages";
  const byPage = Object.fromEntries(ps.open_pages.map((e) => [e.page, e]));
  const browse = bookBrowsable(p) ? browseStart(p) : null;
  const first = browse ?? ps.pos;
  for (const pg of [first, first + 1]) {
    const col = document.createElement("div");
    col.className = "page-col";
    let el;
    if (pg < 1 || pg > ps.book_size) {
      el = document.createElement("div");
      el.className = "page-void";
      col.appendChild(el);
    } else {
      if (browse !== null) {
        el = browsedPageEl(p, ps, pg);
      } else if (byPage[pg]) {
        const entry = byPage[pg];
        el = entry.card ? openPageEl(p, entry) : cardBackEl(entry.page);
        if (entry.card) el.dataset.card = entry.card;
      } else {
        el = cardBackEl(pg, true);  // 卡片已被拿出的頁位
      }
      el.dataset.page = pg;
      col.appendChild(el);
      const no = document.createElement("span");  // 頁碼印在書皮上、卡片之外
      no.className = "page-no";
      no.textContent = t("ui.hidden_page", { n: pg });
      col.appendChild(no);
    }
    pages.appendChild(col);
  }
  cover.appendChild(spine);
  cover.appendChild(pages);
  if (bookBrowsable(p)) {   // 左右鍵在書皮兩緣;「回到目前頁」在上緣,不在目前頁時變亮
    const at = browse ?? Math.min(ps.pos, 32);
    cover.classList.toggle("browsing", browse !== null);
    const prev = bookNavButton("book-prev", t("ui.book.prev"), "‹", at <= 0, () => browseBook(p, -1));
    const next = bookNavButton("book-next", t("ui.book.next"), "›", at >= 32, () => browseBook(p, 1));
    // 開始階段的翻頁提醒:往該方向還有合法的翻閱位置(翻 0 到最多能翻的張數)時發光
    const maxFlip = maxFlips(ps.pos);
    if (S.phase === "start" && p === S.turn_player && iControl(p) && !S.pending && maxFlip > 0) {
      if (at > ps.pos) prev.classList.add("flip-glow");
      if (at < ps.pos + 2 * maxFlip) next.classList.add("flip-glow");
    }
    cover.appendChild(prev);
    cover.appendChild(next);
    cover.appendChild(bookNavButton("book-current", t("ui.book.current"), t("ui.book.current"),
      browse === null, () => browseBook(p, 0)));
    // 查閱魔書:書皮下緣,與上緣的「回到目前頁」相對
    cover.appendChild(bookNavButton("book-review", t("ui.review_book"), t("ui.review_book"), false,
      () => showBookReview(p)));
  }
  if (ps.pos > ps.book_size) {   // 魔書耗盡:兩個頁位都是書末之後的空位,標籤疊在書皮中央
    const out = document.createElement("span");
    out.className = "book-exhausted";
    out.textContent = t("ui.book_exhausted");
    cover.appendChild(out);
  }
  block.appendChild(cover);
  block.appendChild(discardPileEl(p, ps));
  return block;
}

// MP token 托盤:1 顆=1 MP、每排 8 顆;超過 16 顆折疊為「●×N」;數字保底
function mpTrayEl(p, mp) {
  const tray = document.createElement("div");
  tray.className = "mp-tray";
  tray.dataset.mpTray = p;
  tray.title = `${t("ui.mp")} ${mp}`;
  const tokens = document.createElement("div");
  tokens.className = "mp-tokens";
  if (mp > 16) {
    tray.classList.add("folded");
    const big = document.createElement("span");
    big.className = "mp-token big";
    tokens.appendChild(big);
    const n = document.createElement("span");
    n.className = "mp-fold-count";
    n.textContent = `×${mp}`;
    tokens.appendChild(n);
  } else {
    for (let i = 0; i < mp; i++) {
      const tk = document.createElement("span");
      tk.className = "mp-token";
      tokens.appendChild(tk);
    }
  }
  const num = document.createElement("span");
  num.className = "mp-count";
  num.textContent = `${t("ui.mp")} ${mp}`;
  tray.appendChild(tokens);
  tray.appendChild(num);
  return tray;
}

// 卡片實例的行動按鈕生成器:不再渲染於卡面,由放大檢視(zoom)依實例上下文即時取得
function slotButtons(p, slot) {
  const buttons = [];
  const ab = slot.ability;
  if (ab && iControl(p)) {
    const label = ab.mode === "mp" ? t("ui.ability_mp", { n: ab.mp_cost }) : t("ui.ability");
    const usable = abilityUsableNow(p, ab, slot.ability_used, slot.ability_block);
    buttons.push({
      label, disabled: !usable.ok, reason: usable.reason,
      onclick: () => send({ type: "use_field_ability", player: p, zone: "mamodo", slot_uid: slot.uid }),
    });
  }
  // 魔物效果攻擊(M-027 バルトロ〈裝甲〉、效果賦予的):回合玩家、非戰鬥、非決策時可宣告;
  // 每個效果一個按鈕,賦予的附來源卡名(battle-ui「多個魔物效果攻擊的按鈕」)
  if (iControl(p) && p === S.turn_player && canActNow(p)) {
    for (const spec of slot.mamodo_attacks || []) {
      const blocked = usedReason(spec.used)
        || (S.players[p].mp < spec.mp_cost ? mpReason(p, spec.mp_cost) : null);
      const args = { power: spec.power, dam: spec.damage, name: cname(spec.source),
                     ability: grantedAbilityName(spec.source) };
      buttons.push({
        label: spec.source === slot.top ? t("ui.mamodo_attack", args)
          : t(args.ability ? "ui.mamodo_attack_named" : "ui.mamodo_attack_from", args),
        primary: true, disabled: !!blocked, reason: blocked,
        onclick: () => send({ type: "declare_attack", player: p, mode: "mamodo", slot_uid: slot.uid,
                              ability: spec.ability }),
      });
    }
  }
  // 魔物效果防禦(M-039):防禦宣告時,防方可不用戰術卡、以這隻魔物防禦
  if (slot.mamodo_defense && iControl(p) && !S.pending && S.battle && S.battle.step === "defense"
      && p === 1 - S.battle.attacker) {
    const spec = slot.mamodo_defense;
    const blocked = S.battle.attack_undefendable ? t("ui.undefendable")
      : usedReason(slot.mamodo_defense_used)
      || (S.players[p].mp < spec.mp_cost ? mpReason(p, spec.mp_cost) : null);
    buttons.push({
      label: t("ui.mamodo_defense", { power: spec.power }),
      primary: true, disabled: !!blocked, reason: blocked,
      onclick: () => send({ type: "declare_defense", player: p, mode: "mamodo", slot_uid: slot.uid }),
    });
  }
  // 「1アクションを使って…捨て札にできる」(M-046):非戰鬥中、輪到自己行動時
  if (slot.action_discard && canActNow(p)) {
    buttons.push({
      label: t("ui.action_discard"),
      onclick: () => send({ type: "use_action_effect", player: p, zone: "mamodo", slot_uid: slot.uid }),
    });
  }
  return buttons;
}

function slotEl(p, slot) {
  const ctx = { kind: "slot", p, uid: slot.uid };
  return markPickable(markUsable(cardEl(slot.top, {
    injured: slot.injured,
    petrified: slot.petrified,
    power: slot.power,
    badges: blockedBadges(slot, slot.top),
    zoomCtx: ctx,
  }), ctx), ctx);
}

// 可用卡發光:可操作的一方的卡片,放大檢視中有任一啟用的行動按鈕(同一套判斷)
function markUsable(el, ctx) {
  if (iControl(ctx.p) && (zoomActions(ctx).buttons || []).some((b) => !b.disabled)) {
    el.classList.add("usable");
  }
  return el;
}

// 魔物槽上的搭檔(快照 partners 的一項):card 為 null 時取第 1 張
function slotPartner(slot, card) {
  const partners = slot.partners || [];
  return card == null ? partners[0] || null : partners.find((x) => x.card === card) || null;
}

// 搭檔 pc 的效果按鈕;指令帶卡號(battle-api「魔物槽的搭檔清單」:裝 2 張時必須指定)
function partnerButtons(p, slot, pc) {
  const buttons = [];
  const ab = pc.ability;
  const target = { player: p, zone: "partner", slot_uid: slot.uid, card: pc.card };
  if (ab && iControl(p)) {
    const label = ab.mode === "discard" ? t("ui.ability_discard")
      : ab.mode === "mp" ? t("ui.ability_mp", { n: ab.mp_cost }) : t("ui.ability");
    const usable = abilityUsableNow(p, ab, pc.ability_used, pc.ability_block);
    buttons.push({
      label, disabled: !usable.ok, reason: usable.reason,
      onclick: () => send({ type: "use_field_ability", ...target }),
    });
  }
  if (pc.action_discard && canActNow(p)) {   // P-020:1 個行動棄掉
    buttons.push({
      label: t("ui.action_discard"),
      onclick: () => send({ type: "use_action_effect", ...target }),
    });
  }
  return buttons;
}

// 獨立卡區的卡(MJ12)的效果按鈕:與搭檔效果相同的標籤與停用原因(battle-ui「MJ12 的放出與效果操作」)
function fieldCardButtons(p, fc) {
  const ab = fc.ability;
  if (!ab || !iControl(p)) return fieldAttackButtons(p, fc);
  const label = ab.mode === "discard" ? t("ui.ability_discard")
    : ab.mode === "mp" ? t("ui.ability_mp", { n: ab.mp_cost }) : t("ui.ability");
  const usable = abilityUsableNow(p, ab, fc.ability_used, fc.ability_block);
  return [{
    label, disabled: !usable.ok, reason: usable.reason,
    onclick: () => send({ type: "use_field_ability", player: p, zone: "field", field_uid: fc.uid }),
  }];
}

// 場上卡的效果攻擊(MJ-007):回合玩家、非戰鬥、非決策時可宣告;停用原因依快照的 attack_block
function fieldAttackButtons(p, fc) {
  const spec = fc.attack;
  if (!spec || !iControl(p) || p !== S.turn_player) return [];
  const block = fc.attack_block;
  const reason = block === "used" ? t("ui.ability.used_turn")
    : block === "mp" ? mpReason(p, spec.mp_cost)
    : block ? t(`error.attack.${block}`)
    : !canActNow(p) ? nonbattleWaitReason() : null;
  return [{
    label: t("ui.field_attack", { power: spec.power, dam: spec.damage }), primary: true,
    disabled: !!reason, reason,
    onclick: () => send({ type: "declare_attack", player: p, mode: "field", field_uid: fc.uid }),
  }];
}

function partnerEl(p, slot, pc) {
  const ctx = { kind: "partner", p, uid: slot.uid, card: pc.card };
  return markPickable(markUsable(cardEl(pc.card, { small: true, zoomCtx: ctx,
    badges: blockedBadges(slot, pc.card) }), ctx), ctx);
}

// 常駐效果失效中(快照 blocked_effects):卡上的「失效」標記
function blockedBadges(slot, num) {
  return (slot.blocked_effects || []).some((b) => b.card === num)
    ? [{ cls: "blocked-mark", text: t("ui.effect_blocked.badge") }] : [];
}

// 效果已使用(快照的 *_used:"turn" 本回合已用、"game" 一場限 1 次已用)時的停用原因;未使用回傳 null
function usedReason(used) {
  if (used === "condition") return t("ui.condition");   // 魔物效果攻擊的使用條件(Ex-052 / Ex-055)
  if (used === "book_damage_blocked") return t("error.attack.book_damage_blocked");   // P-053
  return used === "game" ? t("ui.ability.used_game") : used ? t("ui.ability.used_turn") : null;
}

// 快照的效果使用可否(battle-api「效果的使用可否快照」)對應的原因文字;MP 另帶數值
const ABILITY_BLOCK_KEYS = {
  partner_restricted: "error.ability.partner_restricted", mamodo_locked: "error.ability.mamodo_locked",
  mamodo_restricted: "error.ability.mamodo_restricted", timing_battle: "ui.why.battle_only",
  timing_nonbattle: "ui.why.nonbattle_only", own_turn: "ui.ability.own_turn_only", used: "ui.ability.used_turn",
  per_game: "ui.ability.used_game", condition: "error.ability.condition",
  discard_cost_restricted: "error.ability.discard_cost_restricted",
};

function mpReason(p, cost) { return t("ui.spell.mp", { mp: S.players[p].mp, cost }); }

// 卡本身能用、但現在不是時機:說明什麼時候才能用(效果按鈕)
function waitReason() {
  if (S.pending) return t("ui.why.pending");
  if (S.phase !== "battle") return t("ui.why.start");
  if (S.battle && S.battle.step !== "effects") return t("ui.why.effects_step");
  return t("ui.why.not_your_action");
}

// 翻開頁的放出、使用、攻擊在現在不能用的原因(只在非戰鬥中、輪到自己時可用)
function nonbattleWaitReason() {
  if (S.pending) return t("ui.why.pending");
  if (S.phase !== "battle") return t("ui.why.start");
  if (S.battle || S.battle_in) return t("ui.why.in_battle");
  return t("ui.why.not_your_action");
}

// block:快照的使用可否(持有者才有;undefined 時退回以已使用與規格判斷)。卡本身的原因優先,其次是時機
function abilityUsableNow(p, ab, used, block) {
  // 沒有另外對應的原因碼用引擎的錯誤字串(error.ability.<code>,如 last_mamodo、petrified)
  if (block) return { ok: false, reason: block === "mp" ? mpReason(p, ab.mp_cost)
    : t(ABILITY_BLOCK_KEYS[block] || `error.ability.${block}`) };
  if (block === undefined && usedReason(used)) return { ok: false, reason: usedReason(used) };
  if (S.pending || S.phase !== "battle") return { ok: false, reason: waitReason() };
  if (S.battle) {
    if (ab.timing === "nonbattle") return { ok: false, reason: t("ui.why.nonbattle_only") };
    if (S.battle.step !== "effects" || S.battle.effect_turn !== p) return { ok: false, reason: waitReason() };
  } else {
    if (ab.timing === "battle") return { ok: false, reason: t("ui.why.battle_only") };
    if (S.battle_in ? p !== 1 - S.battle_in.attacker : S.action_player !== p) return { ok: false, reason: waitReason() };
  }
  if (ab.own_turn && S.turn_player !== p) return { ok: false, reason: t("ui.ability.own_turn_only") };
  if (ab.mp_cost > S.players[p].mp) return { ok: false, reason: mpReason(p, ab.mp_cost) };
  return { ok: true };
}

// P-015:從魔書任意頁宣告攻擊(條件與翻開頁的攻擊按鈕相同,使用魔物的選擇也相同)
// 待命允許從翻開的頁以外使用的卡(P-015 / P-037 / Ex-037 / PR-006):按鈕與翻開的頁相同(攻擊、事件卡、非戰鬥戰術),
// 能不能用由引擎判斷;按下時先關閉魔書網格,使用魔物的選擇才看得到
function anyPageButtons(p, entry) {
  if (!iControl(p)) return [];
  return pageButtons(p, entry).map((b) => ({ ...b, onclick: () => { closeBookReview(); b.onclick(); } }));
}

// E-010:玩家 p 本回合借用且尚未使用的搭檔效果(作用中效果中的 borrow_partner);沒有則 null
function borrowedEffect(p) {
  return (S.effects || []).find((e) => e.kind === "borrow_partner" && e.owner === p && !e.used) || null;
}

function borrowedButtons(p, borrow) {
  if (!iControl(p) || !borrow.ability) return [];
  const restricted = (S.effects || []).some((e) => e.kind === "restriction"
    && e.flag === "no_partner_effects" && e.target_player === p);
  let usable = abilityUsableNow(p, borrow.ability, undefined, S.players[p].borrowed_block);
  if (usable.ok && restricted) usable = { ok: false, reason: t("error.ability.partner_restricted") };
  return [{
    label: t("ui.use_borrowed"), primary: true, disabled: !usable.ok, reason: usable.reason,
    onclick: () => send({ type: "use_borrowed_effect", player: p }),
  }];
}

// 事件卡的「使用」按鈕;timingBlock:時機不符時的理由(優先顯示)
function eventButton(p, entry, def, timingBlock) {
  const ps = S.players[p];
  const cost = entry.cost !== undefined ? entry.cost : (def.cost || 0);   // 快照的費用含 M-040 的加成
  const freeLocked = cost === 0                                            // M-110:不能使用費用 0 的事件卡
    && (S.effects || []).some((e) => e.kind === "free_event_lock" && e.target_player === p);
  const blocked = timingBlock ? timingBlock
    : ps.events_exhausted ? t("ui.used")
    : entry.effect_lock ? t(`error.event.${entry.effect_lock}_locked`)   // M-115〜M-117
    : entry.condition_ok === false ? t("ui.condition")
    : freeLocked ? t("error.event.free_cost_blocked")
    : cost > ps.mp ? mpReason(p, cost)
    : (def.ad === "A" && p !== S.turn_player) ? t("ui.spell.own_turn")
    : (def.ad === "D" && p === S.turn_player) ? t("ui.spell.other_turn") : null;
  return {
    label: t("ui.use_event"), primary: true, disabled: !!blocked, reason: blocked,
    onclick: () => send({ type: "use_book_card", player: p, page: entry.page }),
  };
}

function pageButtons(p, entry) {
  const def = CARDS[entry.card];
  const buttons = [];

  if (def.type === "event" && def.effect_icon === "battle" && iControl(p) && !S.pending
      && S.battle && S.battle.step === "effects" && S.battle.effect_turn === p) {
    buttons.push(eventButton(p, entry, def, null));   // 戰鬥中輪到自己使用效果
  }
  if (canActNow(p)) {
    if (def.type === "mamodo" || def.type === "partner" || def.type === "mj12") {
      // 能不能放出依快照的 play_block(與指令同一判斷);搭檔的裝備對象兩隻以上時由玩家選;MJ12 進獨立卡區
      const blocked = entry.play_block ? t(`error.play.${entry.play_block}`) : null;
      buttons.push({
        label: t("ui.play"), primary: true, disabled: !!blocked, reason: blocked,
        onclick: () => (def.type === "partner"
          ? pickPartnerTarget(p, entry, (uid) => send({ type: "play_card", player: p, page: entry.page, slot_uid: uid }))
          : send({ type: "play_card", player: p, page: entry.page })),
      });
    } else if (def.type === "event") {
      // 有戰鬥圖示的事件卡(E-053)只能在戰鬥中的「効果の使用」使用;干擾圖示的(Ex-096)只能在對手的行動後回應
      buttons.push(eventButton(p, entry, def, def.effect_icon === "battle" ? t("ui.why.battle_only")
        : def.effect_icon === "jammer" ? t("ui.why.jammer_only") : null));
    }
    // 非戰鬥戰術:非戰鬥中輪到自己,或確認進入戰鬥時非回合玩家插入的 1 個行動(由 canActNow 判斷);
    // 兩用戰術(快照 dual_mode,PR-026)另有攻擊按鈕(battle-ui「兩用戰術的按鈕」)
    if (def.type === "spell" && (def.effect_icon === "nonbattle" || entry.dual_mode)) {
      const u = nonbattleSpellUsable(p, entry);
      buttons.push({   // 兩用戰術:攻擊也是「使用」,另一種用法標明非戰鬥
        label: t(entry.dual_mode ? "ui.use_nonbattle" : "ui.use_event"), primary: true, disabled: !u.ok, reason: u.reason,
        onclick: () => pickSpellUser(p, entry,
          (uid) => send({ type: "use_book_card", player: p, page: entry.page, slot_uid: uid })),
      });
    }
    if (def.type === "spell" && def.effect_icon !== "nonbattle" && p === S.turn_player && !S.battle_in) {
      const u = spellUsable(p, entry, true);
      if (["A", "AD"].includes(def.ad)) {
        buttons.push({
          label: t("ui.attack"), primary: true, disabled: !u.ok, reason: u.reason,
          onclick: () => pickSpellUser(p, entry,
            (uid) => send({ type: "declare_attack", player: p, page: entry.page, slot_uid: uid })),
        });
      }
    }
  }

  const defenseStep = !S.pending && S.battle && S.battle.step === "defense" && p === 1 - S.battle.attacker;
  if (!buttons.length && !defenseStep && iControl(p)) {   // 現在不能用:主要動作以停用按鈕附原因呈現,不使卡片發光
    const idle = idlePageButton(p, def);
    if (idle) buttons.push({ ...idle, primary: true, disabled: true, onclick: () => {} });
  }

  if (defenseStep && iControl(p)) {
    const u = spellUsable(p, entry, false);
    if (["D", "AD"].includes(def.ad) && def.type === "spell" && def.effect_icon !== "nonbattle") {
      const blocked = S.battle.attack_undefendable ? t("ui.undefendable") : (u.ok ? null : u.reason);
      buttons.push({
        label: t("ui.defend"), primary: true,
        disabled: S.battle.attack_undefendable || !u.ok, reason: blocked,
        onclick: () => pickSpellUser(p, entry,
          (uid) => send({ type: "declare_defense", player: p, page: entry.page, slot_uid: uid })),
      });
    }
  }

  return buttons;
}

// 翻開頁現在不能用時的主要動作與原因(battle-ui「停用按鈕的原因」)
function idlePageButton(p, def) {
  if (def.type === "mamodo" || def.type === "partner") return { label: t("ui.play"), reason: nonbattleWaitReason() };
  if (def.type === "event" || (def.type === "spell" && def.effect_icon === "nonbattle")) {
    return { label: t("ui.use_event"), reason: nonbattleWaitReason() };
  }
  if (def.type !== "spell") return null;
  if (["A", "AD"].includes(def.ad) && p === S.turn_player) return { label: t("ui.attack"), reason: nonbattleWaitReason() };
  if (["D", "AD"].includes(def.ad)) return { label: t("ui.defend"), reason: t("ui.why.defend_only") };
  if (def.ad === "A") return { label: t("ui.attack"), reason: t("ui.why.attack_own_turn") };
  return null;
}

function openPageEl(p, entry) {
  const ctx = { kind: "page", p, page: entry.page };
  const el = markPickable(markUsable(cardEl(entry.card, { cost: entry.cost, zoomCtx: ctx }), ctx), ctx);
  if (entry.in_use) el.classList.add("in-use");  // 宣告中的攻防戰術:發光標示
  return el;
}

// 以攻擊魔物槽 uid 取其卡名(魔物效果攻擊顯示用)
// 魔物效果攻擊時代替戰術呈現的固定魔力來源卡(魔力明細中 kind 為 fixed 的來源;與魔物本身相同時不另列)。
// 對決舞台與魔力對決對峙演出共用
function fixedPowerSource(breakdown, mamodo) {
  const fixed = (breakdown || []).find((i) => i.kind === "fixed");
  return fixed && fixed.source && fixed.source !== mamodo ? fixed.source : null;
}

// 對決舞台一方的縮小卡面:魔物+戰術(魔物效果攻擊為固定魔力來源卡),點擊開純展示放大檢視;被無效時加標記
// granted:效果賦予的魔物效果攻擊的來源卡(S-207 等),戰術格改放「魔物效果攻擊」文字、效果名稱與來源卡小圖示
function stageCards(player, slotUid, spell, breakdown, negated, granted = null) {
  const box = document.createElement("div");
  box.className = "stage-cards";
  const slot = S.players[player].slots.find((s) => s.uid === slotUid);
  const mamodo = slot ? slot.top : null;
  if (!spell) spell = fixedPowerSource(breakdown, mamodo);
  for (const num of [mamodo, spell]) {
    if (!num) continue;
    const cell = document.createElement("div");
    cell.className = "stage-card";
    cell.dataset.card = num;
    cell.appendChild(cardEl(num));
    cell.onclick = (ev) => { ev.stopPropagation(); zoom(num); };
    box.appendChild(cell);
  }
  if (granted) box.appendChild(grantedAttackCell(granted));
  if (negated) {
    const mark = document.createElement("span");
    mark.className = "stage-negated";
    mark.textContent = t("anim.showdown.negated");
    box.appendChild(mark);
  }
  return box;
}

// 魔物效果攻擊的記錄:效果賦予的(事件帶 granted_by)附賦予的效果名稱
function logMamodoAttack(key, ev) {
  const ability = ev.granted_by ? grantedAbilityName(ev.granted_by) : null;
  return t(ability ? `${key}_named` : key, { player: pname(ev.attacker), mamodo: cname(ev.mamodo), ability });
}

// 舞台戰術格的賦予魔物效果攻擊:「魔物效果攻擊」文字、效果名稱與來源卡小圖示
function grantedAttackCell(num) {
  const cell = document.createElement("div");
  cell.className = "stage-granted";
  cell.dataset.granted = num;
  const title = document.createElement("span");
  title.className = "granted-title";
  title.textContent = t("ui.stage_granted_attack");
  cell.appendChild(title);
  const name = grantedAbilityName(num);
  if (name) {
    const ab = document.createElement("span");
    ab.className = "granted-name";
    ab.textContent = t("ui.stage_granted_name", { ability: name });
    cell.appendChild(ab);
  }
  cell.appendChild(sourceCardIcon(num));
  return cell;
}

// 來源卡小圖示(賦予的魔物效果攻擊):卡圖上方裁切,點擊開放大檢視
function sourceCardIcon(num) {
  const icon = document.createElement("span");
  icon.className = "source-icon";
  icon.dataset.card = num;
  icon.title = cname(num);
  const img = document.createElement("img");
  img.src = artUrl(num);
  img.alt = cname(num);
  img.onerror = () => { img.onerror = null; img.src = "/static/back.jpg"; };
  icon.appendChild(img);
  icon.onclick = (ev) => { ev.stopPropagation(); zoom(num); };
  icon._num = num;   // 詳情面板的懸停
  return icon;
}

function attackerName(player, slotUid) {
  const slot = S.players[player].slots.find((s) => s.uid === slotUid);
  return slot ? cname(slot.top) : "";
}

// 對決舞台:非戰鬥時收為發光細線,battle_in/battle 時展開承載攻防資訊與合計魔力
// 時機指示(中線):開始 › 戰鬥階段〔非戰鬥中 ⇄ 戰鬥中:開始確認 → 防禦 → 效果〕 › 結束
const IN_BATTLE_STEPS = ["battle_in", "defense", "effects"];

function renderTimingTrack() {
  const track = document.getElementById("timing-track");
  const timing = currentTiming();
  track.replaceChildren();
  track.classList.toggle("hidden", timing === "over");
  if (timing === "over") return;
  const span = (cls, text) => {
    const el = document.createElement("span");
    el.className = cls;
    el.textContent = text;
    return el;
  };
  const step = (key) => {
    const el = span("step" + (key === timing ? " current" : ""), t(`track.${key}`));
    el.dataset.step = key;
    el.onclick = () => openRules(RULE_LINKS[`timing.${key}`]);   // 連到規則頁的說明
    return el;
  };
  // 窄螢幕只顯示當下所在的一層:不在戰鬥中收起戰鬥中的子步驟,在戰鬥中收起外層(開始、戰鬥階段、結束)
  const battling = IN_BATTLE_STEPS.includes(timing);
  track.classList.toggle("in-battle", battling);
  const inBattle = span("seg-battle" + (battling ? "" : " collapsed"), "");
  inBattle.appendChild(span("seg-label", t("track.in_battle")));
  IN_BATTLE_STEPS.forEach((key, i) => {
    if (i) inBattle.appendChild(span("sep", "→"));
    inBattle.appendChild(step(key));
  });
  const phase = span("seg-phase", "");
  phase.append(span("seg-label", t("track.battle")), span("sep outer", "〔"), step("nonbattle"),
    span("sep", "⇄"), inBattle, span("sep outer", "〕"));
  track.append(step("start"), span("sep", "›"), phase, span("sep", "›"), step("end"));
}

// 回合轉盤(行動欄左端,取代摘要文字):外圈「回合玩家」箭頭指向回合玩家那一側(下方 0°、上方 180°);
// 非戰鬥中已 pass 一次順時鐘多轉 45°,表示再 pass 就換人。角度累計保存:轉回時反向 45°,其餘一律順時鐘轉到目標。
// 右側「行動玩家」箭頭指向等待輸入的一方。轉盤元素常駐(不隨行動欄重建),旋轉才有動畫。
let dialAngle = null;
let dialRoom = null;

function renderTurnDial() {
  const cluster = document.getElementById("turn-cluster");
  const timing = currentTiming();
  cluster.classList.toggle("hidden", timing === "over");
  if (timing === "over") return;
  const dial = document.getElementById("turn-dial");
  const tilted = (timing === "nonbattle" || timing === "end") && S.consecutive_passes >= 1;
  const target = (topPlayerIndex() === S.turn_player ? 180 : 0) + (tilted ? 45 : 0);
  const room = SESSION && SESSION.code;
  const instant = dialAngle === null || dialRoom !== room;
  if (instant) {
    dialAngle = target;
  } else {
    const cur = ((dialAngle % 360) + 360) % 360;
    if (target === (cur + 315) % 360) dialAngle -= 45;               // 有人行動:轉回
    else dialAngle += (target - cur + 360) % 360;                    // 順時鐘前進
  }
  dialRoom = room;
  dial.classList.toggle("instant", instant);
  dial.dataset.angle = dialAngle;
  dial.style.setProperty("--dial-angle", `${dialAngle}deg`);
  dial.querySelector(".dial-tab-text").textContent = t("ui.turn_dial.label");
  dial.querySelector(".dial-tab").classList.toggle("up", topPlayerIndex() === S.turn_player);
  const center = dial.querySelector(".dial-center");
  const phase = IN_BATTLE_STEPS.includes(timing) ? "battle" : timing;   // start / nonbattle / battle / end
  center.textContent = t(`ui.turn_dial.${phase}`);
  center.dataset.phase = phase;

  const awaited = awaitedPlayer();
  const pointer = document.getElementById("acting-pointer");
  pointer.querySelector(".pointer-text").textContent = t("ui.turn_dial.acting");
  pointer.classList.toggle("up", awaited !== null && topPlayerIndex() === awaited);
  pointer.classList.toggle("hidden", awaited === null);
  cluster.setAttribute("aria-label", awaited === null ? "" : actionSummary(awaited, timing));

  const note = document.getElementById("dial-note");               // 傾斜時的固定小字提示(不隨外圈旋轉)
  const me = selfPlayer();                                            // 下一個回合是誰的,依觀看者稱呼
  note.textContent = me === null ? t("ui.turn_dial.one_pass.named", { player: pname(1 - S.turn_player) })
    : t(S.turn_player === me ? "ui.turn_dial.one_pass.opp" : "ui.turn_dial.one_pass.mine");
  note.classList.toggle("hidden", !(tilted && timing === "nonbattle"));
  if (instant) {
    void dial.offsetWidth;                                           // 先套用角度再恢復動畫
    dial.classList.remove("instant");
  }
}

function renderBattleStage() {
  const stage = document.getElementById("battle-stage");
  const content = document.getElementById("stage-content");
  content.innerHTML = "";
  const open = !!(S.battle || S.battle_in);
  stage.classList.toggle("open", open);
  if (!open) return;
  // 標籤一律 DOM 建構(textContent + 卡名包可點 span):暱稱不進 innerHTML
  const mkLabel = (cls, text, nums) => {
    const span = document.createElement("span");
    span.className = cls;
    span.textContent = text;
    linkCardNames(span, nums || []);
    return span;
  };
  if (S.battle_in) {
    const bi = S.battle_in;
    const label = bi.spell
      ? t("ui.battle_in_hint", { player: pname(bi.attacker), spell: cname(bi.spell) })
      : bi.card   // 場上卡的效果攻擊(MJ-007)
        ? t("ui.battle_in_hint_field", { player: pname(bi.attacker), card: cname(bi.card) })
        : t("ui.battle_in_hint_mamodo", { player: pname(bi.attacker),
            mamodo: attackerName(bi.attacker, bi.slot) });
    const att = document.createElement("div");
    att.className = "stage-side attack";
    att.appendChild(stageCards(bi.attacker, bi.slot, bi.spell || bi.card || null, null, false, bi.granted_by));
    content.appendChild(att);
    content.appendChild(mkLabel("stage-hint", label, bi.spell ? [bi.spell] : bi.card ? [bi.card] : []));
    return;
  }
  const b = S.battle;
  // 魔物效果攻擊:攻方以魔物名代替戰術名呈現
  const attackLabel = b.attack_spell
    ? t("ui.battle_attack", { player: pname(b.attacker), spell: cname(b.attack_spell) })
    : t("ui.battle_attack_mamodo", { player: pname(b.attacker),
        mamodo: b.attack_card ? cname(b.attack_card) : attackerName(b.attacker, b.attack_slot) });
  const att = document.createElement("div");
  att.className = "stage-side attack";
  att.appendChild(stageCards(b.attacker, b.attack_slot, b.attack_spell,
    b.attack_granted_by ? null : b.attacker_breakdown, b.attack_negated, b.attack_granted_by));
  att.appendChild(mkLabel("side-label",
    attackLabel +
    (b.attack_negated ? `(${t("ui.negated")})` : "") +
    (b.attack_undefendable ? `(${t("ui.undefendable")})` : ""),
    b.attack_spell ? [b.attack_spell] : []));
  const attTotal = document.createElement("span");
  attTotal.className = "side-total";
  attTotal.id = "stage-att-total";
  attTotal.textContent = b.attacker_total;
  attTotal.onclick = () => showBreakdown({ ...b, live: true });
  att.appendChild(attTotal);
  const mid = document.createElement("div");
  mid.className = "stage-vs";
  mid.textContent = t("ui.battle");
  const def = document.createElement("div");
  def.className = "stage-side defense";
  // 防禦方:宣告前「等待防禦宣告」、不防禦時「不防禦」;魔物效果防禦(M-039)沒有戰術,以魔物名呈現
  const defender = 1 - b.attacker;
  const negatedNote = b.defense_negated ? `(${t("ui.negated")})` : "";
  def.appendChild(b.defense_spell
    ? mkLabel("side-label",
        t("ui.battle_defense", { player: pname(defender), spell: cname(b.defense_spell) }) + negatedNote,
        [b.defense_spell])
    : b.defense_slot
      ? mkLabel("side-label", t("ui.battle_defense_mamodo", { player: pname(defender),
          mamodo: attackerName(defender, b.defense_slot) }) + negatedNote)
      : mkLabel("side-label", t(b.step === "defense" ? "ui.battle_no_defense_yet" : "anim.showdown.no_defense")));
  const defTotal = document.createElement("span");
  defTotal.className = "side-total";
  defTotal.id = "stage-def-total";
  defTotal.textContent = b.defender_total;
  defTotal.onclick = () => showBreakdown({ ...b, live: true });
  def.appendChild(defTotal);
  if (b.defense_slot) def.appendChild(stageCards(defender, b.defense_slot, b.defense_spell, null, b.defense_negated));
  content.appendChild(att);
  content.appendChild(mid);
  content.appendChild(def);
  if (b.step === "effects") {
    const hint = document.createElement("div");
    hint.className = "stage-hint";
    hint.textContent = t("ui.battle_effects_hint", { player: pname(b.effect_turn) });
    content.appendChild(hint);
  }
}

// 行動欄摘要(回合轉盤的 aria-label):輪到誰、誰的回合、目前的時機。可操作的一方以「你」稱呼(本機與觀戰以名稱)
function actionSummary(awaited, timing) {
  const me = selfPlayer();
  const turn = me === null ? t("ui.turn_of.named", { player: pname(S.turn_player) })
    : t(S.turn_player === me ? "ui.turn_of.mine" : "ui.turn_of.opp");
  const params = { turn, timing: t(`timing.${timing}`), player: pname(awaited) };
  if (me !== null && awaited === me) return t("ui.summary.mine", params);
  if (me !== null) return t("ui.summary.wait", params);
  return t("ui.summary.named", params);
}

// 詳細提示:依時機與是否回合玩家,對應規則書「戰鬥階段可做的事」
function actionHints(awaited, timing) {
  if (S.pending && timing !== "end") return ["hint.pending"];
  if (timing === "nonbattle") return awaited === S.turn_player ? HINTS.nonbattle_turn : HINTS.nonbattle_other;
  if (timing === "start" && S.turn_no === 1) return ["hint.start_first"];   // 大會規則:先攻第 1 回合翻頁不得 MP
  return HINTS[timing] || [];
}
const HINTS = {
  start: ["hint.start"],
  nonbattle_turn: ["hint.play", "hint.field_effect", "hint.own_turn_cards", "hint.attack", "hint.pass_end"],
  nonbattle_other: ["hint.play", "hint.field_effect", "hint.opp_turn_cards", "hint.pass_end"],
  battle_in: ["hint.allow_battle", "hint.insert_action"],
  defense: ["hint.defend", "hint.no_defense"],
  effects: ["hint.battle_effects", "hint.pass_showdown"],
  end: ["hint.deploy"],
};

function hintsShown() {
  try { return localStorage.getItem("gash-action-hints") === "shown"; } catch (_) { return false; }
}

// ---------------------------------------------------------------- 自動 pass(battle-ui「自動 pass」)

// 快照的 idle.auto:等待中的非回合玩家沒有其他可用行動時的預設回應(pass / 進入戰鬥 / 不防禦)。
// 開關記在瀏覽器,預設開;演出播完後倒數,放大檢視或卡片行動選單開著時暫停(關閉後重新倒數)
const AUTO_PASS_KEY = "gash-auto-pass";
const AUTO_PASS_MS = 3000;
let AUTO_PASS = null;   // { key, cmd, player, elapsed, running, timer }

function autoPassOn() {
  if (isTutorial()) return false;   // 教學中由玩家自己回應(自動回應會繞過鎖定步驟)
  try { return localStorage.getItem(AUTO_PASS_KEY) !== "off"; } catch (_) { return true; }
}

function cancelAutoPass() {
  if (AUTO_PASS && AUTO_PASS.timer) clearInterval(AUTO_PASS.timer);
  AUTO_PASS = null;
}

function autoPassKey() {
  return S && S.idle && S.idle.auto ? `${S.event_count}:${JSON.stringify(S.idle.auto)}` : null;
}

function scheduleAutoPass() {
  const key = autoPassKey();
  const awaited = key ? awaitedPlayer() : null;
  if (!key || !autoPassOn() || PICK || awaited === null || !iControl(awaited)) { cancelAutoPass(); return; }
  if (AUTO_PASS && AUTO_PASS.key === key) return;            // 同一個決策點:倒數照舊
  cancelAutoPass();
  const state = { key, cmd: S.idle.auto, player: awaited, elapsed: 0, running: false, timer: null };
  AUTO_PASS = state;
  Anim.idle().then(() => {
    if (AUTO_PASS !== state) return;
    state.running = true;
    renderActionBar();                                       // 顯示倒數中
    state.timer = setInterval(() => {
      if (AUTO_PASS !== state) { clearInterval(state.timer); return; }
      if (ZOOM || CARD_MENU) { state.elapsed = 0; return; }  // 查看卡片時暫停,關閉後重新倒數
      state.elapsed += 100;
      if (state.elapsed < AUTO_PASS_MS) return;
      cancelAutoPass();
      // 送出前再確認:同一個決策點、沒有送出中的指令、開關仍開(玩家自己回應後狀態前進,鍵就不同)
      if (autoPassKey() !== state.key || SENDING > 0 || !autoPassOn()) return;
      send({ ...state.cmd, player: state.player });
    }, 100);
  });
}

function autoPassToggleEl() {
  const label = document.createElement("label");
  label.className = "auto-pass-toggle";
  const box = document.createElement("input");
  box.type = "checkbox";
  box.checked = autoPassOn();
  box.onchange = () => {
    try { localStorage.setItem(AUTO_PASS_KEY, box.checked ? "on" : "off"); } catch (_) { /* 本次不記 */ }
    if (!box.checked) cancelAutoPass();
    renderActionBar();
  };
  const full = document.createElement("span");
  full.className = "auto-pass-label";
  full.textContent = t("ui.auto_pass");
  label.append(box, full);
  if (AUTO_PASS && AUTO_PASS.running) {
    const count = document.createElement("span");
    count.className = "auto-pass-count";
    count.textContent = t("ui.auto_pass_counting");
    label.appendChild(count);
  }
  return label;
}

function renderActionBar() {
  const outer = document.getElementById("action-bar");
  const bar = document.getElementById("action-main");   // 左端的回合轉盤常駐,只重建右側內容
  bar.innerHTML = "";
  outer.classList.remove("mine");
  if (SENDING > 0 && !sendingNoteTimer) renderSendingNote();   // 已過延遲:重建後保留「處理中…」
  if (!S || S.phase === "game_over") { cancelAutoPass(); return; }
  scheduleAutoPass();
  const me = myViewer();
  if ((me === 0 || me === 1) && R && R.unresponsive && R.unresponsive[1 - me]) {   // 對手沒有回應:結束或繼續等
    const box = document.createElement("div");
    box.className = "absence-prompt";
    const title = document.createElement("span");
    title.textContent = t("ui.absence.title");
    const end = document.createElement("button");
    end.className = "primary";
    end.textContent = t("ui.absence.end");
    end.onclick = () => roomAction("absence", { action: "end" });
    const wait = document.createElement("button");
    wait.textContent = t("ui.absence.wait");
    wait.onclick = () => roomAction("absence", { action: "wait" });
    box.append(title, end, wait);
    bar.appendChild(box);
  }
  if (iControl(S.turn_player) && S.players[S.turn_player].end_flip_loses) {   // 最後一對頁:回合結束就落敗
    const warn = document.createElement("span");
    warn.className = "end-flip-warning";
    warn.textContent = t("ui.end_flip_warning");
    bar.appendChild(warn);
  }
  const timing = currentTiming();
  const awaited = awaitedPlayer();
  const mine = awaited !== null && iControl(awaited);
  outer.classList.toggle("mine", mine);              // 輪到自己:行動欄醒目
  let details = null;
  if (mine && PICK) {                                  // 決策:行動欄顯示決策區塊,目標在原位置選
    bar.appendChild(PICK.local ? localPromptEl() : choicePromptEl());
    return;
  }
  if (!mine && S.pending) {                            // 等待別人決策:等待提示與目前的擲幣結果(原在頂欄)
    const results = (S.pending.info && S.pending.info.results) || [];
    const note = document.createElement("span");
    note.className = "waiting-note";
    note.textContent = (myViewer() === "spectator" ? t("ui.waiting_choice", { player: pname(S.pending.player) })
      : t("ui.opponent_choosing")) + (results.length ? t("ui.sep.bar") + coinResultsText(results) : "");
    bar.appendChild(note);
  }
  if (mine) {                                          // 詳細提示只對可操作的一方
    const toggle = document.createElement("button");
    toggle.className = "hint-toggle";
    toggle.textContent = t(hintsShown() ? "ui.hints.hide" : "ui.hints.show");
    toggle.onclick = () => {
      try { localStorage.setItem("gash-action-hints", hintsShown() ? "hidden" : "shown"); } catch (_) { /* 本次不記 */ }
      renderActionBar();
    };
    bar.appendChild(toggle);
    if (hintsShown()) {
      details = document.createElement("ul");
      details.className = "hint-details";
      for (const key of actionHints(awaited, timing)) {
        const li = document.createElement("li");
        li.textContent = t(key);
        if (RULE_LINKS[key]) {                         // 連到規則頁的對應段落
          const link = document.createElement("button");
          link.className = "rule-link";
          link.textContent = "?";
          link.title = t("ui.rules.link");
          link.onclick = () => openRules(RULE_LINKS[key]);
          li.appendChild(link);
        }
        details.appendChild(li);
      }
    }
  }
  const addBtn = (label, onclick, primary, note) => {
    const btn = document.createElement("button");
    if (note) {                                        // 兩行:上行按鈕名稱,下行小字附註
      const main = document.createElement("span");
      main.className = "btn-label";
      main.textContent = label;
      const sub = document.createElement("span");
      sub.className = "btn-note";
      sub.textContent = note;
      btn.classList.add("noted");
      btn.append(main, sub);
    } else {
      btn.textContent = label;
    }
    if (primary) btn.classList.add("primary");
    btn.onclick = onclick;
    bar.appendChild(btn);
  };

  const addBorrowBtn = () => {
    const borrow = borrowedEffect(awaited);          // E-010:借來的搭檔效果(該搭檔離場也在)
    if (borrow) {
      addBtn(t("ui.borrowed_effect", { card: cname(borrow.card) }),
        () => zoom(borrow.card, { kind: "borrowed", p: awaited }));
    }
  };

  if (mine && !S.pending) {
    if (timing === "start") {
      // 依魔書翻閱到的對頁決定翻幾張:目前頁 = 不翻頁,往後第 n 個對頁 = 翻 n 張;不對應時只給提示
      const tp = S.turn_player;
      const pos = S.players[tp].pos;
      const maxFlip = maxFlips(pos);
      const n = ((bookBrowsable(tp) ? browseStart(tp) : null) ?? pos) - pos;
      const count = n / 2;
      if (count >= 0 && count <= maxFlip) {
        const mp = S.turn_no === 1 ? 0 : 2 * count;   // 大會規則:先攻第 1 回合翻頁不得 MP(game-engine「開始階段翻頁」)
        const loses = (S.players[tp].flip_end_loses || [])[count];   // 翻了之後本回合結束會落敗
        // 停在目前頁且能翻頁:提醒用魔書的 › 選擇張數(翻了會落敗的加註優先)
        const note = loses ? t("ui.flip_end_loses")
          : count === 0 && maxFlip > 0 ? t("ui.flip_0_note", { max: maxFlip }) : undefined;
        addBtn(count === 0 ? t("ui.flip_0") : t("ui.flip_n", { n: count, mp }),
          () => send({ type: "flip_pages", player: tp, count }), true, note);
        if (loses) bar.lastElementChild.classList.add("flip-loses");
      } else {
        const hint = document.createElement("span");
        hint.className = "flip-hint";
        hint.textContent = t("ui.flip_browse_hint", { max: maxFlip });
        bar.appendChild(hint);
      }
    } else if (timing === "battle_in") {
      addBtn(t("ui.allow_battle"),
        () => send({ type: "battle_in_response", player: awaited, allow: true }), true, t("ui.allow_battle_note"));
      addBorrowBtn();                                 // E-010:借來的搭檔效果也能當插入的 1 個行動
    } else if (timing === "defense") {
      addBtn(t("ui.no_defense"), () => send({ type: "no_defense", player: awaited }));
    } else {
      // 非戰鬥中對手已 pass 一次:回合玩家再 pass 就結束戰鬥階段,在最後一對頁時會落敗
      const endsTurnAndLoses = timing !== "effects" && !S.battle && !S.battle_in && awaited === S.turn_player
        && S.consecutive_passes === 1 && S.players[awaited].end_flip_loses;
      const passNote = timing === "effects" ? "ui.pass_note.battle"
        : endsTurnAndLoses ? "ui.pass_note.end_flip_loses"
        : awaited === S.turn_player ? "ui.pass_note.own_turn" : "ui.pass_note.opp_turn";
      addBtn(t("ui.pass"), () => send({ type: "pass", player: awaited }), false, t(passNote));
      addBorrowBtn();
    }
    if (timing !== "start") {
      // P-015 等:待命允許從魔書任意頁使用的卡,只要現在有一張按得下去(網格卡片選單有未停用的按鈕,
      // 與翻開的頁同一判斷)就放入口:攻擊、防禦、對手回合的非戰鬥中、插入行動、戰鬥中的效果使用都一致。
      // 只放一個按鈕開魔書網格,可用的頁在網格上標示(P-037 可用的卡很多,每頁一個按鈕會塞滿行動列)
      const anyPage = (S.players[awaited].any_page_spells || [])
        .filter((e) => CARDS[e.card] && anyPageButtons(awaited, e).some((b) => !b.disabled));
      if (anyPage.length) {
        addBtn(anyPage.length === 1 ? t("ui.any_page_spell", { card: cname(anyPage[0].card) })
          : t("ui.any_page_cards", { n: anyPage.length }), () => showBookReview(awaited));
      }
    }
    if (S.idle && S.idle.has_actions) {               // 非回合玩家:除了預設回應還有可用的效果或行動(不列出)
      const hint = document.createElement("span");
      hint.className = "idle-hint";
      hint.textContent = t("ui.idle_has_actions");
      bar.appendChild(hint);
    }
  }
  if ((me === 0 || me === 1 || me === "all") && !isTutorial()) bar.appendChild(autoPassToggleEl());   // 觀戰者、教學不顯示
  if (details) bar.appendChild(details);
}

// ---------------------------------------------------------------- 決策對話框

// dismissable:檢視用的視窗(棄牌區),可點空白、按 Esc 或「關閉」關掉;決策對話框不能隨手關閉
function showDialog(title, options, sourceNum = null, notes = [], { dismissable = false } = {}) {
  const overlay = document.getElementById("dialog-overlay");
  overlay.dataset.dismissable = dismissable ? "1" : "";
  document.getElementById("dialog-title").textContent = title;
  const notesEl = document.getElementById("dialog-notes");   // 決策的公開脈絡(如目前擲幣結果)
  notesEl.replaceChildren(...notes.map((text) => {
    const line = document.createElement("div");
    line.textContent = text;
    return line;
  }));
  notesEl.classList.toggle("hidden", !notes.length);
  // 來源卡:通用標題之外,以來源卡的名稱與效果文提供脈絡(效果文為中譯,只供閱讀)
  const source = document.getElementById("dialog-source");
  source.innerHTML = "";
  const z = sourceNum ? TEXT[sourceNum] : null;
  if (z) {
    const name = document.createElement("div");
    name.className = "src-name";
    name.textContent = t("ui.choice_source", { card: cname(sourceNum) });
    const effect = document.createElement("div");
    effect.className = "src-effect";
    effect.textContent = z.effect || "";
    source.append(name, effect);
  }
  source.classList.toggle("hidden", !z);
  const holder = document.getElementById("dialog-options");
  holder.innerHTML = "";
  for (const opt of options) {
    if (opt.cardNum && opt.keepOpen) {   // 棄牌區:視窗留著,點卡開行動選單(選擇後由 choosePick 關閉)或放大檢視
      const el = cardEl(opt.cardNum, { small: true, zoomCtx: opt.ctx });
      if (opt.pickable) el.classList.add("pickable");
      holder.appendChild(el);
    } else if (opt.cardNum) {
      const el = cardEl(opt.cardNum, { small: true });
      if (opt.pickable) el.classList.add("pickable");
      el.onclick = () => { overlay.classList.add("hidden"); opt.onpick(); };
      holder.appendChild(el);
    } else {
      const btn = document.createElement("button");
      btn.textContent = opt.label;
      btn.onclick = () => { overlay.classList.add("hidden"); opt.onpick(); };
      holder.appendChild(btn);
    }
  }
  if (dismissable && options.some((o) => o.cardNum)) {
    const close = document.createElement("button");
    close.className = "dialog-close";
    close.textContent = t("ui.close");
    close.onclick = closeDismissableDialog;
    holder.appendChild(close);
  }
  overlay.classList.remove("hidden");
}

function closeDismissableDialog() {
  const overlay = document.getElementById("dialog-overlay");
  if (overlay.dataset.dismissable) overlay.classList.add("hidden");
}
document.getElementById("dialog-overlay").addEventListener("click", (ev) => {
  if (ev.target.id === "dialog-overlay") closeDismissableDialog();
});
document.addEventListener("keydown", (ev) => {
  const overlay = document.getElementById("dialog-overlay");
  if (ev.key === "Escape" && !overlay.classList.contains("hidden") && overlay.dataset.dismissable
      && document.getElementById("zoom-overlay").classList.contains("hidden")) closeDismissableDialog();
});

// ---------------------------------------------------------------- 決策:在原位置選擇

// 目前決策的選項(只對決策者):目標依選項的 zone 對應到畫面位置,其餘為按鈕或直接列出的卡
//   slot:    "玩家:uid:mamodo" 或 "玩家:uid:partner:卡號" → value       book: "玩家:頁碼" → {value, card}
//   discard: "玩家:索引" → value                     buttons / cards:提示區的按鈕與退回列出的卡
let PICK = null;

// 前端的場上選擇(使用戰術的魔物、搭檔的裝備對象):候選在場上發光,點開放大檢視按「選擇」。
// {player, title, source, options: Map(slot uid → {selectable, note, reason}), onpick};收到新快照時清除
let LOCAL_PICK = null;

function startLocalPick(pick) {
  closeZoom();
  LOCAL_PICK = pick;
  render();
}

function cancelLocalPick() {
  LOCAL_PICK = null;
  render();
}

function pickState() {
  if (S && !S.pending && LOCAL_PICK) {
    const pick = { player: LOCAL_PICK.player, slot: new Map(), book: new Map(), discard: new Map(),
                   buttons: [], cards: [], books: new Set(), discards: new Set(), local: true };
    for (const [uid, opt] of LOCAL_PICK.options) {
      if (opt.selectable) pick.slot.set(`${LOCAL_PICK.player}:${uid}:mamodo`, uid);
    }
    return pick;
  }
  if (!S || !S.pending || !S.pending.options || !iControl(S.pending.player)) return null;
  const pd = S.pending;
  if (pd.kind === "stone_recovery") {   // 一次決定每體的處理,由提示中的列操作,不在盤面點選
    return { player: pd.player, slot: new Map(), book: new Map(), discard: new Map(), field: new Map(),
             buttons: [], cards: [], books: new Set(), discards: new Set(), stone: true };
  }
  const results = (pd.info && pd.info.results) || [];
  const pick = { player: pd.player, slot: new Map(), book: new Map(), discard: new Map(), field: new Map(),
                 buttons: [], cards: [], books: new Set(), discards: new Set() };
  for (const opt of pd.options) {
    const value = opt.index !== undefined ? opt.index : opt.value !== undefined ? opt.value : opt.page;
    const label = choiceLabel(opt, results);
    if (opt.label === "end_review") pick.books.add(opt.player);   // 結束檢視:另給開啟對手魔書的按鈕
    if (label !== null) { pick.buttons.push({ label, value }); continue; }
    if (opt.zone === "slot" || (opt.zone === "partner" && opt.slot != null)) {
      const slot = S.players[opt.player]?.slots.find((x) => x.uid === opt.slot);
      const onPartner = slot && opt.card && opt.card !== slot.top && slotPartner(slot, opt.card);
      const key = onPartner ? `${opt.player}:${opt.slot}:partner:${opt.card}` : `${opt.player}:${opt.slot}:mamodo`;
      if (slot) { pick.slot.set(key, value); continue; }
    } else if (opt.zone === "book") {
      pick.book.set(`${opt.player}:${opt.page}`, { value, card: opt.card });
      pick.books.add(opt.player);
      continue;
    } else if (opt.zone === "discard") {
      pick.discard.set(`${opt.player}:${opt.index}`, value);
      pick.discards.add(opt.player);
      continue;
    } else if (opt.zone === "field") {                                  // 獨立卡區(Ex-074)
      const fc = (S.players[opt.player]?.field_cards || []).find((f) => f.uid === opt.uid);
      if (fc) { pick.field.set(`${opt.player}:${opt.uid}`, value); continue; }
    }
    if (opt.card) pick.cards.push({ card: opt.card, value });            // 對應不到位置:直接列出
    else if (opt.page !== undefined) pick.buttons.push({ label: t("ui.page_n", { n: opt.page }), value });
    else pick.buttons.push({ label: String(value), value });
  }
  return pick;
}

// 純選項的按鈕文字;不是純選項時回傳 null
function choiceLabel(opt, results) {
  switch (opt.label) {
    case "no_protect": return t("choice.no_protect");
    case "keep": return t("choice.keep");
    case "reflip": {
      const n = opt.coin ?? opt.value;   // 選項附來源卡(M-012 / Ex-026)時以 coin 為第幾枚
      const face = results[n] ? t(`ui.coin_face.${results[n]}`) : "";
      if (!opt.card) return t("choice.reflip", { n: n + 1, face });
      return t(opt.mp ? "choice.reflip.paid" : "choice.reflip.card", { card: cname(opt.card), mp: opt.mp, n: n + 1, face });
    }
    case "opp_reflip": {
      const face = results[opt.value] ? t(`ui.coin_face.${results[opt.value]}`) : "";
      return t("choice.opp_reflip", { n: opt.value + 1, face });
    }
    case "pay_reflip": return t("choice.pay_reflip");
    case "stop": return t("choice.stop");
    case "skip": return t("choice.skip");
    case "pick_none": return t("choice.pick_none");                         // M-118:選任意張,還沒選
    case "pick_done": return t("choice.pick_done", { n: opt.count });
    case "jammer_use": {   // 多張ジャマー可用時同時列出(named):前面加上ジャマー的卡名
      const text = t(opt.event ? "choice.jammer_use.event" : opt.redo ? "choice.jammer_use.redo"
        : opt.coin ? "choice.jammer_use.coin" : opt.discard ? "choice.jammer_use.discard" : "choice.jammer_use",
      { card: cname(opt.card), cost: opt.cost, redo: opt.redo });
      return opt.named ? t("choice.jammer_use.named", { jammer: cname(opt.jammer), text }) : text;
    }
    case "set_heads": return opt.card ? t("choice.set_heads.card", { card: cname(opt.card), n: opt.coin + 1 })
      : t("choice.set_heads", { n: opt.coin + 1 });
    case "end_phase_effect": return t("choice.end_phase_effect", { card: cname(opt.card), number: opt.card });
    case "spell_discount_use": return t("choice.spell_discount_use", { cost: opt.cost, power: signed(opt.power) });
    case "spell_free_use": return t("choice.spell_free_use");
    case "s043_fuse": return t("choice.s043_fuse");
    case "s043_split": return t("choice.s043_split");
    case "heal_injured": return t("choice.heal_injured");
    case "heal_all_injured": return t("choice.heal_all_injured");
    case "heal_all_injured_both": return t("choice.heal_all_injured_both");   // Ex-093
    case "mp_amount": return t("choice.mp_amount", { n: opt.amount });        // Ex-098
    case "restrict_both_effects_spells": return t("choice.restrict_both_effects_spells");
    case "coin_redirect_damage": return t("choice.coin_redirect_damage");
    case "opponent_no_defense_spell": return t("choice.opponent_no_defense_spell");
    case "opponent_no_protect": return t("choice.opponent_no_protect");
    case "wood_damage_own": return t("choice.wood_damage_own");             // M-095
    case "wood_damage_opponent": return t("choice.wood_damage_opponent");
    case "damage_plus_one": return t("choice.damage_plus_one");
    case "power_plus_2000": return t("choice.power_plus_2000");             // S-204
    case "damage_minus_one": return t("choice.damage_minus_one");
    case "gain_mp_2": return t("choice.gain_mp_2");
    case "gain_mp_3": return t("choice.gain_mp_3");
    case "reduce_opponent_mp_3": return t("choice.reduce_opponent_mp_3");
    case "both_mp_plus_2": return t("choice.both_mp_plus_2");
    case "both_mp_minus_2": return t("choice.both_mp_minus_2");
    case "extra_cost":
      if (opt.amount && opt.effect) return t(`choice.extra_cost.${opt.effect}`, { amount: opt.amount });   // Ex-063
      if (!opt.amount) return t("choice.extra_cost_none");
      // 只列出非 0 的增加量(S-183 只加傷害、S-097 只加魔力;非反擊防禦時引擎已把傷害設為 0)
      if (opt.power && opt.damage) return t("choice.extra_cost", { amount: opt.amount, power: opt.power, damage: opt.damage });
      return opt.damage ? t("choice.extra_cost_damage", { amount: opt.amount, damage: opt.damage })
        : t("choice.extra_cost_power", { amount: opt.amount, power: opt.power });
    case "damage_book": return t("choice.damage_book");
    case "damage_mamodo": return t("choice.damage_mamodo");
    case "damage_opponent_stone_tablet": return t("choice.damage_opponent_stone_tablet");          // Ex-000
    case "damage_opponent_non_stone_tablet": return t("choice.damage_opponent_non_stone_tablet");
    case "discard_opponent_partner": return t("choice.discard_opponent_partner");
    case "negated_effect":   // E-052:這回合被無效的自己的效果
      return t("choice.negated_effect", { card: cname(opt.card), kind: t(`choice.negated_effect.kind.${opt.kind}`) });
    case "end_review": return t("choice.end_review");
  }
  if (opt.item && opt.item.kind === "book") return pname(opt.item.player) + t("ui.book");   // 受傷順序的魔書項
  return null;
}

function choosePick(value) {
  if (BOOK_VIEW !== null) closeBookReview();   // 從魔書網格選完就關閉,回到場面
  document.getElementById("dialog-overlay").classList.add("hidden");   // 從棄牌區選完也關閉
  if (PICK && PICK.local) {                    // 前端的場上選擇:交給發起者,不送 choose
    const onpick = LOCAL_PICK.onpick;
    LOCAL_PICK = null;
    render();
    onpick(value);
    return;
  }
  const submit = () => send({ type: "choose", player: PICK.player, value });
  const opt = value === null && S.pending && (S.pending.options || []).find((o) => o.value === null);
  if (opt && opt.label === "pick_none") {      // 一張都沒選就要結束:先確認(battle-ui「一張都沒選就結束選擇時先確認」)
    showDialog(t("ui.pick_none.confirm"), [
      { label: t("ui.pick_none.yes"), onpick: submit },
      { label: t("ui.pick_none.back"), onpick: () => {} },
    ]);
    return;
  }
  submit();
}

// 實例是否為可選目標:回傳選項值,不是時 undefined
function pickValue(ctx) {
  if (!PICK || !ctx) return undefined;
  if (ctx.kind === "slot") return PICK.slot.get(`${ctx.p}:${ctx.uid}:mamodo`);
  if (ctx.kind === "partner") return PICK.slot.get(`${ctx.p}:${ctx.uid}:partner:${ctx.card}`);
  if (ctx.kind === "page" || (ctx.kind === "pick" && ctx.zone === "book")) return PICK.book.get(`${ctx.p}:${ctx.page}`)?.value;
  if (ctx.kind === "pick" && ctx.zone === "discard") return PICK.discard.get(`${ctx.p}:${ctx.index}`);
  if (ctx.kind === "field") return PICK.field && PICK.field.get(`${ctx.p}:${ctx.uid}`);
  return undefined;
}

function markPickable(el, ctx) {
  if (pickValue(ctx) !== undefined) el.classList.add("pickable");
  return el;
}

// 放大檢視的「選擇」按鈕
function pickButtons(ctx) {
  if (PICK && PICK.local) {                    // 前端的場上選擇:附費用;不可選者停用並顯示原因
    const opt = ctx && ctx.kind === "slot" && ctx.p === PICK.player ? LOCAL_PICK.options.get(ctx.uid) : null;
    if (!opt) return [];
    const label = opt.note ? `${t("ui.pick")}(${opt.note})` : t("ui.pick");
    return [{ label, primary: true, disabled: !opt.selectable, reason: opt.reason, onclick: () => choosePick(ctx.uid) }];
  }
  const value = pickValue(ctx);
  if (value === undefined) return [];
  return [{ label: t("ui.pick"), primary: true, warning: pickWarning(ctx), onclick: () => choosePick(value) }];
}

// 選了會離場的目標(引擎在保護選項標 leaves,見 battle-api「保護的後果預告快照」):「選擇」上方的警告
function pickWarning(ctx) {
  const value = pickValue(ctx);
  if (value === undefined || !S.pending) return null;
  const opt = (S.pending.options || []).find((o) => o.value === value);
  if (!opt) return null;
  const parts = [];
  if (opt.mp_cost) parts.push(t("ui.protect_mp_cost", { n: opt.mp_cost }));   // S-172:以這隻保護要付 MP
  if (opt.leaves) {
    const reason = opt.leave_reason === "injured" ? t("ui.leave_reason.injured")
      : `${cname(opt.leave_reason)} ${opt.leave_reason}`;
    parts.push(t("ui.protect_leaves", { reason }));
  }
  return parts.length ? parts.join(t("ui.sep.list")) : null;
}

function warningEl(text, cls) {
  const el = document.createElement("div");
  el.className = `pick-warning ${cls}`;
  el.textContent = text;
  return el;
}

function protectDamageText(d) {
  const cost = d.protect_mp_cost ? t("choice.protect_damage.mp_cost", { n: d.protect_mp_cost }) : "";   // S-172
  if (d.kind === "book") {
    const text = t("choice.protect_damage.book", { player: pname(d.player), amount: d.amount });
    return (d.lethal ? text + t("choice.protect_damage.lethal") : text) + cost;
  }
  const slot = S.players[d.player]?.slots.find((s) => s.uid === d.slot);
  const name = slot ? cname(slot.top) : "";
  return t(d.injured ? "choice.protect_damage.slot_injured" : "choice.protect_damage.slot", { card: name }) + cost;
}

// 前端場上選擇的提示:標題、來源卡、「在場上選擇」提示與「取消」
function localPromptEl() {
  const box = document.createElement("div");
  box.className = "choice-prompt";
  const title = document.createElement("div");
  title.className = "choice-title";
  title.textContent = LOCAL_PICK.title;
  box.appendChild(title);
  const z = LOCAL_PICK.source ? TEXT[LOCAL_PICK.source] : null;
  if (z) {
    const source = document.createElement("div");
    source.className = "choice-source";
    const name = document.createElement("div");
    name.className = "src-name";
    name.textContent = t("ui.choice_source", { card: cname(LOCAL_PICK.source) });
    source.appendChild(name);
    box.appendChild(source);
  }
  const hint = document.createElement("div");
  hint.className = "choice-hint";
  hint.textContent = t("ui.pick_hint.slot");
  box.appendChild(hint);
  const opts = document.createElement("div");
  opts.className = "choice-options";
  const cancel = document.createElement("button");
  cancel.textContent = t("ui.cancel");
  cancel.onclick = cancelLocalPick;
  opts.appendChild(cancel);
  box.appendChild(opts);
  return box;
}

// 誘發原因:同行動記錄的說明;回翻另外寫明方向(這些效果只因回翻而誘發)
function triggerCauseText(ev) {
  if (ev.type === "pages_turned" && ev.count < 0) {
    return t("ui.trigger_cause.turned_back", { player: pname(ev.player), count: -ev.count, source: cname(ev.source) });
  }
  return logLine(ev);
}

// 行動欄的決策區塊:標題、來源卡、公開脈絡、提示、按鈕;對應不到位置的卡直接列出
function choicePromptEl() {
  const pd = S.pending;
  const box = document.createElement("div");
  box.className = "choice-prompt";
  const titleKey = `choice.title.${pd.kind}`;
  const title = document.createElement("div");
  title.className = "choice-title";
  title.textContent = t("ui.choice_title", { player: pname(pd.player), title: DICT[titleKey] ? t(titleKey) : pd.kind });
  box.appendChild(title);
  const z = pd.source ? TEXT[pd.source] : null;
  if (z) {                     // 來源卡:名稱與效果文(效果文為譯文,只供閱讀)
    const source = document.createElement("div");
    source.className = "choice-source";
    const name = document.createElement("div");
    name.className = "src-name";
    name.textContent = t("ui.choice_source", { card: cname(pd.source) });
    const effect = document.createElement("div");
    effect.className = "src-effect";
    effect.textContent = z.effect || "";
    source.append(name, effect);
    box.appendChild(source);
  }
  const cause = pd.info && pd.info.cause;     // 同時誘發的順序:使這些效果誘發的事件
  if (cause) {
    const note = document.createElement("div");
    note.className = "choice-notes choice-cause";
    note.textContent = t("ui.trigger_cause", { event: triggerCauseText(cause) });
    box.appendChild(note);
  }
  const damage = pd.info && pd.info.damage;   // 保護決策:目前這份傷害
  if (damage) {
    const note = document.createElement("div");
    note.className = "choice-notes choice-damage";
    note.textContent = protectDamageText(damage);
    box.appendChild(note);
  }
  const results = (pd.info && pd.info.results) || [];
  if (results.length) {
    const notes = document.createElement("div");
    notes.className = "choice-notes";
    notes.textContent = coinResultsText(results);
    box.appendChild(notes);
  }
  const hints = [];
  if (PICK.slot.size) hints.push(t("ui.pick_hint.slot"));
  if (PICK.books.size) hints.push(t("ui.pick_hint.book"));
  if (PICK.discards.size) hints.push(t("ui.pick_hint.discard"));
  if (hints.length) {
    const hint = document.createElement("div");
    hint.className = "choice-hint";
    hint.textContent = hints.join(t("ui.sep.list"));
    box.appendChild(hint);
  }
  const row = document.createElement("div");
  row.className = "choice-options";
  const addBtn = (label, onclick, primary, note) => {
    const btn = document.createElement("button");
    if (note) {                                        // 兩行:上行按鈕名稱,下行小字附註
      const main = document.createElement("span");
      main.className = "btn-label";
      main.textContent = label;
      const sub = document.createElement("span");
      sub.className = "btn-note";
      sub.textContent = note;
      btn.classList.add("noted");
      btn.append(main, sub);
    } else {
      btn.textContent = label;
    }
    if (primary) btn.classList.add("primary");
    btn.onclick = onclick;
    row.appendChild(btn);
  };
  for (const q of PICK.books) {
    addBtn(PICK.books.size > 1 || q !== PICK.player ? t("ui.pick_open_book_of", { player: pname(q) }) : t("ui.pick_open_book"),
      () => showBookReview(q), true);
  }
  for (const q of PICK.discards) {
    addBtn(PICK.discards.size > 1 || q !== PICK.player ? t("ui.pick_open_discard_of", { player: pname(q) }) : t("ui.pick_open_discard"),
      () => showDiscard(q), true);
  }
  for (const b of PICK.buttons) addBtn(b.label, () => choosePick(b.value));
  box.appendChild(row);
  if (PICK.stone) box.appendChild(stoneRecoveryEl(pd));
  if (PICK.cards.length) {
    const cards = document.createElement("div");
    cards.className = "choice-cards";
    for (const c of PICK.cards) {
      const el = cardEl(c.card, { small: true });
      el.onclick = () => choosePick(c.value);
      cards.appendChild(el);
    }
    box.appendChild(cards);
  }
  return box;
}

// 結束階段的石版魔物回復(battle-ui「結束階段的石版魔物回復對話框」):逐體選回復 / 捨棄 / 不處理,按「完成」一次送出。
// 回復受 MP 限制、捨棄不能讓場上變成 0 體,超出時按鈕停用並寫出原因
let STONE_PLAN = { key: null, plan: {} };
function stoneRecoveryEl(pd) {
  const key = JSON.stringify([pd.player, pd.options.map((o) => o.slot)]);
  if (STONE_PLAN.key !== key) STONE_PLAN = { key, plan: {} };
  const plan = STONE_PLAN.plan;
  const cost = (pd.info && pd.info.cost) || 2;
  const mp = pd.info ? pd.info.mp : S.players[pd.player].mp;
  const total = S.players[pd.player].slots.length;
  const count = (action) => Object.values(plan).filter((v) => v === action).length;
  const box = el("div", "stone-recovery");
  for (const opt of pd.options) {
    const current = plan[opt.slot] || "keep";
    const r = el("div", "stone-recovery-row");
    r.dataset.slot = opt.slot;
    r.append(mamodoAvatarEl(opt.card), el("span", "stone-recovery-name", cname(opt.card)));
    const reasons = [];
    const recoverOk = opt.can_recover && (current === "recover" || (count("recover") + 1) * cost <= mp);
    const discardOk = opt.can_discard && (current === "discard" || count("discard") + 1 < total);
    if (!recoverOk) reasons.push(t("ui.stone.why_mp"));
    if (!discardOk) reasons.push(t("ui.stone.why_last"));
    for (const [action, label, ok] of [["recover", t("ui.stone.recover", { n: cost }), recoverOk],
                                       ["discard", t("ui.stone.discard"), discardOk],
                                       ["keep", t("ui.stone.keep"), true]]) {
      const btn = el("button", current === action ? "selected" : "", label);
      btn.dataset.action = action;
      btn.disabled = !ok;
      btn.setAttribute("aria-pressed", String(current === action));
      btn.onclick = () => { plan[opt.slot] = action; render(); };
      r.appendChild(btn);
    }
    if (reasons.length) r.appendChild(el("span", "stone-recovery-why", reasons.join(t("ui.sep.list"))));
    box.appendChild(r);
  }
  const done = el("button", "primary stone-recovery-done", t("ui.stone.done"));
  done.onclick = () => {
    const value = Object.fromEntries(Object.entries(plan).filter(([, v]) => v !== "keep").map(([k, v]) => [String(k), v]));
    choosePick(value);
  };
  box.appendChild(done);
  return box;
}

// 目前擲幣結果:「第 1 枚:正面、第 2 枚:反面」
function coinResultsText(results) {
  return t("ui.coin_results", { list: results.map((r, i) =>
    t("ui.coin_n", { n: i + 1, face: t(`ui.coin_face.${r}`) })).join(t("ui.sep.list")) });
}

// ---------------------------------------------------------------- 純展示資訊(魔力明細、作用中效果)

let INFO = null;   // 開啟中的資訊對話框 {kind}

// ---------------------------------------------------------------- 更新內容
// 進入首頁時,最新一版還沒按過「確認」就跳出該版;確認才記在 gash-release-seen,同一次載入只跳一次
const RELEASE_SEEN_KEY = "gash-release-seen";
let releasePopped = false;

function releaseBlock(r) {
  const sec = document.createElement("div");
  sec.className = "info-section release";
  const h = document.createElement("h4");
  const ver = document.createElement("span");
  ver.textContent = r.version + (r.title ? ` ${r.title}` : "");
  const date = document.createElement("span");
  date.className = "release-date";
  date.textContent = r.date;
  h.append(ver, date);
  sec.appendChild(h);
  if (r.images && r.images.length) {   // 圖片(例如新產品):一列縮圖,下方寫說明;載入失敗只留說明
    const row = document.createElement("div");
    row.className = "release-images";
    for (const image of r.images) {
      const fig = document.createElement("figure");
      const img = document.createElement("img");
      img.src = image.src;
      img.alt = image.alt;
      img.loading = "lazy";
      img.onerror = () => img.remove();
      const cap = document.createElement("figcaption");
      cap.textContent = image.alt;
      fig.append(img, cap);
      row.appendChild(fig);
    }
    sec.appendChild(row);
  }
  if (r.items.length) {
    const ul = document.createElement("ul");
    for (const item of r.items) {
      const li = document.createElement("li");
      li.textContent = t("release.item", { kind: t(`release.kind.${item.kind}`), text: item.text });
      ul.appendChild(li);
    }
    sec.appendChild(ul);
  }
  return sec;
}

// "v1.3.1" → [1, 3, 1];看不懂時 null
function parseVersion(v) {
  const m = /^v?(\d+)\.(\d+)\.(\d+)$/.exec(v || "");
  return m ? m.slice(1).map(Number) : null;
}

function versionCompare(a, b) {
  for (let i = 0; i < 3; i++) if (a[i] !== b[i]) return a[i] - b[i];
  return 0;
}

// 跳出的版本:最新一版所屬的版本線(主.次版號相同)中還沒確認過的,由舊到新(功能版在上、維修版依序在下);
// 已確認的版本看不懂時整條版本線都顯示
function popupReleases(seen) {
  const latest = RELEASES[0];
  const lv = parseVersion(latest.version);
  if (!lv) return [latest];
  const sv = parseVersion(seen);
  const line = RELEASES.filter((r) => {
    const v = parseVersion(r.version);
    return v && v[0] === lv[0] && v[1] === lv[1] && (!sv || versionCompare(v, sv) > 0);
  });
  line.sort((a, b) => versionCompare(parseVersion(a.version), parseVersion(b.version)));
  return line.length ? line : [latest];
}

function maybeShowRelease() {
  if (!RELEASES || releasePopped) return;
  const latest = RELEASES[0];
  let seen = null;
  try {
    seen = localStorage.getItem(RELEASE_SEEN_KEY);
    if (seen === null) {             // 新訪客:不先看更新紀錄,記為已確認最新一版
      localStorage.setItem(RELEASE_SEEN_KEY, latest.version);
      return;
    }
  } catch (_) { /* 無法存取:視為未確認 */ }
  if (seen === latest.version) return;
  releasePopped = true;
  showInfo("release-latest", t("ui.release.latest", { version: latest.version }), popupReleases(seen).map(releaseBlock));
  const confirm = document.getElementById("info-close");
  confirm.textContent = t("ui.release.confirm");
  confirm.onclick = () => {
    try { localStorage.setItem(RELEASE_SEEN_KEY, latest.version); } catch (_) { /* 本次載入不再跳出 */ }
    closeInfo();
  };
}

function showReleaseHistory() {
  showInfo("release-history", t("ui.release.title"), RELEASES.map(releaseBlock));
}

function showInfo(kind, title, body) {
  INFO = { kind };
  document.getElementById("info-title").textContent = title;
  const close = document.getElementById("info-close");
  close.textContent = t("ui.close");
  close.onclick = closeInfo;
  document.getElementById("info-body").replaceChildren(...body);
  document.getElementById("info-overlay").classList.remove("hidden");
}

// 檢視對手翻開的頁:依頁碼列出卡片(可點開放大檢視),按「確定」關閉;不是決策,對局照常
function showPeek(peeks) {
  const body = peeks.map((ev) => {
    const sec = document.createElement("div");
    sec.className = "info-section peek";
    for (const { page, card } of [...ev.cards].sort((a, b) => a.page - b.page)) {
      const item = document.createElement("div");
      item.className = "peek-item";
      const no = document.createElement("div");
      no.className = "peek-page-no";
      no.textContent = t("ui.page_n", { n: page });
      item.append(no, cardEl(card, { small: true }));
      sec.appendChild(item);
    }
    return sec;
  });
  showInfo("peek", t("ui.peek.title"), body);
  document.getElementById("info-close").textContent = t("ui.ok");
}

function closeInfo() {
  const wasResult = INFO && INFO.kind === "result";
  INFO = null;
  document.getElementById("info-overlay").classList.add("hidden");
  if (wasResult) renderTopbar();   // 顯示重新開啟結算面板的按鈕
}
document.getElementById("info-overlay").onclick = (e) => {
  if (e.target.id === "info-overlay") closeInfo();
};

function signed(n) { return n > 0 ? `+${n}` : String(n); }

// 一列:說明(卡名可點)+ 右側數值或時效
function infoRow(text, nums, right, rightCls) {
  const row = document.createElement("div");
  row.className = "info-row";
  const label = document.createElement("span");
  label.textContent = text;
  linkCardNames(label, nums);
  const value = document.createElement("span");
  value.className = rightCls;
  value.textContent = right;
  row.append(label, value);
  return row;
}

function infoSection(title, rows, emptyText) {
  const sec = document.createElement("div");
  sec.className = "info-section";
  const h = document.createElement("h4");
  h.textContent = title;
  sec.appendChild(h);
  if (!rows.length) {
    const empty = document.createElement("div");
    empty.className = "info-empty";
    empty.textContent = emptyText;
    sec.appendChild(empty);
  }
  sec.append(...rows);
  return sec;
}

const BREAKDOWN_BASE = new Set(["mamodo", "spell", "fixed", "card"]);   // 基礎值不帶正負號(card 為卡面費用)

// 魔力勝負明細:ev 為 showdown 事件或快照的 battle(live=true 為即時明細)
function showBreakdown(ev) {
  const side = (who, total, items) => infoSection(
    t(who === "attack" ? "ui.breakdown.attack" : "ui.breakdown.defense",
      { player: pname(who === "attack" ? ev.attacker : 1 - ev.attacker), total }),
    items.map((i) => infoRow(
      t(`breakdown.${i.kind}`, { card: i.source ? cname(i.source) : "" }),
      i.source ? [i.source] : [],
      BREAKDOWN_BASE.has(i.kind) ? String(i.amount) : signed(i.amount), "info-amount")),
    t("ui.breakdown.no_defense"));
  const body = [side("attack", ev.attacker_total, ev.attacker_breakdown),
                side("defense", ev.defender_total, ev.defender_breakdown)];
  if (!ev.live) {
    const result = document.createElement("div");
    result.className = "info-result";
    result.textContent = t(`log.showdown.${ev.winner}`);
    body.push(result);
  }
  showInfo("breakdown", t(ev.live ? "ui.breakdown.live_title" : "ui.breakdown.title"), body);
}

// 作用中效果:依擁有者分組;說明依種類取 i18n,沒有專屬文字時退回來源卡效果文
function renderEffectsInfo() {
  const effects = (S && S.effects) || [];
  const body = [0, 1].map((p) => infoSection(pname(p),
    effects.filter((e) => e.owner === p).map((e) =>
      infoRow(t("ui.effects.item", { card: cname(e.source), text: effectText(e) }), [e.source],
              effectWhen(e), "info-when")),
    t("ui.effects.none")));
  showInfo("effects", t("ui.effects.title"), body);
}

function mamodoName(family) {
  const num = Object.keys(CARDS).find((n) => CARDS[n].type === "mamodo" && CARDS[n].related_mamodo === family);
  return num && TEXT[num] ? TEXT[num].name : family;
}

function effectTarget(e) {
  if (e.target_slot !== null && e.target_slot !== undefined) {
    const owner = e.target_player !== null && e.target_player !== undefined ? e.target_player : e.owner;
    const slot = S.players[owner].slots.find((sl) => sl.uid === e.target_slot);
    return slot ? cname(slot.top) : t("ui.effects.gone_mamodo");
  }
  return e.target_player !== null && e.target_player !== undefined ? pname(e.target_player) : pname(e.owner);
}

function effectText(e) {
  let key = e.type === "modifier" && e.kind === "restriction"
    ? `effect.restriction.${e.flag}` : `effect.${e.type}.${e.kind}`;
  if (e.mamodo && DICT[`${key}.mamodo`] !== undefined) key += ".mamodo";   // 限定魔物的版本
  if (e.used && DICT[`${key}.used`] !== undefined) key += ".used";          // E-010 借用的效果已使用
  if (e.copy_card && DICT[`${key}.copy`] !== undefined) key += ".copy";    // M-035 魔力等於選定的魔物
  if (e.side && DICT[`${key}.${e.side}`] !== undefined) key += `.${e.side}`;   // MJ-002 / MJ-005 攻擊 / 防禦
  if (e.phase && DICT[`${key}.${e.phase}`] !== undefined) key += `.${e.phase}`;   // Ex-054 只在戰鬥階段(E-056 整回合)
  if (e.opponent_attack && DICT[`${key}.opponent`] !== undefined) key += ".opponent";   // S-153 對手每次攻擊時
  if (DICT[key] === undefined) return (TEXT[e.source] && TEXT[e.source].effect) || e.source;
  const changes = [];
  if (e.base_zero) changes.push(t("effect.piece.base_zero"));
  if (e.base_delta || e.cost) changes.push(t("effect.piece.base_cost", { n: signed(e.base_delta || e.cost) }));
  if (e.power_delta || e.power) changes.push(t("effect.piece.power", { n: signed(e.power_delta || e.power) }));
  if (e.cost_delta) changes.push(t("effect.piece.cost", { n: signed(e.cost_delta) }));
  if (e.optional) changes.push(t("effect.piece.optional"));
  return t(key, { target: effectTarget(e), amount: signed(e.amount || 0),
    mamodo: e.mamodo ? mamodoName(e.mamodo) : t("effect.any_mamodo"),
    card: e.card ? cname(e.card) : "", changes: changes.join(t("ui.sep.list")),
    // 戰術名稱(引擎以日文名稱完全相符比對,PR-010 / S-159)以該語言的卡名顯示
    name: (e.names || (e.name ? [e.name] : [])).map(localName).join(t("ui.sep.list")),
    attr: e.attr ? t(`attr.${e.attr}`) : "", page: e.page ?? "",
    value: e.value ?? 0, copy: e.copy_card ? cname(e.copy_card) : "", turn: e.turn ?? "",
    min_total: e.min_total ?? "", count: e.count ?? "" });
}

// 時效:「至下回合結束」「下一回合」依建立回合相對於目前回合換算
function effectWhen(e) {
  if (e.type === "standby") return t(`effect.expires.${e.expires}`);
  if (e.type === "static") return t("effect.duration.while_on_field");   // P-031 等場上的常駐禁止
  const later = e.created_turn === S.turn_no;
  if (e.duration === "until_end_next_turn" || e.duration === "next_turn") {
    return t(later ? `effect.duration.${e.duration}` : "effect.duration.turn");
  }
  if (e.duration === "until_end_own_next_turn") {   // S-075:建立回合、下一回合、再下一回合依序縮短
    const passed = S.turn_no - e.created_turn;
    return t(passed <= 0 ? "effect.duration.until_end_own_next_turn"
      : passed === 1 ? "effect.duration.until_end_next_turn" : "effect.duration.turn");
  }
  return t(`effect.duration.${e.duration}`);
}

document.getElementById("effects-toggle").onclick = () => renderEffectsInfo();
document.getElementById("prefs-toggle").onclick = () => renderPrefsInfo();
document.getElementById("lang-toggle").onclick = () => renderLangInfo();

// ---------------------------------------------------------------- 意見回報

// 給開發者看的環境資訊:固定格式、不翻譯;不帶 token、暱稱、牌組
function feedbackContext() {
  const parts = [`lang=${LANG}`, `ver=${META.version || "unknown"}`];
  if (SESSION) parts.push(`mode=${SESSION.mode}`, `room=${SESSION.code}`);
  if (S) parts.push(`turn=${S.turn_no}`, `phase=${S.phase}`);
  parts.push(`ua=${navigator.userAgent}`);
  return parts.join("; ");
}

function feedbackFormUrl(context) {
  const url = new URL(FEEDBACK.formUrl);
  if (FEEDBACK.contextEntry) {
    url.searchParams.set("usp", "pp_url");
    url.searchParams.set(FEEDBACK.contextEntry, context);
  }
  return url.href;
}

function openFeedback() {
  const context = feedbackContext();
  const channel = (kind, href) => {
    const sec = document.createElement("div");
    sec.className = "info-section feedback-channel";
    const link = document.createElement("a");
    link.className = `feedback-${kind}`;
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = t(`ui.feedback.${kind}`);
    const desc = document.createElement("p");
    desc.className = "feedback-desc";
    desc.textContent = t(`ui.feedback.${kind}_desc`);
    sec.append(link, desc);
    return sec;
  };
  const body = [];
  const intro = document.createElement("p");
  intro.className = "feedback-desc";
  intro.textContent = t("ui.feedback.intro");
  body.push(intro);
  if (FEEDBACK.formUrl) body.push(channel("form", feedbackFormUrl(context)));
  body.push(channel("github", FEEDBACK.issuesUrl));

  const sec = document.createElement("div");
  sec.className = "info-section";
  const h = document.createElement("h4");
  h.textContent = t("ui.feedback.context");
  const text = document.createElement("code");
  text.className = "feedback-context";
  text.textContent = context;
  const copy = document.createElement("button");
  copy.className = "feedback-copy";
  copy.textContent = t("ui.feedback.copy");
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(context);
      copy.textContent = t("ui.feedback.copied");
    } catch {
      copy.textContent = t("ui.feedback.copy_failed");
    }
  };
  sec.append(h, text, copy);
  body.push(sec);
  showInfo("feedback", t("ui.feedback.title"), body);
}
document.getElementById("feedback-toggle").onclick = () => openFeedback();

// ---------------------------------------------------------------- 規則頁

// 時機指示的步驟與行動欄提示 → 規則頁段落(測試檢查每個段落都存在)
const RULE_LINKS = {
  "timing.start": "turn",
  "timing.nonbattle": "actions",
  "timing.battle_in": "battle",
  "timing.defense": "battle",
  "timing.effects": "battle",
  "timing.end": "advanced",
  "hint.start": "turn",
  "hint.start_first": "turn",
  "hint.play": "actions",
  "hint.field_effect": "actions",
  "hint.own_turn_cards": "actions",
  "hint.opp_turn_cards": "actions",
  "hint.pass_end": "actions",
  "hint.attack": "battle",
  "hint.allow_battle": "battle",
  "hint.insert_action": "battle",
  "hint.defend": "battle",
  "hint.no_defense": "battle",
  "hint.battle_effects": "battle",
  "hint.pass_showdown": "battle",
  "hint.deploy": "advanced",
};

// 範例卡上各圖示的位置:卡圖(465×679)上的像素框 [範例卡, x, y, w, h],換成百分比後與卡圖一起等比例縮放。
// 範例卡標示與圖示對照共用這份位置表;換卡圖版本時只需調整這裡
const ART_W = 465, ART_H = 679;
const ART_BOXES = {
  type: ["M-001", 18, 28, 88, 88],
  power: ["M-001", 28, 575, 94, 70],
  battle: ["M-001", 30, 488, 54, 42],
  cost: ["S-001", 378, 26, 58, 56],
  attack: ["S-001", 380, 90, 60, 58],
  defense: ["S-001", 382, 155, 54, 54],
  damage: ["S-001", 362, 598, 62, 56],
  nobattle: ["S-026", 380, 155, 60, 60],
  cutin: ["M-026", 30, 492, 54, 50],
};
const RULE_FIGURES = ["M-001", "S-001", "S-026", "M-026"];
const RULE_ICONS = ["cost", "attack", "defense", "nobattle", "battle", "cutin", "power", "damage"];
const ICON_FALLBACK = { cost: "1", attack: "A", defense: "D", nobattle: "NO BATTLE", battle: "BATTLE",
                        cutin: "CUT-IN", power: "Power", damage: "1→" };   // 缺圖時的文字標籤

// 以百分比裁出卡圖上的 [x, y, w, h] 範圍(規則頁圖示、卡池篩選的類型徽章與魔物圖示共用)
function artCrop(card, [x, y, w, h], cls = "icon-crop") {
  const crop = el("span", cls);
  crop.style.backgroundImage = `url(${artUrl(card)})`;
  crop.style.aspectRatio = `${w} / ${h}`;
  crop.style.backgroundSize = `${(ART_W / w) * 100}% auto`;
  crop.style.backgroundPosition = `${(x / (ART_W - w)) * 100}% ${(y / (ART_H - h)) * 100}%`;
  return crop;
}

// 卡圖是另外安裝的外部資源:逐張探測,載入失敗時改以文字呈現
const artProbe = {};
function probeArt(num) {
  if (!artProbe[num]) {
    artProbe[num] = new Promise((done) => {
      const img = new Image();
      img.onload = () => done(true);
      img.onerror = () => done(false);
      img.src = artUrl(num);
    });
  }
  return artProbe[num];
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function rulesMissingNote(body) {
  if (!body.querySelector(".rules-missing-art")) {
    body.querySelector(".rules-figure-wrap").prepend(el("div", "rules-missing-art", RULES.figure.missing));
  }
}

function renderRuleFigure(body) {
  const wrap = el("div", "rules-figure-wrap");
  const row = el("div", "rules-figures");
  const legend = el("ol", "rules-legend");
  let n = 0;
  for (const card of RULE_FIGURES) {
    const box = el("figure", "rules-figure");
    const frame = el("div", "rules-art");
    const img = el("img");
    img.alt = cname(card);
    frame.appendChild(img);
    for (const [key, [owner, x, y, w, h]] of Object.entries(ART_BOXES)) {
      if (owner !== card) continue;
      n += 1;
      const ring = el("span", "rules-mark");          // 框住圖示、編號放在角落,不遮住圖示
      Object.assign(ring.style, { left: `${(x / ART_W) * 100}%`, top: `${(y / ART_H) * 100}%`,
        width: `${(w / ART_W) * 100}%`, height: `${(h / ART_H) * 100}%` });
      ring.appendChild(el("span", "rules-mark-no", String(n)));
      frame.appendChild(ring);
      legend.appendChild(el("li", null, RULES.figure.marks[key]));
    }
    box.append(frame, el("figcaption", null, cname(card)));
    row.appendChild(box);
    probeArt(card).then((ok) => {
      if (ok) { img.src = artUrl(card); return; }
      frame.replaceChildren(el("div", "rules-art-missing", cname(card)));
      rulesMissingNote(body);
    });
  }
  wrap.append(el("h4", null, RULES.figure.title), row, legend);
  return wrap;
}

function renderRuleIcons(body) {
  const wrap = el("div", "rules-icons");
  wrap.appendChild(el("h4", null, RULES.figure.icons_title));
  for (const key of RULE_ICONS) {
    const [card, x, y, w, h] = ART_BOXES[key];
    const fallback = ICON_FALLBACK[key];
    const item = el("div", "rules-icon");
    const slot = el("span", "icon-slot");
    item.append(slot, el("span", null, RULES.figure.marks[key]));
    wrap.appendChild(item);
    probeArt(card).then((ok) => {
      if (!ok) {
        slot.replaceChildren(el("span", "icon-fallback", fallback));
        rulesMissingNote(body);
        return;
      }
      slot.replaceChildren(artCrop(card, [x, y, w, h]));
    });
  }
  return wrap;
}

// 賽季表:依 data/seasons.json 與卡片資料產生(battle-ui「規則頁的賽季段落」),補卡或調整範圍不必改內容檔
const SEASON_PREFIXES = ["M", "S", "P", "E", "PR", "Ex"];

// 產品的賽季:收錄卡中最晚的卡的賽季;虛擬產品(Ex 卡、特典カード)跨賽季,範圍由 Ex、PR 欄表示
function productSeasons() {
  const out = {};
  for (const code of (FILTER_CFG.products || []).flat()) {
    if (code === "ex" || code === "promo") continue;
    let max = null;
    for (const c of Object.values(CARDS)) {
      if (!(c.sets || []).includes(code)) continue;
      const season = cardSeason(c.number);
      if (season !== null) max = Math.max(max || 0, season);
    }
    if (max !== null) (out[max] = out[max] || []).push(code);
  }
  return out;
}

function renderRuleSeasons() {
  const labels = RULES.seasons;
  // 只列可選的賽季;已定義但還不能選的賽季,開放時(加入 selectable)才出現
  const ids = Object.keys(SEASONS.seasons).map(Number).filter((n) => SEASONS.selectable.includes(n))
    .sort((a, b) => a - b);
  const prefixes = [...SEASON_PREFIXES];
  for (const id of ids) for (const k of Object.keys(SEASONS.seasons[id])) if (!prefixes.includes(k)) prefixes.push(k);
  const products = productSeasons();
  const wrap = el("div", "rules-seasons");
  const table = el("table");
  const headRow = el("tr");
  for (const h of [labels.season, ...prefixes, labels.products]) headRow.appendChild(el("th", null, h));
  table.appendChild(el("thead")).appendChild(headRow);
  const tbody = table.appendChild(el("tbody"));
  for (const id of ids) {
    const tr = el("tr");
    tr.dataset.season = String(id);
    tr.appendChild(el("th", null, t("ui.season.n", { n: id })));
    for (const k of prefixes) {
      const max = SEASONS.seasons[id][k];
      tr.appendChild(el("td", "range", max ? `001–${String(max).padStart(3, "0")}` : "—"));
    }
    tr.appendChild(el("td", "products", (products[id] || []).map((code) => t(`product.${code}`)).join(t("ui.sep.list"))));
    tbody.appendChild(tr);
  }
  wrap.appendChild(table);
  // 特別歸屬的卡依賽季併成一句:可選賽季只寫所屬賽季(卡號不在範圍內,表格看不出來),不可選賽季另註目前不能選
  const special = {};
  for (const [card, n] of Object.entries(SEASONS.special || {})) (special[n] = special[n] || []).push(card);
  for (const n of Object.keys(special).map(Number).sort((a, b) => a - b)) {
    const label = SEASONS.selectable.includes(n) ? labels.note_selectable : labels.note;
    const cards = special[n].sort().join(t("ui.sep.list"));
    wrap.appendChild(el("p", "rules-season-note", label.replace("{card}", cards).replace("{n}", n)));
  }
  return wrap;
}

function buildRules() {
  const body = document.getElementById("rules-body");
  const toc = document.getElementById("rules-toc");
  if (body.dataset.built) return;
  body.dataset.built = "1";
  document.getElementById("rules-title").textContent = RULES.title;
  toc.replaceChildren(el("div", "rules-toc-title", RULES.toc));
  for (const sec of RULES.sections) {
    const link = el("button", "rules-toc-item", sec.title);
    link.dataset.section = sec.id;
    link.onclick = () => scrollToRule(sec.id);
    toc.appendChild(link);
    const box = el("section", "rules-section");
    box.id = `rules-sec-${sec.id}`;
    box.appendChild(el("h4", null, sec.title));
    for (const block of sec.blocks) {
      if (block.p) box.appendChild(el("p", null, block.p));
      if (block.list) {
        const ul = el("ul");
        for (const item of block.list) ul.appendChild(el("li", null, item));
        box.appendChild(ul);
      }
      if (block.figure) box.appendChild(renderRuleFigure(body));
      if (block.icons) box.appendChild(renderRuleIcons(body));
      if (block.seasons) box.appendChild(renderRuleSeasons());
    }
    body.appendChild(box);
  }
  body.addEventListener("scroll", markRuleToc);
}

// 目錄標示:內容區頂端所在的段落
function markRuleToc() {
  const body = document.getElementById("rules-body");
  const top = body.getBoundingClientRect().top + 50;
  let current = RULES.sections[0].id;
  for (const sec of RULES.sections) {
    if (document.getElementById(`rules-sec-${sec.id}`).getBoundingClientRect().top <= top) current = sec.id;
  }
  for (const item of document.querySelectorAll("#rules-toc .rules-toc-item")) {
    item.classList.toggle("current", item.dataset.section === current);
  }
}

function scrollToRule(sectionId) {
  const sec = document.getElementById(`rules-sec-${sectionId}`);
  const body = document.getElementById("rules-body");
  if (sec) body.scrollTop += sec.getBoundingClientRect().top - body.getBoundingClientRect().top;
  markRuleToc();
}

// 開啟規則頁(可指定段落);只是蓋在畫面上,對局照常進行
function openRules(sectionId = null) {
  if (!RULES) return;
  buildRules();
  const close = document.getElementById("rules-close");
  close.textContent = RULES.close;
  close.onclick = closeRules;
  document.getElementById("rules-overlay").classList.remove("hidden");
  if (sectionId) scrollToRule(sectionId);
  else markRuleToc();
}

function closeRules() {
  document.getElementById("rules-overlay").classList.add("hidden");
}
document.getElementById("rules-overlay").onclick = (e) => {
  if (e.target.id === "rules-overlay") closeRules();
};
document.getElementById("rules-toggle").onclick = () => openRules();

function showDiscard(p) {
  const ps = S.players[p];
  const hint = pickHint(p, "discard");            // 決策目標:另以決策標題與來源卡提示要選什麼
  showDialog(pname(p) + t("ui.sep.meta") + t("ui.discard", { n: ps.discard.length }),
    ps.discard.length
      ? ps.discard.map((num, index) => {
        const ctx = { kind: "pick", zone: "discard", p, index };   // 決策目標:卡片行動選單提供「選擇」
        const target = pickValue(ctx) !== undefined;
        return { cardNum: num, pickable: target, ctx: target ? ctx : undefined, keepOpen: true };
      })
      : [{ label: t("ui.close"), onpick: () => {} }],
    hint ? hint.source : null, hint ? [hint.title] : [], { dismissable: true });
}

// 查閱魔書:對頁網格呈現 32 頁,標示當前翻開 / 已離場 / 已用戰術頁。
// 決策目標在魔書中時,可選頁發光,點了在放大檢視選擇;對手的魔書只有選項中的頁有卡面,其他頁為卡背
let BOOK_VIEW = null;   // 開啟中的魔書網格屬於哪位玩家

function showBookReview(p) {
  const ps = S.players[p];
  const targets = bookTargets(p);
  const revealed = ps.book ? null : revealedBook(p);   // 檢視對手魔書:整本卡面
  const overlay = document.getElementById("book-review-overlay");
  if (!ps.book && !targets.length && !revealed) { closeBookReview(); return; }
  // 開啟時捲到當前翻開的對頁;開啟期間的重繪保留玩家捲動的位置
  const box = document.getElementById("book-review");
  const keepScroll = BOOK_VIEW === p ? box.scrollTop : null;
  BOOK_VIEW = p;
  document.getElementById("book-review-title").textContent =
    ps.book && iControl(p) ? t("ui.book_review_title")
      : revealed ? t(targets.length ? "ui.book_revealed_title" : "ui.book_revealed_none", { player: pname(p) })
        : pname(p) + t("ui.book");
  const hint = pickHint(p, "book");               // 除了發光,也寫出這次要選什麼
  const hintEl = document.getElementById("book-review-hint");
  hintEl.textContent = !hint ? ""
    : hint.source ? t("ui.pick_hint_with_source", { title: hint.title, card: cname(hint.source) }) : hint.title;
  hintEl.classList.toggle("hidden", !hint);
  const close = document.getElementById("book-review-close");
  close.textContent = t("ui.close");
  close.onclick = closeBookReview;
  const grid = document.getElementById("book-review-grid");
  grid.innerHTML = "";
  const consumed = new Set(ps.consumed_pages || []);
  const usedSpell = new Set(ps.used_spell_pages || []);
  const isOpen = (pg) => pg === ps.pos || pg === ps.pos + 1;

  const anyPage = new Map((ps.any_page_spells || []).map((e) => [e.page, e]));
  const cell = (pg) => {
    const ctx = { kind: "pick", zone: "book", p, page: pg };
    const target = PICK && PICK.book.get(`${p}:${pg}`);
    const usable = anyPage.get(pg);   // P-015:可從魔書使用的戰術頁
    const num = ps.book ? ps.book[pg - 1] : target ? target.card : revealed && revealed.get(pg);
    const wrap = document.createElement("div");
    wrap.className = "review-cell";
    wrap.dataset.page = pg;
    if (isOpen(pg) && !consumed.has(pg)) wrap.classList.add("open");
    if (target || usable) wrap.classList.add("pickable");
    const tag = (cls, key) => `<span class="review-tag ${cls}">${t(key)}</span>`;
    let marks = "";
    if (isOpen(pg) && !consumed.has(pg)) marks += tag("cur", "ui.book_page_current");
    if (consumed.has(pg)) marks += tag("left", "ui.book_page_left");
    else if (usedSpell.has(pg)) marks += tag("used", "ui.book_spell_used");
    let card;
    if (num && !consumed.has(pg)) {
      const zoomCtx = target ? ctx : usable ? { kind: "any_page", p, page: pg } : undefined;
      card = cardEl(num, { small: true, zoomCtx });
      card.dataset.card = num;
      if (target || usable) card.classList.add("pickable");
    } else {
      card = cardBackEl(pg, consumed.has(pg));
      if (target) card.onclick = () => choosePick(target.value);   // 空頁:沒有卡面可放大,點了即選
    }
    wrap.appendChild(card);
    const foot = document.createElement("div");
    foot.className = "review-foot";
    foot.innerHTML = `<span class="review-pno">${t("ui.page_n", { n: pg })}</span>${marks}`;
    wrap.appendChild(foot);
    return wrap;
  };

  const spread = (pages, single) => {
    const el = document.createElement("div");
    el.className = "review-spread" + (single ? " single" : "");
    for (const pg of pages) el.appendChild(cell(pg));
    grid.appendChild(el);
  };
  spread([1], true);
  for (let i = 2; i <= 31; i += 2) spread([i, i + 1], false);
  spread([32], true);
  overlay.classList.remove("hidden");
  if (keepScroll !== null) {
    box.scrollTop = keepScroll;
  } else {
    const cur = grid.querySelector(`.review-cell[data-page="${Math.max(ps.pos, 1)}"]`);
    box.scrollTop = 0;
    const head = document.getElementById("book-review-head").offsetHeight;   // 標題列固定在上緣
    if (cur) box.scrollTop = cur.parentElement.getBoundingClientRect().top - box.getBoundingClientRect().top - head - 8;
  }
}

function closeBookReview() {
  BOOK_VIEW = null;
  document.getElementById("book-review-overlay").classList.add("hidden");
}
document.getElementById("book-review-overlay").onclick = (e) => {
  if (e.target.id === "book-review-overlay") closeBookReview();
};

// ---------------------------------------------------------------- 行動記錄

function logLine(ev) {
  const P = { player: ev.player !== undefined ? pname(ev.player) : "" };
  switch (ev.type) {
    case "game_started": return t("log.game_started");
    case "turn_started": return t("log.turn_started", { turn: ev.turn, player: pname(ev.player) });
    case "turn_ended": return t("log.turn_ended");
    case "phase_changed": return t("log.phase_changed", { phase: t(`ui.phase.${ev.phase}`) });
    case "pages_flipped":
      return ev.mp_gained ? t("log.pages_flipped", { ...P, count: ev.count, mp: ev.mp_gained })
                          : t("log.pages_flipped_forced", { ...P, count: ev.count });
    case "pages_turned": return t("log.pages_turned", { ...P, count: Math.abs(ev.count), source: cname(ev.source) || ev.source });
    case "page_turn_restricted": return t("log.page_turn_restricted", { ...P, source: cname(ev.source) || ev.source });
    case "restrictions_removed":
    case "power_ups_removed":   // Ex-070
      return ev.sources && ev.sources.length
        ? t("log.restrictions_removed", { ...P, cards: ev.sources.map((n) => t("ui.quoted_card", { card: cname(n) })).join(t("ui.sep.list")) })
        : t("log.restrictions_removed_none", P);
    case "mp_reduction_prevented": return t("log.mp_reduction_prevented", { ...P, source: cname(ev.source) || ev.source });
    case "mp_gain_prevented": {
      // why:no_gain(P-044)/ start_cap(M-076)/ cap(M-102);沒有 why 的是 P-020(source 為想增加 MP 的效果)
      const key = { no_gain: "log.mp_gain_blocked", start_cap: "log.mp_gain_start_capped", cap: "log.mp_gain_capped" }[ev.why];
      return t(key || "log.mp_gain_prevented", { ...P, source: cname(ev.source) || ev.source, cap: ev.cap });
    }
    case "opp_mp_reduction_restricted": return t("log.opp_mp_reduction_restricted", { ...P, source: cname(ev.source) || ev.source });
    case "mp_changed":
      return ev.delta >= 0 ? t("log.mp_changed_gain", { ...P, delta: ev.delta, mp: ev.mp })
                           : t("log.mp_changed_pay", { ...P, delta: -ev.delta, mp: ev.mp });
    case "card_played":
      if (ev.stacked) return t("log.card_played_stacked", { ...P, card: cname(ev.card) });
      if (ev.forced) return t("log.card_played_forced", { ...P, card: cname(ev.card) });
      return t("log.card_played", { ...P, card: cname(ev.card) });
    case "book_card_used":   // 戰術依是否帶使用魔物描述;事件卡維持「使用事件卡」
      if (CARDS[ev.card] && CARDS[ev.card].type === "spell") {
        return ev.mamodo
          ? t("log.spell_used_by", { ...P, mamodo: cname(ev.mamodo), card: cname(ev.card) })
          : t("log.spell_used", { ...P, card: cname(ev.card) });
      }
      return t("log.book_card_used", { ...P, card: cname(ev.card) });
    case "ability_used":
      return ev.via   // E-010 借用的搭檔效果:顯示為使用者經 E-010 使用
        ? t("log.ability_used_borrowed", { ...P, source: cname(ev.via), card: cname(ev.card) })
        : t("log.ability_used", { ...P, card: cname(ev.card) });
    case "passed": return t("log.passed", P);
    case "battle_in_check":
      return ev.spell
        ? t("log.battle_in_check", { player: pname(ev.attacker), spell: cname(ev.spell) })
        : ev.card ? t("log.battle_in_check_field", { player: pname(ev.attacker), card: cname(ev.card) })
        : logMamodoAttack("log.battle_in_check_mamodo", ev);
    case "battle_in_voided": return t("log.battle_in_voided");
    case "field_attack_declared": return t("log.field_attack_declared", { player: pname(ev.player), card: cname(ev.card) });
    case "field_attack_failed": return t("log.field_attack_failed", { player: pname(ev.player), card: cname(ev.card) });
    case "battle_started":
      return ev.spell
        ? t("log.battle_started", { player: pname(ev.attacker), spell: cname(ev.spell) })
        : ev.card ? t("log.battle_started_field", { player: pname(ev.attacker), card: cname(ev.card) })
        : logMamodoAttack("log.battle_started_mamodo", ev);
    case "card_returned_to_book": return t("log.card_returned_to_book", { ...P, card: cname(ev.card) });
    case "trigger_resolving": return t("log.trigger_resolving", { ...P, card: cname(ev.card) });
    case "stack_detached": return t("log.stack_detached", { ...P, card: cname(ev.detached) });
    case "coin_set": return t("log.coin_set", { ...P, card: cname(ev.card), n: ev.index + 1 });
    case "action_effect_used": return t("log.action_effect_used", { ...P, card: cname(ev.card) });
    case "discard_prevented": return t("log.discard_prevented", { ...P, card: cname(ev.card) });
    case "opponent_pages_swapped": return t("log.opponent_pages_swapped", { ...P, a: ev.pages[0], b: ev.pages[1] });
    case "defense_declared":   // 魔物效果防禦(M-039)沒有戰術
      return ev.spell ? t("log.defense_declared", { ...P, spell: cname(ev.spell) })
        : t("log.mamodo_defense_declared", { ...P, card: cname(ev.mamodo) });
    case "no_defense": return t("log.no_defense", P);
    case "battle_effects_step": return t("log.battle_effects_step");
    case "coin_flipped":
      if (ev.source === "setup") return t("log.coin_first", { player: pname(ev.player) });
      return t(`log.coin_flipped.${ev.result}`, { ...P, source: cname(ev.source) || ev.source });
    case "showdown":
      return t("log.showdown", { att: ev.attacker_total, def: ev.defender_total,
        winner: t(`log.showdown.${ev.winner}`) });
    case "attack_negated": return t("log.attack_negated", { source: cname(ev.source) || ev.source || "" });
    case "defense_negated": return t("log.defense_negated", { source: cname(ev.source) || ev.source || "" });
    case "damage_dealt": return t("log.damage_dealt.book", { ...P, amount: ev.amount });
    case "damage_prevented":
      return ev.reason === "no_target" ? t("log.damage_no_target", P)
        : ev.source ? t("log.damage_prevented_by", { ...P, card: cname(ev.source) }) : t("log.damage_prevented", P);
    case "effect_blocked":   // 一次性時點的常駐效果被「使えない」擋下
      return t("log.effect_blocked", { ...P, card: cname(ev.card),
        by: (ev.by || []).map((n) => t("ui.quoted_card", { card: cname(n) })).join(t("ui.sep.list")) });
    case "damage_negated": return t("log.damage_negated", { card: cname(ev.card) });
    case "protected":   // P-027:保護者是對手的魔物時,寫出持有者與被保護的一方
      return ev.target_player !== undefined && ev.target_player !== ev.player
        ? t("log.protected_by_opponent", { player: pname(ev.target_player), owner: pname(ev.player), card: cname(ev.card) })
        : t("log.protected", { ...P, card: cname(ev.card) });
    case "mamodo_injured":   // M-059:效果使其負傷(不是傷害)時寫出來源
      return ev.source ? t("log.mamodo_injured_by", { ...P, card: cname(ev.card), source: cname(ev.source) })
        : t("log.mamodo_injured", { ...P, card: cname(ev.card) });
    case "protect_forced": return t("log.protect_forced", { ...P, card: cname(ev.card), source: cname(ev.source) });
    case "attack_redirected": return t("log.attack_redirected", { card: cname(ev.card), source: cname(ev.source) });
    case "mamodo_discarded": return t("log.mamodo_discarded", { ...P, card: cname(ev.cards[ev.cards.length - 1]) });
    case "mamodo_healed": return t("log.mamodo_healed", { ...P, card: cname(ev.card) });
    case "mamodo_petrified": return t("log.mamodo_petrified", { ...P, card: cname(ev.card) });
    case "mamodo_unpetrified": return t("log.mamodo_unpetrified", { ...P, card: cname(ev.card) });
    case "card_discarded": return t("log.card_discarded", { ...P, card: cname(ev.card) });
    case "mp_gain_replaced":   // M-089:MP 增加的對象被替代
      return t("log.mp_gain_replaced", { from: pname(ev.from_player), to: pname(ev.to_player), n: ev.amount,
        source: cname(ev.source) });
    case "partner_discard_prevented":   // M-107:搭檔不會被棄掉
      return t("log.partner_discard_prevented", { ...P, card: cname(ev.card), source: cname(ev.source) });
    case "field_card_effect": return t("log.field_card_effect", { ...P, card: cname(ev.card), n: ev.amount });
    case "first_player_set":
      return t(ev.reason === "tutorial" ? "log.first_player_set_tutorial" : "log.first_player_set", { player: pname(ev.player) });
    case "standby_set":
      return ev.kind === "spell_reuse" && ev.card   // S-098:寫出選定的戰術
        ? t("log.spell_reuse_set", { player: pname(ev.owner), source: cname(ev.source), card: cname(ev.card), page: ev.page })
        : t("log.standby_set", { player: pname(ev.owner), card: cname(ev.source) });
    case "standby_resolved": return t("log.standby_resolved", { card: cname(ev.card) });
    case "modifier_added": return t("log.modifier_added", { card: cname(ev.source) || ev.source });
    case "effect_applied": return t("log.effect_applied", { source: cname(ev.source) || ev.source });
    case "effect_negated": return t("log.effect_negated", { ...P, source: cname(ev.source), card: cname(ev.negated) });
    case "effect_undone": {   // E-052:有退回 MP 才寫 MP;費用棄掉的卡列出回到原位的
      const parts = [];
      if (ev.mp) parts.push(t("log.effect_undone.mp", { mp: ev.mp }));
      if (ev.returned && ev.returned.length) {
        parts.push(t("log.effect_undone.returned",
          { cards: ev.returned.map((n) => t("ui.quoted_card", { card: cname(n) })).join(t("ui.sep.list")) }));
      }
      return t("log.effect_undone", { ...P, card: cname(ev.card) })
        + (parts.length ? t("log.effect_undone.detail", { detail: parts.join(t("ui.sep.list")) }) : "");
    }
    case "effect_redone": return t("log.effect_redone", { ...P, source: cname(ev.source), card: cname(ev.card) });
    case "battle_ended": return t("log.battle_ended");
    case "choice_required": return t("log.choice_required", P);
    case "book_revealed": return t("log.book_revealed", P);
    case "pages_peeked": return t("log.pages_peeked", P);
    case "game_ended": return t("log.game_ended", { player: pname(ev.winner), reason: endReasonText(ev.winner, ev.reason) });
    default: return null;
  }
}

function appendLog(events) {
  const holder = document.getElementById("log");
  for (const ev of events) {
    if (ev.seq < logSeq) continue;
    logSeq = ev.seq + 1;
    let line = logLine(ev);
    if (!line) continue;
    if (ev.timeout) line += t("ui.timeout_mark");
    const el = document.createElement("div");
    el.className = "ev";
    if (ev.type === "turn_started") el.classList.add("turn");
    if (["battle_started", "showdown", "game_ended", "attack_negated"].includes(ev.type)) {
      el.classList.add("important");
    }
    el.textContent = line;
    linkCardNames(el, cardRefs(ev));  // 卡名可點開檢視
    if (ev.type === "showdown" && ev.attacker_breakdown) {
      const ref = document.createElement("span");
      ref.className = "breakdown-ref";
      ref.textContent = t("ui.breakdown.open");
      ref.onclick = () => showBreakdown(ev);
      el.appendChild(ref);
    }
    holder.appendChild(el);
  }
  holder.scrollTop = holder.scrollHeight;
  updateLogTab();
}

// ---------------------------------------------------------------- 倒數計時

setInterval(() => {
  const el = document.getElementById("countdown");
  if (!R || !R.timer_seconds || !R.deadline || !S || S.phase === "game_over") {
    el.textContent = "";
    return;
  }
  const remain = Math.max(0, Math.round(R.deadline - (Date.now() / 1000 - clockDrift)));
  el.textContent = t("ui.countdown", { n: remain });
}, 500);

// ---------------------------------------------------------------- 牌組構築器

let B = null;  // {deck:{id,name,pages[32]}, selected: 頁index|null, 篩選(newPoolFilters)}

function showBuilder() {
  const draft = DeckStore.loadDraft();
  const deck = draft && Array.isArray(draft.pages) && draft.pages.length === 32
    ? draft
    : { id: null, name: t("builder.new"), pages: Array(32).fill(null) };
  B = { deck, selected: null, ...newPoolFilters() };
  show("builder");
  renderBuilderAll();
}

function builderMutated() {
  DeckStore.saveDraft(B.deck);
  renderBook();
  renderValidation();
}

function loadDeckIntoBuilder(deck) {
  B.deck = { id: deck.id, name: deck.name, pages: [...deck.pages] };
  B.selected = null;
  DeckStore.saveDraft(B.deck);
  renderBuilderAll();
}

// --- 頁位互動:選中→點另一頁=移動/互換;點選中的有卡頁=移除 ---
function togglePage(i) {
  const pages = B.deck.pages;
  if (B.selected === i) {
    B.selected = null;                   // 再點選中的頁 → 取消選取(移除改用頁位上的「移除」,避免連點誤刪)
  } else if (B.selected !== null && pages[B.selected]) {
    [pages[B.selected], pages[i]] = [pages[i], pages[B.selected]];  // 移動/互換
    B.selected = null;
  } else {
    B.selected = i;
  }
  builderMutated();
}

function removePage(i) {
  B.deck.pages[i] = null;                // 移除後仍選中這頁,可直接從卡池補卡
  B.selected = i;
  builderMutated();
}

function placeCard(num) {
  const pages = B.deck.pages;
  let target = B.selected;
  if (target === null) target = pages.indexOf(null);
  if (target === -1 || target === null) return;
  pages[target] = num;
  if (B.selected === null || pages.indexOf(null) !== -1) {
    B.selected = null;
  }
  builderMutated();
}

function swapPages(i, j) {
  const pages = B.deck.pages;
  [pages[i], pages[j]] = [pages[j], pages[i]];
  B.selected = null;
  builderMutated();
}

// --- 渲染 ---

function renderBuilderAll() {
  const head = document.getElementById("builder-head");
  document.getElementById("builder-back").textContent = t("builder.back");
  document.getElementById("builder-back").onclick = () => {
    history.replaceState(null, "", "/");
    renderLanding();  // 牌組清單可能已變,刷新選單
    show("landing");
  };
  document.getElementById("builder-save").textContent = t("builder.save");
  document.getElementById("builder-save").onclick = () => {
    B.deck = DeckStore.save({ ...B.deck, pages: [...B.deck.pages] });
    DeckStore.saveDraft(B.deck);
    renderDeckList();
    toast(t("builder.saved"));
  };
  document.getElementById("builder-delete").textContent = t("builder.delete");
  document.getElementById("builder-delete").onclick = () => {
    if (B.deck.id) DeckStore.remove(B.deck.id);
    loadDeckIntoBuilder({ id: null, name: t("builder.new"), pages: Array(32).fill(null) });
  };
  document.getElementById("builder-export").textContent = t("builder.export");
  document.getElementById("builder-export").onclick = () =>
    showIO(t("builder.io_title.export"), exportDeckCode(B.deck.pages), true);
  document.getElementById("builder-import").textContent = t("builder.import");
  document.getElementById("builder-import").onclick = () =>
    showIO(t("builder.io_title.import"), "", false, (text) => {
      const result = importDeckCode(text);
      if (result.error) {
        toast(t(result.error.key, result.error.params));
        return false;
      }
      const deck = DeckStore.create(t("builder.new"), result.pages);
      loadDeckIntoBuilder(deck);
      toast(t("builder.import_ok"));
      return true;
    });

  const nameInput = document.getElementById("builder-name");
  nameInput.placeholder = t("builder.deck_name");
  nameInput.value = B.deck.name;
  nameInput.onchange = () => {
    B.deck.name = nameInput.value || t("builder.new");
    DeckStore.saveDraft(B.deck);
  };

  renderDeckList();
  renderNewSelect();
  renderPoolFilters();
  renderPool();
  renderBook();
  renderValidation();
  document.getElementById("book-hint").textContent = t("builder.book");
}

function renderDeckList() {
  const sel = document.getElementById("builder-deck-list");
  sel.innerHTML = "";
  const head = document.createElement("option");
  head.value = "";
  head.textContent = t("builder.my_decks");
  sel.appendChild(head);
  for (const d of DeckStore.list()) {
    const opt = document.createElement("option");
    opt.value = d.id;
    opt.textContent = d.name + (d.valid ? "" : t("ui.deck.invalid_suffix"));
    if (d.id === B.deck.id) opt.selected = true;
    sel.appendChild(opt);
  }
  sel.onchange = () => {
    const deck = DeckStore.get(sel.value);
    if (deck) loadDeckIntoBuilder(deck);
  };
}

function renderNewSelect() {
  const sel = document.getElementById("builder-new");
  sel.innerHTML = "";
  const head = document.createElement("option");
  head.value = "";
  head.textContent = t("builder.new") + "…";
  sel.appendChild(head);
  const opts = [["blank", t("builder.new_blank")]];
  for (const p of PRESETS) {                 // 從探索得到的每個預組複製起手
    opts.push(["preset:" + p.id, t("builder.new_from_deck", { name: presetName(p) })]);
  }
  for (const d of DeckStore.list()) {
    opts.push(["copy:" + d.id, t("builder.new_from_deck", { name: d.name })]);
  }
  for (const [value, label] of opts) {
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent = label;
    sel.appendChild(opt);
  }
  sel.onchange = async () => {
    const v = sel.value;
    sel.value = "";
    if (!v) return;
    let pages = Array(32).fill(null);
    if (v.startsWith("preset:")) {
      pages = await fetchPresetPages(v.slice(7));
    } else if (v.startsWith("copy:")) {
      const src = DeckStore.get(v.slice(5));
      if (src) pages = [...src.pages];
    }
    loadDeckIntoBuilder({ id: null, name: t("builder.new"), pages });
  };
}

function renderPoolFilters() {
  renderCardPoolFilters(document.getElementById("pool-filters"), B, renderPool, { pending: true });
}

// 卡池圖示篩選(deck-builder「卡池圖示篩選列」「卡池篩選的選取方式」):類型徽章平鋪(多選),魔物、產品各一顆按鈕展開圖示網格(單選)。
// ftypes 為集合,空集合不篩選;fmamodo / fproduct / fseason 為選取的項目,null 不篩選;跨組全部符合。filters.fopen 記目前展開的網格
// 賽季篩選為累計:選第 N 賽季顯示卡片賽季 ≤ N 的卡(deck-builder「卡池賽季篩選」)
// 「其他」:主要 4 種以外的類型(MJ12,之後的バルカン),不必每多一種類型就加一顆徽章
const MAIN_POOL_TYPES = ["mamodo", "partner", "spell", "event"];
const POOL_TYPES = [...MAIN_POOL_TYPES, "other"];
function poolType(def) { return MAIN_POOL_TYPES.includes(def.type) ? def.type : "other"; }

// 標籤篩選(deck-builder「卡池標籤篩選」):干擾、石版、W 魔物、圖示(A / D / AD)、中級 / 上級、戰術屬性(依卡數多寡)。
// 同一組(group)互斥:圖示(完全相符)、中級與上級、各屬性之間只能選一個;不同組要同時符合
const TAG_ATTRS = ["雷", "重力", "土", "風", "水", "氷", "木", "火"];
const POOL_TAGS = [
  { key: "jammer", group: "jammer", label: () => t("card.icon.jammer"),
    has: (def) => (def.effect_icons || [def.effect_icon]).includes("jammer") },
  { key: "stone_tablet", group: "stone", label: () => t("card.tag.stone_tablet"), has: (def) => !!def.stone_tablet },
  { key: "w_mamodo", group: "w", label: () => t("card.tag.w_mamodo"), has: (def) => !!def.w_mamodo },
  ...["A", "D", "AD"].map((ad) => ({ key: `ad:${ad}`, group: "ad", label: () => ad, has: (def) => def.ad === ad })),
  { key: "intermediate", group: "class", label: () => t("card.class.intermediate"), has: (def) => def.class === "intermediate" },
  { key: "superior", group: "class", label: () => t("card.class.superior"), has: (def) => def.class === "superior" },
  ...TAG_ATTRS.map((a) => ({ key: `attr:${a}`, group: "attr", label: () => t(`attr.${a}`), has: (def) => def.attr_name === a })),
];

// 卡號順序(deck-builder「卡池排序」):原有的前綴(M / P / S / E)優先,接著 Ex-,最後 PR-;同前綴依編號
const NUMBER_PREFIX_RANK = { Ex: 1, PR: 2 };
function compareCardNumbers(a, b) {
  const [pa, na] = a.split("-"), [pb, nb] = b.split("-");
  return (NUMBER_PREFIX_RANK[pa] || 0) - (NUMBER_PREFIX_RANK[pb] || 0) || pa.localeCompare(pb) || Number(na) - Number(nb);
}
const TYPE_BADGES = { mamodo: ["M-001", "魔"], partner: ["P-001", "使"], spell: ["S-001", "術"], event: ["E-001", "鍵"],
  other: ["MJ-001", "他"] };   // 「其他」的圖示先用 MJ12 的符號
const MAMODO_ART = [26, 24, 412, 388];   // 魔物卡的插圖區(卡名列以上),所有魔物卡共用
let FILTER_CFG = { products: [], mamodo_groups: [], mamodo_merge: {} };   // frontend/pool-filters.json:產品分排、魔物分組與合併

const FILTER_MENUS = ["mamodo", "product", "season", "tag"];

function newPoolFilters() {
  return { ftypes: new Set(), fmamodo: null, fproduct: null, fseason: null, ftags: new Set(), fopen: null, fquery: "" };
}

// 卡圖裁切的圖示(探測結果有快取,重繪不閃爍)。fallback 為文字時先放文字,卡圖可載入才換成裁切;
// 沒有 fallback 時卡圖無法載入就移除圖示,只留旁邊的文字
function artIcon(card, box, fallback, cls) {
  const holder = el("span", "filter-icon " + cls, fallback || "");
  if (!card) { if (!fallback) holder.remove(); return holder; }
  probeArt(card).then((ok) => {
    if (ok) holder.replaceChildren(artCrop(card, box, "filter-crop"));
    else if (!fallback) holder.remove();
  });
  return holder;
}

function productIcon(code) {
  const holder = el("span", "filter-icon product-icon");
  const img = new Image();
  img.alt = "";
  img.onerror = () => holder.remove();   // 缺圖:只留產品名稱
  img.src = `/static/products/${code}.webp`;
  holder.appendChild(img);
  return holder;
}

// 魔物篩選用的家族:設定檔 mamodo_merge 列出的家族併入目標家族(如金色のガッシュベル → ガッシュ・ベル)
function filterFamily(fam) {
  return (FILTER_CFG.mamodo_merge || {})[fam] || fam;
}

// 卡片在魔物篩選中屬於的家族:W魔物屬於名字中的兩隻魔物(不自成家族),其餘為 related_mamodo
function filterFamilies(def) {
  // W魔物:名字中的兩隻魔物;多魔物戰術(PR-026 等):每一隻對應魔物;專用指令(S-213):專用的魔物
  if (def.command_mamodo) return [filterFamily(def.command_mamodo)];
  return (def.w_mamodo ? def.w_names : def.joint_mamodo || [def.related_mamodo]).map(filterFamily);
}

// 魔物名稱去掉括號註記(「ロブノス(分身体)」→「ロブノス」)
function familyLabel(name) {
  return name.replace(/\s*[（(][^（()）]*[）)]\s*$/, "");
}

// 魔物網格的項目:卡池列得出卡片的家族,依設定檔順序,沒列出的依代表卡卡號接在最後;另加「無」(指令戰術)
function mamodoFilterItems(withPending) {
  const reps = {};   // 家族 → 代表卡(卡號最小的魔物卡;卡池沒有該家族的魔物卡時為 null,只顯示名稱)
  for (const c of poolCards(withPending)) {
    for (const fam of filterFamilies(c)) {
      if (!fam || fam === COMMAND_MAMODO) continue;
      if (!(fam in reps)) reps[fam] = null;
      if (c.type === "mamodo" && !c.w_mamodo                                  // W魔物不當代表卡
          && (!reps[fam] || compareCardNumbers(c.number, reps[fam]) < 0)) reps[fam] = c.number;
    }
  }
  // 分組(主要 / 媒體原創 / 次要)與組內順序依設定檔;沒列出的家族依代表卡卡號接在最後一組(次要)的最後
  const groups = FILTER_CFG.mamodo_groups || [];
  const order = groups.flatMap((g) => g.families);
  const groupOf = (fam) => {
    const g = groups.find((x) => x.families.includes(fam));
    return g ? g.group : (groups.length ? groups[groups.length - 1].group : null);
  };
  const rank = (fam) => (order.includes(fam) ? order.indexOf(fam) : order.length);
  const fams = Object.keys(reps).sort((x, y) => rank(x) - rank(y)
    || (!reps[x] - !reps[y]) || (reps[x] && reps[y] ? compareCardNumbers(reps[x], reps[y]) : 0));
  return fams.map((fam) => ({ key: fam, card: reps[fam], group: groupOf(fam),
    label: familyLabel(reps[fam] && TEXT[reps[fam]] ? TEXT[reps[fam]].name : fam) }));
}

// 卡片是否屬於產品:「ex」是依卡號前綴的虛擬產品(Ex- 開頭的所有卡,跨各魔本拡張シート)
function productHas(def, code) {
  return code === "ex" ? def.number.startsWith("Ex-") : (def.sets || []).includes(code);
}

// 產品網格的各排:依設定檔,只列卡池列得出卡片的產品(再收錄產品不在設定檔中,不列出)
function productFilterRows(withPending) {
  const cards = poolCards(withPending);
  return (FILTER_CFG.products || []).map((row) => row.filter((code) => cards.some((c) => productHas(c, code))))
    .filter((row) => row.length);
}

// 只勾「事件」時魔物篩選停用(事件沒有對應魔物),保留選取
function mamodoFilterPaused(filters) {
  return filters.ftypes.size === 1 && filters.ftypes.has("event");
}

// 卡池文字搜尋(deck-builder「卡池文字搜尋」):全形轉半形、不分大小寫
function searchNormalize(text) {
  return text.normalize("NFKC").toLowerCase();
}

// 每張卡的比對字串:卡號(含去掉連字號)、目前語言的卡名、日文原名、效果名、效果文;語言切換會重新載入,不必失效
const SEARCH_TEXT = new Map();
function searchText(num) {
  if (!SEARCH_TEXT.has(num)) {
    const z = TEXT[num] || {};
    SEARCH_TEXT.set(num, searchNormalize([num, num.replace(/-/g, ""), z.name, z.name_ja, z.attr, z.effect]
      .filter(Boolean).join("\n")));
  }
  return SEARCH_TEXT.get(num);
}

function poolCardMatches(def, filters) {
  if (filters.fquery && !searchText(def.number).includes(searchNormalize(filters.fquery.trim()))) return false;
  if (filters.ftypes.size && !filters.ftypes.has(poolType(def))) return false;
  if (filters.ftags && POOL_TAGS.some((tag) => filters.ftags.has(tag.key) && !tag.has(def))) return false;   // 各組都要符合
  if (filters.fmamodo && !mamodoFilterPaused(filters)
      && !(isCommandSpell(def) && !def.command_mamodo ? [MAMODO_NONE] : filterFamilies(def)).includes(filters.fmamodo)) return false;   // 事件沒有對應魔物,不符合
  if (filters.fproduct && !productHas(def, filters.fproduct)) return false;
  if (filters.fseason) {
    const season = cardSeason(def.number);
    if (season === null || season > Number(filters.fseason)) return false;
  }
  return true;
}

function renderCardPoolFilters(holder, filters, onChange, opts = {}) {
  holder.replaceChildren();
  holder.classList.add("pool-filters");
  const bar = el("div", "filter-bar");

  const typeButtons = POOL_TYPES.map((ty) => {
    const [card, mark] = TYPE_BADGES[ty];
    const btn = el("button", "filter-type");
    btn.type = "button";
    btn.dataset.type = ty;
    btn.title = btn.ariaLabel = t("builder.type." + ty);
    btn.append(artIcon(card, ART_BOXES.type.slice(1), mark, "type-icon"),   // 各類型卡的徽章與 M-001 同位置
      el("span", "filter-label", t("builder.type." + ty)), el("span", "filter-check", "✓"));   // 多選:勾選的打勾
    btn.onclick = () => {
      if (filters.ftypes.has(ty)) filters.ftypes.delete(ty); else filters.ftypes.add(ty);
      sync(); onChange();
    };
    bar.appendChild(btn);
    return btn;
  });

  const mamodoItems = mamodoFilterItems(opts.pending);
  const productRows = productFilterRows(opts.pending);
  const groups = {
    mamodo: { key: "fmamodo", label: t("builder.filter.mamodo"),
      items: [{ key: MAMODO_NONE, label: t("builder.filter.none"), title: t("builder.filter.none_title") },
        ...mamodoItems] },
    product: { key: "fproduct", label: t("builder.filter.product"),
      items: productRows.flat().map((code) => ({ key: code, label: t("product." + code) })) },
    season: { key: "fseason", label: t("builder.filter.season"),
      items: SEASONS.selectable.map((n) => ({ key: String(n), label: t("ui.season.n", { n }),
        short: t("ui.season.short", { n }) })) },
    tag: { key: "ftags", multi: true, label: t("builder.filter.tag"),
      items: POOL_TAGS.map((tag) => ({ key: tag.key, label: tag.label() })) },
  };
  // 圖示 + 文字;「無」與賽季只有文字
  const itemFace = (group, item) => {
    const face = [];
    if (group === "season") return [el("span", "filter-caption", item.label)];
    if (group === "tag") {   // 多選:前面一個方框,勾選時框內打勾
      const box = el("span", "filter-box");
      box.appendChild(el("span", "filter-check", "✓"));
      return [box, el("span", "filter-caption", item.label)];
    }
    if (group === "product") face.push(productIcon(item.key));
    else if (item.key !== MAMODO_NONE) face.push(artIcon(item.card, MAMODO_ART, null, "mamodo-icon"));
    face.push(el("span", "filter-caption", item.label));
    return face;
  };
  // 再點一次已選取的項目:取消選擇(與點「全部」相同)
  const choose = (group, key) => {
    const field = groups[group].key;
    if (groups[group].multi) {   // 多選:切換勾選、網格保持展開;「全部」(key null)清除
      if (!filters[field]) filters[field] = new Set();
      if (key === null) filters[field].clear();
      else if (filters[field].has(key)) filters[field].delete(key);
      else {   // 同一組互斥:換掉同組已勾的標籤
        const group = POOL_TAGS.find((tag) => tag.key === key)?.group;
        for (const tag of POOL_TAGS) if (tag.group === group) filters[field].delete(tag.key);
        filters[field].add(key);
      }
      sync(); onChange();
      return;
    }
    filters[field] = filters[field] === key ? null : key;
    filters.fopen = null;
    sync(); onChange();
    menus[group].btn.focus();
  };

  const menus = {};
  for (const group of FILTER_MENUS) {
    const g = groups[group];
    const btn = el("button", "filter-menu");
    btn.type = "button";
    btn.dataset.group = group;
    btn.setAttribute("aria-haspopup", "true");
    btn.append(el("span", "filter-menu-label", g.label), el("span", "filter-summary"));
    btn.onclick = () => { filters.fopen = filters.fopen === group ? null : group; sync(); };
    bar.appendChild(btn);

    const panel = el("div", "filter-panel hidden");
    panel.dataset.group = group;
    panel.setAttribute("role", "group");
    panel.ariaLabel = g.label;
    const allBtn = el("button", "filter-tile filter-all", t("builder.filter.all"));
    allBtn.type = "button";
    allBtn.onclick = () => choose(group, null);
    panel.appendChild(allBtn);
    const tiles = {};
    const tileFor = (item) => {
      const tile = el("button", "filter-tile");
      tile.type = "button";
      tile.dataset.key = item.key;
      tile.title = tile.ariaLabel = item.title || item.label;
      tile.append(...itemFace(group, item));
      tile.onclick = () => choose(group, item.key);
      tiles[item.key] = tile;
      return tile;
    };
    if (group === "tag") {   // 分四列:干擾・石版・W 魔物(三組,不互斥)/ 圖示 / 中級・上級 / 屬性
      for (const rowGroups of [["jammer", "stone", "w"], ["ad"], ["class"], ["attr"]]) {
        const line = el("div", "filter-tag-row");
        for (const tag of POOL_TAGS.filter((x) => rowGroups.includes(x.group))) line.appendChild(tileFor(g.items.find((it) => it.key === tag.key)));
        panel.appendChild(line);
      }
    } else if (group === "product") {
      for (const row of productRows) {
        const line = el("div", "filter-row");
        for (const code of row) line.appendChild(tileFor(g.items.find((it) => it.key === code)));
        panel.appendChild(line);
      }
    } else {
      // 魔物:各組前加組名(佔整列),「無」在最前、不屬於任何組
      const grid = el("div", "filter-grid");
      let shown = null;
      for (const item of g.items) {
        if (item.group && item.group !== shown) {
          shown = item.group;
          grid.appendChild(el("div", "filter-group-title", t(`builder.filter.mamodo_group.${item.group}`)));
        }
        grid.appendChild(tileFor(item));
      }
      panel.appendChild(grid);
    }
    menus[group] = { btn, panel, tiles, allBtn };
  }
  // 重置:清除所有篩選與搜尋(沒有篩選時停用)
  const resetBtn = el("button", "filter-reset", t("builder.filter.reset"));
  resetBtn.type = "button";
  resetBtn.onclick = () => {
    filters.ftypes.clear();
    filters.fmamodo = filters.fproduct = filters.fseason = null;
    if (filters.ftags) filters.ftags.clear();
    filters.fquery = "";
    searchBox.value = "";
    filters.fopen = null;
    sync(); onChange();
  };
  bar.appendChild(resetBtn);
  // 搜尋框:篩選列上方獨立一行(篩選列維持一行);輸入即篩選,Esc 清空(金手指視窗不關閉)
  const searchBox = el("input", "pool-search");
  searchBox.type = "search";
  searchBox.placeholder = t("builder.search");
  searchBox.setAttribute("aria-label", t("builder.search"));
  searchBox.value = filters.fquery || "";
  searchBox.addEventListener("input", () => { filters.fquery = searchBox.value; sync(); onChange(); });
  searchBox.addEventListener("keydown", (ev) => {
    if (ev.key !== "Escape" || !searchBox.value) return;
    ev.preventDefault();
    ev.stopPropagation();
    searchBox.value = "";
    filters.fquery = "";
    sync(); onChange();
  });
  holder.append(searchBox, bar, ...FILTER_MENUS.map((group) => menus[group].panel));

  function sync() {
    for (const btn of typeButtons) btn.setAttribute("aria-pressed", String(filters.ftypes.has(btn.dataset.type)));
    resetBtn.disabled = !(filters.ftypes.size || filters.fmamodo || filters.fproduct || filters.fseason
      || (filters.ftags && filters.ftags.size) || filters.fquery);
    const paused = mamodoFilterPaused(filters);
    if (paused && filters.fopen === "mamodo") filters.fopen = null;
    for (const group of FILTER_MENUS) {
      const { btn, panel, tiles, allBtn } = menus[group];
      const g = groups[group];
      const current = filters[g.key];
      const open = filters.fopen === group;
      btn.disabled = group === "mamodo" && paused;
      btn.setAttribute("aria-expanded", String(open));
      panel.classList.toggle("hidden", !open);
      const summary = btn.querySelector(".filter-summary");
      if (g.multi) {   // 多選:勾選的 tile 打勾;摘要為「全部」、單一名稱或個數
        const set = current || new Set();
        allBtn.setAttribute("aria-pressed", String(!set.size));
        for (const [key, tile] of Object.entries(tiles)) tile.setAttribute("aria-pressed", String(set.has(key)));
        const picked = g.items.filter((item) => set.has(item.key));
        const text = !picked.length ? t("builder.filter.all")
          : picked.length === 1 ? picked[0].label : t("builder.filter.n_selected", { n: picked.length });
        summary.replaceChildren(el("span", "filter-caption", text));
        btn.ariaLabel = `${g.label}: ${picked.length ? picked.map((item) => item.label).join(t("ui.sep.list")) : t("builder.filter.all")}`;
        continue;
      }
      allBtn.setAttribute("aria-pressed", String(!current));
      for (const [key, tile] of Object.entries(tiles)) tile.setAttribute("aria-pressed", String(current === key));
      // 按鈕摘要:未選取為「全部」,否則為選取項目的圖示與名稱
      const picked = g.items.find((item) => item.key === current);
      // 賽季按鈕用短標示,窄螢幕的篩選列才放得下
      const face = !picked ? [t("builder.filter.all")]
        : group === "season" ? [el("span", "filter-caption", picked.short)] : itemFace(group, picked);
      summary.replaceChildren(...face);
      btn.ariaLabel = `${g.label}: ${picked ? picked.label : t("builder.filter.all")}`;
    }
  }
  sync();

  // 點網格外或 Esc 收起(每個 holder 只掛一組監聽)
  document.removeEventListener("pointerdown", holder._closeFilters, true);
  holder._closeFilters = (ev) => {   // 點在展開的網格與它的按鈕以外(含篩選區內的空白處)就收起
    const open = filters.fopen && menus[filters.fopen];
    if (open && !open.panel.contains(ev.target) && !open.btn.contains(ev.target)) { filters.fopen = null; sync(); }
  };
  document.addEventListener("pointerdown", holder._closeFilters, true);
  holder.onkeydown = (ev) => {
    if (ev.key !== "Escape" || !filters.fopen) return;
    ev.preventDefault();
    ev.stopPropagation();   // 金手指是 dialog:Esc 只收起網格,不關閉視窗
    const btn = menus[filters.fopen].btn;
    filters.fopen = null;
    sync();
    btn.focus();
  };
}

function renderPool() {
  renderCardPool(document.getElementById("pool-grid"), B, placeCard, { detail: true, pending: true });
}

// 卡池排序(deck-builder「卡池排序」):依類型 魔物 → 搭檔 → 戰術 → 事件 → MJ12,同類型依卡號。
// Ex- 與 PR- 整批排在最後、各自依編號(不分類型);魔物網格的代表卡與家族仍用 compareCardNumbers
const POOL_SORT_TYPES = [...MAIN_POOL_TYPES, "mj12"];
function comparePoolCards(a, b) {
  const rank = (n) => NUMBER_PREFIX_RANK[n.split("-")[0]] || 0;
  return rank(a) - rank(b)
    || (rank(a) ? 0 : POOL_SORT_TYPES.indexOf(CARDS[a].type) - POOL_SORT_TYPES.indexOf(CARDS[b].type))
    || compareCardNumbers(a, b);
}

// 魔物篩選的「無」:只留指令戰術
const MAMODO_NONE = "__none__";

function renderCardPool(grid, filters, onPick, opts = {}) {
  grid.innerHTML = "";
  const numbers = poolCards(opts.pending).map((c) => c.number).sort(comparePoolCards);
  for (const num of numbers) {
    const def = CARDS[num];
    if (!poolCardMatches(def, filters)) continue;
    const el = cardEl(num, { small: true, detail: opts.detail });
    const pending = PENDING.has(num);   // 尚未開放:顯示但不可選,詳情按鈕照常放大檢視
    const pickCard = () => (pending ? toast(t("builder.pending_blocked")) : onPick(num));
    el.onclick = pickCard;
    el.setAttribute("role", "button");
    el.tabIndex = 0;
    el.setAttribute("aria-label", `${num} ${cname(num)}` + (pending ? ` ${t("builder.pending")}` : ""));
    if (pending) {
      el.classList.add("pending");   // 不設 aria-disabled:它會連帶停用卡片內的詳情按鈕;狀態由名稱與點選提示表達
      el.appendChild(Object.assign(document.createElement("span"), { className: "pending-badge", textContent: t("builder.pending") }));
    }
    el.onkeydown = (ev) => {
      if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pickCard(); }
    };
    grid.appendChild(el);
  }
}

function pageSlotEl(i) {
  return bookPageSlotEl(i, B.deck.pages, B.selected, {
    scope: "builder", enabled: () => true, select: togglePage, swap: swapPages, remove: removePage, detail: true,
  });
}

function bookPageSlotEl(i, pages, selected, actions) {
  const slot = document.createElement("div");
  slot.className = "page-slot" + (selected === i ? " selected" : "")
    + (pages[i] ? " filled" : "");
  slot.dataset.page = i;
  slot.setAttribute("role", "button");
  slot.setAttribute("aria-pressed", String(selected === i));
  slot.setAttribute("aria-label", `P${i + 1} ${pages[i] ? cname(pages[i]) : t("builder.empty_page", { n: i + 1 })}`);
  slot.tabIndex = 0;
  const pick = () => { if (actions.enabled()) actions.select(i); };
  const pno = document.createElement("span");
  pno.className = "pno";
  const num = pages[i];
  const full = i === 0 ? t("builder.page_first") : i === 31 ? t("builder.page_last") : `P${i + 1}`;
  // 放了卡時首頁 / 末頁只顯示頁碼,讓出右上角給卡號;完整說明留在提示與空頁
  pno.textContent = num ? `P${i + 1}` : full;
  pno.title = full;
  slot.appendChild(pno);
  if (num) {
    const card = cardEl(num, { small: true, detail: actions.detail });
    card.onclick = (ev) => { ev.stopPropagation(); pick(); };
    card.querySelector("img").draggable = false;
    slot.appendChild(card);
    if (actions.remove && selected === i) {     // 選中的有卡頁位:明確的移除按鈕
      const rm = document.createElement("button");
      rm.className = "slot-remove";
      rm.textContent = t("builder.remove");
      rm.onclick = (ev) => { ev.stopPropagation(); if (actions.enabled()) actions.remove(i); };
      slot.appendChild(rm);
    }
    slot.draggable = true;
    slot.ondragstart = (ev) => {
      if (!actions.enabled()) { ev.preventDefault(); return; }
      ev.dataTransfer.setData("application/x-gash-page", JSON.stringify({ scope: actions.scope, index: i }));
      ev.dataTransfer.effectAllowed = "move";
    };
  } else {
    const label = document.createElement("span");
    label.className = "empty-label";
    label.textContent = t("builder.empty_page", { n: i + 1 });
    slot.appendChild(label);
  }
  slot.onclick = pick;
  slot.onkeydown = (ev) => {
    if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pick(); }
    else if ((ev.key === "Delete" || ev.key === "Backspace") && actions.remove && selected === i && pages[i]
             && actions.enabled()) { ev.preventDefault(); actions.remove(i); }
  };
  slot.ondragover = (ev) => {
    if (!actions.enabled() || !Array.from(ev.dataTransfer.types).includes("application/x-gash-page")) return;
    ev.preventDefault();
    slot.classList.add("dragover");
  };
  slot.ondragleave = () => slot.classList.remove("dragover");
  slot.ondragend = () => slot.classList.remove("dragover");
  slot.ondrop = (ev) => {
    ev.preventDefault();
    slot.classList.remove("dragover");
    if (!actions.enabled()) return;
    try {
      const from = JSON.parse(ev.dataTransfer.getData("application/x-gash-page"));
      if (from.scope === actions.scope && Number.isInteger(from.index) &&
          from.index >= 0 && from.index < pages.length && from.index !== i) actions.swap(from.index, i);
    } catch (_) { /* 忽略外部拖入的非頁位資料。 */ }
  };
  return slot;
}

function renderBook() {
  renderBookGrid(document.getElementById("book-grid"), pageSlotEl);
}

function renderBookGrid(grid, renderSlot) {
  const focused = grid.contains(document.activeElement)
    ? document.activeElement.closest(".page-slot")?.dataset.page : null;
  grid.replaceChildren();
  const spread = (indices, single) => {
    const el = document.createElement("div");
    el.className = "spread" + (single ? " single" : "");
    for (const i of indices) el.appendChild(renderSlot(i));
    grid.appendChild(el);
  };
  spread([0], true);
  for (let i = 1; i < 31; i += 2) spread([i, i + 1], false);
  spread([31], true);
  if (focused != null) grid.querySelector(`[data-page="${focused}"]`)?.focus({ preventScroll: true });
}

// 魔書組合的提醒:以魔書內容為鍵快取,只採用最後一次請求的結果
let DECK_WARN = { key: null, list: [] };
let deckWarnSeq = 0;

function requestDeckWarnings(pages, key) {
  const seq = ++deckWarnSeq;
  api("/api/decks/warnings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pages }),
  }).then((d) => {
    if (seq !== deckWarnSeq) return;
    DECK_WARN = { key, list: d.warnings || [] };
    if (B) renderValidation();
  }).catch(() => {});
}

function renderValidation() {
  // 魔書名稱旁的「第 N 賽季起」(deck-builder「魔書的賽季標示」):只是資訊,不影響合法性提示
  const tag = document.getElementById("builder-season");
  tag.title = t("ui.season.help");
  tag.onclick = () => openRules("seasons");         // 查閱各賽季的範圍(deck-builder「魔書的賽季標示」)
  const season = deckSeason(B.deck.pages);
  tag.classList.toggle("hidden", season === null || !Number.isFinite(season));
  tag.textContent = season === null || !Number.isFinite(season) ? "" : t("ui.season.from", { n: season });
  const bar = document.getElementById("builder-validation");
  bar.innerHTML = "";
  const errors = validateDeckPages(B.deck.pages);
  if (errors.length === 0) {
    const ok = document.createElement("span");
    ok.className = "ok";
    ok.textContent = t("builder.valid");
    bar.appendChild(ok);
  } else {
    for (const e of errors) {
      const el = document.createElement("span");
      el.className = "err";
      el.textContent = t(e.key, e.params);
      bar.appendChild(el);
    }
  }
  // 組合的提醒(deck-builder「魔書組合的提醒」):伺服器以引擎判斷,不影響合法性;取得前不顯示
  const pages = B.deck.pages.map((c) => c || null);
  const warnKey = JSON.stringify(pages);
  if (DECK_WARN.key === warnKey) {
    for (const w of DECK_WARN.list) {
      const el = document.createElement("span");
      el.className = "warn";
      el.textContent = t(`builder.warn.${w.kind}`, { card: cname(w.card), page: w.page });
      bar.appendChild(el);
    }
  } else {
    requestDeckWarnings(pages, warnKey);
  }
  const mamodo = B.deck.pages.filter((c) => c && CARDS[c].type === "mamodo").length;
  const stat = document.createElement("span");
  stat.className = "stat";
  stat.textContent = t("builder.mamodo_count", { n: mamodo });
  bar.appendChild(stat);
}

function showIO(title, text, readonly, onConfirm) {
  const overlay = document.getElementById("io-overlay");
  document.getElementById("io-title").textContent = title;
  const ta = document.getElementById("io-text");
  ta.value = text;
  ta.readOnly = readonly;
  const actions = document.getElementById("io-actions");
  actions.innerHTML = "";
  if (readonly) {
    const copy = document.createElement("button");
    copy.textContent = t("ui.copy");
    copy.onclick = () => {
      navigator.clipboard.writeText(ta.value);
      copy.textContent = t("ui.copied");
    };
    actions.appendChild(copy);
  } else {
    const confirm = document.createElement("button");
    confirm.textContent = t("builder.confirm_import");
    confirm.onclick = () => {
      if (onConfirm(ta.value) !== false) overlay.classList.add("hidden");
    };
    actions.appendChild(confirm);
    ta.placeholder = t("builder.import_placeholder");
  }
  const close = document.createElement("button");
  close.textContent = t("ui.close");
  close.onclick = () => overlay.classList.add("hidden");
  actions.appendChild(close);
  overlay.classList.remove("hidden");
}

// ---------------------------------------------------------------- 設定頁

const SETUP_MODES = ["npc", "friend", "local"];
let friendMode = "create";

// 上次的選擇(localStorage gash-setup):{npc: {deck, opp, level}, friend: {deck, timer, mode}, local: {deck0, deck1}}
const SETUP_FIELDS = {
  "season-npc": ["npc", "season"], "season-friend": ["friend", "season"],
  "season-local": ["local", "season"], "season-tables": ["tables", "season"],
  "deck-npc": ["npc", "deck"], "deck-npc-opp": ["npc", "opp"], "npc-level": ["npc", "level"],
  "deck-friend": ["friend", "deck"], "timer-select": ["friend", "timer"],
  "deck-local-0": ["local", "deck0"], "deck-local-1": ["local", "deck1"],
  "deck-tables": ["tables", "deck"], "timer-tables": ["tables", "timer"],
};

function loadSetup() {
  try {
    const v = JSON.parse(localStorage.getItem("gash-setup"));
    return v && typeof v === "object" && !Array.isArray(v) ? v : {};
  } catch (_) {
    return {};
  }
}

function setupPref(mode) {
  const v = loadSetup()[mode];
  return v && typeof v === "object" ? v : {};
}

function rememberSetup(mode, key, value) {
  const all = loadSetup();
  all[mode] = { ...setupPref(mode), [key]: value };
  try { localStorage.setItem("gash-setup", JSON.stringify(all)); } catch (_) { /* 不可用時不記 */ }
}

// 選單重新產生後還原:記住的值是可選的選項才選,否則維持缺省;先還原賽季,牌組選單才知道哪些可選
function restoreSetup() {
  const fields = Object.entries(SETUP_FIELDS);
  const restore = (entries) => {
    for (const [id, [mode, key]] of entries) {
      const sel = document.getElementById(id);
      const value = setupPref(mode)[key];
      const opt = [...sel.options].find((o) => o.value === value);
      if (opt && !opt.disabled) sel.value = value;
    }
  };
  restore(fields.filter(([id]) => id.startsWith("season-")));
  applySeasonLimits();
  restore(fields.filter(([id]) => !id.startsWith("season-")));
}

function openSetup(mode, opts = {}) {
  for (const m of SETUP_MODES) {
    document.getElementById(`setup-${m}`).classList.toggle("hidden", m !== mode);
  }
  document.getElementById("setup-title").textContent = t(`ui.landing.${mode}`);
  if (mode === "friend") {
    const saved = setupPref("friend").mode;
    setFriendMode(opts.friendMode || (saved === "join" ? "join" : "create"), false);
  }
  show("setup");
}

function closeSetup() {
  history.replaceState(null, "", "/");   // 由加入連結進來時,避免重新整理又回到加入模式
  show("landing");
}

// 與朋友對戰:建立 / 加入切換,只改顯示,不清除已填的值;remember 為 false 時(加入連結)不記住
function setFriendMode(mode, remember = true) {
  friendMode = mode;
  for (const btn of document.querySelectorAll("#friend-mode button")) {
    const on = btn.dataset.mode === mode;
    btn.classList.toggle("active", on);
    btn.setAttribute("aria-pressed", String(on));
  }
  document.getElementById("friend-desc").textContent = t(`ui.landing.${mode}_desc`);
  document.getElementById("friend-timer-row").classList.toggle("hidden", mode !== "create");
  document.getElementById("friend-season-row").classList.toggle("hidden", mode !== "create");
  applySeasonLimits();
  document.getElementById("friend-code-row").classList.toggle("hidden", mode !== "join");
  document.getElementById("friend-submit").textContent = t(`ui.landing.${mode}`);
  if (remember) rememberSetup("friend", "mode", mode);
}

function submitFriend() {
  if (friendMode === "create") { createRoom(); return; }
  const code = document.getElementById("join-code").value.trim();
  if (code) joinRoom(code);
}

// ---------------------------------------------------------------- 牌桌(game-tables)

// 牌桌頁:列表每 5 秒更新(只在牌桌頁且頁面可見時);暱稱、牌組、開桌計時記在瀏覽器
const TABLES_REFRESH_MS = 5000;
const TABLE_TIMERS = [30, 60, 120];
let tablesTimer = null;
let tablesSeq = 0;
let TABLE_LIST = [];
let tableConfirm = null;     // 入座衝突時等待確認的桌號

function openTables() {
  hideTableConfirm();
  show("tables");
}

function renderTablesForm() {
  document.getElementById("tables-title").textContent = t("ui.landing.tables");
  document.getElementById("tables-back").textContent = t("ui.setup.back");
  document.getElementById("tables-back").onclick = () => show("landing");
  document.getElementById("name-tables-label").textContent = t("ui.name.self");
  document.getElementById("name-tables").placeholder = t("ui.name.placeholder");
  document.getElementById("deck-tables-label").textContent = t("ui.deck.select");
  document.getElementById("timer-tables-label").textContent = t("ui.tables.timer");
  const sel = document.getElementById("timer-tables");
  sel.innerHTML = "";
  for (const n of TABLE_TIMERS) {
    const opt = document.createElement("option");
    opt.value = String(n);
    opt.textContent = t("ui.timer.n", { n });
    sel.appendChild(opt);
  }
  sel.value = "60";
  document.getElementById("tables-confirm-join").textContent = t("ui.tables.join");
  document.getElementById("tables-confirm-cancel").textContent = t("ui.cancel");
  renderTablesGrid();
}

async function refreshTables() {
  const seq = ++tablesSeq;
  try {
    const body = await api("/api/tables");
    if (seq !== tablesSeq) return;
    TABLE_LIST = body.tables;
  } catch (_) { return; }   // 失敗:維持上一次的列表
  renderTablesGrid();
}

function syncTables() {
  clearInterval(tablesTimer);
  tablesTimer = null;
  const onTables = !document.getElementById("tables").classList.contains("hidden");
  if (!onTables || document.visibilityState === "hidden") return;
  refreshTables();
  tablesTimer = setInterval(refreshTables, TABLES_REFRESH_MS);
}

document.addEventListener("visibilitychange", syncTables);

function tableName(name, seat) {
  return name || t("ui.player", { n: seat + 1 });
}

function clockText(seconds) {
  const s = Math.max(0, seconds | 0);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function renderTablesGrid() {
  const grid = document.getElementById("tables-grid");
  grid.replaceChildren(...TABLE_LIST.map((tb) => {
    // 俯視的牌桌:上下兩個座位夾著橢圓桌面;桌面寫桌號、狀態與計時
    const card = document.createElement("div");
    card.className = `table-card ${tb.state}`;
    card.dataset.table = tb.number;
    card.dataset.state = tb.state;
    const seat = (index) => {
      const el = document.createElement("div");
      const name = tb.names[index];
      const taken = tb.state !== "empty" && (index === 0 || tb.state !== "waiting");
      el.className = `table-seat ${index ? "bottom" : "top"} ${taken ? "taken" : "free"}`;
      el.textContent = taken ? tableName(name, index) : t("ui.tables.free_seat");
      return el;
    };
    const felt = document.createElement("div");
    felt.className = "table-felt";
    const head = document.createElement("h3");
    head.textContent = t("ui.tables.number", { n: tb.number });
    const state = document.createElement("p");
    state.className = "table-state";
    state.textContent = t(`ui.tables.state.${tb.state}`);
    felt.append(head, state);
    const info = [];
    if (tb.timer_seconds) info.push(t("ui.tables.timer_short", { n: tb.timer_seconds }));   // 桌面空間小:短寫
    if (tb.season) info.push(t("ui.season.short", { n: tb.season }));
    if (tb.state === "waiting") info.push(t("ui.tables.waited", { time: clockText(tb.waiting_seconds) }));
    if (info.length) {
      const meta = document.createElement("p");
      meta.className = "table-info";
      meta.textContent = info.join(t("ui.sep.dot"));
      felt.appendChild(meta);
    }
    const btn = document.createElement("button");
    if (tb.state === "empty") {
      btn.className = "primary";
      btn.textContent = t("ui.tables.sit");
      btn.onclick = () => sitTable(tb.number, "empty");
    } else if (tb.state === "waiting") {
      btn.className = "primary";
      btn.textContent = t("ui.tables.join");
      btn.onclick = () => sitTable(tb.number, "waiting");
    } else {
      btn.textContent = t("ui.tables.spectate");
      btn.onclick = () => spectateTable(tb);
    }
    card.append(seat(0), felt, seat(1), btn);
    // 所選魔書超出開桌賽季(空桌)或該桌賽季(等待中)時不能入座
    const limit = tb.state === "empty" ? selectedSeason("season-tables") : tb.state === "waiting" ? tb.season : null;
    const deckSeasonNow = optionSeason(document.getElementById("deck-tables").selectedOptions[0]);
    if (limit && deckSeasonNow !== null && deckSeasonNow > limit) {
      btn.disabled = true;
      const note = document.createElement("p");
      note.className = "table-note";
      note.textContent = t("ui.tables.season_mismatch", { n: limit });
      card.appendChild(note);
    }
    return card;
  }));
}

function spectateTable(tb) {
  const params = new URLSearchParams(tb.spectate_url.split("?")[1] || "");
  enterSpectate(params.get("spectate"), params.get("token"));
}

async function sitTable(number, expect) {
  hideTableConfirm();
  const payload = { name: saveNick(document.getElementById("name-tables").value),
                    deck: deckPayload("deck-tables"), expect };
  if (expect === "empty") {
    payload.timer_seconds = Number(document.getElementById("timer-tables").value);
    payload.season = selectedSeason("season-tables");
  }
  try {
    const body = await api(`/api/tables/${number}/sit`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    });
    enterTableRoom(body, number, expect === "empty" ? 0 : 1);
  } catch (err) {
    if (err.code === "table.taken" && err.detail) {
      showTableConfirm(number, err.detail);            // 剛有人開桌:顯示實際設定,確認才對戰
    } else {
      toast(t("ui.error", { msg: err.message }));
    }
    refreshTables();
  }
}

function showTableConfirm(number, detail) {
  tableConfirm = number;
  const box = document.getElementById("tables-confirm");
  document.getElementById("tables-confirm-text").textContent = t("ui.tables.taken", {
    n: number, host: tableName(detail.host, 0), timer: t("ui.timer.n", { n: detail.timer_seconds }),
    season: t("ui.season.n", { n: detail.season }) });
  document.getElementById("tables-confirm-join").onclick = () => sitTable(number, "waiting");
  document.getElementById("tables-confirm-cancel").onclick = hideTableConfirm;
  box.classList.remove("hidden");
}

function hideTableConfirm() {
  tableConfirm = null;
  document.getElementById("tables-confirm").classList.add("hidden");
}

function enterTableRoom(body, number, viewer) {
  SESSION = { code: body.code, mode: "online", viewer, tokens: { me: body.player_token }, table: number };
  saveSession();
  history.replaceState(null, "", `/?room=${body.code}`);
  R = body.room;
  if (viewer === 0) {
    showWaiting(body);
  } else {
    resetLog();
    applyPayload(body);
    show("layout");
  }
  openWS();
}

async function leaveTableWaiting() {
  const { table, tokens } = SESSION;
  try {
    await api(`/api/tables/${table}/leave`, { method: "POST", headers: { "X-Player-Token": tokens.me } });
  } catch (_) { /* 已被空出:照樣離開 */ }
  try { localStorage.removeItem(`gash-room-${SESSION.code}`); } catch (_) { /* 忽略 */ }
  leaveRoom();
  openTables();
}

// 勝負原因點名敗方(頂欄、行動記錄、結算面板共用)
function endReasonText(winner, reason) {
  return t(`ui.reason.${reason}`, { player: pname(1 - winner) });
}

// 結算面板:每個房間在終局演出後自動跳出一次;關閉後由頂欄的「結算」重新開啟
let RESULT_SEEN = null;

function maybeShowResult() {
  if (!SESSION || !S || S.phase !== "game_over" || RESULT_SEEN === SESSION.code) return;
  if (document.getElementById("layout").classList.contains("hidden")) return;   // 已進入等待畫面等其他畫面
  showResult();
}

function showResult() {
  RESULT_SEEN = SESSION.code;
  showInfo("result", t("ui.result.title"), []);
  renderResultInfo();
  renderTopbar();
}

function renderResultInfo() {
  if (!S || S.phase !== "game_over") { closeInfo(); return; }
  const v = myViewer();
  const head = document.createElement("p");
  head.className = "result-head";
  head.textContent = v === 0 || v === 1 ? t(S.winner === v ? "ui.result.win" : "ui.result.lose")
    : t("ui.winner", { player: pname(S.winner) });
  if (v === 0 || v === 1) head.classList.add(S.winner === v ? "win" : "lose");
  const lines = [endReasonText(S.winner, S.end_reason), t("ui.result.turns", { n: S.turn_no })];
  if (R && R.npc && R.npc.deck) lines.push(t("ui.npc.deck_reveal", { deck: npcDeckName(R.npc.deck) }));
  const info = document.createElement("div");
  info.className = "result-info";
  for (const text of lines) {
    const line = document.createElement("p");
    line.textContent = text;
    info.appendChild(line);
  }
  for (const p of [0, 1]) {
    const ps = S.players[p];
    const line = document.createElement("p");
    line.className = "result-player";
    line.textContent = t("ui.result.player", { player: pname(p), pages: Math.max(0, ps.book_size - ps.pos),
      mamodo: ps.slots.length });
    info.appendChild(line);
  }
  const actions = document.createElement("div");
  actions.className = "result-actions";
  if (tableChoiceShown()) {
    actions.appendChild(tableChoiceEl());
  } else {
    const rematch = LAST_SETUP && LAST_SETUP.mode === SESSION.mode && (v === 0 || v === "all");
    if (rematch) actions.appendChild(resultButton(t(SESSION.mode === "npc" ? "ui.result.rematch" : "ui.result.again"),
      true, startRematch));
    actions.appendChild(resultButton(t("ui.result.home"), !rematch, leaveRoom));
  }
  document.getElementById("info-body").replaceChildren(head, info, actions);
}

function resultButton(label, primary, onclick) {
  const btn = document.createElement("button");
  btn.textContent = label;
  if (primary) btn.className = "primary";
  btn.onclick = onclick;
  return btn;
}

// 再戰 / 再來一場:離開目前的房間,以上一次的開局設定開新局(NPC 隨機牌組由伺服器重新抽選)
async function startRematch() {
  const setup = LAST_SETUP;
  closeInfo();
  wsWanted = false;
  if (ws) ws.close();
  if (setup.mode === "npc") await startNpcWith(setup);
  else await startLocalWith(setup);
}

// 牌桌對局結束後:對局雙方選擇再戰 / 離開
function tableChoiceShown() {
  return !!(R && R.table && SESSION && SESSION.table && (SESSION.viewer === 0 || SESSION.viewer === 1));
}

function tableChoiceEl() {
  const box = document.createElement("div");
  box.className = "table-choice";
  const me = SESSION.viewer;
  const choices = R.table.choices || {};
  const mine = choices[String(me)];
  const opp = choices[String(1 - me)];
  const status = document.createElement("span");
  status.className = "table-choice-status";
  const parts = [t("ui.tables.opp_status", { status: t(`ui.tables.choice.${opp || "pending"}`) })];
  if (R.table.choice_seconds_left !== null && R.table.choice_seconds_left !== undefined) {
    parts.push(t("ui.tables.seconds_left", { n: R.table.choice_seconds_left }));
  }
  status.textContent = parts.join(t("ui.sep.bar"));
  box.appendChild(status);
  if (mine === "rematch") {
    const wait = document.createElement("span");
    wait.className = "table-choice-wait";
    wait.textContent = t("ui.tables.rematch_waiting");
    box.appendChild(wait);
  }
  for (const choice of ["rematch", "leave"]) {
    if (mine === "rematch" && choice === "rematch") continue;
    const btn = document.createElement("button");
    btn.dataset.choice = choice;
    btn.className = choice === "rematch" ? "primary" : "";
    btn.textContent = t(`ui.tables.${choice}`);
    btn.onclick = () => chooseTable(choice);
    box.appendChild(btn);
  }
  return box;
}

async function chooseTable(choice) {
  const { table, tokens, code } = SESSION;
  try {
    await api(`/api/tables/${table}/choice`, {
      method: "POST", headers: { "Content-Type": "application/json", "X-Player-Token": tokens.me },
      body: JSON.stringify({ choice }),
    });
  } catch (err) {
    toast(t("ui.error", { msg: err.message }));
    return;
  }
  if (choice === "leave") {
    try { localStorage.removeItem(`gash-room-${code}`); } catch (_) { /* 忽略 */ }
    leaveRoom();
    openTables();
  }
}

// 伺服器在同一桌開了新房間(雙方再戰,或對方離開後自己成為開桌者):改連新房間
function moveToTableRoom(msg) {
  wsWanted = false;
  if (ws) ws.close();
  if (SESSION.viewer === "spectator") {
    enterSpectate(msg.code, msg.spectator_token);
    return;
  }
  try { localStorage.removeItem(`gash-room-${SESSION.code}`); } catch (_) { /* 忽略 */ }
  SESSION = { code: msg.code, mode: "online", viewer: msg.seat, tokens: { me: msg.token }, table: msg.table };
  saveSession();
  history.replaceState(null, "", `/?room=${msg.code}`);
  resumeRoom(msg.code);
}

// ---------------------------------------------------------------- 對戰中人數(首頁)

// 只在首頁且頁面可見時更新:進入首頁、回到頁面時立即抓取,之後每 30 秒一次
const ONLINE_REFRESH_MS = 30000;
let onlineTimer = null;
let onlineSeq = 0;      // 請求交錯時只採用最後一次發出的結果

async function refreshOnline() {
  const seq = ++onlineSeq;
  let count = null;
  try {
    const res = await fetch("/api/online");
    if (res.ok) count = (await res.json()).count;
  } catch (_) { /* 失敗:不顯示 */ }
  if (seq !== onlineSeq) return;
  const ok = Number.isInteger(count) && count >= 0;
  const el = document.getElementById("landing-online");
  el.textContent = !ok ? "" : count > 0 ? t("ui.online.count", { n: count }) : t("ui.online.none");
  el.classList.toggle("hidden", !ok);   // 失敗時不留著舊值,也不當成 0
  el.classList.toggle("none", count === 0);
}

function syncOnline() {
  clearInterval(onlineTimer);
  onlineTimer = null;
  const onLanding = !document.getElementById("landing").classList.contains("hidden");
  if (!onLanding || document.visibilityState === "hidden") return;
  refreshOnline();
  onlineTimer = setInterval(refreshOnline, ONLINE_REFRESH_MS);
}

document.addEventListener("visibilitychange", syncOnline);

// ---------------------------------------------------------------- 入口頁渲染與啟動

function renderLanding() {
  document.getElementById("landing-title").setAttribute("aria-label", t("app.title"));
  const entries = {
    tutorial: () => startTutorial(),
    npc: () => openSetup("npc"),
    tables: () => openTables(),
    friend: () => openSetup("friend"),
    local: () => openSetup("local"),
    builder: () => {
      history.replaceState(null, "", "/?builder=1");
      showBuilder();
    },
    rules: () => openRules(),
    feedback: () => openFeedback(),
  };
  for (const [key, onclick] of Object.entries(entries)) {
    const entry = document.getElementById(`entry-${key}`);
    entry.querySelector(".entry-title").textContent = t(`ui.landing.${key}`);
    entry.querySelector(".entry-desc").textContent = t(`ui.landing.${key}_desc`);
    entry.onclick = onclick;
  }
  // 教學入口:未完成時醒目提示(發光、「第一次玩?」標籤),完成後改為一般樣式加「已完成」
  const tutorialEntry = document.getElementById("entry-tutorial");
  const done = tutorialDone();
  tutorialEntry.classList.toggle("done", done);
  tutorialEntry.classList.toggle("todo", !done);
  tutorialEntry.querySelector(".entry-badge").textContent = t(done ? "tutorial.done_badge" : "tutorial.todo_badge");
  document.getElementById("disclaimer-fan").textContent = t("ui.landing.disclaimer_fan");
  document.getElementById("disclaimer-rights").textContent = t("ui.landing.disclaimer_rights", { feedback: t("ui.landing.feedback") });
  document.getElementById("landing-version").textContent = META.version ? t("ui.version", { v: META.version }) : "";
  const releaseOpen = document.getElementById("release-open");
  releaseOpen.textContent = t("ui.release.open");
  releaseOpen.classList.toggle("hidden", !RELEASES);
  releaseOpen.onclick = showReleaseHistory;

  // 設定頁
  document.getElementById("setup-back").textContent = t("ui.setup.back");
  document.getElementById("setup-back").onclick = closeSetup;
  document.getElementById("npc-start").textContent = t("ui.landing.go");
  document.getElementById("npc-start").onclick = startNpc;
  document.getElementById("local-start").textContent = t("ui.landing.go");
  document.getElementById("local-start").onclick = startLocal;
  document.getElementById("friend-submit").onclick = submitFriend;
  for (const btn of document.querySelectorAll("#friend-mode button")) {
    btn.textContent = t(`ui.landing.${btn.dataset.mode}`);
    btn.onclick = () => setFriendMode(btn.dataset.mode);
  }
  setFriendMode(friendMode, false);

  document.getElementById("npc-level-label").textContent = t("ui.npc.level");
  const levelSel = document.getElementById("npc-level");
  levelSel.innerHTML = "";
  for (const level of ["normal", "dummy"]) {          // 缺省:一般
    const opt = document.createElement("option");
    opt.value = level;
    opt.textContent = t(`ui.npc.level.${level}`);
    levelSel.appendChild(opt);
  }

  document.getElementById("timer-label").textContent = t("ui.landing.timer");
  const sel = document.getElementById("timer-select");
  sel.innerHTML = "";
  for (const [value, label] of [["", t("ui.timer.off")],
      ["30", t("ui.timer.n", { n: 30 })], ["60", t("ui.timer.n", { n: 60 })],
      ["120", t("ui.timer.n", { n: 120 })]]) {
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent = label;
    sel.appendChild(opt);
  }
  document.getElementById("join-code-label").textContent = t("ui.landing.room_code");

  // 暱稱欄位(標籤/placeholder/預填上次;本機測試的兩個暱稱不預填)
  document.getElementById("name-local-0-label").textContent = t("ui.name.p1");
  document.getElementById("name-local-1-label").textContent = t("ui.name.p2");
  document.getElementById("name-friend-label").textContent = t("ui.name.self");
  document.getElementById("name-npc-label").textContent = t("ui.name.self");
  for (const id of ["name-local-0", "name-local-1", "name-npc", "name-friend"]) {
    document.getElementById(id).placeholder = t("ui.name.placeholder");
  }
  for (const id of ["name-npc", "name-friend", "name-tables"]) {
    document.getElementById(id).value = loadNick();
  }

  // 牌組選單(本機×2 / NPC / 與朋友對戰)
  document.getElementById("deck-local-0-label").textContent = t("ui.deck.p1");
  document.getElementById("deck-local-1-label").textContent = t("ui.deck.p2");
  document.getElementById("deck-friend-label").textContent = t("ui.deck.select");
  document.getElementById("deck-npc-label").textContent = t("ui.deck.select");
  document.getElementById("deck-npc-opp-label").textContent = t("ui.deck.npc");
  for (const id of DECK_SELECTS) deckOptions(document.getElementById(id));
  for (const id of ["season-npc", "season-friend", "season-local", "season-tables"]) renderSeasonSelect(id);
  renderTablesForm();
  const npcDeck = document.getElementById("deck-npc-opp");
  const random = document.createElement("option");      // 缺省:隨機
  random.value = NPC_RANDOM_DECK;
  random.textContent = t("ui.deck.random");
  npcDeck.prepend(random);
  npcDeck.value = NPC_RANDOM_DECK;

  // 上次的選擇:變更時就記住(先去構築器再回來也保留),重新產生選單後還原
  for (const [id, [mode, key]] of Object.entries(SETUP_FIELDS)) {
    const field = document.getElementById(id);
    field.onchange = () => {
      rememberSetup(mode, key, field.value);
      if (id.startsWith("season-")) applySeasonLimits();
      if (id === "season-tables" || id === "deck-tables") renderTablesGrid();
    };
  }
  restoreSetup();

  document.getElementById("share-join-label").textContent = t("ui.share.join");
  document.getElementById("share-spec-label").textContent = t("ui.share.spectate");
  for (const btn of document.querySelectorAll("[data-copy]")) {
    btn.textContent = t("ui.copy");
    btn.onclick = () => {
      navigator.clipboard.writeText(document.getElementById(btn.dataset.copy).value);
      btn.textContent = t("ui.copied");
      setTimeout(() => { btn.textContent = t("ui.copy"); }, 1500);
    };
  }
  document.getElementById("leave-room").onclick = () => (isTutorial() ? leaveTutorial() : leaveRoom());
  document.getElementById("forfeit").onclick = () => showDialog(t("ui.forfeit.confirm"), [
    { label: t("ui.forfeit"), onpick: () => roomAction("forfeit") },
    { label: t("ui.cancel"), onpick: () => {} },
  ]);
  const title = document.getElementById("title");
  title.onclick = goHome;
  title.onkeydown = (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); goHome(); } };
  renderAssetsHint();
}

// 卡圖未安裝/不完整的非阻斷提示(不擋任何流程,缺圖卡面以卡背佔位)
function renderAssetsHint() {
  const el = document.getElementById("assets-hint");
  const a = META.assets;
  if (!a) { el.classList.add("hidden"); return; }
  if (!a.installed || a.count === 0) {
    el.textContent = t("ui.assets.missing", { dir: a.install_dir });
  } else if (a.count < a.expected) {
    el.textContent = t("ui.assets.partial", { count: a.count, expected: a.expected });
  } else {
    el.classList.add("hidden");
    return;
  }
  el.classList.remove("hidden");
}

// 構築器複製起手用:按需抓某預組的 32 頁(避免探索清單背全部 pages)
async function fetchPresetPages(id) {
  try {
    const d = await fetch(`/data/decks/${encodeURIComponent(id)}.json`).then((r) => r.json());
    return Array.isArray(d.pages) ? [...d.pages] : Array(32).fill(null);
  } catch (_) {
    return Array(32).fill(null);
  }
}

async function fetchJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: ${res.status}`);
  return res.json();
}

// 目前語言的字典與卡片文字;載入失敗時退回中文,不讓頁面空白
async function loadLanguage() {
  LANGS = await fetchJson("/static/i18n/languages.json").catch(() => LANGS);
  LANG = detectLang();
  const files = (lang) => Promise.all([fetchJson(`/static/i18n/${lang}.json`), fetchJson(`/data/cards.${lang}.json`)]);
  try {
    [DICT, TEXT] = await files(LANG);
  } catch (_) {
    LANG = FALLBACK_LANG;
    [DICT, TEXT] = await files(LANG);
  }
  TEXT_NAMES = TEXT._names || {};
  TEXT = Object.fromEntries(Object.entries(TEXT).filter(([k]) => !k.startsWith("_")));
  RULES = await fetchJson(`/static/i18n/rules.${LANG}.json`)
    .catch(() => fetchJson(`/static/i18n/rules.${FALLBACK_LANG}.json`)).catch(() => null);
  const releases = await fetchJson(`/static/i18n/releases.${LANG}.json`)
    .catch(() => fetchJson(`/static/i18n/releases.${FALLBACK_LANG}.json`)).catch(() => null);
  RELEASES = releases && Array.isArray(releases.releases) && releases.releases.length ? releases.releases : null;
  document.documentElement.lang = LANG;   // 日文以 :lang(ja) 換日文字型
}

// ---------------------------------------------------------------- 維護公告
// 伺服器上的公告檔(GET /api/announcement):載入時與每 2 分鐘查詢,對局中的玩家也看得到;
// 關閉的公告 id 記在瀏覽器,同一則不再顯示,新的 id 再顯示
const ANN_KEY = "gash-announcement-dismissed";
const ANN_POLL_MS = 120000;
let ANNOUNCEMENT = null;

async function refreshAnnouncement() {
  try {
    const r = await fetch("/api/announcement");
    if (!r.ok) return;                                // 查詢失敗:維持目前顯示
    ANNOUNCEMENT = (await r.json()).announcement;
  } catch (_) { return; }
  renderAnnouncement();
}

function renderAnnouncement() {
  const el = document.getElementById("announcement");
  const a = ANNOUNCEMENT;
  let dismissed = null;
  try { dismissed = localStorage.getItem(ANN_KEY); } catch (_) { /* 無法讀取:視為沒關閉過 */ }
  const msg = a && (a.message[LANG] || a.message["zh-TW"] || Object.values(a.message)[0]);
  const visible = !!(a && msg && a.id !== dismissed);
  el.classList.toggle("hidden", !visible);
  if (!visible) return;
  el.querySelector(".ann-text").textContent = msg;   // 純文字
  const close = el.querySelector(".ann-close");
  close.textContent = "×";
  close.title = close.ariaLabel = t("ui.close");
  close.onclick = () => {
    try { localStorage.setItem(ANN_KEY, a.id); } catch (_) { /* 只在本次隱藏 */ }
    el.classList.add("hidden");
  };
}

async function boot() {
  let presets;
  [, CARDS, presets, META] = await Promise.all([
    loadLanguage(),
    fetch("/data/cards.json").then((r) => r.json()).then((list) =>
      Object.fromEntries(list.map((c) => [c.number, c]))),
    fetch("/api/decks").then((r) => r.json()).then((d) => d.decks).catch(() => []),
    fetch("/api/meta").then((r) => r.json()).catch(() => META),
    fetch("/data/seasons.json").then((r) => r.json())
      .then((d) => { SEASONS = d; }).catch(() => {}),
    fetch("/data/pending_cards.json").then((r) => r.json())
      .then((d) => { PENDING = new Set(d.cards || []); }).catch(() => {}),
    fetch("/static/pool-filters.json").then((r) => r.json())
      .then((d) => { FILTER_CFG = d; }).catch(() => {}),
  ]);
  PRESETS = presets && presets.length ? presets : [{ id: DEFAULT_PRESET, name: DEFAULT_PRESET }];
  applyMotionClass();
  renderLanding();
  renderTopbar();
  refreshAnnouncement();
  setInterval(refreshAnnouncement, ANN_POLL_MS);

  const params = new URLSearchParams(location.search);
  if (params.has("join")) {
    // 開與朋友對戰的加入模式並預填房號,讓加入者先選暱稱與牌組再加入
    document.getElementById("join-code").value = params.get("join").toUpperCase();
    openSetup("friend", { friendMode: "join" });
  } else if (params.has("spectate")) {
    enterSpectate(params.get("spectate"), params.get("token") || "");
  } else if (params.has("room")) {
    await resumeRoom(params.get("room"));
  } else if (params.has("builder")) {
    showBuilder();
  } else {
    show("landing");
  }
}

boot();
