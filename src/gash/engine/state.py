"""遊戲狀態資料模型。

魔書頁面模型:pos = 目前翻開對頁的第一頁(1-based)。
- 準備階段後 pos=2(翻開第 2、3 頁);翻 1 張(1 對頁)= pos+2。
- pos=32 時只剩最後一頁;pos>32 = 魔書耗盡(敗北條件)。
- 已離開魔書的卡(魔物/搭檔放到場上)記錄於 consumed_pages;戰術/事件卡使用後仍留在魔書中。
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Callable, Literal, NamedTuple, TypedDict

from .cards import CardDef

BOOK_SIZE = 32
MAX_FIELD_MAMODO = 3

# --- 階段 ---
SETUP = "setup"
START = "start"
BATTLE = "battle"
END = "end"            # 結束階段(含停下等待的決策:效果排序、石版魔物回復、魔物消失處理的選頁等)
GAME_OVER = "game_over"

# --- 戰鬥子步驟 ---
BATTLE_IN = "battle_in"        # 戰鬥開始確認中(等待非回合玩家回應)
STEP_DEFENSE = "defense"       # 等待防禦宣告
STEP_EFFECTS = "effects"       # 戰鬥中效果輪流

# --- 禁止旗標 ---
NO_SPELLS = "no_spells"                    # 不能使用戰術卡
NO_PARTNER_EFFECTS = "no_partner_effects"  # 搭檔卡效果失效
NO_PROTECT = "no_protect"                  # 不能保護(魔書與魔物的傷害,戰鬥時效)
NO_DEFENSE = "no_defense"                  # 不能防禦(戰鬥時效)
NO_ATTACK_SPELL = "no_attack_spell"        # 不能使用戰術卡攻擊(P-014)
NO_MAMODO_EFFECTS = "no_mamodo_effects"    # 魔物卡效果失效(E-025)
MAMODO_LOCKED = "mamodo_locked"            # 指定魔物:禁其效果(target_slot)與其名稱的戰術(data["mamodo"])(E-024)
EFFECTS_LOCKED = "effects_locked"          # 指定魔物:禁其魔物效果與它身上搭檔的效果,不禁戰術(target_slot)(Ex-071)
NO_MP_GAIN = "no_mp_gain"                  # MP 不能增加(翻頁、效果都算)(P-044)
MAMODO_EFFECTS_LOCKED = "mamodo_effects_locked"   # 指定魔物:只禁其「魔物の効果」(target_slot)(M-081)
PARTNER_LOCKED = "partner_locked"          # 指定魔物身上「那一張」搭檔(data["card"])的效果(Ex-054)
FIELD_LOCKED = "field_locked"              # 獨立卡區的那一張卡(data["field_uid"])的效果(Ex-054)
ATTACK_ONCE = "attack_once"                # 本回合最多攻擊 1 次(M-093;「攻撃」不是 E-045 的三種限制)
NO_PARTNER_ATTACH = "no_partner_attach"    # 指定魔物(target_slot)不能被裝上搭檔卡(E-055;「つけられない」不是三種限制之一)
NO_STONE_TABLET_EFFECTS = "no_stone_tablet_effects"   # 禁石版魔物的「魔物の効果」(依當下的最上層判斷)(Ex-049)
NO_EFFECTS_AND_SPELLS = "no_effects_and_spells"  # 不能使用魔物效果與戰術(S-075,整個玩家)
NO_ATTACK = "no_attack"                    # 不能攻擊(戰術與魔物效果攻擊,E-039;不屬於可移除的分類)
ONLY_MAMODO = "only_mamodo"                # 選定魔物(target_slot)以外:禁效果與保護,禁其名稱的戰術(E-043)
PROTECT_ONLY = "protect_only"              # 只能以選定魔物(target_slot)保護(P-026)
NO_EVENTS = "no_events"                    # 不能使用事件卡(P-042;不屬於可移除的分類)
NO_DEFENSE_SPELL_SLOT = "no_defense_spell_slot"  # 不能使用選定魔物名稱(data["mamodo"])的防禦戰術(P-043)
NO_PROTECT_SLOT = "no_protect_slot"        # 選定魔物(target_slot)不能保護(P-043)
NO_NAMED_SPELLS = "no_named_spells"        # 不能使用「data["mamodo"]」の術(PR-009)
NO_DISCARD_COST_EFFECTS = "no_discard_cost_effects"  # 不能使用「このカードを捨て札にする→」的效果(S-144)
PARTNER_NO_DISCARD = "partner_no_discard"  # 場上的搭檔不會被棄掉、也不能棄掉搭檔(M-107;魔物入墓時照樣一起棄)

# --- modifier 時效 ---
DUR_BATTLE = "battle"                    # 本場戰鬥中
DUR_TURN = "turn"                        # 本回合(至結束階段完畢)
DUR_UNTIL_END_NEXT_TURN = "until_end_next_turn"  # 至下回合結束階段
DUR_NEXT_TURN = "next_turn"              # 僅下一回合中生效(E-001)
DUR_UNTIL_END_OWN_NEXT_TURN = "until_end_own_next_turn"  # 至建立者的下一個回合結束階段(S-075)
DUR_GAME = "game"                        # 本場遊戲中(M-064);綁定魔物時隨該魔物離場失效


@dataclass
class Modifier:
    """持續效果。kind: power / damage_delta / damage_double / restriction / no_damage / spell_cost_zero"""
    kind: str
    source: str                 # 來源卡號
    owner: int                  # 建立者
    duration: str
    created_turn: int
    target_player: int | None = None   # 效果作用對象玩家(restriction: 被限制者)
    target_slot: int | None = None     # 作用的魔物槽 uid
    amount: int = 0
    flag: str | None = None            # restriction 旗標名
    data: dict[str, Any] = field(default_factory=dict)
    use_id: int | None = None          # 效果編號(game-engine「效果編號」):同一次使用產生的紀錄相同

    def active(self, turn_no: int) -> bool:
        if self.duration == DUR_NEXT_TURN:
            return turn_no == self.created_turn + 1
        return True


@dataclass
class Standby:
    """待命效果:於指定觸發時機自動解決。kind 由效果 handler 與引擎共同約定。"""
    kind: str                   # 例: attack_undefendable / no_defense_next_battle / start_phase_effect ...
    source: str
    owner: int
    created_turn: int
    data: dict[str, Any] = field(default_factory=dict)
    use_id: int | None = None   # 效果編號(game-engine「效果編號」)


@dataclass
class PartnerCard:
    """裝在魔物上的搭檔卡。owner 為搭檔的持有者(M-058 借來的對手的搭檔);None 為魔物槽的玩家。"""
    card: str
    owner: int | None = None


@dataclass(init=False)
class MamodoSlot:
    uid: int
    stack: list[str]            # 疊放的魔物卡號,最上層生效
    injured: bool = False
    petrified: bool = False      # 石版状態(規則書第 33 頁);與 injured 互斥
    partners: list[PartnerCard] = field(default_factory=list)   # 裝上的搭檔,依裝上的順序(M-131 可裝 2 張)
    column: int | None = None   # 場上欄位(0–2,由左至右);只表示位置,不影響規則

    def __init__(self, uid: int, stack: list[str], injured: bool = False, petrified: bool = False,
                 partners: list[PartnerCard] | None = None, column: int | None = None,
                 partner: str | None = None, partner_owner: int | None = None):
        self.uid = uid
        self.stack = stack
        self.injured = injured
        self.petrified = petrified
        self.partners = list(partners) if partners else []
        if partner is not None:
            self.partners = [PartnerCard(partner, partner_owner)]
        self.column = column

    @property
    def top(self) -> str:
        return self.stack[-1]

    @property
    def partner_cards(self) -> list[str]:
        return [p.card for p in self.partners]

    def partner_of(self, card: str | None) -> PartnerCard | None:
        return next((p for p in self.partners if p.card == card), None) if card else None

    # ---- 測試相容:只有 1 張搭檔時的舊寫法。src/ 不得使用(tests/test_partner_list.py 掃描)。
    @property
    def partner(self) -> str | None:
        return self.partners[0].card if self.partners else None

    @partner.setter
    def partner(self, card: str | None) -> None:
        self.partners = [PartnerCard(card)] if card else []

    @property
    def partner_owner(self) -> int | None:
        return self.partners[0].owner if self.partners else None

    @partner_owner.setter
    def partner_owner(self, owner: int | None) -> None:
        if self.partners:
            self.partners[0].owner = owner


@dataclass
class FieldCard:
    """獨立卡區的卡:不裝在魔物上的場上卡片(MJ12;之後的獨立バルカン)。uid 與魔物槽共用序號。"""
    uid: int
    card: str


def active_slots(slots: list["MamodoSlot"]) -> list["MamodoSlot"]:
    """效果計算魔物數量時算入的魔物:石版状態的不算(規則書第 33 頁「カードの効果などで、魔物の数を数えるときは、
    石版状態の魔物の数は数えません」)。場上上限、有沒有魔物等場上判斷仍用全部的魔物槽。"""
    return [s for s in slots if not s.petrified]


def slot_columns(slots: list["MamodoSlot"]) -> dict[int, int]:
    """各魔物槽的欄位(uid → 欄位)。沒有欄位的魔物槽(測試或金手指直接建立)依清單順序補最左邊的空欄。"""
    out = {s.uid: s.column for s in slots if s.column is not None}
    for s in slots:
        if s.column is None:
            out[s.uid] = min(c for c in range(len(slots) + 1) if c not in out.values())
    return out


def free_column(slots: list["MamodoSlot"]) -> int:
    """最左邊的空欄。"""
    used = set(slot_columns(slots).values())
    return min(c for c in range(len(slots) + 1) if c not in used)


def place_slot(slots: list["MamodoSlot"], slot: "MamodoSlot") -> "MamodoSlot":
    """魔物登場:放在最左邊的空欄;其他魔物的欄位不變。"""
    slot.column = free_column(slots)
    slots.append(slot)
    return slot


@dataclass
class PlayerState:
    book: list[str]                            # 32 頁卡號(效果可換頁/回書,故為可變)
    pos: int = 1                               # 目前對頁的第一頁
    mp: int = 0
    slots: list[MamodoSlot] = field(default_factory=list)
    field_cards: list[FieldCard] = field(default_factory=list)   # 獨立卡區,依出場順序(game-engine「獨立卡區與 MJ12」)
    discard: list[str] = field(default_factory=list)
    consumed_pages: set[int] = field(default_factory=set)   # 已離開魔書的頁(1-based)
    spell_page_uses: dict[int, int] = field(default_factory=dict)  # 本回合各戰術卡頁已使用次數
    events_used_this_turn: int = 0             # 本回合已使用的事件卡張數(上限見 engine.event_limit)
    used_abilities: set[str] = field(default_factory=set)   # 本回合已用啟動效果 key
    used_nonbattle_pages: set[int] = field(default_factory=set)  # 本回合已用的非戰鬥戰術所在頁(以頁計,同名的另一頁仍可用)
    attacked_spell_pages: set[int] = field(default_factory=set)  # 本回合以攻擊宣告過的戰術頁(攻擊每回合 1 次,PR-026)
    used_per_game: set[str] = field(default_factory=set)    # 一場遊戲限一次
    discarded_this_turn: list[str] = field(default_factory=list)  # 本回合入墓的卡(E-022)
    page_effect_used: bool = False        # 本回合已用「翻自己魔書」的效果(P-010 / E-005)
    page_back_effect_used: bool = False   # 本回合已用「回翻自己魔書」的效果(P-018 / E-005)
    page_effect_limited: bool = False     # 本回合受 P-010「合計1回」限制:之後的翻自己魔書效果不發生
    page_back_effect_limited: bool = False  # 本回合受 P-018「合計1回」限制
    # 用過「減少對手 MP」效果的回合(E-018 直前回合限制);只保留本回合與前一回合
    opp_mp_reduced_turns: set[int] = field(default_factory=set)
    # 本回合被對手的效果實際減少的 MP 總量(E-028 / E-035)、本回合開始階段增加的 MP(P-035);回合結束歸零
    mp_reduced_by_opponent: int = 0
    attacks_this_turn: int = 0             # 本回合開始過的自己攻擊的戰鬥數(M-093)
    # 各回合開始過攻擊的自己魔物槽 UID(M-088「直前の自分のターンに…この魔物で攻撃」);只保留近三回合
    attacked_slots_by_turn: dict[int, list[int]] = field(default_factory=dict)
    # 自己的魔物宣告過指令以外戰術的回合(Ex-082;之後被無效也算);只保留本回合與前一回合
    noncommand_spell_turns: set[int] = field(default_factory=set)
    book_damage_this_turn: int = 0         # 本回合自己魔書實際受到的傷害合計(Ex-076)
    pages_turned_by_opponent: int = 0   # 本回合被對手傷害以外的效果實際翻過的張數(M-084)
    start_phase_mp_total: int = 0   # 本回合開始階段增加的 MP 合計(翻頁與效果;M-076、P-035)
    # 本回合自己對對手魔書或對手魔物實際造成過傷害(E-041);回合結束歸零
    dealt_damage_this_turn: bool = False
    # 各回合宣告過的戰術屬性(Ex-043「直前のターンに…『雷』属性の術を使っていれば」);只保留本回合與前一回合
    # 清單(可重複):E-052 把被無效的使用當作沒用過時只移除一筆
    spell_attrs_by_turn: dict[int, list[str]] = field(default_factory=dict)
    spell_names_by_turn: dict[int, list[str]] = field(default_factory=dict)  # 宣告過的戰術卡名(S-129 / S-146)
    battle_phase_mp_lost: dict[int, int] = field(default_factory=dict)      # 各回合戰鬥階段中減少的 MP(Ex-101)
    # 這回合被對手無效的自己的效果的使用紀錄(game-engine「被無效的效果」;E-052);回合結束清空
    negated_this_turn: list[dict] = field(default_factory=list)
    # 最近一次自己的行動以效果使自己增加的 MP 與當時的 action_seq(Ex-025「直後」);ジャマー還原時一併還原
    last_effect_mp_gain: dict | None = None

    def open_pages(self) -> list[int]:
        """目前翻開、且卡片仍在魔書中的頁碼。"""
        pages = [p for p in (self.pos, self.pos + 1) if 1 <= p <= BOOK_SIZE]
        return [p for p in pages if p not in self.consumed_pages]

    def card_at(self, page: int) -> str:
        return self.book[page - 1]

    def pages_remaining(self) -> int:
        return max(0, BOOK_SIZE + 1 - self.pos - (1 if self.pos <= BOOK_SIZE else 0))

    def book_exhausted(self) -> bool:
        return self.pos > BOOK_SIZE


@dataclass
class BattleState:
    attacker: int
    step: str                            # STEP_DEFENSE / STEP_EFFECTS
    attack_page: int | None              # 魔物效果攻擊(M-027)時為 None
    attack_spell: str | None             # 魔物效果攻擊時為 None
    attack_slot: int                     # 使用戰術(或魔物效果攻擊)的魔物槽 uid
    attack_negated: bool = False
    attack_undefendable: bool = False
    defense_page: int | None = None
    defense_spell: str | None = None
    defense_slot: int | None = None
    defense_declared: bool = False       # 已做出防禦/不防禦決定
    defense_negated: bool = False
    effect_passes: int = 0
    data: dict[str, Any] = field(default_factory=dict)   # 效果掛載的戰鬥內旗標

    @property
    def defender(self) -> int:
        return 1 - self.attacker


@dataclass
class PendingChoice:
    """引擎等待玩家決策。kind: protect / choose_target / reflip / resolve_order ..."""
    kind: str
    player: int
    options: list[dict]
    source: str | None = None
    data: dict[str, Any] = field(default_factory=dict)      # 私有:續體等內部資料,不送出
    info: dict[str, Any] = field(default_factory=dict)      # 公開的決策脈絡(如目前擲幣結果),對所有視角可見


class DamageItem(TypedDict, total=False):
    """一份待處理的傷害(DamageContext.items 的一項)。"""
    kind: Literal["book", "slot"]   # 對魔書或對魔物
    player: int                     # 受方(魔書或魔物的持有者)
    slot_uid: int                   # kind == "slot":受傷害的魔物
    amount: int                     # 魔書:傷害量(每 1 點翻 1 張);魔物:受傷與傷害量無關,固定 1
    step: int                       # 效果文指定先後時的分段(S-168「この順で」),只在同一段內由受方決定順序;省略為 0
    no_protect: bool                # 引擎寫入:受方已選擇不保護,不再詢問


class DamageContext(TypedDict, total=False):
    """一次傷害流程的上下文(engine._start_damage 開始)。

    傷害可能停下來等保護、受傷順序等決定(PendingChoice.data["ctx"] 帶著同一個 dict),
    所以處理進度與處理完之後要做什麼都記在這裡,跨過多次 submit 傳下去。
    處理完由 engine._finish_damage 依 cause 分流。
    """
    cause: Literal["battle_attack", "battle_counter", "battle_effect", "effect"]
    # battle_attack:攻擊傷害。只有它會觸發 on_damage / on_protected / on_defense_damaged、保護者棄掉等
    # battle_counter:【カウンター】的反擊傷害。M-031 等免疫與攻擊一樣看合計魔力
    # battle_effect:戰鬥中由戰術效果造成的其他傷害(S-185 / S-191),不觸發攻擊專屬的效果
    #   以上三種處理完都走 _finish_battle_damage,最後 _end_battle 結束戰鬥
    # effect:戰鬥以外(或與戰鬥流程無關)的效果傷害,處理完呼叫 after 指定的回呼
    source: str | None              # 造成傷害的卡號(戰術、魔物、事件等)
    source_player: int              # 造成傷害的玩家(使用 source 的人)
    amount: int                     # 傷害量(給 on_defense_damaged 等效果參考;每一項實際的量在 DamageItem.amount)
    after: str                      # 只用於 cause == "effect":處理完要呼叫的回呼,為 reg.CHOICE_RESOLVERS 的鍵名
    #   (與玩家選擇後的 resolver 同一張表、同一個介面,value 帶 None,data 帶這個 ctx);
    #   目前只有 "effect_tree_resume":效果樹在傷害後還有節點時,依 tree_cont 續行。省略時處理完就結束
    tree_cont: dict                 # 搭配 after="effect_tree_resume":效果樹的續行資料(停在哪個節點、綁定的值;tree.CONT_KEY)
    # 以下由引擎寫入
    items: list[DamageItem]         # 尚未處理的傷害,_process_damage 逐項取出
    dealt: bool                     # 至少一項實際造成了傷害(沒被免疫擋下、沒被無效)
    protected: bool                 # 被保護過(S-112「この術のダメージを『かばわれた』とき」)


@dataclass
class GameState:
    players: list[PlayerState]
    turn_player: int = 0
    turn_no: int = 1
    phase: str = SETUP
    action_player: int | None = None      # 戰鬥階段中目前可行動者
    consecutive_passes: int = 0
    battle_in: dict | None = None         # 戰鬥開始確認中 {page, slot, attacker}
    # 被插入行動打斷的攻擊宣告 {attacker, page, mamodo_attack, slot, turn_no}(宣告時已公開;有效範圍見 engine.interrupted_attack)
    interrupted_attack: dict | None = None
    battle: BattleState | None = None
    pending: PendingChoice | None = None
    modifiers: list[Modifier] = field(default_factory=list)
    standby: list[Standby] = field(default_factory=list)
    battle_phase_acted: bool = False      # 本回合戰鬥階段中已有行動(PR-005「バトルフェイズの一番最初」)
    action_seq: int = 0                   # 已處理的行動(非 choose 的指令)數;「直後」的判斷用(Ex-025)
    # 效果編號(game-engine「效果編號」):每次從頭解決效果配發一個;解決期間產生的持續效果與待命記在 use_id
    use_seq: int = 0
    current_use: int | None = None
    winner: int | None = None
    end_reason: str | None = None
    _uid_seq: int = 0

    def next_uid(self) -> int:
        self._uid_seq += 1
        return self._uid_seq

    def slot_by_uid(self, player: int, uid: int) -> MamodoSlot | None:
        for s in self.players[player].slots:
            if s.uid == uid:
                return s
        return None

    def field_card_by_uid(self, player: int, uid) -> FieldCard | None:
        return next((f for f in self.players[player].field_cards if f.uid == uid), None)

    def find_mamodo(self, player: int, name: str) -> MamodoSlot | None:
        """以魔物名(英文 related_mamodo 名)找自己場上的魔物槽。"""
        from .cards import card_db
        db = card_db()
        for s in self.players[player].slots:
            if db[s.top].related_mamodo == name:
                return s
        return None


MAX_TRIGGER_DEPTH = 20   # 誘發的巢狀層數的安全上限:不是規則,超過代表引擎或卡片登記有誤


class Triggered(NamedTuple):
    """一個已經誘發、等待解決的效果。player 為持有者;resolve(batch) 解決它。"""
    number: str
    player: int
    resolve: Callable[[list[dict]], None]


class TriggerSuspended(Exception):
    """誘發效果在解決途中需要玩家決策:中止目前的指令(game-engine「誘發效果的中途決策」)。
    由 engine.submit 捕捉;盤面停在觸發點,回答後從快照重跑。"""


class TapeRng:
    """亂數錄製器:記下這個指令抽過的亂數;重跑時先依序回放 replay,用完才接續 inner。
    不存 RNG 的內部狀態,NPC 的副本才不會知道之後的擲幣結果。"""

    def __init__(self, inner, replay=()):
        self.inner = inner
        self.replay = list(replay)
        self.tape: list = []

    def _draw(self, fn):
        value = self.replay.pop(0) if self.replay else fn()
        self.tape.append(value)
        return value

    def random(self):
        return self._draw(self.inner.random)

    def randint(self, a, b):
        return self._draw(lambda: self.inner.randint(a, b))


@dataclass
class Game:
    """引擎頂層:狀態 + RNG + 卡片資料庫。"""
    state: GameState
    rng: random.Random
    db: dict[str, CardDef]
    events: list[dict] = field(default_factory=list)   # 全部歷史事件(含序號)
    _trigger_depth: int = 0
    # 待提供的ジャマー回應(M-026):{"player", "negated", "snapshot"};snapshot 為效果解決前的 GameState
    jammer: dict | None = None
    # 擲硬幣的ジャマー(M-065)擲幣中:待無效的行動(含快照);擲硬幣子階段結束後的 callback 取用
    jammer_coin: dict | None = None
    # 後果預告用的副本(保護的後果預告):副本裡不再計算預告,避免連鎖傷害時層層複製
    previewing: bool = False
    # 中止中的誘發(game-engine「誘發效果的中途決策」):
    # {"snapshot": {"state", "jammer", "jammer_coin", "events_len"}, "command", "answers", "tape", "published"}
    suspended: dict | None = None
    # 重跑中尚未套用的答案(行程內暫存,只在 engine.submit 重跑期間不為 None)
    replay_answers: list | None = None
    # MP 增加的替代效果樹的結果(行程內暫存;engine._replace_mp_gain 執行前清空、執行後讀取)
    mp_gain_replaced_by: int | None = None

    def emit(self, batch: list[dict], type_: str, **payload) -> dict:
        ev = self._record(batch, type_, payload)
        self._resolve_triggered(batch, self._collect_triggers([ev]), ev)
        return ev

    def emit_together(self, batch: list[dict], events: list[tuple[str, dict]],
                      own_effects: Callable[[], list[Triggered]]) -> None:
        """一件事產生多個事件、或發生這件事的卡自己也有效果時(魔物入墓):先發出全部事件,再一起收集並解決
        誘發的效果(game-engine「同時誘發的順序」)。own_effects 在事件發出後呼叫,回傳那些卡自己誘發的效果。"""
        evs = [self._record(batch, type_, payload) for type_, payload in events]
        self._resolve_triggered(batch, self._collect_triggers(evs) + own_effects(), evs[0])

    def _record(self, batch: list[dict], type_: str, payload: dict) -> dict:
        ev = {"seq": len(self.events), "type": type_, **payload}
        if type_ == "mp_changed" and payload.get("delta", 0) < 0 and self.state.phase == BATTLE:
            ps = self.state.players[payload["player"]]   # Ex-101:費用與效果的減少都算,只保留本回合
            turn = self.state.turn_no
            ps.battle_phase_mp_lost = {turn: ps.battle_phase_mp_lost.get(turn, 0) - payload["delta"]}
        self.events.append(ev)
        batch.append(ev)
        return ev

    def _collect_triggers(self, events: list[dict]) -> list[Triggered]:
        """[IN PLAY] 這些事件使場上哪些卡誘發。只在這時判斷一次誘發條件與「使えない」,之後輪到時不再檢查。
        回傳的順序是固定順序:事件、登記順序、玩家 0 再玩家 1、魔物槽。"""
        from .effects import registry as reg
        from .effects.tree import trigger_context
        from .engine import card_effect_blocked, locked_effect_category
        found: list[Triggered] = []
        if self.state.phase == GAME_OVER:
            return found
        for ev in events:
            for number, when, handler in reg.TRIGGERS.get(ev["type"], ()):
                for owner in (0, 1):
                    for slot in self.state.players[owner].slots:
                        cards = [slot.top] + ([slot.partner] if slot.partner else [])
                        if number in cards and when.test(self, trigger_context(number, owner, slot, ev)) \
                                and not card_effect_blocked(self, owner, slot, number) \
                                and not locked_effect_category(self, owner, f"{number}:trigger.{ev['type']}"):
                            found.append(Triggered(
                                number, owner, lambda batch, h=handler, o=owner, s=slot, e=ev: h(self, batch, o, s, e)))
        return found

    def _resolve_triggered(self, batch: list[dict], effects: list[Triggered], cause: dict) -> None:
        """逐一解決同時誘發的效果:剩下 2 種以上卡號時由回合玩家選下一個,否則依固定順序。
        cause 是使它們誘發的事件(一件事有多個事件時取第一個),給畫面說明正在處理什麼。
        每個效果解決前發出 trigger_resolving,畫面以它聚焦來源卡,再演出效果的結果。
        途中新誘發的效果在 resolve 內部的 emit 解決完,才回到這裡剩下的。"""
        if not effects:
            return
        if self._trigger_depth >= MAX_TRIGGER_DEPTH:
            raise RuntimeError(f"誘發的效果巢狀超過 {MAX_TRIGGER_DEPTH} 層:{effects[0].number}")
        effects = list(effects)
        self._trigger_depth += 1
        try:
            while effects and self.state.phase != GAME_OVER:
                numbers = list(dict.fromkeys(e.number for e in effects))
                number = numbers[0] if len(numbers) == 1 else self._ask_trigger_order(batch, numbers, cause)
                effect = next(e for e in effects if e.number == number)
                effects.remove(effect)
                self._record(batch, "trigger_resolving", {"player": effect.player, "card": number})
                before = self.state.pending
                effect.resolve(batch)
                self._settle_nested_choices(batch, before)
        finally:
            self._trigger_depth -= 1

    def _ask_trigger_order(self, batch: list[dict], numbers: list[str], cause: dict) -> str:
        """由回合玩家選下一個要解決的卡號。重跑中有錄下的答案就直接套用,否則中止目前的指令。"""
        from .engine import IllegalCommand
        st = self.state
        before = st.pending
        options = [{"value": n, "label": "end_phase_effect", "card": n} for n in numbers]
        st.pending = PendingChoice(kind="effect_order", player=st.turn_player, options=options,
                                   info={"cause": dict(cause)})
        self.emit(batch, "choice_required", kind="effect_order", player=st.turn_player, options=options)
        if not self.replay_answers:
            raise TriggerSuspended()
        value = self.replay_answers.pop(0)
        if value not in numbers:
            raise IllegalCommand("choose.invalid", "須選擇要先解決的效果")
        st.pending = before
        return value

    def _settle_nested_choices(self, batch: list[dict], before) -> None:
        """誘發效果建立了新的決策:重跑中有錄下的答案就直接套用,否則中止目前的指令。
        觸發它的效果要等這個誘發效果解決完才繼續(規則書第 38 頁)。"""
        from .engine import _handle_choose
        while self.state.pending is not None and self.state.pending is not before:
            if not self.replay_answers:
                raise TriggerSuspended()
            _handle_choose(self, batch, {"value": self.replay_answers.pop(0)})
