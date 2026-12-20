"""效果樹:以不可變節點組合卡片效果,由直譯器逐層解決。

- 節點是 frozen dataclass,樹在註冊時建好並存入 EFFECTS,對局期間不變。
- 效果在停點(等玩家選擇 / 擲幣確認 / 待命)停下時,只把續體 (effect_id, path, ctx, floor)
  這份純資料存進 PendingChoice / Standby,不存閉包;醒來時由 resume() 依 path 找回節點繼續。
- path 是停點節點本身的位置(從根往下的子節點索引);節點完成後沿 path 上溯,
  Sequence 依序解決其後尚未執行的兄弟節點。floor 是上溯的下界(Standby 觸發的子樹為脫離式,
  不再上溯到排程它的祖先)。
"""

from __future__ import annotations

import functools
from dataclasses import dataclass, field
from typing import Any, ClassVar, Literal, TypedDict

from ..cards import EVENT, PARTNER
from ..state import (
    active_slots,
    DUR_BATTLE, DUR_TURN, DUR_UNTIL_END_NEXT_TURN, MAMODO_LOCKED, NO_ATTACK, NO_ATTACK_SPELL, NO_DEFENSE_SPELL_SLOT,
    NO_EFFECTS_AND_SPELLS, NO_MAMODO_EFFECTS, NO_NAMED_SPELLS, NO_PROTECT, NO_PROTECT_SLOT, NO_SPELLS,
    MAMODO_EFFECTS_LOCKED, NO_STONE_TABLET_EFFECTS, ONLY_MAMODO, PROTECT_ONLY, PendingChoice,
)
from . import registry as reg
from .primitives import (
    empties_own_field,
    add_modifier, add_power, add_restriction, add_spell_power, attach_partner_from_book, coin_info,
    discard_from_book, discard_option, discard_partner, flip_coins, partner_discard_prevented,
    effect_locked,
    family, families, acting_names, heal_slot, mamodo_name, mark_opp_mp_reduced, mp_guarded, partner_discard_guarded, own_book_turn_effect, page_option, play_mamodo_from_book, reduce_mp,
    mp_counter_after_reduction, mp_zero_bonus, reduce_opponent_mp, return_to_book, run_on_play, selectable_opponent_slots,
    selectable_own_slots, shares_name, spell_names,
    card_name_key,
    schedule_standby, slot_option, stack_base, stack_card, take_from_book, partner_option, chosen_partner,
    turn_pages,
)

# 引擎內建的 pending kind,Choose.prompt 不得與之相同
RESERVED_KINDS = frozenset({
    "protect", "damage_order", "deploy_page", "injure_instead_target",
    "coin_confirm", "opp_coin_redo",
})

# SpellRider 中可以傳效果樹的掛鉤(其餘欄位是旗標或數值查詢,不是效果)
RIDER_TREE_HOOKS = ("on_declare", "on_damage", "on_win", "on_defense_damaged", "on_counter", "on_protected",
                    "on_effects_end", "on_lose")

CHOICE_KEY = "tree_choice"   # Choose 建立的 pending:引擎只依此鍵把回應交給 resume
CONT_KEY = "tree_cont"       # Coin / Standby / 傷害(state.DamageContext.tree_cont)的 callback payload,只由 effect_tree_resume 讀取
TOKEN_KEY = "tree_token"
USE_KEY = "use_id"            # ctx 中的效果編號(game-engine「效果編號」);持續效果 / 待命記在 use_id 欄位



class EffectContext(TypedDict, total=False):
    """效果樹的 ctx:一次效果解決的上下文(run_effect 建立,停下時隨續體存進 PendingChoice / Standby,
    resume 取回)。與傷害流程的 state.DamageContext 是不同的東西。

    除了下列固定的鍵,節點也會把選擇結果等綁定到自訂名稱(Choose / Remember… 的 bind,
    之後以 Ref(name) 讀取),那些鍵依卡片而不同,不列在這裡。
    """
    # --- 入口(run_effect 的呼叫端)給的 ---
    player: int                     # 效果擁有者;AsOpponent 子樹內換成對手(「自分」指對手、由對手選)
    source: str                     # 效果來源的卡號
    self_slot: int | None           # 這張卡所在的魔物 UID(魔物 / 搭檔的效果、常駐誘發、攻擊時的待命)
    user_slot: int | None           # 使用這張戰術的魔物 UID(戰鬥以外的戰術,S-136;S-140 可為 None)
    page: int                       # 使用中的事件卡的頁碼(register_event)
    side: Literal["attack", "defense"]   # 戰術的 on_declare:以攻擊或防禦使用;場上卡的攻擊為 "attack"
    amount: int                     # on_defense_damaged:受到的傷害量;MP 增加的替代:原本增加的量
    recipient: int                  # MP 增加的替代:原本接受 MP 的玩家
    event: dict                     # 常駐誘發(register_trigger):觸發它的事件(emit 的內容)
    field_uid: int                  # 場上卡的攻擊:那張場上卡的 UID
    target: Any                     # 攻擊時的待命(ON_ATTACK):排程時綁定的對象(通常是對手的魔物 UID)
    target_mamodo: str | None       # 同上:排程時對象魔物的家族名
    # --- 引擎 / 節點寫入的 ---
    use_id: int | None              # 效果編號(USE_KEY;game-engine「效果編號」),_in_use 配發
    as_opponent: bool               # AsOpponent 子樹內為 True(「相手の効果」的判斷,E-027 / M-049)
    standby_turn_lock: str          # 待命的解決(S-153):排定時擋下翻對手魔書的卡號(M-116),"" 為沒有被擋
    results: list[bool]             # 最近一次擲幣的結果(Coin 等寫入,True 為正面)
    heads_total: int                # TallyCoin:累計的正面次數(E-058)
    tails_seen: bool                # TallyCoin:擲出過反面
    returning: list[str]            # 魔物放回魔書時尚未放回的卡(由上而下)
    returned_pages: list[int]       # 已放回的頁碼(PR-016)
    w_number: str                   # 放出中的 W 魔物卡號
    w_event: dict                   # 放出 W 魔物時要發的事件附加內容(如 from_discard)
    keep_partner: Any               # 放出 W 魔物時選擇保留的搭檔(PLACE_W 的 Choose 綁定)
    shielded: int                   # NegateNextDamageThisBattle:受保護的魔物 UID
    done: str                       # run_effect 的 done:效果樹完成時要呼叫的回呼(reg.CHOICE_RESOLVERS 的鍵名)


EFFECTS: dict[str, "Effect"] = {}
TREE_HOOKS: set[tuple[str, str]] = set()   # 已以效果樹註冊的 (卡號, 掛鉤)

# Coin 同步 callback 用的行程內暫存(不進 state):token -> {"results": [...]}
_INFLIGHT: dict[int, dict] = {}
_next_token = 0


@dataclass(frozen=True)
class Run:
    """一次直譯的執行環境(行程內暫存,不進 state)。"""
    game: Any
    batch: list
    effect_id: str
    # 根節點已完成時放入完成時的 ctx(_ascend 越過根節點;run_effect / resume 結束後依此呼叫 done)
    completed: list = field(default_factory=list)

    def cont(self, ctx: EffectContext, path: tuple, floor: int = 0) -> dict:
        return {"effect_id": self.effect_id, "path": list(path), "ctx": dict(ctx), "floor": floor}


def _check_who(who: str) -> None:
    if who not in ("self", "opponent"):
        raise ValueError(f"對象須為 'self' 或 'opponent',收到 {who!r}")


def _who(ctx: EffectContext, who: str) -> int:
    """把 "self" / "opponent" 換成玩家編號(相對於效果擁有者 ctx["player"])。"""
    return ctx["player"] if who == "self" else 1 - ctx["player"]


# ================================================================ 節點基底

@dataclass(frozen=True)
class Effect:
    """效果節點。run() 回傳 True=已完成、False=已停下(續體已存入 state)。"""

    def children(self) -> tuple["Effect", ...]:
        return ()

    @property
    def may_suspend(self) -> bool:
        return any(c.may_suspend for c in self.children())

    def run(self, rt: Run, ctx: EffectContext, path: tuple) -> bool:
        raise NotImplementedError

    def resume(self, rt: Run, ctx: EffectContext, value: Any, path: tuple, floor: int) -> None:
        raise NotImplementedError(f"{type(self).__name__} 不是停點節點")

    def leave(self, ctx: EffectContext) -> EffectContext:
        """子樹非同步完成、上溯經過本節點時呼叫,回傳繼續往外層使用的 ctx。預設不變;
        AsOpponent 用它把 ctx["player"] 換回原本的效果擁有者。"""
        return ctx

    def resume_choice(self, rt: Run, ctx: EffectContext, value: Any, path: tuple, floor: int) -> None:
        """由 CHOICE_KEY 續體恢復(玩家回應了此節點建立的 pending)。預設與 resume 相同;
        同時會停在「擲硬幣子階段」與「玩家選擇」兩種停點的節點(CoinWithPaidReflip)才需要區分。"""
        self.resume(rt, ctx, value, path, floor)


@dataclass(frozen=True)
class Nothing(Effect):
    def run(self, rt, ctx, path):
        return True


@dataclass(frozen=True)
class BattleExit(Effect):
    """戰鬥出口節點(effect-tree「戰鬥出口節點」):開始戰鬥傷害,把勝負後這一步的完成交給傷害流程。
    開始傷害時回傳 False(效果樹不再續行、不算完成,done 不觸發);沒有對象或不造成傷害時回傳 True
    (效果樹照常完成,由 done 推進勝負後的處理)。只能用在 BATTLE_EXIT_HOOKS,而且後面不能再有節點(validate_tree)。"""


@dataclass(frozen=True)
class Sequence(Effect):
    steps: tuple[Effect, ...] = ()

    def children(self):
        return self.steps

    def run(self, rt, ctx, path):
        for i, step in enumerate(self.steps):
            if not step.run(rt, ctx, path + (i,)):
                return False
        return True


@dataclass(frozen=True)
class SeparateEffects(Sequence):
    """效果文以「●」列出、各自獨立的效果(Ex-021):依序解決,每一步各自配發效果編號,
    「整個效果取除」時互不牽連(game-engine「效果編號」)。各步只能同步完成。"""

    def __post_init__(self):
        if any(step.may_suspend for step in self.steps):
            raise ValueError("SeparateEffects 的各步只能同步完成,不可包含 Choose / Coin")

    def run(self, rt, ctx, path):
        for i, step in enumerate(self.steps):
            sub = {**ctx, USE_KEY: None}
            _in_use(rt.game, sub, lambda: step.run(rt, sub, path + (i,)))
        return True


@dataclass(frozen=True)
class When(Effect):
    """條件成立解決 then,否則解決 otherwise(預設無效果)。條件只在進入時判斷一次。"""
    cond: Any = None
    then: Effect = field(default_factory=Nothing)
    otherwise: Effect = field(default_factory=Nothing)

    def children(self):
        return (self.then, self.otherwise)

    def run(self, rt, ctx, path):
        idx = 0 if self.cond.test(rt.game, ctx) else 1
        return self.children()[idx].run(rt, ctx, path + (idx,))


@dataclass(frozen=True)
class RepeatWhile(Effect):
    """條件成立時重複解決 body(每輪開始時判斷)。body 停下後恢復時,由 _ascend 回到這裡再判斷條件、繼續迴圈。
    body 每輪都必須改變條件所看的狀態(通常記在 battle.data),否則不會結束。"""
    cond: Any = None
    body: Effect = field(default_factory=Nothing)

    def children(self):
        return (self.body,)

    def run(self, rt, ctx, path):
        while self.cond.test(rt.game, ctx):
            if not self.body.run(rt, ctx, path + (0,)):
                return False
        return True


@dataclass(frozen=True)
class AsOpponent(Effect):
    """以對手的視角解決 then:子樹內 ctx["player"] 為對手,選擇由對手決定、「自己」指對手。

    完成後外層的 ctx["player"] 仍是效果擁有者(同步完成時外層 ctx 本來就沒被換;
    非同步恢復時由 leave 換回)。子樹綁定的名稱(Choose 的 bind 等)會留在 ctx 中。
    子樹內 ctx["as_opponent"] 為 True,供「相手の効果」的判斷(E-027 與 M-049)。
    """
    then: Effect = field(default_factory=Nothing)

    def children(self):
        return (self.then,)

    def run(self, rt, ctx, path):
        inner = dict(ctx)
        inner["player"] = 1 - ctx["player"]
        inner["as_opponent"] = True
        done = self.then.run(rt, inner, path + (0,))
        if done:
            ctx.update({k: v for k, v in inner.items() if k not in ("player", "as_opponent")})
        return done

    def leave(self, ctx):
        out = dict(ctx)
        out["player"] = 1 - ctx["player"]
        out.pop("as_opponent", None)
        return out


def opponent_then_self(effect: Effect) -> "Sequence":
    """效果文「相手は…。自分は…。(この順で)」:先以對手視角、再以自己視角各解決一次 effect。"""
    return Sequence(steps=(AsOpponent(then=effect), effect))


@dataclass(frozen=True)
class Ref:
    """引用 ctx 中先前綁定的名稱(例如 Choose 綁定的 slot UID)。"""
    name: str


# ================================================================ 條件

@dataclass(frozen=True)
class SideIs:
    side: str

    def test(self, game, ctx) -> bool:
        return ctx.get("side") == self.side


@dataclass(frozen=True)
class DamageCounts:
    """這張戰術的傷害會用到:用於攻擊,或用於【カウンター】防禦(card-effects「非反擊防禦不提供增加傷害的選項」)。
    作為 EffectOptions 的 requires:非反擊防禦時移除「傷害 +N」的選項(S-204)。"""

    def test(self, game, ctx) -> bool:
        if ctx.get("side") == "attack":
            return True
        rider = reg.SPELL_RIDERS.get(ctx.get("source"))
        return bool(rider and rider.counter)


@dataclass(frozen=True)
class HeadsAtLeast:
    count: int = 1

    def test(self, game, ctx) -> bool:
        return sum(ctx["results"]) >= self.count


@dataclass(frozen=True)
class OpponentBookDamageAllowed:
    """自己場上卡「傷害對手魔書」的效果沒被對手的 P-053 擋下。"""

    def test(self, game, ctx) -> bool:
        from ..engine import book_damage_effects_blocked
        return book_damage_effects_blocked(game, ctx["player"]) is None


@dataclass(frozen=True)
class Always:
    """恆真條件:用於「不分支,只是需要先擲幣」的效果(如依正面數量計算數值)。"""

    def test(self, game, ctx) -> bool:
        return True


@dataclass(frozen=True)
class Bound:
    """ctx 中先前綁定的 name 等於 value(依 Choose 的選擇分支,如 S-043 融合 / 分裂)。"""
    name: str
    value: Any

    def test(self, game, ctx) -> bool:
        return ctx.get(self.name) == self.value


@dataclass(frozen=True)
class OpponentOpenPagesLackSpell:
    """對手目前翻開的頁中沒有戰術卡(S-104)。"""

    def test(self, game, ctx) -> bool:
        from ..cards import SPELL
        opp = game.state.players[1 - ctx["player"]]
        return not any(game.db[opp.card_at(p)].type == SPELL for p in opp.open_pages())


@dataclass(frozen=True)
class BattleRemembered:
    """本場戰鬥宣告時記下的 battle.data[key] 等於 value(見 RememberInBattle)。"""
    key: str = ""
    value: Any = True

    def test(self, game, ctx) -> bool:
        battle = game.state.battle
        return battle is not None and battle.data.get(self.key) == self.value


@dataclass(frozen=True)
class OwnMpAtMost:
    """自己 MP 不超過 n(M-002)。"""
    n: int = 0

    def test(self, game, ctx) -> bool:
        return game.state.players[ctx["player"]].mp <= self.n


@dataclass(frozen=True)
class SelfAttackedInPreviousOwnTurn:
    """「直前の自分のターンに、自分がこの魔物で攻撃をしていれば」(M-088):目前回合之前最近一次自己的回合,
    這隻魔物(槽 UID)開始過攻擊的戰鬥。戰術攻擊與魔物效果攻擊都算。"""

    def __call__(self, game, player, slot) -> bool:
        st = game.state
        previous = st.turn_no - (2 if st.turn_player == player else 1)
        return slot.uid in st.players[player].attacked_slots_by_turn.get(previous, ())


@dataclass(frozen=True)
class UsedNonCommandSpellThisTurn:
    """「このターン中に、自分の魔物がコマンド以外の術を使っていれば」(Ex-082):宣告時記錄,之後被無效也算。"""

    def test(self, game, ctx) -> bool:
        return game.state.turn_no in game.state.players[ctx["player"]].noncommand_spell_turns


@dataclass(frozen=True)
class AttackIsMamodoEffect:
    """目前戰鬥的攻擊是「魔物の効果」的攻擊(S-157;場上卡 MJ-007 的攻擊不算)。"""

    def test(self, game, ctx) -> bool:
        from ..engine import is_mamodo_effect_attack
        battle = game.state.battle
        return battle is not None and is_mamodo_effect_attack(battle)


@dataclass(frozen=True)
class OpponentOpenPagesLackDefenseSpell:
    """對手目前翻開的頁中,沒有可用來防禦的戰術卡(M-018)。"""

    def test(self, game, ctx) -> bool:
        opp = game.state.players[1 - ctx["player"]]
        return not any(game.db[opp.card_at(p)].type == "spell" and game.db[opp.card_at(p)].can_defend()
                       for p in opp.open_pages())


@dataclass(frozen=True)
class DetachedFromSelf:
    """觸發事件 stack_detached 是本魔物身上的 number 被分離入墓(M-028)。"""
    number: str

    def test(self, game, ctx) -> bool:
        ev = ctx["event"]
        return ev.get("slot") == ctx["self_slot"] and ev.get("detached") == self.number


@dataclass(frozen=True)
class OwnHasPartner:
    """自己場上至少有一隻魔物裝有搭檔(E-027)。"""

    def test(self, game, ctx) -> bool:
        return any(s.partners for s in game.state.players[ctx["player"]].slots)


@dataclass(frozen=True)
class OwnFieldHas:
    """自己場上有頂層為 number 的魔物(S-048 需要巴爾多羅本體 / P-006 需要コルル(変身後))。
    可當 When 條件(test),也可當啟動條件(fn(game, player, slot))。"""
    number: str

    def test(self, game, ctx) -> bool:
        return any(s.top == self.number for s in game.state.players[ctx["player"]].slots)

    def __call__(self, game, player, slot=None) -> bool:
        return self.test(game, {"player": player})


@dataclass(frozen=True)
class OwnFieldHasNames:
    """自己場上有每一個名稱的魔物(M-127「自分の『キャンチョメ』と『ティオ』がいれば」):W 魔物一隻可以符合
    兩個名稱;石版状態的也算在場(不是數數量)。"""
    names: tuple

    def test(self, game, ctx) -> bool:
        present = set().union(*(families(game, s) for s in game.state.players[ctx["player"]].slots))
        return set(self.names) <= present


@dataclass(frozen=True)
class HeadsCount:
    """恰好 count 次正面(E-005 的三分支需精確計數,而非門檻)。"""
    count: int = 0

    def test(self, game, ctx) -> bool:
        return sum(ctx["results"]) == self.count


# ================================================================ 使用前置條件(reg.event 的 when=,簽名 fn(game, player))

def has_own_mamodo(game, player) -> bool:
    """自己場上有可被選擇的魔物(M-075 / Ex-099 雙方都不能選)。"""
    return bool(selectable_own_slots(game, player))


def has_partner_discarded_this_turn(game, player) -> bool:
    ps = game.state.players[player]
    return any(n in ps.discarded_this_turn and game.db[n].type == PARTNER for n in ps.discard)


def has_own_injured_mamodo(game, player) -> bool:
    return any(s.injured for s in selectable_own_slots(game, player))


def turned_by_opponent_this_turn(game, player, slot=None) -> bool:
    """這回合自己的魔書被對手傷害以外的效果翻過(M-084)。"""
    return game.state.players[player].pages_turned_by_opponent > 0


def opponent_mp_not_reduced_by_self(game, player, slot=None) -> bool:
    """本回合自己的效果還沒有實際使對手 MP 減少過(P-051「すでに…へらしているときには使えない」)。"""
    return game.state.players[1 - player].mp_reduced_by_opponent == 0


def mp_reduced_by_opponent(game, player) -> bool:
    """本回合自己的 MP 被對手的效果減少過(E-028 / E-035)。"""
    return game.state.players[player].mp_reduced_by_opponent > 0


def has_two_or_more_mamodo(game, player) -> bool:
    return len(active_slots(game.state.players[player].slots)) >= 2      # 石版状態的不算


def opponent_has_mamodo(game, player) -> bool:
    """選得到對手的魔物(S-121 保護的除外)。"""
    return bool(selectable_opponent_slots(game, player))


@dataclass(frozen=True)
class HasOptions:
    """選項規格至少有一個選項。可當事件卡的 when=(fn(game, player))、啟動型效果的
    condition=(fn(game, player, slot),ctx 另含 self_slot),也可當 When 的條件(test)。"""
    spec: Any

    def __call__(self, game, player, slot=None) -> bool:
        ctx = {"player": player}
        if slot is not None:
            ctx["self_slot"] = slot.uid
        return bool(self.spec.options(game, ctx))

    def test(self, game, ctx) -> bool:
        return bool(self.spec.options(game, ctx))


@dataclass(frozen=True)
class OwnDiscardAllowed:
    """會排定棄掉自己魔物的效果的使用條件(Ex-021 / E-042):P-048 沒有作用,或自己場上魔物少於 min_own 體
    (不會選到自己的魔物)。P-048 在使用時判斷,已排定的棄牌照常執行(game-engine「不能棄掉自己的魔物」)。"""
    min_own: int = 1

    def __call__(self, game, player, slot=None) -> bool:
        from ..engine import own_mamodo_discard_blocked
        return (len(game.state.players[player].slots) < self.min_own
                or not own_mamodo_discard_blocked(game, player))

    def test(self, game, ctx) -> bool:
        return self(game, ctx["player"])


@dataclass(frozen=True)
class All:
    """所有條件都成立:當使用條件時參數原樣轉給每個條件;當 When 條件時呼叫各自的 test。"""
    conds: tuple = ()

    def __init__(self, *conds):
        object.__setattr__(self, "conds", tuple(conds))

    def __call__(self, *args) -> bool:
        return all(c(*args) for c in self.conds)

    def test(self, game, ctx) -> bool:
        """當 When 條件:每個條件都要有 test。"""
        return all(c.test(game, ctx) for c in self.conds)


@dataclass(frozen=True)
class AnyOf:
    """任一條件成立(介面同 All)(E-034:可放出ティオ或可裝備大海恵)。"""
    conds: tuple = ()

    def __init__(self, *conds):
        object.__setattr__(self, "conds", tuple(conds))

    def __call__(self, *args) -> bool:
        return any(c(*args) for c in self.conds)

    def test(self, game, ctx) -> bool:
        return any(c.test(game, ctx) for c in self.conds)


# ================================================================ 選項規格 / 觸發時機

@dataclass(frozen=True)
class OwnMamodo:
    """自己場上可被選擇的魔物(M-075 / Ex-099 除外);以穩定的 slot UID 作為選項值。
    discard:選來棄掉的(E-019),P-048 作用時沒有選項。keep_field:選來棄掉(含之後才棄掉的待命,Ex-021),
    會讓自己場上變成 0 體的除外(game-engine「不能自己讓場上變成 0 體」,使用時判斷)。"""
    discard: bool = False
    keep_field: bool = False
    named: str = ""   # 只列名稱(家族)相符的魔物(S-185「自分の『フェイン』」)

    def options(self, game, ctx) -> list[dict]:
        from ..engine import own_mamodo_discard_blocked
        player = ctx["player"]
        if self.discard and own_mamodo_discard_blocked(game, player):
            return []
        return [slot_option(player, s) for s in selectable_own_slots(game, player, discard=self.discard)
                if not (self.keep_field and empties_own_field(game, player, s))
                and (not self.named or shares_name(self.named, family(game, s)))]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇自己場上的魔物")


@dataclass(frozen=True)
class PlayablePartnerInDiscard:
    """棄牌堆中的搭檔卡:其家族魔物在場上尚有空位,且場上沒有同名搭檔(E-011)。name 指定時只列該名稱(M-092)。
    可裝的魔物有多隻時由使用者選(SlotsForDiscardPartner;使用者 2026-11-28)。"""
    name: str = ""

    @staticmethod
    def slots_for(game, player, card) -> list:
        """可裝備 card 的魔物:同家族、還能再裝搭檔、沒有被禁止裝備搭檔。"""
        from ..engine import has_partner_room
        return [s for s in game.state.players[player].slots
                if card.related_mamodo in families(game, s)
                and has_partner_room(game, s) and not partner_attach_blocked(game, player, s)]

    def _targets(self, game, player) -> list[dict]:
        from ..engine import discard_return_blocked, name_deploy_blocked
        if discard_return_blocked(game, player):   # M-085
            return []
        ps = game.state.players[player]
        out = []
        for i, number in enumerate(ps.discard):
            card = game.db[number]
            if card.type != PARTNER or (self.name and card.name_ja != self.name):
                continue
            slots = self.slots_for(game, player, card)
            if not slots:
                continue
            if any(game.db[c].name_ja == card.name_ja for s in ps.slots for c in s.partner_cards):
                continue
            if name_deploy_blocked(game, player, card):   # Ex-053
                continue
            out.append(discard_option(player, i, number, slot_uid=slots[0].uid))
        return out

    def options(self, game, ctx) -> list[dict]:
        return self._targets(game, ctx["player"])

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {t["value"] for t in self._targets(game, ctx["player"])}:
            raise IllegalCommand("choose.invalid", "須選擇棄牌區中可放出的搭檔卡")



@dataclass(frozen=True)
class SlotsForDiscardPartner:
    """可裝備棄牌區 index 綁定那張搭檔卡的魔物(E-011 / M-092)。選項值為 slot UID。"""
    index: Ref = Ref("choice")

    def options(self, game, ctx) -> list[dict]:
        ps = game.state.players[ctx["player"]]
        idx = ctx.get(self.index.name)
        if not isinstance(idx, int) or not 0 <= idx < len(ps.discard):
            return []
        card = game.db[ps.discard[idx]]
        return [slot_option(ctx["player"], s) for s in PlayablePartnerInDiscard.slots_for(game, ctx["player"], card)]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇可裝備此搭檔的魔物")

@dataclass(frozen=True)
class OwnOpenPages:
    """自己魔書目前翻開、且卡片仍在魔書中的頁(M-016)。選項值為頁碼。"""

    def options(self, game, ctx) -> list[dict]:
        ps = game.state.players[ctx["player"]]
        return [page_option(ctx["player"], p, ps.card_at(p)) for p in ps.open_pages()]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in game.state.players[ctx["player"]].open_pages():
            raise IllegalCommand("choose.invalid", "須選擇目前翻開頁面的卡")


@dataclass(frozen=True)
class OwnEarlierPages:
    """自己魔書中比目前翻開頁更前面、且卡片仍在魔書中的頁(M-016)。選項值為頁碼。"""

    def options(self, game, ctx) -> list[dict]:
        from ..engine import own_book_pages
        ps = game.state.players[ctx["player"]]
        return [page_option(ctx["player"], p, ps.card_at(p))
                for p in own_book_pages(game, ctx["player"]) if p < ps.pos]   # Ex-060:前面的頁不能移動

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇之前頁面的卡")


@dataclass(frozen=True)
class OwnBookPartnerNamed:
    """自己魔書中(尚未離開的)名稱為 name 的搭檔卡頁(M-020 大海恵 / M-021 窪塚泳太)。"""
    name: str

    def options(self, game, ctx) -> list[dict]:
        from ..engine import deploy_from_book_blocked, name_deploy_blocked, own_book_pages
        if deploy_from_book_blocked(game, ctx):   # M-120
            return []
        ps = game.state.players[ctx["player"]]
        return [page_option(ctx["player"], p, ps.card_at(p))
                for p in own_book_pages(game, ctx["player"])
                if not name_deploy_blocked(game, ctx["player"], game.db[ps.card_at(p)])   # Ex-053
                and game.db[ps.card_at(p)].type == PARTNER
                and game.db[ps.card_at(p)].name_ja == self.name]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇魔書中對應的搭檔卡")


@dataclass(frozen=True)
class OwnBookSpellsNamed:
    """自己魔書任一頁(不限翻開的頁)上卡名完全為 name 的戰術卡(PR-026「自分の魔本の好きなページにある
    『バルドフォルス』」)。選項值為頁碼。"""
    name: str

    def options(self, game, ctx) -> list[dict]:
        from ..cards import SPELL
        from ..engine import own_book_pages
        ps = game.state.players[ctx["player"]]
        return [page_option(ctx["player"], p, ps.card_at(p)) for p in own_book_pages(game, ctx["player"])
                if game.db[ps.card_at(p)].type == SPELL and game.db[ps.card_at(p)].name_ja == self.name]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇魔書中指定名稱的戰術卡")


@dataclass(frozen=True)
class UsesWhileOwnFieldHas:
    """戰術卡自身的每回合次數(reg.spell_self_use_limit):自己場上有 names 的全部魔物時為 uses,否則 1
    (PR-026「自分の『ガッシュ・ベル』と『ティオ』がいれば、自分はこの術を1ターンに2回まで使える」;W 魔物算兩個名稱)。"""
    names: tuple
    uses: int = 2

    def __call__(self, game, player) -> int:
        present = set().union(*(families(game, s) for s in game.state.players[player].slots))
        return self.uses if set(self.names) <= present else 1


@dataclass(frozen=True)
class FixedUses:
    """戰術卡自身的每回合次數(reg.spell_self_use_limit):固定 uses 次(S-216「この術は1ターンに2回まで使える」)。"""
    uses: int = 2

    def __call__(self, game, player) -> int:
        return self.uses


@dataclass(frozen=True)
class OwnBookEvents:
    """自己魔書中(尚未離開的)事件卡頁,任意頁(Ex-037)。選項值為頁碼。"""

    def options(self, game, ctx) -> list[dict]:
        from ..engine import own_book_pages
        ps = game.state.players[ctx["player"]]
        return [page_option(ctx["player"], p, ps.card_at(p))
                for p in own_book_pages(game, ctx["player"]) if game.db[ps.card_at(p)].type == EVENT]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇魔書中的事件卡")


@dataclass(frozen=True)
class OpponentInjuredMamodo:
    """對手場上負傷的魔物(M-029)。選項值為 slot UID。"""

    def options(self, game, ctx) -> list[dict]:
        opp = 1 - ctx["player"]
        return [slot_option(opp, s) for s in selectable_opponent_slots(game, ctx["player"]) if s.injured]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        slot = game.state.slot_by_uid(1 - ctx["player"], value if isinstance(value, int) else -1)
        if slot is None or not slot.injured or slot not in selectable_opponent_slots(game, ctx["player"]):
            raise IllegalCommand("choose.invalid", "須選擇對手場上負傷的魔物")


@dataclass(frozen=True)
class DiscardedCardsToReturn:
    """可選擇放回魔書空頁的自己棄牌堆卡(卡號屬於 numbers);魔書沒有空頁時沒有選項。
    選項值為棄牌索引,另附一個「不使用」(value=None, label="skip")——效果文為「…できる」(M-025)。"""
    numbers: tuple = ()

    def _targets(self, game, player) -> list[dict]:
        from ..engine import discard_return_blocked
        ps = game.state.players[player]
        if not ps.consumed_pages or discard_return_blocked(game, player):   # M-085
            return []
        return [discard_option(player, i, n) for i, n in enumerate(ps.discard) if n in self.numbers]

    def options(self, game, ctx) -> list[dict]:
        targets = self._targets(game, ctx["player"])
        return targets + [{"value": None, "label": "skip"}] if targets else []

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value is not None and value not in {t["value"] for t in self._targets(game, ctx["player"])}:
            raise IllegalCommand("choose.invalid", "須選擇棄牌區的羅布諾斯卡")


@dataclass(frozen=True)
class OpponentOpenPageCards:
    """對手目前翻開的頁中可棄掉的卡(最後一頁除外)(S-078);card_type 指定時只列該類型(M-045 搭檔卡)。
    選項值為頁碼。"""
    card_type: str | None = None

    def options(self, game, ctx) -> list[dict]:
        from ..state import BOOK_SIZE
        opp = 1 - ctx["player"]
        ps = game.state.players[opp]
        return [page_option(opp, p, ps.card_at(p)) for p in ps.open_pages()
                if p not in ps.consumed_pages and p < BOOK_SIZE
                and (self.card_type is None or game.db[ps.card_at(p)].type == self.card_type)]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇對手翻開頁的卡")


@dataclass(frozen=True)
class OrSkip:
    """在 spec 的選項後加「不使用」(value None);spec 沒有選項時也沒有「不使用」。效果文「…まで」可不選。"""
    spec: Any = None

    def options(self, game, ctx) -> list[dict]:
        opts = self.spec.options(game, ctx)
        return opts + [{"value": None, "label": "skip"}] if opts else []

    def validate(self, game, ctx, value) -> None:
        if value is not None:
            self.spec.validate(game, ctx, value)


@dataclass(frozen=True)
class UsedSpellPagesThisTurn:
    """本回合自己已使用過的戰術頁(戰鬥或非戰鬥;卡片仍在魔書中),使用中的卡(ctx["source"])除外(S-098)。
    選項值為頁碼。"""

    def options(self, game, ctx) -> list[dict]:
        from ..cards import SPELL
        player = ctx["player"]
        ps = game.state.players[player]
        pages = sorted((set(p for p, n in ps.spell_page_uses.items() if n > 0) | set(ps.used_nonbattle_pages))
                       - set(ps.consumed_pages))
        return [page_option(player, p, ps.card_at(p)) for p in pages
                if game.db[ps.card_at(p)].type == SPELL and ps.card_at(p) != ctx.get("source")]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇本回合已使用過的戰術")


@dataclass(frozen=True)
class OwnOtherMamodo:
    """自己場上這隻(self_slot)以外的魔物(M-050「自分の他の魔物」)。"""

    def options(self, game, ctx) -> list[dict]:
        player = ctx["player"]
        return [slot_option(player, s) for s in selectable_own_slots(game, player) if s.uid != ctx.get("self_slot")]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇自己的其他魔物")


@dataclass(frozen=True)
class DiscardedMamodoToReturn:
    """自己棄牌堆中的魔物卡,魔書有空頁時才可選(E-033)。選項值為棄牌索引;效果文不是「できる」,
    所以沒有「不使用」。"""

    def options(self, game, ctx) -> list[dict]:
        from ..cards import MAMODO
        from ..engine import discard_return_blocked
        ps = game.state.players[ctx["player"]]
        if not ps.consumed_pages or discard_return_blocked(game, ctx["player"]):   # M-085
            return []
        return [discard_option(ctx["player"], i, n) for i, n in enumerate(ps.discard)
                if game.db[n].type == MAMODO]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇棄牌區的魔物卡")


@dataclass(frozen=True)
class OwnEmptyBookPages:
    """自己魔書的空頁(卡片已離開的頁),依頁序(M-025 放回)。選項值為頁碼。"""

    def options(self, game, ctx) -> list[dict]:
        return [page_option(ctx["player"], p) for p in sorted(game.state.players[ctx["player"]].consumed_pages)]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in game.state.players[ctx["player"]].consumed_pages:
            raise IllegalCommand("choose.invalid", "須選擇魔書的空頁")


@dataclass(frozen=True)
class OwnPartneredMamodo:
    """自己場上的搭檔(以卡為單位;E-027 選保留哪張、PR-014);選項值見 primitives.partner_option。"""

    def options(self, game, ctx) -> list[dict]:
        player = ctx["player"]
        return [partner_option(player, s, c) for s in selectable_own_slots(game, player) for c in s.partner_cards]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        slot, _card = chosen_partner(game, ctx["player"], value)
        if slot is None or slot not in selectable_own_slots(game, ctx["player"]):
            raise IllegalCommand("choose.invalid", "須選擇自己場上的搭檔卡")


@dataclass(frozen=True)
class OwnPartnersToDiscard:
    """選自己場上任意張搭檔來棄掉時的下一個選項(M-118「好きなだけ選び」):排除已選的(ctx[picked]),
    並提供結束選擇;還沒選任何一張時標為 pick_none(前端先確認)。沒有可選的、已結束選擇(ctx[bind] 為 None)
    或搭檔不能被棄掉(M-107)時沒有選項。選項值見 primitives.partner_option。"""
    bind: str = "partner"
    picked: str = "picked_partners"

    def options(self, game, ctx) -> list[dict]:
        from ..engine import partner_discard_blocked
        if ctx.get(self.bind, "") is None or partner_discard_blocked(game, ctx["player"]):
            return []
        picked = ctx.get(self.picked, ())
        out = [o for o in OwnPartneredMamodo().options(game, ctx) if o["value"] not in picked]
        if not out:
            return []
        return out + [{"value": None, "label": "pick_done", "count": len(picked)} if picked
                      else {"value": None, "label": "pick_none"}]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in [o["value"] for o in self.options(game, ctx)]:
            raise IllegalCommand("choose.invalid", "須選擇自己場上還沒選的搭檔卡,或結束選擇")


@dataclass(frozen=True)
class RememberPickedPartner(Effect):
    """把 OwnPartnersToDiscard 選中的搭檔記入 ctx[picked];選擇結束時不記。"""
    bind: str = "partner"
    picked: str = "picked_partners"

    def run(self, rt, ctx, path):
        if ctx[self.bind] is not None:
            ctx[self.picked] = [*ctx.get(self.picked, ()), ctx[self.bind]]
        return True


@dataclass(frozen=True)
class DiscardPickedPartnersForMp(Effect):
    """依序棄掉 ctx[picked] 的自己的搭檔,之後自己 MP 增加實際棄掉的張數 × per(M-118)。"""
    per: int = 1
    picked: str = "picked_partners"

    def run(self, rt, ctx, path):
        from ..engine import gain_mp
        game, player = rt.game, ctx["player"]
        # 先全部對應到 (slot, 卡):一隻魔物裝 2 張時,棄掉 1 張後選項值的格式會變(primitives.partner_value)
        chosen = [chosen_partner(game, player, value) for value in ctx.get(self.picked, ())]
        count = 0
        for slot, card in chosen:
            if slot is not None and slot.partner_of(card) is not None:
                discard_partner(game, rt.batch, player, slot, card, ctx["source"])
                count += slot.partner_of(card) is None
        gain_mp(game, rt.batch, player, count * self.per, ctx["source"], by=player)
        return True


@dataclass(frozen=True)
class OpponentMamodoExcept:
    """對手場上的魔物,名稱為 name 的除外(P-027「ゾボロン」以外)。選項值為 slot UID。"""
    name: str

    def options(self, game, ctx) -> list[dict]:
        opp = 1 - ctx["player"]
        return [slot_option(opp, s) for s in selectable_opponent_slots(game, ctx["player"])
                if mamodo_name(game, s) != self.name]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", f"須選擇「{self.name}」以外的對手魔物")


def partner_attach_blocked(game, player, slot) -> bool:
    """E-055:player 不能為這隻魔物裝上搭檔(engine.partner_attach_blocked)。"""
    from ..engine import partner_attach_blocked as blocked
    return blocked(game, player, slot)


def _partner_slots(game, player, card) -> list:
    """player 場上可裝備 card(搭檔卡)的魔物:同家族、還能再裝搭檔、不是石版状態。"""
    from ..engine import has_partner_room
    return [s for s in game.state.players[player].slots
            if card.related_mamodo in families(game, s) and has_partner_room(game, s) and not s.petrified
            and not partner_attach_blocked(game, player, s)]


@dataclass(frozen=True)
class AttachablePartnerPagesInOwnBook:
    """自己魔書中(尚未離開的)搭檔卡頁,且場上有可裝備它的魔物(E-027);name 指定時只列該名稱(E-034)。
    選項值為頁碼。excluding_self(卡號)時以 self_slot 身上的這張搭檔已棄掉的場面判斷(P-036 以費用支付後的場面
    判斷使用條件)。"""
    name: str = ""
    excluding_self: str = ""

    def options(self, game, ctx) -> list[dict]:
        from ..engine import deploy_from_book_blocked, name_deploy_blocked, own_book_pages, same_name_in_play
        if deploy_from_book_blocked(game, ctx):   # M-120
            return []
        player = ctx["player"]
        ps = game.state.players[player]
        # 借用(E-010)時不棄掉搭檔,self_slot 不是使用者的魔物:照一般場面判斷
        self_slot = game.state.slot_by_uid(player, ctx.get("self_slot", -1)) if self.excluding_self else None
        if self_slot is not None and self_slot.partner_of(self.excluding_self) is None:   # 棄掉的是這張(P-036)
            self_slot = None
        out = []
        for p in own_book_pages(game, player):          # Ex-060
            card = game.db[ps.card_at(p)]
            if card.type != PARTNER or (self.name and card.name_ja != self.name):
                continue
            if name_deploy_blocked(game, player, card):   # Ex-053
                continue
            if self_slot is None:
                if _partner_slots(game, player, card):
                    out.append(page_option(player, p, card.number))
                continue
            leaving = game.db[self.excluding_self]
            slots = _partner_slots(game, player, card) + (
                [self_slot] if card.related_mamodo in families(game, self_slot) else [])
            if slots and (not same_name_in_play(game, player, card) or card.name_ja == leaving.name_ja):
                out.append(page_option(player, p, card.number))
        return out

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇魔書中可放出的搭檔卡")


@dataclass(frozen=True)
class SlotsForBookPartner:
    """可裝備自己魔書 page 綁定那頁搭檔卡的魔物(E-027)。選項值為 slot UID。"""
    page: Ref = Ref("page")

    def options(self, game, ctx) -> list[dict]:
        ps = game.state.players[ctx["player"]]
        card = game.db[ps.card_at(ctx[self.page.name])]
        return [slot_option(ctx["player"], s) for s in _partner_slots(game, ctx["player"], card)]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇可裝備此搭檔的魔物")


@dataclass(frozen=True)
class OwnInjuredMamodo:
    """自己場上負傷的魔物(E-007)。"""

    def options(self, game, ctx) -> list[dict]:
        player = ctx["player"]
        return [slot_option(player, s) for s in selectable_own_slots(game, player) if s.injured]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        slot = game.state.slot_by_uid(ctx["player"], value if isinstance(value, int) else -1)
        if slot is None or not slot.injured:
            raise IllegalCommand("choose.invalid", "須選擇自己場上的負傷魔物")


@dataclass(frozen=True)
class OpponentMamodo:
    """對手場上的魔物(E-024)。"""

    def options(self, game, ctx) -> list[dict]:
        opp = 1 - ctx["player"]
        return [slot_option(opp, s) for s in selectable_opponent_slots(game, ctx["player"])]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        slot = game.state.slot_by_uid(1 - ctx["player"], value if isinstance(value, int) else -1)
        if slot is None or slot not in selectable_opponent_slots(game, ctx["player"]):
            raise IllegalCommand("choose.invalid", "須選擇對手場上的魔物")


@dataclass(frozen=True)
class UnhandledOpponentMamodo:
    """可選的對手魔物中,這場戰鬥尚未處理過的(battle.data[key] 記下已處理的 UID;S-166 / S-168
    「これを相手の魔物すべてについておこなう」)。"""
    key: str = "handled_targets"

    def options(self, game, ctx) -> list[dict]:
        battle = game.state.battle
        done = set(battle.data.get(self.key, ())) if battle is not None else set()
        return [o for o in OpponentMamodo().options(game, ctx) if o["value"] not in done]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇尚未處理的對手魔物")


@dataclass(frozen=True)
class OpponentNonMamodoCards:
    """對手場上魔物以外的卡(S-167「相手の魔物以外のカード」):魔物身上可被對手效果棄掉的搭檔(值為魔物槽 UID,
    M-049 / M-078 保護的除外)與獨立卡區的卡(值為該卡 UID;UID 全域唯一)。排除 battle.data[key] 已選的。"""
    key: str = "discard_targets"

    def options(self, game, ctx) -> list[dict]:
        opp = 1 - ctx["player"]
        battle = game.state.battle
        done = set(battle.data.get(self.key, ())) if battle is not None else set()
        out = OpponentPartneredMamodo(discard=True).options(game, ctx)
        out += [{"value": f.uid, "card": f.card, "zone": "field", "player": opp, "uid": f.uid}
                for f in game.state.players[opp].field_cards]
        return [o for o in out if o["value"] not in done]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇對手魔物以外的卡")


@dataclass(frozen=True)
class DiscardPicksRemain:
    """S-167 的逐張選擇還能繼續:沒選「不使用」、已選張數少於正面數(ctx["results"]),且還有可選的卡。"""
    key: str = "discard_targets"

    def test(self, game, ctx) -> bool:
        battle = game.state.battle
        if battle is None or battle.data.get(self.key + "_done"):
            return False
        heads = sum(1 for r in ctx.get("results", ()) if r)
        return len(battle.data.get(self.key, ())) < heads and bool(OpponentNonMamodoCards(self.key).options(game, ctx))


@dataclass(frozen=True)
class OpponentDiscardedPartner:
    """對手捨て札的搭檔卡,不需對應魔物;自己場上已有同名搭檔的除外(同名搭檔同場限 1 張)(M-058)。"""

    @staticmethod
    def _targets(game, player) -> list[dict]:
        from ..engine import discard_return_blocked, same_name_in_play
        if discard_return_blocked(game, player):   # M-085
            return []
        opp = 1 - player
        from ..engine import name_deploy_blocked
        return [discard_option(opp, i, number) for i, number in enumerate(game.state.players[opp].discard)
                if game.db[number].type == PARTNER and not same_name_in_play(game, player, game.db[number])
                and not name_deploy_blocked(game, player, game.db[number])]   # Ex-053

    def options(self, game, ctx) -> list[dict]:
        return self._targets(game, ctx["player"])

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {t["value"] for t in self._targets(game, ctx["player"])}:
            raise IllegalCommand("choose.invalid", "須選擇對手棄牌區的搭檔卡")


@dataclass(frozen=True)
class PartnerDiscardedThisTurn:
    """棄牌堆中本回合入墓的搭檔卡,且其家族魔物在場上尚有空位(尚未裝備搭檔)。
    name:指定時只列名稱完全相符的搭檔(M-113「ナゾナゾ博士」)。"""
    name: str = ""

    def _targets(self, game, player) -> list[dict]:
        from ..engine import discard_return_blocked, name_deploy_blocked
        if discard_return_blocked(game, player):   # M-085
            return []
        ps = game.state.players[player]
        out = []
        for i, number in enumerate(ps.discard):
            card = game.db[number]
            if card.type != PARTNER or number not in ps.discarded_this_turn:
                continue
            if self.name and card.name_ja != self.name:
                continue
            if name_deploy_blocked(game, player, card):   # Ex-053:本回合入墓的搭檔本身就同名
                continue
            slot = next((s for s in PlayablePartnerInDiscard.slots_for(game, player, card)), None)
            if slot is None:
                continue
            out.append(discard_option(player, i, number, slot_uid=slot.uid))
        return out

    def options(self, game, ctx) -> list[dict]:
        return self._targets(game, ctx["player"])

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if not any(t["value"] == value for t in self._targets(game, ctx["player"])):
            raise IllegalCommand("choose.invalid", "須選擇可放回的搭檔")


@dataclass(frozen=True)
class OpponentPartneredMamodo:
    """對手場上裝有搭檔的魔物;以 slot UID 作為選項值,顯示的卡為其搭檔。
    usable_only:只列可使用的搭檔(有啟動效果),排除「このカードが場にある→」的被動搭檔(E-010)。
    discard:選來棄掉時,排除不會被對手效果棄掉的搭檔(M-049)。
    names:指定時只列名稱完全相符的搭檔(M-104「『高嶺清麿』か『カフカ・サンビーム』」)。"""
    usable_only: bool = False
    discard: bool = False
    names: tuple = ()

    def _ok(self, game, opp, slot, card) -> bool:
        if self.usable_only and (card not in reg.ACTIVATED or slot.petrified):
            return False   # 石版状態の魔物についたパートナーの効果は使えません(選搭檔卡來棄掉則不受影響)
        if self.names and game.db[card].name_ja not in self.names:
            return False
        return not (self.discard and partner_discard_guarded(game, opp, slot, card))

    def options(self, game, ctx) -> list[dict]:
        opp = 1 - ctx["player"]
        return [partner_option(opp, s, c) for s in game.state.players[opp].slots for c in s.partner_cards
                if self._ok(game, opp, s, c)]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        slot, card = chosen_partner(game, 1 - ctx["player"], value)
        if slot is None or not self._ok(game, 1 - ctx["player"], slot, card):
            raise IllegalCommand("choose.invalid", "須選擇對手場上的搭檔卡")


@dataclass(frozen=True)
class DeployableMamodoInOwnBook:
    """自己魔書中可放出的魔物頁(E-012):場上未滿;變身後的魔物需場上有其變身前魔物,
    其餘不得與場上魔物同名;M-126 還要有足夠的魔物。選項值為頁碼。"""

    @staticmethod
    def _targets(game, player, extra: int = 0) -> list[dict]:
        """extra:放出條件的魔物數要多算的數量(Ex-046 判斷第 2 張時算進第 1 隻)。"""
        from ..engine import (MAX_FIELD_MAMODO, deploy_from_book_blocked, deploy_requirement_unmet,
                              name_deploy_blocked, own_book_pages, same_name_in_play)
        if deploy_from_book_blocked(game, {"player": player}):   # M-120
            return []
        from ..cards import MAMODO
        from ..engine import w_place_block
        ps = game.state.players[player]
        full = len(ps.slots) >= MAX_FIELD_MAMODO
        out = []
        for p in own_book_pages(game, player):          # Ex-060
            number = ps.card_at(p)
            card = game.db[number]
            if card.type != MAMODO or name_deploy_blocked(game, player, card):   # Ex-053
                continue
            if card.w_names:                             # W 魔物:要有底(場上已滿也可以,底會被棄掉)
                if w_place_block(game, player, card) is None:
                    out.append(page_option(player, p, number))
                continue
            if full or deploy_requirement_unmet(game, player, number, extra):   # M-126
                continue
            if number in reg.STACK_ON:
                if stack_base(game, player, number) is None:
                    continue
            elif same_name_in_play(game, player, card):
                continue
            out.append(page_option(player, p, number))
        return out

    name: str = ""   # 指定時只列名稱相同的魔物(E-034「ティオ」)
    exclude: str = ""   # ctx 中要排除的頁(PR-016:前半放回的頁)
    stone_tablet: bool = False   # 只列石版魔物(E-060)
    no_stack: bool = False   # 不列疊放的魔物(Ex-046)
    pair: bool = False       # 只列放出後仍有第 2 張可放的卡(Ex-046 的第 1 張)

    def options(self, game, ctx) -> list[dict]:
        from ..engine import MAX_FIELD_MAMODO
        targets = self._filtered(game, ctx)
        if self.pair:
            if len(game.state.players[ctx["player"]].slots) + 2 > MAX_FIELD_MAMODO:
                return []

            def name(t):
                return game.db[t["card"]].related_mamodo   # ( ) 內不同也算同名
            after_one_more = self._filtered(game, ctx, extra=1)
            # W 魔物放出時棄掉底下的魔物,場上的數量不變
            targets = [t for t in targets
                       if any(o["value"] != t["value"] and name(o) != name(t)
                              for o in (targets if game.db[t["card"]].w_names else after_one_more))]
        return targets

    def _filtered(self, game, ctx, extra: int = 0) -> list[dict]:
        targets = self._targets(game, ctx["player"], extra)
        if self.exclude:
            targets = [t for t in targets if t["value"] not in ctx.get(self.exclude, ())]
        if self.name:
            targets = [t for t in targets if game.db[t["card"]].name_ja == self.name]
        if self.no_stack:
            targets = [t for t in targets if t["card"] not in reg.STACK_ON]
        if self.stone_tablet:
            targets = [t for t in targets if game.db[t["card"]].stone_tablet]
        return targets

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {t["value"] for t in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇魔書中可放出的魔物卡")


@dataclass(frozen=True)
class MamodoOrPartnerPagesInOwnBook:
    """自己魔書中可放出的魔物頁與可裝備的搭檔頁,依頁碼排序(MJ-003「魔物カードかパートナーカード1枚を選び」)。
    選項值為頁碼。"""

    def options(self, game, ctx) -> list[dict]:
        opts = DeployableMamodoInOwnBook().options(game, ctx) + AttachablePartnerPagesInOwnBook().options(game, ctx)
        return sorted(opts, key=lambda o: o["page"])

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇魔書中可放出的魔物卡或可裝備的搭檔卡")


@dataclass(frozen=True)
class BoundPageIsPartner:
    """ctx 中綁定的自己魔書頁是搭檔卡(MJ-003 依選中的卡分為裝備或放出)。"""
    page: Ref = Ref("page")

    def test(self, game, ctx) -> bool:
        ps = game.state.players[ctx["player"]]
        return game.db[ps.card_at(ctx[self.page.name])].type == PARTNER


@dataclass(frozen=True)
class OpponentFieldCards:
    """對手獨立卡區中指定類型的卡(Ex-074「相手の場のMJ12カード」)。選項值為該卡的 uid。"""
    card_type: str = "mj12"

    def options(self, game, ctx) -> list[dict]:
        opp = 1 - ctx["player"]
        return [{"value": f.uid, "card": f.card, "zone": "field", "player": opp, "uid": f.uid}
                for f in game.state.players[opp].field_cards if game.db[f.card].type == self.card_type]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇對手場上的 MJ12 卡")


@dataclass(frozen=True)
class OpponentBookCards:
    """對手魔書中(尚未離開的)指定類型的卡;exclude_last 時排除末頁(E-016 戰術 / E-017 事件)。
    card_type 為 None 時不限類型;restricting 時只列具有限制效果的卡(E-045)。"""
    card_type: str | None
    exclude_last: bool = False
    restricting: bool = False
    names: tuple = ()                    # 只列名稱完全相符的卡(Ex-072「プロフェッサー・ダルタニアン」)
    same_name_as_discard: bool = False   # 只列與對手棄牌區中某張卡同名的卡(E-050,card_name_key)
    after_current: bool = False          # 只列今のページより後ろ(翻開的頁之後)的頁(PR-013)
    excluding: str = ""                  # 排除 ctx 中這個綁定已選的頁(Ex-072 的第 2 張)

    def options(self, game, ctx) -> list[dict]:
        from ..engine import book_hidden
        if book_hidden(game, 1 - ctx["player"]):   # M-079:自分の魔本は相手に見られない
            return []
        opp = game.state.players[1 - ctx["player"]]
        keys = {card_name_key(game.db[n].name_ja) for n in opp.discard} if self.same_name_as_discard else None
        out = []
        for p in range(1, 33):
            if p in opp.consumed_pages or (self.exclude_last and p == 32):
                continue
            if self.after_current and p <= opp.pos + 1:
                continue
            if self.excluding and ctx.get(self.excluding) == p:
                continue
            number = opp.card_at(p)
            card = game.db[number]
            if self.card_type is not None and card.type != self.card_type:
                continue
            if self.restricting and not restriction_kinds(number):
                continue
            if self.names and card.name_ja not in self.names:
                continue
            if keys is not None and card_name_key(card.name_ja) not in keys:
                continue
            out.append(page_option(1 - ctx["player"], p, number))
        return out

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇對手書中對應類型的卡")


@dataclass(frozen=True)
class OwnBookCopiesOf:
    """自己魔書中(尚未離開的)卡號為 number 的頁(S-043 / S-048)。"""
    number: str

    def options(self, game, ctx) -> list[dict]:
        from ..engine import deploy_from_book_blocked, name_deploy_blocked, own_book_pages
        ps = game.state.players[ctx["player"]]
        if name_deploy_blocked(game, ctx["player"], game.db[self.number]) \
                or deploy_from_book_blocked(game, ctx):   # Ex-053、M-120
            return []
        return [page_option(ctx["player"], p, ps.card_at(p))
                for p in own_book_pages(game, ctx["player"]) if ps.card_at(p) == self.number]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇魔書中的指定卡")


@dataclass(frozen=True)
class RobnosTransformMode:
    """羅布諾斯雙向轉換的模式(S-043),只列可完整執行的模式:
    融合:場上二體 ≥2 且魔書有完全體;分裂:場上有完全體、魔書至少 2 張二體,且棄掉完全體後場上放得下 2 隻。"""
    double: str = "M-024"
    complete: str = "M-025"

    def _modes(self, game, ctx) -> list[str]:
        from ..state import MAX_FIELD_MAMODO
        slots = game.state.players[ctx["player"]].slots
        doubles = sum(1 for s in slots if s.top == self.double)
        completes = sum(1 for s in slots if s.top == self.complete)
        in_book = lambda number: len(OwnBookCopiesOf(number).options(game, ctx))  # noqa: E731
        modes = []
        if doubles >= 2 and in_book(self.complete) >= 1:
            modes.append("fuse")
        if completes and in_book(self.double) >= 2 and len(slots) - 1 + 2 <= MAX_FIELD_MAMODO:
            modes.append("split")
        return modes

    def options(self, game, ctx) -> list[dict]:
        return [{"value": m, "label": f"s043_{m}"} for m in self._modes(game, ctx)]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in self._modes(game, ctx):
            raise IllegalCommand("choose.invalid", "此模式目前無法執行")


@dataclass(frozen=True)
class EffectOptions:
    """「次の効果の、片方または両方を、好きな順で使う」的效果選項(E-021)。

    entries 為 (value, label, requires):requires 為選項規格時,至少有一個選項該效果才可選;為條件(有 test)時
    條件成立才可選(P-053 擋下 P-041 的魔書傷害);None 表示恆可選。
    after 為先前選擇的綁定名稱:排除已用的效果,並加「不使用」(value None);沒有其他可用效果時不加。
    """
    entries: tuple = ()
    after: str = ""

    def _available(self, game, ctx) -> list[tuple]:
        used = ctx.get(self.after) if self.after else None
        return [(value, label) for value, label, requires in self.entries
                if value != used and (requires is None or (
                    requires.test(game, ctx) if hasattr(requires, "test") else requires.options(game, ctx)))]

    def options(self, game, ctx) -> list[dict]:
        out = [{"value": value, "label": label} for value, label in self._available(game, ctx)]
        if self.after and out:
            out.append({"value": None, "label": "skip"})
        return out

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value is None and self.after:
            return
        if value not in [v for v, _ in self._available(game, ctx)]:
            raise IllegalCommand("choose.invalid", "無效的效果選擇")


@dataclass(frozen=True)
class NextStartPhase:
    """下一個開始階段;own=True 時為效果擁有者的下一個開始階段(M-067「次の自分のターンのスタートフェイズ」)。"""
    kind: ClassVar[str] = "start_phase"
    own: bool = False



@dataclass(frozen=True)
class EffectUsable:
    """自己現在能使用 category 類的效果(M-115 / M-116 / M-117 沒有擋下):EffectOptions 的選項條件(E-049 / Ex-033)。"""
    category: str

    def test(self, game, ctx) -> bool:
        from ..engine import effect_lock
        return effect_lock(game, ctx["player"], self.category) is None


# ================================================================ 停點節點

@dataclass(frozen=True)
class Choose(Effect):
    """玩家選擇:單一選項自動解決(auto_single=False 時仍由玩家選);多選項建立 pending,
    回應後把選到的值綁定到 bind。"""
    target: Any = None
    bind: str = "choice"
    prompt: str = ""
    then: Effect = field(default_factory=Nothing)
    auto_single: bool = True

    def children(self):
        return (self.then,)

    @property
    def may_suspend(self) -> bool:
        return True

    def run(self, rt, ctx, path):
        game = rt.game
        options = self.target.options(game, ctx)
        if not options:
            return True
        if len(options) == 1 and self.auto_single:
            ctx[self.bind] = options[0]["value"]
            return self.then.run(rt, ctx, path + (0,))
        game.state.pending = PendingChoice(
            kind=self.prompt, player=ctx["player"], options=options, source=ctx["source"],
            data={CHOICE_KEY: rt.cont(ctx, path)})
        game.emit(rt.batch, "choice_required", kind=self.prompt, player=ctx["player"],
                  options=options)
        return False

    def resume(self, rt, ctx, value, path, floor):
        self.target.validate(rt.game, ctx, value)   # 驗證失敗拋出,引擎保留 pending
        ctx[self.bind] = value
        if self.then.run(rt, ctx, path + (0,)):
            _ascend(rt, ctx, path, floor)


@dataclass(frozen=True)
class AwaitBookReviewEnd(Effect):
    """檢視對手魔書後沒有可選的卡:停下等檢視者「結束檢視」,在這之前對手不能行動。
    選項附對手魔書所有未離開頁的卡面(pending 的選項只送給決策者),重新整理後仍可檢視。"""
    prompt: ClassVar[str] = "end_book_review"

    @property
    def may_suspend(self) -> bool:
        return True

    def run(self, rt, ctx, path):
        game = rt.game
        player = ctx["player"]
        opp = game.state.players[1 - player]
        options = [{"value": None, "label": "end_review", "player": 1 - player,
                    "cards": [{"page": p, "card": opp.card_at(p)}
                              for p in range(1, 33) if p not in opp.consumed_pages]}]
        game.state.pending = PendingChoice(
            kind=self.prompt, player=player, options=options, source=ctx["source"],
            data={CHOICE_KEY: rt.cont(ctx, path)})
        game.emit(rt.batch, "choice_required", kind=self.prompt, player=player, options=options)
        return False

    def resume(self, rt, ctx, value, path, floor):
        from ..engine import IllegalCommand
        if value is not None:
            raise IllegalCommand("choose.invalid", "只能結束檢視")
        _ascend(rt, ctx, path, floor)


@dataclass(frozen=True)
class Standby(Effect):
    """排程待命(脫離式):排程後立即完成;觸發時只解決 then,不再上溯。

    then 只能同步完成(不含會停下的節點),由註冊時的 validate_tree 檢查。
    """
    at: Any = field(default_factory=NextStartPhase)
    expires: str = "turn"
    then: Effect = field(default_factory=Nothing)
    restricts: tuple = ()   # 待命中的限制分類(作用於對手),供 P-034 / E-036 移除(S-074)

    def children(self):
        return (self.then,)

    @property
    def may_suspend(self) -> bool:
        return False

    def run(self, rt, ctx, path):
        data = {"callback": "effect_tree_resume", "expires": self.expires,
                CONT_KEY: rt.cont(ctx, path, floor=len(path) + 1)}
        if self.restricts:
            data["restricts"] = list(self.restricts)
        if getattr(self.at, "own", False):
            data["own_start"] = True
        schedule_standby(rt.game, rt.batch, kind=self.at.kind, source=ctx["source"], owner=ctx["player"],
                         data=data)
        return True

    def resume(self, rt, ctx, value, path, floor):
        self.then.run(rt, ctx, path + (0,))


def _flip(rt: Run, ctx: EffectContext, path: tuple, count: int, flipper: int):
    """擲幣並經過擲硬幣子階段。子階段同步結束時回傳結果;停在子階段的 pending 時回傳 None,
    之後由 effect_tree_resume 以 CONT_KEY 續體呼叫 path 節點的 resume(value=結果)。"""
    global _next_token
    _next_token += 1
    token = _next_token
    holder: dict = {}
    _INFLIGHT[token] = holder
    try:
        flip_coins(rt.game, rt.batch, flipper, count, ctx["source"], "effect_tree_resume",
                   {CONT_KEY: rt.cont(ctx, path), TOKEN_KEY: token})
    finally:
        _INFLIGHT.pop(token, None)
    return holder.get("results")


@dataclass(frozen=True)
class OwnMamodoAndPartnerCount:
    """計數規格:自己場上魔物與搭檔的數量(E-046 的擲幣次數)。"""

    def value(self, game, ctx) -> int:
        slots = active_slots(game.state.players[ctx["player"]].slots)      # 石版状態的魔物不算
        return len(slots) + sum(len(s.partners) for s in slots)


@dataclass(frozen=True)
class NegateNextDamageThisBattle(Effect):
    """[待命] 本場戰鬥中,自己頂層為 number 的魔物下一次受到傷害時不受該傷害,之後解決 then
    (脫離式,同 Standby;then 只能同步完成)。ctx["shielded"] 為受保護魔物的 UID(P-006)。"""
    number: str = ""
    then: Effect = field(default_factory=Nothing)

    def children(self):
        return (self.then,)

    @property
    def may_suspend(self) -> bool:
        return False

    def run(self, rt, ctx, path):
        slot = next((s for s in rt.game.state.players[ctx["player"]].slots if s.top == self.number), None)
        if slot is None:
            return True
        ctx = dict(ctx, shielded=slot.uid)
        schedule_standby(rt.game, rt.batch, kind="negate_damage", source=ctx["source"], owner=ctx["player"],
                         data={"slot_uid": slot.uid, "after": "effect_tree_resume", "expires": "battle",
                               CONT_KEY: rt.cont(ctx, path, floor=len(path) + 1)})
        return True

    def resume(self, rt, ctx, value, path, floor):
        self.then.run(rt, ctx, path + (0,))


@dataclass(frozen=True)
class Coin(Effect):
    """由 flipper 擲 count 枚硬幣(經過擲硬幣子階段),確認後依條件走 then / otherwise。

    count 可為計數規格(有 value(game, ctx),如 OwnMamodoAndPartnerCount),在執行時計算;0 枚時不擲,
    以空結果分支(E-046)。
    flipper="opponent" 時由對手擲(E-020):M-012 由對手決定、M-019 由效果擁有者決定。
    ctx["player"] 始終是效果擁有者,不因擲幣者改變。
    """
    count: Any = 1
    on: Any = field(default_factory=HeadsAtLeast)
    then: Effect = field(default_factory=Nothing)
    otherwise: Effect = field(default_factory=Nothing)
    flipper: str = "self"

    def __post_init__(self):
        _check_who(self.flipper)

    def children(self):
        return (self.then, self.otherwise)

    @property
    def may_suspend(self) -> bool:
        return True

    def run(self, rt, ctx, path):
        count = self.count if isinstance(self.count, int) else self.count.value(rt.game, ctx)
        if count == 0:
            return self._branch(rt, ctx, path, [])
        results = _flip(rt, ctx, path, count, _who(ctx, self.flipper))
        if results is None:
            return False    # 進入擲硬幣子階段的 pending,之後由 resume 接手
        return self._branch(rt, ctx, path, results)

    def _branch(self, rt, ctx, path, results) -> bool:
        ctx["results"] = [bool(r) for r in results]
        idx = 0 if self.on.test(rt.game, ctx) else 1
        return self.children()[idx].run(rt, ctx, path + (idx,))

    def resume(self, rt, ctx, value, path, floor):
        if self._branch(rt, ctx, path, value):
            _ascend(rt, ctx, path, floor)


@dataclass(frozen=True)
class CoinWithPaidReflip(Effect):
    """擲 count 枚硬幣;符合 on 則解決 then。不符合時,若 MP ≥ cost 就詢問是否付 cost 重擲,
    可重複任意次(E-011)。

    迴圈只發生在本節點內部:玩家選擇重擲時付費後重新執行本節點(同一個 path),
    直到結果符合、玩家停止或 MP 不足時,本節點才算完成並上溯一次。
    兩種停點:擲硬幣子階段(CONT_KEY → resume)、重擲詢問(CHOICE_KEY → resume_choice)。
    """
    count: int = 1
    on: Any = field(default_factory=HeadsAtLeast)
    cost: int = 0
    prompt: str = ""
    then: Effect = field(default_factory=Nothing)

    def children(self):
        return (self.then,)

    @property
    def may_suspend(self) -> bool:
        return True

    def run(self, rt, ctx, path):
        return self._flip_and_branch(rt, ctx, path, floor=0)

    def _flip_and_branch(self, rt, ctx, path, floor) -> bool:
        results = _flip(rt, ctx, path, self.count, ctx["player"])
        if results is None:
            return False
        return self._after_results(rt, ctx, path, floor, results)

    def _after_results(self, rt, ctx, path, floor, results) -> bool:
        ctx["results"] = [bool(r) for r in results]
        if self.on.test(rt.game, ctx):
            return self.then.run(rt, ctx, path + (0,))
        player = ctx["player"]
        if rt.game.state.players[player].mp < self.cost:
            return True     # 無法重擲:本節點結束,無效果
        rt.game.state.pending = PendingChoice(
            kind=self.prompt, player=player, source=ctx["source"],
            options=[{"value": True, "label": "pay_reflip"}, {"value": False, "label": "stop"}],
            data={CHOICE_KEY: rt.cont(ctx, path, floor)}, info=coin_info(results))
        rt.game.emit(rt.batch, "choice_required", kind=self.prompt, player=player)
        return False

    def resume(self, rt, ctx, value, path, floor):
        """擲硬幣子階段結束,value 為結果。"""
        if self._after_results(rt, ctx, path, floor, value):
            _ascend(rt, ctx, path, floor)

    def resume_choice(self, rt, ctx, value, path, floor):
        """玩家回應重擲詢問:True 付費重擲、False 停止。驗證先於任何狀態變更。"""
        from ..engine import IllegalCommand, pay_mp
        if value is not True and value is not False:
            raise IllegalCommand("choose.invalid", "須選擇是否重擲")
        player = ctx["player"]
        if value and rt.game.state.players[player].mp < self.cost:
            raise IllegalCommand("choose.invalid", "MP 不足以重擲")
        if value:
            pay_mp(rt.game, rt.batch, player, self.cost, ctx["source"])
            if not self._flip_and_branch(rt, ctx, path, floor):
                return
        _ascend(rt, ctx, path, floor)


# ================================================================ 葉節點(包裝 primitives)

@dataclass(frozen=True)
class AddPower(Effect):
    """對 target 綁定的魔物加魔力(side="opponent" 時為對手的魔物,Ex-002)。執行時才依 UID 重新查找;
    目標已離場則無效果、無事件。"""
    raises_power: ClassVar[bool] = True   # amount > 0 時是「魔物の魔力を上げる」(Ex-070)
    amount: int = 0
    duration: str = ""
    target: Ref = Ref("slot")
    side: str = "self"

    def __post_init__(self):
        _check_who(self.side)

    def run(self, rt, ctx, path):
        player = ctx["player"]
        owner = _who(ctx, self.side)
        slot = rt.game.state.slot_by_uid(owner, ctx[self.target.name])
        if slot is None:
            return True
        add_power(rt.game, rt.batch, source=ctx["source"], owner=player, target_player=owner,
                  target_slot=slot.uid, amount=self.amount, duration=self.duration)
        return True


@dataclass(frozen=True)
class AddPowerPerOwnMamodo(Effect):
    """自己場上所有魔物(含之後放出的)魔力 +amount × 當下自己場上的魔物數,每次查詢重算(E-048)。"""
    raises_power: ClassVar[bool] = True
    amount: int = 0
    duration: str = DUR_UNTIL_END_NEXT_TURN

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="power_per_own_mamodo", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=player, amount=self.amount)
        return True


@dataclass(frozen=True)
class RestrictOpponent(Effect):
    """對對手設置限制旗標(禁戰術卡等)。"""
    flag: str = ""
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_restriction(rt.game, rt.batch, source=ctx["source"], owner=player,
                        target_player=1 - player, flag=self.flag, duration=self.duration)
        return True


@dataclass(frozen=True)
class NegateAttack(Effect):
    """使目前戰鬥的攻擊無效。"""

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is None:
            return True
        battle.attack_negated = True
        battle.data["attack_negated_by"] = ctx["source"]
        battle.data["attack_negated_owner"] = ctx["player"]   # 被無效的效果(E-052)只算對手的無效
        rt.game.emit(rt.batch, "attack_negated", source=ctx["source"], player=ctx["player"])
        return True


@dataclass(frozen=True)
class MakeNextAttackUndefendable(Effect):
    """[待命] 本回合下一場戰鬥的攻擊不可被防禦。mamodo 指定時,只在以「mamodo」の術攻擊時生效(P-001);
    own_slot 時為這隻魔物的名稱(M-054「この魔物の術」)。判定見 card-effects「『〇〇の術』的判定」。"""
    mamodo: str | None = None
    own_slot: bool = False

    def run(self, rt, ctx, path):
        data = {"expires": "next_battle"}
        if self.mamodo:
            data["mamodo"] = self.mamodo
        if self.own_slot:   # 「この魔物の術」:依這隻魔物的名稱判定(同 mamodo 指定)
            data["mamodo"] = family(rt.game, rt.game.state.slot_by_uid(ctx["player"], ctx["self_slot"]))
        schedule_standby(rt.game, rt.batch, kind="attack_undefendable",
                         source=ctx["source"], owner=ctx["player"], data=data)
        return True


@dataclass(frozen=True)
class MakeAttackUndefendable(Effect):
    """使目前這場戰鬥的攻擊立即不可被防禦(與 MakeNextAttackUndefendable 不同:
    後者是排程給下一場戰鬥的待命,這裡是宣告時直接作用於當前戰鬥)。"""

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is not None:
            battle.attack_undefendable = True
        return True


@dataclass(frozen=True)
class ScheduleInjureInsteadNextWin(Effect):
    """[待命] 本回合下一場戰鬥,沒有指定對象的傷害改為傷害對手 1 隻魔物(S-057);那一場不適用時也用掉。"""

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="injure_instead",
                         source=ctx["source"], owner=ctx["player"], data={"expires": "next_battle"})
        return True


@dataclass(frozen=True)
class GrantFullImmune(Effect):
    """令自己的魔書與魔物至對手下個結束階段前不受傷害(S-037 / S-041)。"""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="full_immune", source=ctx["source"], owner=player,
                     duration=DUR_UNTIL_END_NEXT_TURN, target_player=player)
        return True


@dataclass(frozen=True)
class AdjustDefenseDamage(Effect):
    """調整目前戰鬥中防禦方承受的傷害值(S-027:-1)。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is None:
            return True
        battle.data["defense_damage_delta"] = battle.data.get("defense_damage_delta", 0) + self.amount
        rt.game.emit(rt.batch, "effect_applied", source=ctx["source"], amount=self.amount)
        return True


@dataclass(frozen=True)
class DisableProtection(Effect):
    """本場戰鬥中,防禦方不能保護這個戰術的傷害(打在魔書或經 S-057 等改打魔物都一樣)(S-035 類)。"""
    restricts: ClassVar[tuple[str, ...]] = ("protect",)

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is None:
            return True
        from ..engine import forbid_protection
        forbid_protection(battle, battle.defender)
        rt.game.emit(rt.batch, "effect_applied", source=ctx["source"])
        return True


@dataclass(frozen=True)
class ProtectionCostsMp(Effect):
    """本場戰鬥中,防禦方要付自己的 MP amount 才能保護這個戰術的傷害(S-172「相手自身のMPを3へらさなければ…
    『かばう』ことができない」):可付代價解除的「かばうことができない」限制,記在 battle.data["protect_mp_cost"],
    由引擎的保護決策讀取(比照 S-035 的 DisableProtection)。"""
    restricts: ClassVar[tuple[str, ...]] = ("protect",)
    amount: int = 0

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is not None:
            battle.data["protect_mp_cost"] = {"player": battle.defender, "amount": self.amount}
            rt.game.emit(rt.batch, "effect_applied", source=ctx["source"])
        return True


@dataclass(frozen=True)
class AddSpellPowerPerHeads(Effect):
    """依 ctx["results"](Coin 擲出的結果)的正面數量,為本場戰鬥中這個戰術(ctx["side"] 那一方)的魔力加值(S-040)。"""
    per_head: int = 0

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is None:
            return True
        amount = sum(ctx["results"]) * self.per_head
        add_spell_power(battle, ctx["side"], ctx["source"], amount)
        rt.game.emit(rt.batch, "effect_applied", source=ctx["source"], amount=amount)
        return True


@dataclass(frozen=True)
class HealSlot(Effect):
    """令 target 綁定的魔物回復健康狀態(E-006)。執行時才依 UID 重新查找,目標已離場則無效果。"""
    target: Ref = Ref("slot")

    def run(self, rt, ctx, path):
        player = ctx["player"]
        slot = rt.game.state.slot_by_uid(player, ctx[self.target.name])
        if slot is None:
            return True
        heal_slot(rt.game, rt.batch, player, slot, ctx["source"])
        return True


@dataclass(frozen=True)
class TurnPagesForward(Effect):
    """target("self" / "opponent")的魔書翻頁(效果造成,不獲得 MP);翻完即敗(E-005 / E-014)。
    翻自己的魔書時算「自分の魔本をめくる」效果,受 P-010 的「合計1回」限制。"""
    leaves: int = 1
    target: str = "self"

    def __post_init__(self):
        _check_who(self.target)

    def run(self, rt, ctx, path):
        if self.target == "self":
            own_book_turn_effect(rt.game, rt.batch, ctx["player"], self.leaves, ctx["source"])
            return True
        lock = ctx.get("standby_turn_lock")      # 待命的解決(S-153):M-116 在排定時判斷,卡號為擋下的卡,"" 為沒有
        if lock:
            rt.game.emit(rt.batch, "effect_blocked", player=ctx["player"], card=ctx["source"], slot=None, by=[lock],
                         when="turn_book")
            return True
        turn_pages(rt.game, rt.batch, _who(ctx, self.target), self.leaves, ctx["source"], by=ctx["player"],
                   standby=lock is not None)
        return True


@dataclass(frozen=True)
class TurnPagesBack(Effect):
    """自己魔書回翻頁(E-005 正正);算「自分の魔本をもどす」效果,受 P-018 的「合計1回」限制。"""
    leaves: int = 1

    def run(self, rt, ctx, path):
        own_book_turn_effect(rt.game, rt.batch, ctx["player"], -self.leaves, ctx["source"])
        return True


@dataclass(frozen=True)
class GainMp(Effect):
    """target("self" / "opponent")的 MP 增加固定值(E-020)。"""
    amount: int = 0
    target: str = "self"

    def __post_init__(self):
        _check_who(self.target)

    def run(self, rt, ctx, path):
        from ..engine import gain_mp
        gain_mp(rt.game, rt.batch, _who(ctx, self.target), self.amount, ctx["source"], by=ctx["player"])
        return True


@dataclass(frozen=True)
class GainMpPerHeads(Effect):
    """依 ctx["results"] 的正面數量,為自己增加 MP(E-026:每正面 +2)。"""
    per_head: int = 0

    def run(self, rt, ctx, path):
        from ..engine import gain_mp
        amount = sum(ctx["results"]) * self.per_head
        gain_mp(rt.game, rt.batch, ctx["player"], amount, ctx["source"], by=ctx["player"])
        return True


@dataclass(frozen=True)
class AttachOpponentPartnerToSelf(Effect):
    """把 Choose(OpponentDiscardedPartner()) 選中的對手捨て札的搭檔裝在這隻魔物上,持有者記為對手
    (離場時回到對手的捨て札),並觸發其登場效果(M-058)。"""
    index: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        game = rt.game
        player = ctx["player"]
        opp = 1 - player
        slot = game.state.slot_by_uid(player, ctx.get("self_slot", -1))
        from ..engine import has_partner_room
        from ..state import PartnerCard
        if slot is None or not has_partner_room(game, slot) or partner_attach_blocked(game, ctx["player"], slot):   # 場面已變化 / E-055
            return True
        number = game.state.players[opp].discard.pop(ctx[self.index.name])
        slot.partners.append(PartnerCard(number, opp))
        game.emit(rt.batch, "card_played", player=player, card=number, slot=slot.uid,
                  zone="partner", from_discard=True, owner=opp)
        run_on_play(game, rt.batch, player, slot, number)
        return True


@dataclass(frozen=True)
class AttachPartnerFromDiscard(Effect):
    """把 Choose(spec) 選中的搭檔卡從棄牌堆裝到對應魔物上,並觸發其登場效果(E-011 / E-022)。

    spec 須提供 _targets(game, player) → [{"value": 棄牌索引, "slot_uid": ...}],與 Choose 用的相同。
    """
    spec: Any = field(default_factory=PartnerDiscardedThisTurn)
    index: Ref = Ref("choice")
    until_turn_end: bool = False   # S-090「このターンが終わると捨て札になる」
    slot: Ref | None = None        # 使用者選的裝備對象(E-011 / M-092);None 時用 spec 的對象

    def run(self, rt, ctx, path):
        game = rt.game
        player = ctx["player"]
        ps = game.state.players[player]
        idx = ctx[self.index.name]
        targets = {t["value"]: t for t in self.spec._targets(game, player)}
        t = targets.get(idx)
        if t is None:      # 場面已變化(Choose 已驗證過,理論上不會發生),防禦性放棄
            return True
        uid = ctx.get(self.slot.name) if self.slot is not None else t["slot_uid"]
        slot = game.state.slot_by_uid(player, uid)
        from ..engine import has_partner_room
        from ..state import PartnerCard
        if slot is None or not has_partner_room(game, slot):   # 理論上 Choose 已驗證;防禦性放棄
            return True
        number = ps.discard.pop(idx)
        slot.partners.append(PartnerCard(number))
        game.emit(rt.batch, "card_played", player=player, card=number, slot=slot.uid,
                  zone="partner", from_discard=True)
        if self.until_turn_end:   # 由引擎在回合結束時棄掉(仍裝在這隻魔物上才棄)
            add_modifier(game, rt.batch, kind="discard_partner_at_turn_end", source=ctx["source"], owner=player,
                         duration=DUR_TURN, target_player=player, target_slot=slot.uid, data={"card": number})
        run_on_play(game, rt.batch, player, slot, number)
        return True


@dataclass(frozen=True)
class DiscardChosenOpponentFieldCard(Effect):
    """把對手獨立卡區中 target 綁定的卡棄掉(Ex-074)。執行時依 uid 重新查找,已離場則無效果。"""
    target: Ref = Ref("field")

    def run(self, rt, ctx, path):
        from ..engine import discard_field_card
        opp = 1 - ctx["player"]
        fc = rt.game.state.field_card_by_uid(opp, ctx[self.target.name])
        if fc is not None:
            discard_field_card(rt.game, rt.batch, opp, fc, ctx["source"])
        return True


@dataclass(frozen=True)
class AddPowerToOwnStoneTablets(Effect):
    """自己的石版魔物(含之後放出的)魔力 +amount,到 duration 為止(Ex-069;比照 E-048)。"""
    raises_power: ClassVar[bool] = True
    amount: int = 0
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="power_stone_tablet", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=player, amount=self.amount)
        return True


@dataclass(frozen=True)
class OpponentMamodoByStone:
    """選項規格:自己場上沒有「同類」魔物時,對手場上該類、可被選擇的魔物(Ex-000)。
    stone=True:自己沒有石版魔物時,對手的石版魔物;False:自己沒有石版魔物以外的魔物時,對手的石版魔物以外的魔物。"""
    stone: bool = True

    def options(self, game, ctx) -> list[dict]:
        from ..engine import is_stone_tablet
        player = ctx["player"]
        if any(is_stone_tablet(game, s) == self.stone for s in game.state.players[player].slots):
            return []
        return [slot_option(1 - player, s) for s in selectable_opponent_slots(game, player)
                if is_stone_tablet(game, s) == self.stone]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇符合條件的對手魔物")


@dataclass(frozen=True)
class SidePowerThisTurn(Effect):
    """【ステイ】這回合自己所有攻擊(side "attack")/ 防禦("defense")的合計魔力 +amount(MJ-002 / MJ-005)。"""
    side: str = "attack"
    amount: int = 0

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="side_power", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_TURN, target_player=ctx["player"], amount=self.amount, data={"side": self.side})
        return True


@dataclass(frozen=True)
class DiscardChosenPartner(Effect):
    """棄掉 Choose(OpponentPartneredMamodo()) 選中魔物身上的搭檔卡(S-039)。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        opp = 1 - ctx["player"]
        slot, card = chosen_partner(rt.game, opp, ctx[self.target.name])
        if slot is None:
            return True
        if partner_discard_guarded(rt.game, opp, slot, card):   # M-049:相手の効果では捨て札にならない
            rt.game.emit(rt.batch, "discard_prevented", player=opp, slot=slot.uid, card=card)
            return True
        discard_partner(rt.game, rt.batch, opp, slot, card, ctx["source"])
        return True


@dataclass(frozen=True)
class DiscardAllOpponentPartners(Effect):
    """「相手のパートナーすべてを選び、捨て札にする」(S-199):依場上順序棄掉對手全部的搭檔卡;
    不會被對手效果棄掉的搭檔(M-049)留下。"""

    def run(self, rt, ctx, path):
        opp = 1 - ctx["player"]
        for slot in list(rt.game.state.players[opp].slots):
            for card in list(slot.partner_cards):
                if partner_discard_guarded(rt.game, opp, slot, card):
                    rt.game.emit(rt.batch, "discard_prevented", player=opp, slot=slot.uid, card=card)
                    continue
                discard_partner(rt.game, rt.batch, opp, slot, card, ctx["source"])
        return True


@dataclass(frozen=True)
class AddPowerToAllOpponentMamodo(Effect):
    """S-033「相手の魔物すべてを選び、その魔物の魔力を-2000」:「魔物すべて」不指定特定的魔物卡,之後放出的也算
    (日本玩家回覆的原則,card-effects design「第 5 賽季魔物 C1 的解讀」);對手玩家層級一筆 power_all。
    寫了「選び」:計算時排除當下選不到的魔物(S-121、M-075、Ex-099,石版状態)。"""
    amount: int = 0
    duration: str = ""

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="power_all", source=ctx["source"], owner=ctx["player"],
                     duration=self.duration, target_player=1 - ctx["player"], amount=self.amount,
                     data={"selects": True})
        return True


@dataclass(frozen=True)
class MarkInjuredMamodoDiscarded(Effect):
    """本場戰鬥中,因此戰術負傷的魔物直接入墓而非負傷(S-031)。"""

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is not None:
            battle.data["injure_to_discard"] = True
        return True


@dataclass(frozen=True)
class AddSpellSelfBonus(Effect):
    """此戰術的魔力加值,攻防皆可(依 on_declare 的 ctx["side"])(S-108)。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is None:
            return True
        add_spell_power(battle, ctx["side"], ctx["source"], self.amount)
        return True


@dataclass(frozen=True)
class AddDefenseSelfBonus(Effect):
    """以此戰術防禦時魔力加值(S-016)。事件 source 沿用遷移前的 "defense_bonus"。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is None:
            return True
        add_spell_power(battle, "defense", ctx["source"], self.amount, kind="defense_self")
        rt.game.emit(rt.batch, "effect_applied", source="defense_bonus", amount=self.amount)
        return True


@dataclass(frozen=True)
class AddAttackSelfBonus(Effect):
    """以此戰術攻擊時魔力加值(S-017)。事件 source 沿用遷移前的 "attack_bonus"。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is None:
            return True
        add_spell_power(battle, "attack", ctx["source"], self.amount)
        rt.game.emit(rt.batch, "effect_applied", source="attack_bonus", amount=self.amount)
        return True


@dataclass(frozen=True)
class ReduceOpponentMp(Effect):
    """對手 MP 減少(不足額時歸 0)(S-020)。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        reduce_opponent_mp(rt.game, rt.batch, ctx["player"], self.amount, ctx["source"])
        return True


@dataclass(frozen=True)
class GainMpPerDamage(Effect):
    """依 ctx["amount"](本次受到的傷害 = 翻頁數)為自己增加 MP(S-056:每點 +2)。"""
    per_point: int = 0

    def run(self, rt, ctx, path):
        from ..engine import gain_mp
        gain_mp(rt.game, rt.batch, ctx["player"], ctx["amount"] * self.per_point, ctx["source"], by=ctx["player"])
        return True


@dataclass(frozen=True)
class DamageOpponentBookAndAllMamodo(BattleExit):
    """獲勝時接管傷害流程:對防方魔書造成本戰術傷害,並對其場上每隻魔物各造成 1 點傷害(S-036)。

    on_win 含這個節點時,引擎不再走預設的魔書傷害。
    傷害流程可能進入引擎自己的 pending(保護 / 順序),那是引擎的停點,不是效果樹的停點。
    book_first:效果文指定先魔書、後魔物(S-168「次の効果の両方を、この順で使う」),魔物傷害排在魔書傷害結算之後,
    受方只在魔物傷害之間決定順序。
    """
    book_first: bool = False
    book: bool = True   # False:只對宣告時選定的魔物(S-187 反面、S-198 正面)

    def run(self, rt, ctx, path):
        from ..engine import _attack_damage_amount, _start_damage
        game = rt.game
        player = ctx["player"]
        opp = 1 - player
        battle = game.state.battle
        amount = _attack_damage_amount(game, battle)
        items = []
        if not self.book:
            pass
        elif battle.data.get("injure_instead"):             # S-057:「相手の魔本にダメージ」改為傷害選定的魔物(S-115)
            target = game.state.slot_by_uid(opp, battle.data.get("injure_target", -1)) \
                if battle.data.get("injure_target") is not None else None
            if target is not None:
                items.append({"kind": "slot", "player": opp, "slot_uid": target.uid, "amount": 1})
        elif amount > 0:
            items.append({"kind": "book", "player": opp, "amount": amount})
        declared = battle.data.get("declared_targets")   # 宣告時選定的魔物(只對仍在場者)
        step = {"step": 1} if self.book_first else {}
        items += [{"kind": "slot", "player": opp, "slot_uid": s.uid, "amount": 1, **step}
                  for s in list(game.state.players[opp].slots) if declared is None or s.uid in declared]
        if not items:
            return True
        _start_damage(game, rt.batch, items,
                      {"cause": "battle_attack", "source": battle.attack_spell,
                       "source_player": player, "amount": amount})
        return False


@dataclass(frozen=True)
class RestrictBothPlayers(Effect):
    """雙方各設置一個限制旗標,依玩家 0、1 的順序(E-002 禁戰術 / E-008 搭檔效果失效)。"""
    flag: str = ""
    duration: str = ""

    def run(self, rt, ctx, path):
        for p in (0, 1):
            add_restriction(rt.game, rt.batch, source=ctx["source"], owner=ctx["player"],
                            target_player=p, flag=self.flag, duration=self.duration)
        return True


@dataclass(frozen=True)
class ReduceOwnMp(Effect):
    """自己的 MP 因自己的效果減少(不足額時歸 0)(E-049)。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        reduce_mp(rt.game, rt.batch, ctx["player"], self.amount, ctx["source"])
        return True


@dataclass(frozen=True)
class ZeroBothPlayersMp(Effect):
    """雙方 MP 歸 0;MP 本來就是 0 的一方不發事件(E-004)。對手 MP≥1 時記錄為「減少對手 MP」的效果。"""

    def run(self, rt, ctx, path):
        has_mp = rt.game.state.players[1 - ctx["player"]].mp >= 1
        locked = has_mp and effect_locked(rt.game, rt.batch, ctx["player"], "reduce_mp", ctx["source"])   # M-115
        if has_mp and not locked:   # 效果文註記:MP≥1 時視為「減少 MP」
            mark_opp_mp_reduced(rt.game, ctx["player"])
        zeroed = 0
        for p in (0, 1):
            ps = rt.game.state.players[p]
            if ps.mp and p != ctx["player"] and locked:
                continue
            if ps.mp and p != ctx["player"] and mp_guarded(rt.game, p):   # P-021:對手的效果不能使 MP 減少
                rt.game.emit(rt.batch, "mp_reduction_prevented", player=p, source=ctx["source"])
                continue
            if ps.mp:
                reduced = ps.mp
                if p != ctx["player"]:
                    ps.mp_reduced_by_opponent += ps.mp   # E-028 / E-035:E-004 的歸零也算被對手減少
                rt.game.emit(rt.batch, "mp_changed", player=p, delta=-ps.mp, mp=0,
                             reason=ctx["source"])
                ps.mp = 0
                if p != ctx["player"]:
                    mp_counter_after_reduction(rt.game, rt.batch, p, reduced)   # MJ-006
                    zeroed = reduced
        if zeroed:   # M-094:雙方都歸 0 之後才增加
            mp_zero_bonus(rt.game, rt.batch, ctx["player"], zeroed)
        return True


@dataclass(frozen=True)
class BorrowPartner(Effect):
    """本回合借用 Choose(OpponentPartneredMamodo(usable_only=True)) 選中的對手搭檔卡效果(E-010)。
    以卡號記錄:對象在此時決定,之後該搭檔離場仍可使用(engine._use_borrowed_effect)。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        player = ctx["player"]
        opp_slot, card = chosen_partner(rt.game, 1 - player, ctx[self.target.name])
        if opp_slot is None:
            return True
        add_modifier(rt.game, rt.batch, kind="borrow_partner", source=ctx["source"], owner=player,
                     duration=DUR_TURN, target_player=player,
                     data={"card": card, "used": False})
        return True


@dataclass(frozen=True)
class ScheduleNoProtectNextBattle(Effect):
    """[待命] 本回合下一場戰鬥,對手不能保護(魔書與魔物的傷害)(E-013)。"""
    restricts: ClassVar[tuple[str, ...]] = ("protect",)

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="no_protect",
                         source=ctx["source"], owner=ctx["player"])
        return True


@dataclass(frozen=True)
class ScheduleNoProtectOwnSpellNextBattle(Effect):
    """[待命] 本回合下一場戰鬥,以「この魔物の術」(使用時這隻魔物的名稱)攻擊時,對手不能保護攻擊的傷害(M-091)。"""
    restricts: ClassVar[tuple[str, ...]] = ("protect",)

    def run(self, rt, ctx, path):
        slot = rt.game.state.slot_by_uid(ctx["player"], ctx["self_slot"])
        schedule_standby(rt.game, rt.batch, kind="no_protect_spell", source=ctx["source"], owner=ctx["player"],
                         data={"mamodo": family(rt.game, slot), "expires": "next_battle"})
        return True


@dataclass(frozen=True)
class AdjustAttrSpellDamageThisBattle(Effect):
    """【ステイ】本場戰鬥中,ctx[side_bind]("own" / "opponent")那一方使用的 attr 屬性戰術,傷害依
    ctx[delta_bind]("up" / "down")改變 1(M-095;結果不低於 0,沒有傷害的戰術不變)。"""
    attr: str = ""
    side_bind: str = "side"
    delta_bind: str = "delta"

    def run(self, rt, ctx, path):
        player = ctx["player"]
        target = player if ctx[self.side_bind] == "own" else 1 - player
        add_modifier(rt.game, rt.batch, kind="attr_damage_delta", source=ctx["source"], owner=player,
                     duration=DUR_BATTLE, target_player=target, amount=1 if ctx[self.delta_bind] == "up" else -1,
                     data={"attr": self.attr})
        return True


@dataclass(frozen=True)
class ProtectorsOfSelfDiscardedThisTurn(Effect):
    """本回合「かばった」這隻魔物(槽 UID)的攻擊傷害的魔物入墓,保護的魔物沒有受到傷害也一樣(PR-017)。"""

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="protect_discard_self", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_TURN, target_player=ctx["player"], target_slot=ctx["self_slot"])
        return True


@dataclass(frozen=True)
class PeekOpponentOpenPages(Effect):
    """檢視對手目前翻開的頁面(只對使用者揭露)(E-014 / M-018)。"""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        opp = rt.game.state.players[1 - player]
        rt.game.emit(rt.batch, "pages_peeked", player=1 - player, viewer=player,
                     cards=[{"page": p, "card": opp.card_at(p)} for p in opp.open_pages()])
        return True


@dataclass(frozen=True)
class DiscardChosenMamodo(Effect):
    """把 target 綁定的自己魔物棄掉(E-019)。執行時依 UID 重新查找,已離場則無效果。"""
    target: Ref = Ref("slot")

    def run(self, rt, ctx, path):
        from ..engine import _discard_slot, own_mamodo_discard_blocked
        player = ctx["player"]
        slot = rt.game.state.slot_by_uid(player, ctx[self.target.name])
        if slot is None or own_mamodo_discard_blocked(rt.game, player):   # P-048
            return True
        _discard_slot(rt.game, rt.batch, player, slot, reason=ctx["source"])
        return True


@dataclass(frozen=True)
class BoostPartneredMamodo(Effect):
    """[持續] 自己場上裝有搭檔的魔物魔力加值(E-023)。"""
    raises_power: ClassVar[bool] = True
    amount: int = 0
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="power_partnered", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=player, amount=self.amount)
        return True


@dataclass(frozen=True)
class LockChosenOpponentMamodo(Effect):
    """本回合以 flag 限制 target 綁定的對手魔物:預設封鎖其魔物效果與戰術(E-024);
    P-026 以 `protect_only` 表示對手只能以這隻魔物保護。

    沿用遷移前的作法:先以 add_restriction 建立(此時 modifier_added 事件的 target_slot 為 None),
    再把 modifier 的 target_slot 設為選中的魔物。戰術的限制(「その魔物の術」)依選定時的名稱判定
    (data["mamodo"],card-effects「『〇〇の術』的判定」),魔物效果與保護只看選中的那一隻。
    """
    target: Ref = Ref("choice")
    flag: str = "mamodo_locked"
    duration: str = DUR_TURN

    def run(self, rt, ctx, path):
        player = ctx["player"]
        slot = rt.game.state.slot_by_uid(1 - player, ctx[self.target.name])
        if slot is None:
            return True
        m = add_restriction(rt.game, rt.batch, source=ctx["source"], owner=player,
                            target_player=1 - player, flag=self.flag, duration=self.duration)
        m.target_slot = slot.uid
        m.data["mamodo"] = family(rt.game, slot)
        return True


@dataclass(frozen=True)
class RevealOpponentBook(Effect):
    """對使用者揭露對手魔書中尚未離開的所有頁(E-016 / E-017)。"""

    def run(self, rt, ctx, path):
        from ..engine import book_hidden
        player = ctx["player"]
        if book_hidden(rt.game, 1 - player):   # M-079:自分の魔本は相手に見られない
            return True
        opp = rt.game.state.players[1 - player]
        rt.game.emit(rt.batch, "book_revealed", player=1 - player, viewer=player,
                     cards=[{"page": p, "card": opp.card_at(p)}
                            for p in range(1, 33) if p not in opp.consumed_pages])
        return True


@dataclass(frozen=True)
class DiscardFromOpponentBookPayCost(Effect):
    """棄掉對手魔書中 page 綁定的那頁卡,使用者 MP 減少該卡費用(不足額歸 0)(E-016 / E-017)。"""
    page: Ref = Ref("page")

    def run(self, rt, ctx, path):
        game = rt.game
        player = ctx["player"]
        page = ctx[self.page.name]
        cost = game.db[game.state.players[1 - player].card_at(page)].cost or 0
        discard_from_book(game, rt.batch, 1 - player, page, ctx["source"])
        reduce_mp(game, rt.batch, player, cost, ctx["source"])
        return True


@dataclass(frozen=True)
class WKeepPartnerOptions:
    """以效果放出 W 魔物 ctx["w_number"] 時,底的搭檔中對應的超過 W 魔物的上限(棄掉 M-131 放出 M-124):由持有者
    選擇留下哪張(game-engine「裝 2 張搭檔的魔物」,使用者確認 2026-12-05)。不需選時為空。"""

    def options(self, game, ctx) -> list[dict]:
        from ..engine import w_base, w_keep_choice_needed
        player, number = ctx["player"], ctx["w_number"]
        cards = w_keep_choice_needed(game, player, number)
        if not cards:
            return []
        base, _ = w_base(game, player, game.db[number])
        return [{"value": c, "card": c, "player": player, "zone": "partner", "slot": base.uid} for c in cards]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇要留下的搭檔")


@dataclass(frozen=True)
class PlaceWMamodo(Effect):
    """放出 ctx["w_number"] 的 W 魔物;留下 ctx["keep_partner"](有選時)。"""

    def run(self, rt, ctx, path):
        from ..engine import place_w_mamodo
        place_w_mamodo(rt.game, rt.batch, ctx["player"], ctx["w_number"], keep_partner=ctx.pop("keep_partner", None),
                       **ctx.pop("w_event", {}))
        return True


# 以效果放出 W 魔物:先(需要時)選留下的搭檔,再放出
PLACE_W = Sequence(steps=(Choose(WKeepPartnerOptions(), bind="keep_partner", prompt="pick_partner_to_keep"),
                          PlaceWMamodo()))


@dataclass(frozen=True)
class DeployMamodoFromBook(Effect):
    """把自己魔書 page 綁定的魔物放到場上;變身後的魔物疊放到其變身前魔物上(E-012)。"""
    page: Ref = Ref("page")
    place_w: Effect = PLACE_W

    def children(self):
        return (self.place_w,)

    def run(self, rt, ctx, path):
        from ..state import MamodoSlot, place_slot
        game = rt.game
        player = ctx["player"]
        page = ctx[self.page.name]
        ps = game.state.players[player]
        number = ps.card_at(page)
        ps.consumed_pages.add(page)
        if game.db[number].w_names:
            ctx["w_number"], ctx["w_event"] = number, {}
            return self.place_w.run(rt, ctx, path + (0,))
        if number in reg.STACK_ON:
            stack_card(game, rt.batch, player, stack_base(game, player, number), number)
            return True
        slot = MamodoSlot(uid=game.state.next_uid(), stack=[number])
        place_slot(ps.slots, slot)
        game.emit(rt.batch, "card_played", player=player, card=number, slot=slot.uid, zone="mamodo")
        run_on_play(game, rt.batch, player, slot, number)
        return True


@dataclass(frozen=True)
class PlayMamodoFromBook(Effect):
    """經 play_mamodo_from_book 放出 page 綁定的魔物(受場上 / 同名上限約束)(S-043 融合)。"""
    page: Ref = Ref("page")

    def run(self, rt, ctx, path):
        play_mamodo_from_book(rt.game, rt.batch, ctx["player"], ctx[self.page.name])
        return True


@dataclass(frozen=True)
class StackFromBookOnto(Effect):
    """把自己魔書 page 綁定的卡疊放到場上頂層為 base 的魔物上(S-048);base 空白時疊到登記的疊放對象上(S-086)。"""
    base: str = ""
    page: Ref = Ref("page")

    def run(self, rt, ctx, path):
        game = rt.game
        player = ctx["player"]
        page = ctx[self.page.name]
        if self.base:
            slot = next((s for s in game.state.players[player].slots if s.top == self.base), None)
        else:   # 依登記的疊放對象(S-086:自分の場の「ウマゴン」)
            slot = stack_base(game, player, game.state.players[player].card_at(page))
        if slot is None:
            return True
        number = take_from_book(game, rt.batch, player, page)
        stack_card(game, rt.batch, player, slot, number, from_book=True)
        return True


@dataclass(frozen=True)
class DiscardOwnMamodoByNumber(Effect):
    """把自己場上頂層為 number 的魔物,依場上順序棄掉前 count 隻(S-043)。"""
    number: str = ""
    count: int = 1

    def run(self, rt, ctx, path):
        from ..engine import _discard_slot, own_mamodo_discard_blocked
        player = ctx["player"]
        if own_mamodo_discard_blocked(rt.game, player):   # P-048
            return True
        targets = [s for s in rt.game.state.players[player].slots if s.top == self.number]
        for s in targets[:self.count]:
            _discard_slot(rt.game, rt.batch, player, s, reason=ctx["source"])
        return True


@dataclass(frozen=True)
class ReduceOpponentMpUnlessReducedLastTurn(Effect):
    """對手 MP 減少 amount;若直前的回合自己用過任何「減少對手 MP」的效果,則減 0(E-018 日版)。

    被限制成減 0 時發出 opp_mp_reduction_restricted(行動記錄寫出原因);本次仍算「使用了減少對手 MP
    的效果」,一樣記錄。
    記錄存在 PlayerState.opp_mp_reduced_turns,由 primitives.reduce_opponent_mp /
    mark_opp_mp_reduced 寫入(S-020、P-002、P-019、E-004 等都會寫)。
    """
    amount: int = 0

    def run(self, rt, ctx, path):
        st = rt.game.state
        player = ctx["player"]
        if st.turn_no - 1 in st.players[player].opp_mp_reduced_turns:
            rt.game.emit(rt.batch, "opp_mp_reduction_restricted", player=player, source=ctx["source"])
            mark_opp_mp_reduced(rt.game, player)
            return True
        reduce_opponent_mp(rt.game, rt.batch, player, self.amount, ctx["source"])
        return True


@dataclass(frozen=True)
class DiscardOtherPartners(Effect):
    """自己場上的搭檔卡只保留 keep 綁定那隻魔物身上的,其餘依場上順序棄掉(E-027)。在對手視角下(AsOpponent)
    這是對手的效果:不會被對手的效果棄掉的搭檔(M-049 / M-066)不棄,結果留下 2 張以上也可以(卡頁 FAQ)。"""
    keep: Ref = Ref("keep")

    def run(self, rt, ctx, path):
        player = ctx["player"]
        keep_slot, keep_card = chosen_partner(rt.game, player, ctx[self.keep.name])
        keep = (keep_slot.uid, keep_card) if keep_slot is not None else None
        for s in list(rt.game.state.players[player].slots):
            for card in s.partner_cards:
                if (s.uid, card) == keep:
                    continue
                if ctx.get("as_opponent") and partner_discard_guarded(rt.game, player, s, card):
                    continue
                discard_partner(rt.game, rt.batch, player, s, card, ctx["source"])
        return True


@dataclass(frozen=True)
class AttachPartnerFromBookPage(Effect):
    """把自己魔書 page 綁定那頁的搭檔卡裝到 slot 綁定的魔物上(觸發登場效果)(E-027)。"""
    page: Ref = Ref("page")
    slot: Ref = Ref("slot")

    def run(self, rt, ctx, path):
        player = ctx["player"]
        slot = rt.game.state.slot_by_uid(player, ctx[self.slot.name])
        if slot is None:
            return True
        attach_partner_from_book(rt.game, rt.batch, player, ctx[self.page.name], slot)
        return True


@dataclass(frozen=True)
class IncreaseSelfDamage(Effect):
    """本場戰鬥中這隻魔物的魔物效果與戰術造成的傷害 +amount(M-005),攻擊與【反擊】都算。戰術依這隻魔物的名稱
    判定(data["mamodo"],card-effects「『〇〇の術』的判定」),魔物效果只看這隻(target_slot)。"""
    amount: int = 0
    duration: str = ""

    def run(self, rt, ctx, path):
        slot = rt.game.state.slot_by_uid(ctx["player"], ctx["self_slot"])
        add_modifier(rt.game, rt.batch, kind="damage_delta", source=ctx["source"], owner=ctx["player"],
                     duration=self.duration, target_player=ctx["player"],
                     target_slot=ctx["self_slot"], amount=self.amount, data={"mamodo": family(rt.game, slot)})
        return True


@dataclass(frozen=True)
class PreventDamageToSelf(Effect):
    """這隻魔物不受傷害(M-013 / M-015)。"""
    duration: str = ""

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="no_damage", source=ctx["source"], owner=ctx["player"],
                     duration=self.duration, target_player=ctx["player"], target_slot=ctx["self_slot"])
        return True


@dataclass(frozen=True)
class ScheduleNextSpellBonus(Effect):
    """[待命] 本回合下一場戰鬥中,「mamodo」の術的費用 +cost_delta、魔力 +power_delta(M-008 / P-007)。
    base_zero / base_delta 調整的是「本来のコスト」(Ex-007 類為 0、Ex-035 為 -5;追加費用不受影響)。
    optional:由使用者在宣告戰術時選擇是否套用(M-008「1低いコストで使うことができる。そうしたなら…」)。"""
    mamodo: str = ""
    power_delta: int = 0
    cost_delta: int = 0
    base_zero: bool = False
    base_delta: int = 0
    optional: bool = False
    expires: str = "next_battle"   # "turn":本回合任一場戰鬥中第一次使用(P-023「このターン中のバトルで」)

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="spell_bonus", source=ctx["source"], owner=ctx["player"],
                         data={"mamodo": self.mamodo, "power_delta": self.power_delta,
                               "cost_delta": self.cost_delta, "expires": self.expires,
                               **({"base_zero": True} if self.base_zero else {}),
                               **({"base_delta": self.base_delta} if self.base_delta else {}),
                               **({"optional": True} if self.optional else {})})
        return True


@dataclass(frozen=True)
class ModifyNamedSpellsThisTurn(Effect):
    """本回合自己使用的 mamodo 的戰術中名稱完全為 name 者:本來費用 +cost、魔力 +power(PR-010)。"""
    mamodo: str = ""
    name: str = ""
    cost: int = 0
    power: int = 0

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="spell_named", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_TURN, target_player=ctx["player"],
                     data={"mamodo": self.mamodo, "name": self.name, "cost": self.cost, "power": self.power})
        return True


@dataclass(frozen=True)
class ScheduleSkipEndFlip(Effect):
    """[待命] 本回合結束階段不翻魔書(M-030)。"""

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="skip_end_flip", source=ctx["source"], owner=ctx["player"])
        return True


@dataclass(frozen=True)
class EndThisBattlePhase(Effect):
    """「このバトルフェイズを終了する」:干擾的詢問結束後由引擎結束戰鬥階段(engine._after_command);
    「このターンのエンドフェイズは…『ページをめくってMPを2ふやす』処理はおこなわない」:這回合不論誰的回合(M-077)。"""

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="end_battle_phase", source=ctx["source"], owner=ctx["player"])
        schedule_standby(rt.game, rt.batch, kind="skip_end_flip", source=ctx["source"], owner=ctx["player"],
                         data={"this_turn": True})
        return True


@dataclass(frozen=True)
class TurnOpponentPagesTurnedByOpponent(Effect):
    """對手的魔書翻「本回合自己魔書被對手傷害以外的效果翻過的張數」(M-084)。"""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        count = rt.game.state.players[player].pages_turned_by_opponent
        if count:
            turn_pages(rt.game, rt.batch, 1 - player, count, ctx["source"], by=player)
        return True


@dataclass(frozen=True)
class ScheduleEndPhaseMp(Effect):
    """[待命] 本回合自己的結束階段 MP +amount(E-038);由引擎的結束階段效果在強制翻頁之前解決。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="end_phase_mp", source=ctx["source"], owner=ctx["player"],
                         data={"amount": self.amount})
        return True


@dataclass(frozen=True)
class HealAllOwnMamodo(Effect):
    """自己場上所有魔物回復健康狀態(E-040)。"""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        for slot in list(rt.game.state.players[player].slots):
            heal_slot(rt.game, rt.batch, player, slot, ctx["source"])
        return True


@dataclass(frozen=True)
class DiscardFromOpponentBook(Effect):
    """棄掉對手魔書中 page 綁定的那頁卡(M-011)。"""
    page: Ref = Ref("page")

    def run(self, rt, ctx, path):
        discard_from_book(rt.game, rt.batch, 1 - ctx["player"], ctx[self.page.name], ctx["source"])
        return True


@dataclass(frozen=True)
class SwapBookPages(Effect):
    """交換自己魔書 a、b 兩頁的卡(M-016)。"""
    a: Ref = Ref("open")
    b: Ref = Ref("earlier")

    def run(self, rt, ctx, path):
        ps = rt.game.state.players[ctx["player"]]
        a, b = ctx[self.a.name], ctx[self.b.name]
        ps.book[a - 1], ps.book[b - 1] = ps.book[b - 1], ps.book[a - 1]
        rt.game.emit(rt.batch, "effect_applied", source=ctx["source"], pages=[a, b])
        return True


@dataclass(frozen=True)
class DiscardChosenOpponentMamodo(Effect):
    """把 target 綁定的對手魔物棄掉(M-029)。執行時依 UID 重新查找,已離場則無效果。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        from ..engine import _discard_slot
        opp = 1 - ctx["player"]
        slot = rt.game.state.slot_by_uid(opp, ctx[self.target.name])
        if slot is None:
            return True
        _discard_slot(rt.game, rt.batch, opp, slot, reason=ctx["source"])
        return True


@dataclass(frozen=True)
class ReturnDiscardToBook(Effect):
    """把自己棄牌堆 card 綁定索引的那張卡放回魔書 page 綁定的空頁(M-025)。"""
    card: Ref = Ref("card")
    page: Ref = Ref("page")

    def run(self, rt, ctx, path):
        ps = rt.game.state.players[ctx["player"]]
        idx, page = ctx[self.card.name], ctx[self.page.name]
        if not 0 <= idx < len(ps.discard) or page not in ps.consumed_pages:
            return True
        number = ps.discard.pop(idx)
        return_to_book(rt.game, rt.batch, ctx["player"], number, page)
        return True


@dataclass(frozen=True)
class StealOpponentMp(Effect):
    """對手 MP 減少 amount,自己增加實際減少的量(P-002)。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        from ..engine import gain_mp
        actual = reduce_opponent_mp(rt.game, rt.batch, ctx["player"], self.amount, ctx["source"])
        gain_mp(rt.game, rt.batch, ctx["player"], actual, ctx["source"], by=ctx["player"])
        return True


@dataclass(frozen=True)
class IncreaseAttackDamage(Effect):
    """本場戰鬥中,自己攻擊的魔物造成的傷害 +amount(P-003)。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        from ..state import DUR_BATTLE
        b = rt.game.state.battle
        add_modifier(rt.game, rt.batch, kind="damage_delta", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_BATTLE, target_player=ctx["player"], target_slot=b.attack_slot,
                     amount=self.amount)
        return True


@dataclass(frozen=True)
class DoubleAttackDamage(Effect):
    """本場戰鬥中,自己攻擊的魔物造成的傷害 ×2(P-004)。"""

    def run(self, rt, ctx, path):
        from ..state import DUR_BATTLE
        b = rt.game.state.battle
        add_modifier(rt.game, rt.batch, kind="damage_double", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_BATTLE, target_player=ctx["player"], target_slot=b.attack_slot)
        return True


@dataclass(frozen=True)
class SpellsCostZeroThisTurn(Effect):
    """本回合「mamodo」の術的本來費用為 0(P-005;card-effects「『〇〇の術』的判定」)。"""
    mamodo: str = ""

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="spell_cost_zero", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_TURN, target_player=ctx["player"], data={"mamodo": self.mamodo})
        return True


@dataclass(frozen=True)
class DiscardTopMamodoCard(Effect):
    """把 target 綁定魔物頂層的 number 棄掉、下層留在場上(P-006「下のカードを残して捨て札」)。"""
    number: str = ""
    target: Ref = Ref("shielded")

    def run(self, rt, ctx, path):
        from ..engine import to_discard
        player = ctx["player"]
        slot = rt.game.state.slot_by_uid(player, ctx[self.target.name])
        if slot is None or slot.top != self.number or len(slot.stack) < 2:
            return True
        slot.stack.pop()
        to_discard(rt.game.state.players[player], self.number)
        rt.game.emit(rt.batch, "card_discarded", player=player, card=self.number, zone="mamodo",
                     reason=ctx["source"], slot=slot.uid)
        return True


@dataclass(frozen=True)
class NegateOpponentSpell(Effect):
    """使本場戰鬥中對手的戰術無效(which 見 CanNegateOpponentSpell)(P-009 / P-016 / P-017)。"""
    which: str = "any"

    def run(self, rt, ctx, path):
        b = rt.game.state.battle
        side = _negatable_opponent_spell(rt.game, ctx["player"], self.which)
        if side == "attack":
            b.attack_negated = True
            b.data["attack_negated_by"] = ctx["source"]
            b.data["attack_negated_owner"] = ctx["player"]
            rt.game.emit(rt.batch, "attack_negated", source=ctx["source"], player=ctx["player"])
        elif side == "defense":
            b.defense_negated = True
            b.data["defense_negated_by"] = ctx["source"]
            b.data["defense_negated_owner"] = ctx["player"]
            rt.game.emit(rt.batch, "defense_negated", source=ctx["source"], player=ctx["player"])
        return True


@dataclass(frozen=True)
class TurnOwnPagesOncePerTurn(Effect):
    """翻自己的魔書 leaves 張,並記錄本回合已用過「翻自己魔書」的效果(P-010);翻完即敗。"""
    leaves: int = 1

    def run(self, rt, ctx, path):
        from .primitives import own_page_turn_effect
        own_page_turn_effect(rt.game, rt.batch, ctx["player"], self.leaves, ctx["source"])
        return True


@dataclass(frozen=True)
class TurnOwnPagesBackOncePerTurn(Effect):
    """回翻自己的魔書 leaves 張,並記錄本回合已用過「回翻自己魔書」的效果(P-018)。"""
    leaves: int = 1

    def run(self, rt, ctx, path):
        from .primitives import own_page_turnback_effect
        own_page_turnback_effect(rt.game, rt.batch, ctx["player"], self.leaves, ctx["source"])
        return True


@dataclass(frozen=True)
class SetPowerZeroThisTurn(Effect):
    """本回合 target 綁定的對手魔物魔力為 0(P-011;「魔力設為某值」,後發動者勝出)。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        opp = 1 - ctx["player"]
        slot = rt.game.state.slot_by_uid(opp, ctx[self.target.name])
        if slot is None:
            return True
        add_modifier(rt.game, rt.batch, kind="power_set", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_TURN, target_player=opp, target_slot=slot.uid, data={"value": 0})
        return True


@dataclass(frozen=True)
class CanStackFromBook:
    """自己魔書中有(未離開的)number,且場上有它的疊放對象(S-086)。fn(game, player)。"""
    number: str

    def __call__(self, game, player, slot=None) -> bool:
        from ..engine import deploy_from_book_blocked, name_deploy_blocked, own_book_pages
        ps = game.state.players[player]
        return (not name_deploy_blocked(game, player, game.db[self.number])   # Ex-053
                and not deploy_from_book_blocked(game, {"player": player})    # M-120
                and any(ps.card_at(p) == self.number for p in own_book_pages(game, player))
                and stack_base(game, player, self.number) is not None)


@dataclass(frozen=True)
class OwnBookCopiesNamed:
    """自己魔書中(尚未離開的)卡名完全相符、且場上有疊放對象的頁(S-086「『ウマゴン(シュドルク形態)』1枚を選び」:
    M-046、Ex-077 都是候選)。name 用資料的卡名(全形括號)。"""
    name: str

    def options(self, game, ctx) -> list[dict]:
        from ..engine import deploy_from_book_blocked, name_deploy_blocked, own_book_pages
        if deploy_from_book_blocked(game, ctx):   # M-120
            return []
        player = ctx["player"]
        ps = game.state.players[player]
        out = []
        for p in own_book_pages(game, player):
            number = ps.card_at(p)
            card = game.db.get(number) if number else None
            if (card is None or card.name_ja != self.name or name_deploy_blocked(game, player, card)   # Ex-053
                    or stack_base(game, player, number) is None):
                continue
            out.append(page_option(player, p, number))
        return out

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇魔書中的指定卡")


@dataclass(frozen=True)
class CanStackFromBookNamed:
    """自己魔書中有可疊放到場上的、卡名為 name 的卡(S-086)。fn(game, player)。"""
    name: str

    def __call__(self, game, player, slot=None) -> bool:
        return bool(OwnBookCopiesNamed(self.name).options(game, {"player": player}))


@dataclass(frozen=True)
class HealOwnFamily(Effect):
    """自己場上 family 家族的魔物回復健康(S-072「自分の『ダニー』を『健康状態』にする」;沒有負傷的也可使用)。"""
    family: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        for s in list(rt.game.state.players[player].slots):
            if self.family in families(rt.game, s):
                heal_slot(rt.game, rt.batch, player, s, ctx["source"])
        return True


@dataclass(frozen=True)
class DamageOpponentBookOutsideBattle(Effect):
    """戰鬥外對對手魔書造成此戰術的傷害(含自己戰術的傷害加成,M-033),走一般的保護流程(S-094)。"""

    def run(self, rt, ctx, path):
        from ..engine import _start_damage, own_damage_bonus
        game = rt.game
        player = ctx["player"]
        amount = (game.db[ctx["source"]].damage or 0) + own_damage_bonus(game, player)
        if amount > 0:
            _start_damage(game, rt.batch, [{"kind": "book", "player": 1 - player, "amount": amount}],
                          {"cause": "effect", "source": ctx["source"], "source_player": player, "amount": amount})
        return True


@dataclass(frozen=True)
class ScheduleUndefendableAtTotal(Effect):
    """[待命] 本回合下一場戰鬥,自己以這隻魔物攻擊、合計魔力 ≥ min_total 時對手不能防禦(M-048);
    由 engine.attack_undefendable 依宣告時的合計魔力判定。"""
    min_total: int = 0

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="undefendable_at_total", source=ctx["source"],
                         owner=ctx["player"], data={"expires": "next_battle", "slot_uid": ctx["self_slot"],
                                                    "min_total": self.min_total})
        return True


@dataclass(frozen=True)
class ScheduleNextBattleStandby(Effect):
    """[待命] 本回合下一場戰鬥:kind 由引擎查詢(S-088 spell_base_cost_zero、S-089 attack_power_from_mamodo)。"""
    kind: str = ""

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind=self.kind, source=ctx["source"], owner=ctx["player"],
                         data={"expires": "next_battle"})
        return True


@dataclass(frozen=True)
class RaiseEventLimitThisTurn(Effect):
    """本回合自己的事件卡使用上限為 limit 張(含這張)(E-029)。"""
    limit: int = 1

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="event_limit", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_TURN, target_player=ctx["player"], amount=self.limit)
        return True


@dataclass(frozen=True)
class OpponentBookPagesAround:
    """對手魔書中目前翻開的頁之後(side="after",最後一頁除外)或之前(side="before")、尚未離開的頁(E-037)。
    選項值為頁碼。"""
    side: str = "after"

    def options(self, game, ctx) -> list[dict]:
        from ..state import BOOK_SIZE
        opp = 1 - ctx["player"]
        ps = game.state.players[opp]
        if self.side == "after":
            pages = range(ps.pos + 2, BOOK_SIZE)
        else:
            pages = range(1, min(ps.pos, BOOK_SIZE + 1))
        return [page_option(opp, p, ps.card_at(p)) for p in pages if p not in ps.consumed_pages]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇對手魔書中可互換的頁")


@dataclass(frozen=True)
class SwapOpponentBookPages(Effect):
    """互換對手魔書 a、b 兩頁的卡(E-037)。"""
    a: Ref = Ref("later")
    b: Ref = Ref("earlier")

    def run(self, rt, ctx, path):
        opp = 1 - ctx["player"]
        ps = rt.game.state.players[opp]
        a, b = ctx[self.a.name], ctx[self.b.name]
        ps.book[a - 1], ps.book[b - 1] = ps.book[b - 1], ps.book[a - 1]
        rt.game.emit(rt.batch, "opponent_pages_swapped", player=opp, viewer=ctx["player"], pages=[a, b],
                     source=ctx["source"])
        return True


@dataclass(frozen=True)
class TurnOwnPageLimitedThenGainMp(Effect):
    """翻自己魔書 leaves 張,之後本回合「翻自己魔書」的效果合計只能 1 次(自己算 1 次,同 P-010);
    有翻頁才 MP +amount(E-039「そうしたなら」)。"""
    leaves: int = 1
    amount: int = 0

    def run(self, rt, ctx, path):
        from ..engine import gain_mp
        player = ctx["player"]
        turned = own_book_turn_effect(rt.game, rt.batch, player, self.leaves, ctx["source"])
        rt.game.state.players[player].page_effect_limited = True
        if turned:
            gain_mp(rt.game, rt.batch, player, self.amount, ctx["source"], by=player)
        return True


@dataclass(frozen=True)
class RestrictSelf(Effect):
    """對自己設置限制旗標(E-039 不能攻擊)。"""
    flag: str = ""
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_restriction(rt.game, rt.batch, source=ctx["source"], owner=player,
                        target_player=player, flag=self.flag, duration=self.duration)
        return True


def dealt_damage_this_turn(game, player) -> bool:
    """本回合自己對對手或對手魔物造成過傷害(E-041 的使用條件)。"""
    return game.state.players[player].dealt_damage_this_turn


@dataclass(frozen=True)
class ScheduleEndPhaseTurnOpponent(Effect):
    """[待命] 本回合結束階段翻對手魔書 leaves 頁(E-041);由引擎的結束階段效果解決。"""
    leaves: int = 1

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="end_phase_turn_opponent", source=ctx["source"],
                         owner=ctx["player"], data={"leaves": self.leaves})
        return True


@dataclass(frozen=True)
class ScheduleEndPhaseDiscardExceptKept(Effect):
    """[待命] 雙方各留下 keep / keep_opponent 綁定的魔物,其餘(使用時在場者)於本回合結束階段棄掉(E-042)。"""
    keep: Ref = Ref("keep")
    keep_opponent: Ref = Ref("keep_opponent")

    def run(self, rt, ctx, path):
        st = rt.game.state
        player = ctx["player"]
        kept = {(player, ctx.get(self.keep.name)), (1 - player, ctx.get(self.keep_opponent.name))}
        slots = [[p, s.uid] for p in (player, 1 - player) for s in st.players[p].slots if (p, s.uid) not in kept]
        schedule_standby(rt.game, rt.batch, kind="end_phase_discard", source=ctx["source"], owner=player,
                         data={"slots": slots, "count": len(slots)})
        return True


@dataclass(frozen=True)
class ScheduleDetachSelf(Effect):
    """放出時排定:下一個自己回合的結束階段只棄掉這張卡、留下下層(M-047)。自己的回合放出 → 下一個自己的回合;
    對手的回合放出 → 接下來的自己回合。由引擎在該回合結束階段開始時處理(engine._scheduled_detach)。"""

    def run(self, rt, ctx, path):
        st = rt.game.state
        player = ctx["player"]
        turn = st.turn_no + (2 if st.turn_player == player else 1)
        add_modifier(rt.game, rt.batch, kind="scheduled_detach", source=ctx["source"], owner=player,
                     duration="until_detach", target_player=player, target_slot=ctx["self_slot"],
                     data={"turn": turn})
        return True


@dataclass(frozen=True)
class SetSelfPowerToChosenThisTurn(Effect):
    """本回合這隻魔物的魔力等於 target 綁定的對手魔物當下的魔力(M-035;「魔力設為某值」,後發動者勝出)。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        player, opp = ctx["player"], 1 - ctx["player"]
        target = rt.game.state.slot_by_uid(opp, ctx[self.target.name])
        if target is None or rt.game.state.slot_by_uid(player, ctx["self_slot"]) is None:
            return True
        add_modifier(rt.game, rt.batch, kind="power_set", source=ctx["source"], owner=player,
                     duration=DUR_TURN, target_player=player, target_slot=ctx["self_slot"],
                     data={"copy_player": opp, "copy_slot": target.uid, "copy_card": target.top})
        return True


@dataclass(frozen=True)
class ProtectorsDiscardedThisTurn(Effect):
    """本回合「保護」mamodo 造成的傷害而受傷的魔物改為入墓(P-012)。"""
    mamodo: str = ""

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="protect_discard", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_TURN, target_player=ctx["player"], data={"mamodo": self.mamodo})
        return True


@dataclass(frozen=True)
class ScheduleSpellFromAnyPage(Effect):
    """[待命] 本回合一次,可使用自己魔書任意頁上名為 spell 的戰術卡(P-015);spells 為多個名稱之一(Ex-083)。"""
    spell: str = ""
    spells: tuple = ()

    def run(self, rt, ctx, path):
        data = {"spell_names": list(self.spells)} if self.spells else {"spell_name": self.spell}
        schedule_standby(rt.game, rt.batch, kind="spell_any_page", source=ctx["source"], owner=ctx["player"],
                         data=data)
        return True


@dataclass(frozen=True)
class ScheduleOpponentSpellCostUp(Effect):
    """[待命] 本回合對手下一張使用的戰術卡費用 +amount(P-056);engine._spell_cost_items 計入、使用時消耗。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="opponent_spell_cost_up", source=ctx["source"],
                         owner=ctx["player"], data={"amount": self.amount})
        return True


@dataclass(frozen=True)
class ScheduleAnyPageUse(Effect):
    """[待命] 本回合一次,可從自己魔書翻開的頁以外使用(engine._spell_any_page_standby):
    mamodo + by_name 為「X の術」(依名稱判定),exclude_last 排除最後一頁,events 也允許事件卡(P-037);
    any_spell + attack_only 為任何攻擊戰術,只限下一場戰鬥(PR-006);
    defense_only 只限防禦,discard_after_battle 時那場戰鬥後棄掉從其他頁使用的戰術卡(M-073)。"""
    mamodo: str = ""
    by_name: bool = False
    exclude_last: bool = False
    events: bool = False
    any_spell: bool = False
    attack_only: bool = False
    defense_only: bool = False
    discard_after_battle: bool = False
    next_battle: bool = False

    def run(self, rt, ctx, path):
        data = {k: v for k, v in (("mamodo", self.mamodo), ("by_name", self.by_name),
                                  ("exclude_last", self.exclude_last), ("events", self.events),
                                  ("any_spell", self.any_spell), ("attack_only", self.attack_only),
                                  ("defense_only", self.defense_only),
                                  ("discard_after_battle", self.discard_after_battle)) if v}
        if self.next_battle:
            data["expires"] = "next_battle"
        schedule_standby(rt.game, rt.batch, kind="spell_any_page", source=ctx["source"], owner=ctx["player"],
                         data=data)
        return True


@dataclass(frozen=True)
class ScheduleEventFromChosenPage(Effect):
    """[待命] 本回合一次,可從 page 綁定那一頁使用該事件卡,費用 +cost_delta(Ex-037「本来より1高いコスト」)。
    那一頁翻開時照原本的費用使用(不經過待命)。"""
    page: Ref = Ref("page")
    cost_delta: int = 0

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="spell_any_page", source=ctx["source"], owner=ctx["player"],
                         data={"event_page": ctx[self.page.name], "cost_delta": self.cost_delta})
        return True


@dataclass(frozen=True)
class ScheduleFreeSpell(Effect):
    """[待命] 本回合一次,「この魔物」的戰術中實際費用 max_cost 以下的可以費用 0 使用(PR-001;None 為不限)。
    side 指定時只在那個用途適用(M-088「防御で使うこの魔物の術」為 "defense")。
    名稱在使用時記下,依「『〇〇の術』的判定」;宣告符合條件的戰術時詢問(engine._ask_spell_free)。"""
    max_cost: int | None = 0
    side: str | None = None

    def run(self, rt, ctx, path):
        slot = rt.game.state.slot_by_uid(ctx["player"], ctx["self_slot"])
        data = {"mamodo": family(rt.game, slot), "max_cost": self.max_cost}
        if self.side is not None:
            data["side"] = self.side
        schedule_standby(rt.game, rt.batch, kind="spell_free", source=ctx["source"], owner=ctx["player"],
                         data=data)
        return True


@dataclass(frozen=True)
class ScheduleSpellPageBoost(Effect):
    """[待命] 本回合下一場戰鬥以 page 綁定的那一頁攻擊時,魔力 +power、傷害 +damage(PR-026;多個各自套用即疊加)。
    下一場不是以那一頁攻擊時失效(「次のバトル」的既有規則)。頁碼存在 spell_page(不在快照的公開欄位:
    選的頁可能還沒翻開)。"""
    power: int = 0
    damage: int = 0
    page: Ref = Ref("page")

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="spell_page_boost", source=ctx["source"], owner=ctx["player"],
                         data={"spell_page": ctx[self.page.name], "power": self.power, "damage": self.damage,
                               "name": rt.game.db[rt.game.state.players[ctx["player"]].card_at(ctx[self.page.name])].name_ja,
                               "expires": "next_battle"})
        return True


@dataclass(frozen=True)
class ScheduleAttackSpellBoost(Effect):
    """[待命] 本回合下一場戰鬥的攻擊戰術魔力 +power、傷害 +damage(【ステイ】,PR-006);魔物效果攻擊不適用。"""
    power: int = 0
    damage: int = 0

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="attack_spell_boost", source=ctx["source"], owner=ctx["player"],
                         data={"power": self.power, "damage": self.damage, "expires": "next_battle"})
        return True


@dataclass(frozen=True)
class ReplaceMpGainRecipient(Effect):
    """MP 增加的替代成立:改成持有者(ctx["player"])的 MP 增加(M-089「相手のMPではなく自分のMPがふえる」)。
    結果寫進行程內暫存 game.mp_gain_replaced_by,由 engine._replace_mp_gain 讀取。"""

    def run(self, rt, ctx, path):
        rt.game.mp_gain_replaced_by = ctx["player"]
        return True


@dataclass(frozen=True)
class OpponentTurnedOwnBookBack:
    """觸發器的條件:觸發事件是對手實際回翻對手自己的魔書(回翻 0 張不發事件;P-019、P-041、M-099)。"""

    def test(self, game, ctx) -> bool:
        ev = ctx["event"]
        return ev.get("player") == 1 - ctx["player"] and ev.get("count", 0) < 0


@dataclass(frozen=True)
class GainMpAsOpponentJustGained(Effect):
    """自己的 MP 增加對手上一個行動以效果增加的量(Ex-025「その効果でふえたMPと同じ数だけ」)。"""

    def run(self, rt, ctx, path):
        from ..engine import gain_mp, opponent_just_gained_mp
        gain_mp(rt.game, rt.batch, ctx["player"], opponent_just_gained_mp(rt.game, ctx["player"]),
                ctx["source"], by=ctx["player"])
        return True


@dataclass(frozen=True)
class DamageOpponentBook(Effect):
    """戰鬥外對對手魔書造成 amount 傷害,走一般的保護流程(P-041)。"""
    amount: int = 1

    def run(self, rt, ctx, path):
        from ..engine import _start_damage
        player = ctx["player"]
        _start_damage(rt.game, rt.batch, [{"kind": "book", "player": 1 - player, "amount": self.amount}],
                      {"cause": "effect", "source": ctx["source"], "source_player": player, "amount": self.amount})
        return True


def _mamodo_cards_discarded(game, ev) -> int:
    """入墓事件中的魔物卡張數:mamodo_discarded(整隻魔物入墓)依其中的魔物卡張數計;
    card_discarded(疊放頂層單獨入墓、自魔書棄卡等)只在該卡為魔物卡時計 1 張。"""
    from ..cards import MAMODO
    cards = ev.get("cards", []) if ev["type"] == "mamodo_discarded" else [ev["card"]]
    return sum(1 for n in cards if game.db[n].type == MAMODO)


@dataclass(frozen=True)
class OpponentMamodoCardDiscarded:
    """觸發器的條件:觸發事件是對手的魔物卡入墓(P-013)。"""

    def test(self, game, ctx) -> bool:
        ev = ctx["event"]
        return ev.get("player") == 1 - ctx["player"] and _mamodo_cards_discarded(game, ev) > 0


@dataclass(frozen=True)
class OpponentUsedEvent:
    """觸發器的條件(book_card_used):觸發事件是對手使用事件卡(P-030)。"""

    def test(self, game, ctx) -> bool:
        from ..cards import EVENT
        ev = ctx["event"]
        return ev.get("player") == 1 - ctx["player"] and game.db[ev["card"]].type == EVENT


@dataclass(frozen=True)
class TurnOpponentPagesPerMamodoCardDiscarded(Effect):
    """觸發器:觸發事件中每有 1 張魔物卡入墓,翻對手魔書 1 張(P-013;條件見 OpponentMamodoCardDiscarded)。"""

    def run(self, rt, ctx, path):
        turn_pages(rt.game, rt.batch, 1 - ctx["player"], _mamodo_cards_discarded(rt.game, ctx["event"]),
                   ctx["source"], by=ctx["player"])
        return True


@dataclass(frozen=True)
class ReduceOpponentMpPerPageTurnedBack(Effect):
    """觸發器:觸發事件中每回翻魔書 1 張,對手 MP 減少 per_page(P-019;條件見 OpponentTurnedOwnBookBack)。"""
    per_page: int = 0

    def run(self, rt, ctx, path):
        pages = -ctx["event"]["count"]
        reduce_opponent_mp(rt.game, rt.batch, ctx["player"], self.per_page * pages, ctx["source"])
        return True


@dataclass(frozen=True)
class AddOwnDamageBonus(Effect):
    """本回合自己使用的「魔物の効果」與戰術的傷害 +amount,含【反擊】(M-033)。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="own_damage_bonus", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_TURN, target_player=ctx["player"], amount=self.amount)
        return True


@dataclass(frozen=True)
class GuardOwnMpThisTurn(Effect):
    """本回合自己的 MP 不會因對手的效果減少(P-021);由 primitives.reduce_opponent_mp 等查詢。"""

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="mp_guard", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_TURN, target_player=ctx["player"])
        return True


@dataclass(frozen=True)
class AllowAttrSpellsThisTurn(Effect):
    """本回合自己可用 mamodo 家族的魔物使用所有屬性為 attr 的戰術(P-029)。"""
    mamodo: str = ""
    attr: str = ""

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="spell_compat_attr", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_TURN, target_player=ctx["player"],
                     data={"mamodo": self.mamodo, "attr": self.attr})
        return True


@dataclass(frozen=True)
class IncreaseThisSpellDamage(Effect):
    """目前戰鬥中,攻擊所用的這張戰術傷害 +amount(S-082 / S-083)。"""
    amount: int = 0

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is None:
            return True
        battle.data["attack_damage_delta"] = battle.data.get("attack_damage_delta", 0) + self.amount
        rt.game.emit(rt.batch, "effect_applied", source=ctx["source"], amount=self.amount)
        return True


@dataclass(frozen=True)
class AllowProtectWithOpponentMamodo(Effect):
    """本場戰鬥中,對手的攻擊對自己魔書造成傷害時,可用 target 綁定的對手魔物保護(P-027)。
    由 engine._eligible_protectors 查詢;戰鬥結束時隨 DUR_BATTLE 移除。"""
    target: Ref = Ref("slot")

    def run(self, rt, ctx, path):
        from ..state import DUR_BATTLE
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="protect_with_opponent", source=ctx["source"], owner=player,
                     duration=DUR_BATTLE, target_player=1 - player, target_slot=ctx[self.target.name])
        return True


@dataclass(frozen=True)
class RestrictOthersThanChosen(Effect):
    """在 AsOpponent 中使用:本回合 ctx["player"](被限制的一方)除了 target 綁定的魔物以外,
    其他魔物的效果與戰術不能使用,也不能保護(E-043 由對手選擇保留的魔物)。「以外の魔物の術」依名稱判定:
    目前在場、選定的那一隻以外的魔物的名稱的戰術都不能使用(engine._other_names)。"""
    restricts: ClassVar[tuple[str, ...]] = ("spells", "mamodo_effects", "protect")
    target: Ref = Ref("slot")

    def run(self, rt, ctx, path):
        from ..state import ONLY_MAMODO
        player = ctx["player"]
        if rt.game.state.slot_by_uid(player, ctx[self.target.name]) is None:
            return True
        m = add_restriction(rt.game, rt.batch, source=ctx["source"], owner=1 - player,
                            target_player=player, flag=ONLY_MAMODO, duration=DUR_TURN)
        m.target_slot = ctx[self.target.name]
        return True


@dataclass(frozen=True)
class ProtectAnyway(Effect):
    """自己在「かばうことができない」時仍可保護:target 為 None 時是自己所有魔物(E-031),
    否則是 target 綁定的魔物(M-042)。M-051 等不能保護的魔物不受影響。
    family 指定時只對自己魔書與自己該家族魔物受到的傷害有效,保護者限該家族以外的魔物(S-155「自分の魔本や
    自分の『コルル』へのダメージを、自分の場の他の魔物で」)。"""
    target: Ref | None = None
    duration: str = DUR_TURN
    family: str | None = None

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="protect_anyway", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=player,
                     target_slot=ctx[self.target.name] if self.target else None,
                     data={"mamodo": self.family} if self.family else None)
        return True


@dataclass(frozen=True)
class IgnoreSpellBlock(Effect):
    """「術を使えない」ときにも、target 綁定的魔物的戰術可以使用(M-105【ステイ】;範圍同 M-038,
    見 engine.spell_block)。不是限制,不被移除限制的效果移除;那隻魔物離場後不再適用。"""
    target: Ref = Ref("self_slot")
    duration: str = DUR_TURN

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="ignore_spell_block", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=player, target_slot=ctx[self.target.name])
        return True


@dataclass(frozen=True)
class RemoveRestrictions(Effect):
    """移除持續或待命中、屬於 categories 的限制,整個效果移除(P-034 只移除自己的「術を使えない」;
    E-036 移除雙方三類)。whose:"self" / "both"。"""
    categories: tuple = ()
    whose: str = "self"

    def run(self, rt, ctx, path):
        from ..engine import remove_restrictions
        remove_restrictions(rt.game, rt.batch, ctx["player"], set(self.categories), self.whose)
        return True


@dataclass(frozen=True)
class GrantGuardImmune(Effect):
    """本場戰鬥中,自己以 mamodo 家族的魔物保護對手攻擊的傷害時,該魔物不受傷害(S-079)。"""
    mamodo: str = ""

    def run(self, rt, ctx, path):
        from ..state import DUR_BATTLE
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="guard_immune", source=ctx["source"], owner=player,
                     duration=DUR_BATTLE, target_player=player, data={"mamodo": self.mamodo})
        return True


@dataclass(frozen=True)
class AttackBookDamage(BattleExit):
    """攻擊方獲勝的結算:以攻擊的傷害對防方魔書造成傷害(S-069 / S-070)。
    S-057 的待命生效時改為傷害宣告時選定的對手魔物(S-069)。"""

    def run(self, rt, ctx, path):
        from ..engine import _injure_instead_of_damage, attack_book_damage
        if rt.game.state.battle.data.get("injure_instead"):
            return not _injure_instead_of_damage(rt.game, rt.batch)
        return not attack_book_damage(rt.game, rt.batch)


@dataclass(frozen=True)
class CounterBookDamage(BattleExit):
    """【反擊】的結算:以此戰術的傷害對攻方魔書造成傷害(on_counter;S-109 擲出正面)。"""

    def run(self, rt, ctx, path):
        from ..engine import counter_book_damage
        return not counter_book_damage(rt.game, rt.batch)


@dataclass(frozen=True)
class CounterDamageAttackingMamodo(BattleExit):
    """【反擊】的結算:對攻擊用的魔物造成傷害(on_counter;S-157、S-181、S-219)。
    魔物受到傷害與傷害量無關,不看傷害欄(S-219 傷害欄為空也造成)。"""

    def run(self, rt, ctx, path):
        from ..engine import counter_damage_attacking_mamodo
        return not counter_damage_attacking_mamodo(rt.game, rt.batch)


@dataclass(frozen=True)
class AttackDamageAtLeast:
    """這場攻擊的當下傷害(含 +N 加成)在 amount 以上(S-181「相手の2ダメージ以上の攻撃」)。"""
    amount: int = 0

    def test(self, game, ctx) -> bool:
        from ..engine import _attack_damage_amount
        battle = game.state.battle
        return battle is not None and _attack_damage_amount(game, battle) >= self.amount


def _battle_effect_damage(rt, ctx, items) -> bool:
    """戰鬥中的效果傷害(game-engine「戰鬥中的效果傷害」):原因 battle_effect,處理完接著勝負後的處理。
    回傳給 BattleExit.run:開始傷害時 False,沒有對象時 True。"""
    from ..engine import _start_damage
    if not items:
        return True
    _start_damage(rt.game, rt.batch, items,
                  {"cause": "battle_effect", "source": ctx["source"], "source_player": ctx["player"],
                   "amount": items[0]["amount"]})
    return False


@dataclass(frozen=True)
class DamageOwnSlotInBattle(BattleExit):
    """對自己 target 綁定的魔物造成傷害(可保護),處理完接著勝負後的處理(S-185 on_lose)。"""
    target: Ref = Ref("slot")

    def run(self, rt, ctx, path):
        player = ctx["player"]
        slot = rt.game.state.slot_by_uid(player, ctx[self.target.name])
        return _battle_effect_damage(rt, ctx, [{"kind": "slot", "player": player, "slot_uid": slot.uid, "amount": 1}]
                                     if slot is not None else [])


@dataclass(frozen=True)
class DamageOwnBookWithThisSpell(BattleExit):
    """攻擊獲勝時改為對自己的魔書造成這張戰術的傷害(含加成,可保護;S-191 オモテが1回も出なければ)。
    不是對對手造成的傷害,不觸發 on_damage 等攻擊的效果。"""

    def run(self, rt, ctx, path):
        from ..engine import _attack_damage_amount
        amount = _attack_damage_amount(rt.game, rt.game.state.battle)
        if amount <= 0:
            return True
        return _battle_effect_damage(rt, ctx, [{"kind": "book", "player": ctx["player"], "amount": amount}])


@dataclass(frozen=True)
class DiscardRememberedMamodoThenUser(Effect):
    """棄掉宣告時記下(battle.data[key])的對手魔物;實際棄掉了(那隻已離場或最上層的卡已棄掉)而且使用這張戰術的
    魔物名稱為 named 時,再棄掉使用的魔物(S-189「そうしたなら、この術を使うのに使った『キッド』を捨て札にする」)。"""
    key: str = "discard_target"
    named: str = ""

    def run(self, rt, ctx, path):
        from ..engine import _discard_slot
        game = rt.game
        st = game.state
        battle = st.battle
        player = ctx["player"]
        opp = 1 - player
        uid = battle.data.get(self.key) if battle is not None else None
        target = st.slot_by_uid(opp, uid) if uid is not None else None
        if target is None:
            return True
        top = target.top
        _discard_slot(game, rt.batch, opp, target, reason=ctx["source"])
        if target in st.players[opp].slots and target.top == top:
            return True
        user_uid = battle.attack_slot if player == battle.attacker else battle.defense_slot
        user = st.slot_by_uid(player, user_uid) if user_uid is not None else None
        if user is not None and shares_name(self.named, family(game, user)):
            _discard_slot(game, rt.batch, player, user, reason=ctx["source"])
        return True


@dataclass(frozen=True)
class DiscardPartnersOfRemembered(Effect):
    """棄掉宣告時選定(battle.data["declared_targets"])的對手魔物身上全部的搭檔卡;不會被對手效果棄掉的(M-049)
    留下(S-198 ウラ「その魔物についているパートナーを捨て札にする」)。"""

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        opp = 1 - ctx["player"]
        for uid in (battle.data.get("declared_targets") or ()) if battle is not None else ():
            slot = rt.game.state.slot_by_uid(opp, uid)
            for card in list(slot.partner_cards) if slot is not None else ():
                if partner_discard_guarded(rt.game, opp, slot, card):
                    rt.game.emit(rt.batch, "discard_prevented", player=opp, slot=slot.uid, card=card)
                    continue
                discard_partner(rt.game, rt.batch, opp, slot, card, ctx["source"])
        return True


@dataclass(frozen=True)
class ProtectorsDiscardedThisBattle(Effect):
    """這場戰鬥中,保護這張戰術傷害的魔物入墓(不論是否受到傷害;S-218「この術のダメージを『かばった』魔物は
    捨て札になる」)。由 engine._maybe_discard_protector 讀取。"""

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="protect_discard_battle", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_BATTLE, target_player=1 - ctx["player"], data={"spell": ctx["source"]})
        return True


@dataclass(frozen=True)
class ScheduleThunderBookFlip(Effect):
    """[待命,整場遊戲] 對手的魔書下一次實際受到「雷」屬性戰術的傷害時,再翻 leaves 張後失效(PR-023 / PR-024;
    由 engine._thunder_book_flip 處理,不分使用者)。"""
    leaves: int = 2

    def run(self, rt, ctx, path):
        if effect_locked(rt.game, rt.batch, ctx["player"], "turn_book", ctx["source"]):   # M-116 在排定時判斷
            return True
        schedule_standby(rt.game, rt.batch, kind="thunder_book_flip", source=ctx["source"], owner=ctx["player"],
                         data={"leaves": self.leaves, "expires": "game"})
        return True


@dataclass(frozen=True)
class InjureOpponentMamodoInstead(BattleExit):
    """攻擊方獲勝的結算:改為對宣告時選定的對手魔物造成傷害(S-070)。"""

    def run(self, rt, ctx, path):
        from ..engine import _injure_instead_of_damage
        return not _injure_instead_of_damage(rt.game, rt.batch)


@dataclass(frozen=True)
class RememberInBattle(Effect):
    """把宣告時確定的值存進本場戰鬥的 battle.data[key],供結算時讀取(on_declare 與 on_win 是
    兩次獨立的執行,ctx 不共用)。ref 指定時存綁定的值,否則存 value。"""
    key: str = ""
    ref: Ref | None = None
    value: Any = True

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is not None:
            battle.data[self.key] = ctx[self.ref.name] if self.ref else self.value
        return True


@dataclass(frozen=True)
class RememberOpponentMamodo(Effect):
    """宣告時記下對手場上全部魔物(battle.data["declared_targets"],S-036 / S-101「相手の魔物すべてを選ぶ」)。"""

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is not None:
            battle.data["declared_targets"] = [s.uid for s in selectable_opponent_slots(rt.game, ctx["player"])]
        return True


@dataclass(frozen=True)
class GrantFamilyFighting(Effect):
    """【ステイ】自己的 family 家族魔物擁有「魔物の効果」《格闘》:費用 0,以合計魔力 power 攻擊(傷害 damage)
    或防禦,每回合 1 次(S-113;期間中上場的也算,多張不疊加,由 engine.mamodo_attack_spec 查詢)。"""
    family: str = ""
    power: int = 10000
    damage: int = 1
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="granted_fighting", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=player,
                     data={"mamodo": self.family, "power": self.power, "damage": self.damage})
        return True


@dataclass(frozen=True)
class FamilyNoDamage(Effect):
    """【ステイ】自己的 family 家族魔物不受傷害(S-121;target_slot 為 None,data["mamodo"] 為家族,依當下家族判斷,期間中上場的也算)。"""
    family: str = ""
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="no_damage", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=player, data={"mamodo": self.family})
        return True


@dataclass(frozen=True)
class FamilyUnselectable(Effect):
    """【ステイ】對手的效果「選ぶ」時不能選自己的 family 家族魔物(S-121;primitives.selectable_opponent_slots 查詢)。"""
    family: str = ""
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="unselectable", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=player, data={"mamodo": self.family})
        return True


@dataclass(frozen=True)
class LockUserSlot(Effect):
    """【ステイ】自己不能使用「使用這張非戰鬥戰術的魔物」(ctx["user_slot"])的魔物效果與戰術(S-136)。"""
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        slot = rt.game.state.slot_by_uid(player, ctx.get("user_slot", -1))
        if slot is None:
            return True
        m = add_restriction(rt.game, rt.batch, source=ctx["source"], owner=player,
                            target_player=player, flag="mamodo_locked", duration=self.duration)
        m.target_slot = slot.uid
        m.data["mamodo"] = family(rt.game, slot)
        return True


@dataclass(frozen=True)
class OpponentMamodoWithDiscardCostEffect:
    """對手場上頂層的卡有「このカードを捨て札にする→」效果的魔物(E-054;S-121 保護的除外)。選項值為 slot UID。"""

    def options(self, game, ctx) -> list[dict]:
        opp = 1 - ctx["player"]
        return [slot_option(opp, s) for s in selectable_opponent_slots(game, ctx["player"], discard=True)   # 選來棄掉
                if reg.has_discard_cost_effect(s.top)]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇有「このカードを捨て札にする→」效果的對手魔物")


@dataclass(frozen=True)
class GainMpPerCount(Effect):
    """自己 MP 增加 count 計數規格的值 × per(Ex-073)。"""
    count: Any = None
    per: int = 1

    def run(self, rt, ctx, path):
        from ..engine import gain_mp
        amount = self.count.value(rt.game, ctx) * self.per
        gain_mp(rt.game, rt.batch, ctx["player"], amount, ctx["source"], by=ctx["player"])
        return True


@dataclass(frozen=True)
class ScheduleEndPhaseMpHalfBattleLoss(Effect):
    """[待命] 本回合結束階段,自己 MP 增加「這回合戰鬥階段中自己減少的 MP」的一半(捨去)(Ex-101);
    增加量在解決時才計算,使用前與這張卡的費用都算。"""

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="end_phase_mp", source=ctx["source"], owner=ctx["player"],
                         data={"half_battle_mp_lost": True})
        return True


@dataclass(frozen=True)
class RestrictInBattle(Effect):
    """「このバトル中、…使えない」:宣告時起到戰鬥結束,這張戰術(ctx["side"])被無效時解除(S-117 / S-131;
    game-engine「戰鬥中的禁止於宣告時生效」)。who:"opponent" / "both"。"""
    flag: str = ""
    who: str = "opponent"

    def run(self, rt, ctx, path):
        from ..state import DUR_BATTLE
        player = ctx["player"]
        targets = (1 - player,) if self.who == "opponent" else (0, 1)
        for p in targets:
            add_modifier(rt.game, rt.batch, kind="restriction", source=ctx["source"], owner=player,
                         duration=DUR_BATTLE, target_player=p, flag=self.flag,
                         data={"lift_side": ctx["side"]})
        return True


@dataclass(frozen=True)
class AttackAttrIs:
    """這場攻擊所用戰術的屬性是 attr(S-128「『雷』属性の攻撃」;魔物效果攻擊沒有屬性)。"""
    attr: str = ""

    def test(self, game, ctx) -> bool:
        battle = game.state.battle
        return (battle is not None and battle.attack_spell is not None
                and game.db[battle.attack_spell].attr_name == self.attr)


@dataclass(frozen=True)
class OwnUsedSpellNamedLastTurn:
    """直前的回合,自己宣告過名為 name 的戰術(卡名完全相符;之後被無效也算)(S-129「アシルド」)。"""
    name: str = ""

    def test(self, game, ctx) -> bool:
        st = game.state
        return self.name in st.players[ctx["player"]].spell_names_by_turn.get(st.turn_no - 1, set())


@dataclass(frozen=True)
class AttackDamageIs:
    """這場攻擊的當下傷害(含 +N 加成)在 values 中;防禦時追加了費用則改看 with_extra(Ex-063)。"""
    values: tuple = ()
    with_extra: tuple = ()

    def test(self, game, ctx) -> bool:
        from ..engine import _attack_damage_amount
        battle = game.state.battle
        if battle is None:
            return False
        allowed = self.with_extra if battle.data.get("defense_extra_cost") else self.values
        return _attack_damage_amount(game, battle) in allowed


@dataclass(frozen=True)
class UserPowerExceedsOpponentsBy:
    """使用這張戰術的魔物(ctx["slot"])當下的魔力,比對手每隻魔物的魔力都高 gap 以上;對手沒有魔物時不成立(S-146)。"""
    gap: int = 0

    def test(self, game, ctx) -> bool:
        from ..engine import slot_power
        player = ctx["player"]
        user = game.state.slot_by_uid(player, ctx.get("slot", -1))
        opponents = game.state.players[1 - player].slots
        if user is None or not opponents:
            return False
        mine = slot_power(game, player, user)
        return all(mine >= slot_power(game, 1 - player, s) + self.gap for s in opponents)


@dataclass(frozen=True)
class OpponentDiscardablePartnerCount:
    """計數規格:對手場上可被棄掉的搭檔張數(M-049 保護的除外;S-125 的擲幣次數)。"""

    def value(self, game, ctx) -> int:
        return len(OpponentPartneredMamodo(discard=True).options(game, ctx))


@dataclass(frozen=True)
class RememberPartnersPerHeads(Effect):
    """S-125:對手可棄的搭檔依場上順序各對應 1 枚硬幣(ctx["results"]),擲出正面的魔物記在
    battle.data["partner_targets"],獲勝時由 DiscardRememberedPartners 棄掉。"""

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is None:
            return True
        uids = [o["value"] for o in OpponentPartneredMamodo(discard=True).options(rt.game, ctx)]
        battle.data["partner_targets"] = [u for u, heads in zip(uids, ctx["results"]) if heads]
        return True


@dataclass(frozen=True)
class DiscardRememberedPartners(Effect):
    """棄掉 battle.data["partner_targets"] 中仍在場的對手魔物身上的搭檔(S-125)。"""

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        for uid in (battle.data.get("partner_targets", []) if battle is not None else []):
            DiscardChosenPartner(target=Ref("_remembered")).run(rt, {**ctx, "_remembered": uid}, path)
        return True


@dataclass(frozen=True)
class ReturnableOwnMamodo:
    """自己場上可整疊放回魔書的魔物:魔書的空頁數不少於疊放張數(S-146)。選項值為 slot UID。"""

    def _ok(self, game, player, slot) -> bool:
        return len(slot.stack) <= len(game.state.players[player].consumed_pages)

    def options(self, game, ctx) -> list[dict]:
        player = ctx["player"]
        return [slot_option(player, s) for s in selectable_own_slots(game, player) if self._ok(game, player, s)]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        slot = game.state.slot_by_uid(ctx["player"], value if isinstance(value, int) else -1)
        if slot is None or not self._ok(game, ctx["player"], slot):
            raise IllegalCommand("choose.invalid", "須選擇可放回魔書的自己的魔物")


@dataclass(frozen=True)
class ReturnSlotToBook(Effect):
    """把自己(ctx["player"])target 綁定的魔物整疊放回魔書的空頁:搭檔進棄牌區(比照魔物離場),
    疊放的卡由上而下逐張由該玩家選放回的空頁(比照 M-025;只剩 1 個空頁時自動)(S-146)。"""
    target: Ref = Ref("slot")

    @property
    def may_suspend(self) -> bool:
        return True

    def run(self, rt, ctx, path):
        game = rt.game
        player = ctx["player"]
        ps = game.state.players[player]
        slot = game.state.slot_by_uid(player, ctx.get(self.target.name, -1))
        if slot is None or len(slot.stack) > len(ps.consumed_pages):
            return True
        for card in slot.partner_cards:
            discard_partner(game, rt.batch, player, slot, card, ctx["source"])
        ps.slots.remove(slot)                         # 每張放回時發 card_returned_to_book
        ctx["returning"] = list(reversed(slot.stack))
        return self._place(rt, ctx, path)

    def _place(self, rt, ctx, path) -> bool:
        game = rt.game
        player = ctx["player"]
        ps = game.state.players[player]
        while ctx["returning"]:
            pages = sorted(ps.consumed_pages)
            if len(pages) > 1:
                game.state.pending = PendingChoice(
                    kind="pick_own_empty_page", player=player, source=ctx["source"],
                    options=[page_option(player, p) for p in pages],
                    data={CHOICE_KEY: rt.cont(ctx, path)})
                game.emit(rt.batch, "choice_required", kind="pick_own_empty_page", player=player)
                return False
            number, ctx["returning"] = ctx["returning"][0], ctx["returning"][1:]
            return_to_book(game, rt.batch, player, number, pages[0])
            ctx["returned_pages"] = ctx.get("returned_pages", []) + [pages[0]]
        return True

    def resume(self, rt, ctx, value, path, floor):
        from ..engine import IllegalCommand
        ps = rt.game.state.players[ctx["player"]]
        if value not in ps.consumed_pages:
            raise IllegalCommand("choose.invalid", "須選擇魔書的空頁")
        number, ctx["returning"] = ctx["returning"][0], ctx["returning"][1:]
        return_to_book(rt.game, rt.batch, ctx["player"], number, value)
        ctx["returned_pages"] = ctx.get("returned_pages", []) + [value]   # PR-016
        if self._place(rt, ctx, path):
            _ascend(rt, ctx, path, floor)


@dataclass(frozen=True)
class OpponentDidNotDefend:
    """這場戰鬥防禦方沒有宣告防禦(戰術或魔物效果)。宣告了防禦、之後被無效,仍算有防禦(S-132)。"""

    def test(self, game, ctx) -> bool:
        from ..engine import _defended
        battle = game.state.battle
        return battle is not None and not _defended(battle)


@dataclass(frozen=True)
class OwnDiscardMamodoCards:
    """計數規格:使用者棄牌區的魔物卡張數(S-143;疊放的魔物每張各算)。"""

    def value(self, game, ctx) -> int:
        from ..cards import MAMODO
        return sum(1 for n in game.state.players[ctx["player"]].discard if game.db[n].type == MAMODO)


@dataclass(frozen=True)
class NegatedOwnEffects:
    """選項規格:這回合被對手無效的自己的效果(game-engine「被無效的效果」;E-052)。"""

    def options(self, game, ctx) -> list[dict]:
        return [{"value": rec["id"], "label": "negated_effect", "card": rec["card"], "kind": rec["kind"]}
                for rec in game.state.players[ctx["player"]].negated_this_turn]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in [o["value"] for o in self.options(game, ctx)]:
            raise IllegalCommand("choose.invalid", "須選擇這回合被無效的自己的效果")


@dataclass(frozen=True)
class UndoNegatedEffect(Effect):
    """把 target 綁定的被無效的效果當作沒有使用過:退回費用 MP、費用棄掉的卡回到原位、重設使用紀錄(E-052)。"""
    target: Ref = Ref("record")

    def run(self, rt, ctx, path):
        from ..engine import undo_negated_effect
        undo_negated_effect(rt.game, rt.batch, ctx["player"], ctx[self.target.name])
        return True


@dataclass(frozen=True)
class IncreaseThisSpellDamagePerHeads(Effect):
    """依 ctx["results"](Coin 擲出的結果)的正面數,這場攻擊所用的戰術傷害 + 正面數 × per_head(S-137 / Ex-050)。"""
    per_head: int = 1

    def run(self, rt, ctx, path):
        return IncreaseThisSpellDamage(amount=sum(ctx["results"]) * self.per_head).run(rt, ctx, path)


@dataclass(frozen=True)
class RememberDeclaredTarget(Effect):
    """宣告時選定的對手魔物(ref 綁定的 UID)記為這場攻擊的魔物傷害對象(battle.data["declared_targets"],
    由 DamageOpponentBookAndAllMamodo 讀取;S-115)。"""
    ref: Ref = Ref("slot")

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is not None:
            battle.data["declared_targets"] = [ctx[self.ref.name]]
        return True


@dataclass(frozen=True)
class AddToBattleList(Effect):
    """把 ref 綁定的值加進 battle.data[key] 的清單(附加,不覆蓋)。ref 的值為 None(選了「不使用」)時,
    改設 battle.data[key + "_done"],供逐張選擇結束(S-166 / S-168 的已處理、對象;S-167 的棄牌對象)。"""
    key: str = ""
    ref: Ref = Ref("slot")

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is not None:
            value = ctx.get(self.ref.name)
            if value is None:
                battle.data[self.key + "_done"] = True
            else:
                battle.data[self.key] = list(battle.data.get(self.key, ())) + [value]
        return True


@dataclass(frozen=True)
class DiscardRememberedOpponentCards(Effect):
    """獲勝時棄掉 battle.data[key] 中仍在場的對手卡(S-167):魔物槽 UID 為該魔物身上的搭檔,
    其餘為獨立卡區的卡。"""
    key: str = "discard_targets"

    def run(self, rt, ctx, path):
        from ..engine import discard_field_card
        game = rt.game
        battle = game.state.battle
        opp = 1 - ctx["player"]
        for uid in (battle.data.get(self.key, ()) if battle is not None else ()):
            if game.state.slot_by_uid(opp, uid) is not None:
                DiscardChosenPartner(target=Ref("_remembered")).run(rt, {**ctx, "_remembered": uid}, path)
            elif (fc := game.state.field_card_by_uid(opp, uid)) is not None:
                discard_field_card(game, rt.batch, opp, fc, ctx["source"])
        return True


@dataclass(frozen=True)
class GrantFamilyAttack(Effect):
    """【ステイ】自己的 family 家族魔物擁有只能攻擊的「魔物の効果」:費用 0,以合計魔力 power 攻擊(傷害 damage),
    每回合 1 次(S-165 / S-171 / S-207 / S-208;比照 S-113,期間中上場的也算,由 engine.mamodo_attack_specs 查詢)。
    modifier 種類與 S-113 的《格闘》分開,使用次數與魔物本身的效果分開計算。"""
    family: str = ""
    power: int = 0
    damage: int = 0
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="granted_attack", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=player,
                     data={"mamodo": self.family, "power": self.power, "damage": self.damage})
        return True


@dataclass(frozen=True)
class GrantStoneTabletsAttack(Effect):
    """【ステイ】自己的石版魔物(含之後放出的,比照 Ex-069)擁有只能攻擊的「魔物の効果」:費用 MP mp_cost,
    以合計魔力 power 攻擊(傷害 damage),每回合 1 次(M-114;由 engine.mamodo_attack_specs 查詢)。"""
    power: int = 0
    damage: int = 0
    mp_cost: int = 0
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="granted_attack", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=player,
                     data={"stone_tablet": True, "power": self.power, "damage": self.damage, "mp_cost": self.mp_cost})
        return True


@dataclass(frozen=True)
class PartnerCardsInOpponentDiscard:
    """傷害規格:對手棄牌區的搭檔卡張數(S-173「相手の捨て札のパートナーカードの数×1」)。"""

    def __call__(self, game, battle) -> int:
        opp = 1 - battle.attacker
        return sum(1 for n in game.state.players[opp].discard if game.db[n].type == "partner")


@dataclass(frozen=True)
class DiscardRememberedPartner(Effect):
    """棄掉宣告時記下(battle.data[key],RememberInBattle)的對手魔物身上的搭檔(S-118);
    對象已離場或已沒有搭檔時沒有效果。"""
    key: str = "partner_target"

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        uid = battle.data.get(self.key) if battle is not None else None
        if uid is None:
            return True
        return DiscardChosenPartner(target=Ref("_remembered")).run(rt, {**ctx, "_remembered": uid}, path)


@dataclass(frozen=True)
class AttackNotNegated:
    """本場戰鬥的攻擊尚未被無效(S-106「そうしたなら」:攻擊已被其他效果無效時,這張沒有使它無效)。"""

    def test(self, game, ctx) -> bool:
        battle = game.state.battle
        return battle is not None and not battle.attack_negated


@dataclass(frozen=True)
class ScheduleAfterBattleRestriction(Effect):
    """本場戰鬥結束時(攻擊未被無效)起,對手受 flag 限制(S-068「このバトルの終了後、このターン中、相手は術を
    使えない」)。排定期間是帶分類的待命,P-034 / E-036 可移除。"""
    flag: str = ""
    duration: str = ""
    restricts: tuple = ()

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="after_battle", source=ctx["source"], owner=ctx["player"],
                         data={"expires": "battle", "action": "restrict", "flag": self.flag,
                               "duration": self.duration, "restricts": list(self.restricts)})
        return True


@dataclass(frozen=True)
class ScheduleAfterBattleAttrPower(Effect):
    """本場戰鬥結束時(攻擊未被無效)起,雙方屬性為 attr 的戰術魔力 +amount,至 duration;不重複(S-062)。"""
    attr: str = ""
    amount: int = 0
    duration: str = ""

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="after_battle", source=ctx["source"], owner=ctx["player"],
                         data={"expires": "battle", "action": "attr_power", "attr": self.attr,
                               "amount": self.amount, "duration": self.duration})
        return True


@dataclass(frozen=True)
class AddSelfPowerWhenAttacking(Effect):
    """這隻魔物攻擊的戰鬥中魔力 +amount(M-052;只在 engine._attacking_with 成立時計入)。"""
    raises_power: ClassVar[bool] = True
    amount: int = 0
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="power", source=ctx["source"], owner=player, duration=self.duration,
                     target_player=player, target_slot=ctx["self_slot"], amount=self.amount,
                     data={"when": "attacking"})
        return True


@dataclass(frozen=True)
class ScheduleSpellReuse(Effect):
    """[待命] 使用時選定的那一頁(page 綁定)本回合可再用一次,費用 0,用了就消耗(S-098)。"""
    page: Ref = Ref("reuse_page")

    def run(self, rt, ctx, path):
        page = ctx[self.page.name]
        card = rt.game.state.players[ctx["player"]].card_at(page)
        schedule_standby(rt.game, rt.batch, kind="spell_reuse", source=ctx["source"], owner=ctx["player"],
                         data={"page": page, "card": card})
        return True


@dataclass(frozen=True)
class ScheduleSpellFromNextSpreads(Effect):
    """[待命] 本回合下一場戰鬥中,可使用一次目前翻開頁之後 spreads 個對頁內的 mamodo 家族戰術(M-037);
    any_spell 時不限魔物(S-145)。"""
    mamodo: str = ""
    spreads: int = 2
    any_spell: bool = False

    def run(self, rt, ctx, path):
        pos = rt.game.state.players[ctx["player"]].pos
        pages = list(range(pos + 2, pos + 2 + 2 * self.spreads))
        data = {"mamodo": self.mamodo, "pages": pages, "expires": "next_battle"}
        if self.any_spell:
            data["any_spell"] = True
        schedule_standby(rt.game, rt.batch, kind="spell_any_page", source=ctx["source"], owner=ctx["player"],
                         data=data)
        return True


@dataclass(frozen=True)
class ScheduleRedirectDamage(Effect):
    """[待命] 本回合下一場戰鬥以「mamodo」の術攻擊時,傷害改給 target 綁定的對手魔物(P-022)。"""
    mamodo: str = ""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="redirect_damage", source=ctx["source"], owner=ctx["player"],
                         data={"mamodo": self.mamodo, "slot_uid": ctx[self.target.name], "expires": "next_battle"})
        return True


@dataclass(frozen=True)
class ReduceOpponentMpByStartGain(Effect):
    """對手 MP 減少「對手本回合開始階段增加的 MP × multiplier」(P-035;翻頁與開始階段效果的合計,同 M-076)。"""
    multiplier: int = 2

    def run(self, rt, ctx, path):
        gain = rt.game.state.players[1 - ctx["player"]].start_phase_mp_total
        reduce_opponent_mp(rt.game, rt.batch, ctx["player"], gain * self.multiplier, ctx["source"])
        return True


@dataclass(frozen=True)
class GainMpReducedByOpponent(Effect):
    """自己 MP 增加本回合被對手的效果減少的總量(E-028)。"""

    def run(self, rt, ctx, path):
        from ..engine import gain_mp
        player = ctx["player"]
        gain_mp(rt.game, rt.batch, player, rt.game.state.players[player].mp_reduced_by_opponent, ctx["source"], by=ctx["player"])
        return True


# ================================================================ 數值查詢(SpellRider.damage_bonus 等)
# 這類掛鉤要「回傳數值」、不執行動作也不會停下,所以不是效果樹節點:
# 它們是不可變、可呼叫的規格物件,直接放進 SpellRider 欄位,不經過 EFFECTS / TREE_HOOKS。

# ---- 魔物 / 搭檔卡的查詢:啟動條件 fn(game, player, slot) -> bool、常駐魔力加成

@dataclass(frozen=True)
class OwnSideInBattle:
    """目前的戰鬥是自己攻擊(side="attack")/ 防禦(side="defense")的戰鬥(M-001 / M-010 / M-017
    「自分が攻撃 / 防御するバトル中」);這隻魔物不必參與。"""
    side: str

    def __call__(self, game, player, slot) -> bool:
        b = game.state.battle
        if b is None:
            return False
        return (b.attacker if self.side == "attack" else b.defender) == player


@dataclass(frozen=True)
class OpponentJustGainedMp:
    """對手的上一個行動以效果使自己的 MP 增加,且之後沒有其他行動(Ex-025「直後に使う」)。"""

    def __call__(self, game, player, slot) -> bool:
        from ..engine import opponent_just_gained_mp
        return opponent_just_gained_mp(game, player) > 0


@dataclass(frozen=True)
class SelfInjured:
    """這隻魔物是負傷狀態(M-003 加成 / M-013 使用條件)。"""

    def __call__(self, game, player, slot) -> bool:
        return slot.injured


@dataclass(frozen=True)
class SelfHasNoPartner:
    """這隻魔物尚未裝備搭檔(M-020 / M-021)。"""

    def __call__(self, game, player, slot) -> bool:
        return not slot.partners and not partner_attach_blocked(game, player, slot)   # E-055


@dataclass(frozen=True)
class LockOpponentFieldCards(Effect):
    """相手の場のカードすべてを選ぶ。…相手はそのカードの効果を使えない(Ex-054 / E-056):
    可被選擇的對手魔物 → MAMODO_EFFECTS_LOCKED,當時裝著的搭檔 → PARTNER_LOCKED(data["card"]),
    獨立卡區的卡 → FIELD_LOCKED(data["field_uid"])。battle_phase_only 時只在戰鬥階段作用(Ex-054「このターンの
    バトルフェイズ中」);bind_top 時魔物的封鎖綁在選定時的頂層卡(Ex-054 / E-056:之後疊上的新卡不是被選的卡)。"""
    battle_phase_only: bool = True
    bind_top: bool = False
    restricts: ClassVar[tuple[str, ...]] = ("mamodo_effects",)

    def run(self, rt, ctx, path):
        from ..state import FIELD_LOCKED, MAMODO_EFFECTS_LOCKED, PARTNER_LOCKED
        game, player = rt.game, ctx["player"]
        opp = 1 - player
        locks = []
        for s in selectable_opponent_slots(game, player):
            locks.append((MAMODO_EFFECTS_LOCKED, s.uid, {"top": s.top} if self.bind_top else {}))
            for card in s.partner_cards:
                locks.append((PARTNER_LOCKED, s.uid, {"card": card}))
        for fc in game.state.players[opp].field_cards:
            locks.append((FIELD_LOCKED, None, {"field_uid": fc.uid, "card": fc.card}))
        for flag, uid, data in locks:
            m = add_restriction(game, rt.batch, source=ctx["source"], owner=player, target_player=opp,
                                flag=flag, duration=DUR_TURN)
            m.target_slot = uid
            m.data.update(data)
            if self.battle_phase_only:
                m.data["phase"] = "battle"
        return True


def field_partner_value(p, slot, card) -> str:
    """場上卡選項中搭檔的值:"{玩家}:partner:{uid}",魔物裝 2 張時加上 ":{卡號}"(M-131)。"""
    base = f"{p}:partner:{slot.uid}"
    return base if len(slot.partners) <= 1 else f"{base}:{card}"


@dataclass(frozen=True)
class FieldPassiveNonMamodoCards:
    """選項規格:雙方場上有「このカードが場にある→」效果、不是魔物的卡(搭檔、MJ12)(P-047)。
    對手的搭檔受「相手の効果では捨て札にならない」保護時除外。選項值為 "{玩家}:{zone}:{uid}"。"""

    def options(self, game, ctx) -> list[dict]:
        player = ctx["player"]
        out = []
        for p in (player, 1 - player):
            for s in game.state.players[p].slots:
                for card in s.partner_cards:
                    if reg.has_passive(card) and not (p != player and partner_discard_guarded(game, p, s, card)):
                        out.append({"value": field_partner_value(p, s, card), "card": card, "player": p,
                                    "zone": "partner", "slot": s.uid})
            for fc in game.state.players[p].field_cards:
                if reg.has_passive(fc.card):
                    out.append({"value": f"{p}:field:{fc.uid}", "card": fc.card, "player": p, "zone": "field"})
        return out

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇有「このカードが場にある→」效果、不是魔物的卡")


@dataclass(frozen=True)
class DiscardChosenFieldCard(Effect):
    """把 target 綁定的場上卡("{玩家}:{zone}:{uid}",魔物 / 搭檔 / 獨立卡區)棄掉(P-047、M-087)。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        from ..engine import _discard_slot, discard_attached_partner, discard_field_card
        game = rt.game
        p, zone, uid, *rest = ctx[self.target.name].split(":")
        p, uid = int(p), int(uid)
        if zone == "mamodo":                       # M-087:整疊連同搭檔棄掉
            slot = game.state.slot_by_uid(p, uid)
            if slot is not None:
                _discard_slot(game, rt.batch, p, slot, reason=ctx["source"])
        elif zone == "partner":
            slot = game.state.slot_by_uid(p, uid)
            card = (rest[0] if rest else slot.partners[0].card if slot is not None and slot.partners else None)
            if (slot is not None and slot.partner_of(card)
                    and not partner_discard_prevented(game, rt.batch, p, slot, card, ctx["source"])):
                discard_attached_partner(game, rt.batch, p, slot, card, reason=ctx["source"])
        else:
            fc = game.state.field_card_by_uid(p, uid)
            if fc is not None:
                discard_field_card(game, rt.batch, p, fc, reason=ctx["source"])
        return True


@dataclass(frozen=True)
class SelfHasPartnerNamed:
    """這隻魔物裝著名稱為 name 的搭檔(Ex-052「リィエン」、Ex-055「ゴルドー」、PR-017「シェリー」;完全相符)。"""
    name: str

    def __call__(self, game, player, slot) -> bool:
        return any(game.db[c].name_ja == self.name for c in slot.partner_cards)


@dataclass(frozen=True)
class ScheduleReuseAbility(Effect):
    """[待命] 這回合 1 次,把已用過的 family 的「魔物の効果」以費用 0 再用(Ex-061)。"""
    family: str = ""

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="reuse_ability", source=ctx["source"], owner=ctx["player"],
                         data={"mamodo": self.family})
        return True


@dataclass(frozen=True)
class SelfHasPartner:
    """這隻魔物裝有搭檔(M-004)。"""

    def __call__(self, game, player, slot) -> bool:
        return bool(slot.partners)


@dataclass(frozen=True)
class OwnMamodoAtLeast:
    """自己場上至少 n 隻魔物(M-014)。"""
    n: int = 1

    def __call__(self, game, player, slot) -> bool:
        return len(game.state.players[player].slots) >= self.n


@dataclass(frozen=True)
class OwnBookAtLastPage:
    """自己的魔書翻到最後一頁(M-030)。"""

    def __call__(self, game, player, slot) -> bool:
        return game.state.players[player].pos >= 32


@dataclass(frozen=True)
class Never:
    """永遠不成立的條件 / 查詢。"""

    def __call__(self, game, player, slot) -> bool:
        return False


@dataclass(frozen=True)
class OwnAttackBy:
    """目前的戰鬥中,自己是攻方且攻擊的魔物屬於 mamodo 家族(P-003 / P-004「『X』による」:以攻擊的魔物判定)。
    當 When 條件:不成立時效果不發生(作用對象不是使用條件)。"""
    mamodo: str

    def __call__(self, game, player, slot=None) -> bool:
        b = game.state.battle
        if b is None or b.attacker != player:
            return False
        attacker = game.state.slot_by_uid(player, b.attack_slot)
        return attacker is not None and self.mamodo in acting_names(game, b, attacker)

    def test(self, game, ctx) -> bool:
        return self(game, ctx["player"])


@dataclass(frozen=True)
class NoBattleDamageModifierFrom:
    """本場戰鬥尚未套用過 source 的傷害加成(「重複しない」:P-003 / P-004)。"""
    source: str

    def __call__(self, game, player, slot=None) -> bool:
        from ..state import DUR_BATTLE
        return not any(m.kind in ("damage_delta", "damage_double") and m.source == self.source
                       and m.duration == DUR_BATTLE for m in game.state.modifiers)

    def test(self, game, ctx) -> bool:
        return self(game, ctx["player"])


@dataclass(frozen=True)
class CanNegateOpponentSpell:
    """目前的戰鬥中,對手有可被無效的戰術(P-009 any / P-016 attack / P-017 defense)。
    attack:自己是防方、對手以戰術攻擊(魔物效果攻擊不算)且尚未被無效;defense:自己是攻方、對手以戰術防禦且尚未被無效。"""
    which: str = "any"

    def __call__(self, game, player, slot=None) -> bool:
        return _negatable_opponent_spell(game, player, self.which) is not None


@dataclass(frozen=True)
class OpponentMpAtLeast:
    """對手 MP 在 n 以上(M-044)。"""
    n: int = 0

    def __call__(self, game, player, slot) -> bool:
        return game.state.players[1 - player].mp >= self.n


@dataclass(frozen=True)
class OpponentAttackDamageIs:
    """目前戰鬥是對手的攻擊、尚未被無效,且傷害值(加成後)為 amount(M-043)。"""
    amount: int = 0

    def __call__(self, game, player, slot) -> bool:
        from ..engine import _attack_damage_amount
        b = game.state.battle
        return (b is not None and b.attacker == 1 - player and not b.attack_negated
                and _attack_damage_amount(game, b) == self.amount)


def _negatable_opponent_spell(game, player, which):
    """回傳 "attack" / "defense"(可被無效的對手術)或 None。"""
    b = game.state.battle
    if b is None:
        return None
    if which in ("attack", "any") and b.defender == player and b.attack_spell is not None \
            and not b.attack_negated:
        return "attack"
    if which in ("defense", "any") and b.attacker == player and b.defense_spell is not None \
            and not b.defense_negated:
        return "defense"
    return None


@dataclass(frozen=True)
class OwnPageTurnEffectAvailable:
    """本回合尚未使用「翻自己魔書」的效果、也未受「合計1回」限制(P-010;E-005 反反也算;
    依效果文,翻完魔書而敗北也可以使用)。"""

    def __call__(self, game, player, slot=None) -> bool:
        ps = game.state.players[player]
        return not (ps.page_effect_used or ps.page_effect_limited)


@dataclass(frozen=True)
class OwnPageTurnBackEffectAvailable:
    """本回合尚未使用「回翻自己魔書」的效果、也未受「合計1回」限制(P-018;E-005 正正也算)。
    依效果文,魔書在第一頁時也能使用(回翻 0 張,但 P-018 本身仍算 1 次)。"""

    def __call__(self, game, player, slot=None) -> bool:
        ps = game.state.players[player]
        return not (ps.page_back_effect_used or ps.page_back_effect_limited)


@dataclass(frozen=True)
class SelfPowerBonus:
    """只加給提供者本身(頂層為該卡的魔物),且 when 成立時 +amount(M-003 / M-004)。"""
    amount: int = 0
    when: Any = None

    def bonus(self, game, player, slot, provider) -> int:
        return self.amount if slot.top == provider and self.when(game, player, slot) else 0


@dataclass(frozen=True)
class OwnMamodoPowerBonus:
    """提供者在場上時,自己場上每隻魔物在 when 成立時 +amount(M-014)。"""
    amount: int = 0
    when: Any = None

    def bonus(self, game, player, slot, provider) -> int:
        return self.amount if self.when(game, player, slot) else 0


@dataclass(frozen=True)
class PowerBonus:
    """STATIC_POWER 的登記物件:綁定提供者卡號,引擎以 fn(game, player, slot) 查詢。"""
    provider: str
    spec: Any

    def __call__(self, game, player, slot) -> int:
        return self.spec.bonus(game, player, slot, self.provider)


@dataclass(frozen=True)
class NamedMamodoPowerBonus:
    """自己場上名稱為 name 的魔物(含視為該名稱者)+amount(PR-003)。"""
    name: str
    amount: int

    def bonus(self, game, player, slot, provider) -> int:
        from .primitives import acting_names, mamodo_name
        if len(families(game, slot)) > 1:   # W 魔物:以哪一方的戰術攻防(game-engine「W魔物以哪一方行動」)
            return self.amount if self.name in acting_names(game, game.state.battle, slot) else 0
        return self.amount if mamodo_name(game, slot) == self.name else 0


@dataclass(frozen=True)
class NamedSpellPowerBonus:
    """STATIC_SPELL_POWER:mamodo 的戰術中名稱完全為 name 者魔力 +amount(PR-004)。fn(game, player, spell) -> int。"""
    mamodo: str
    name: str
    amount: int

    def __call__(self, game, player, spell_card) -> int:
        return self.amount if self.mamodo in spell_names(game, spell_card, None) and spell_card.name_ja == self.name else 0


@dataclass(frozen=True)
class TotalPowerWhenBattlingWith:
    """STATIC_TOTAL_POWER:以名稱為 name 的魔物攻擊或防禦時,該方合計魔力 +amount(Ex-036)。
    fn(game, player, slot) -> int。"""
    name: str
    amount: int

    def __call__(self, game, player, slot) -> int:
        from .primitives import mamodo_name
        if len(families(game, slot)) > 1:   # W 魔物:以哪一方的戰術攻防(game-engine「W魔物以哪一方行動」)
            return self.amount if self.name in acting_names(game, game.state.battle, slot) else 0
        return self.amount if mamodo_name(game, slot) == self.name else 0


@dataclass(frozen=True)
class CanUseSpellsWithAttr:
    """戰術相容:這隻魔物可使用其他魔物屬性為 attr 的戰術(M-023「木」)。fn(game, player, slot, spell) -> bool。"""
    attr: str

    def __call__(self, game, player, slot, spell_card) -> bool:
        return spell_card.attr_name == self.attr


@dataclass(frozen=True)
class CanUseSpellsOfMamodo:
    """戰術相容:這隻魔物可使用「mamodo」的戰術(Ex-056「マルス」、Ex-057「エシュロス」)。"""
    mamodo: str

    def __call__(self, game, player, slot, spell_card) -> bool:
        return self.mamodo in spell_names(game, spell_card, slot)


@dataclass(frozen=True)
class CanUseSpellCardNamed:
    """戰術相容:這隻魔物可使用名稱「完全等於」name 的戰術卡,不限家族(Ex-058 術カード「ビライツ」)。"""
    name: str

    def __call__(self, game, player, slot, spell_card) -> bool:
        return spell_card.name_ja == self.name


@dataclass(frozen=True)
class CanUseSpellNamed:
    """戰術相容:這隻魔物可使用 mamodo 家族中名稱「完全等於」name 的戰術(M-029 可用賈修的「ザケル」;
    「バオウ・ザケルガ」等名稱只是包含 ザケル 的戰術不算)。fn(game, player, slot, spell) -> bool。"""
    mamodo: str
    name: str

    def __call__(self, game, player, slot, spell_card) -> bool:
        return self.mamodo in spell_names(game, spell_card, slot) and spell_card.name_ja == self.name


@dataclass(frozen=True)
class SpellUsesPerTurnWhileCopies:
    """自己場上有 copies 隻以上 number 時,名為 spell 的戰術卡每張每回合可用 uses 次(M-024 二身一体)。
    fn(game, player, spell_card) -> int | None(None = 不影響)。"""
    spell: str
    uses: int
    number: str
    copies: int

    def __call__(self, game, player, spell_card):
        if spell_card.name_ja != self.spell:
            return None
        count = sum(1 for s in active_slots(game.state.players[player].slots) if s.top == self.number)
        return self.uses if count >= self.copies else None


@dataclass(frozen=True)
class ImmuneToSpellDamageAtMost:
    """傷害免疫:不受合計魔力 total 以下的戰術在戰鬥中造成的傷害(M-031):攻擊以攻擊方、【反擊】以防禦方的
    合計魔力判斷。魔物效果攻擊不算術;非戰鬥戰術沒有合計魔力,不適用。fn(game, player, slot, ctx) -> bool。"""
    total: int

    def __call__(self, game, player, slot, ctx) -> bool:
        b = game.state.battle
        if b is None:
            return False
        if ctx.get("cause") == "battle_attack" and b.attack_spell is not None:
            return b.data.get("attack_total", 0) <= self.total
        if ctx.get("cause") == "battle_counter":
            return b.data.get("defense_total", 0) <= self.total
        return False


@dataclass(frozen=True)
class AlwaysImmune:
    """傷害免疫:不受任何傷害(M-051)。fn(game, player, slot, ctx) -> bool。"""

    def __call__(self, game, player, slot, ctx) -> bool:
        return True


@dataclass(frozen=True)
class ImmuneToAttackDamage:
    """傷害免疫:不受傷害值為 amount 的攻擊造成的傷害(以加成後的攻擊傷害判定)(M-053)。
    不限對手的攻擊:被 P-027 指定、替對手的魔書保護自己這方的攻擊時也適用。
    fn(game, player, slot, ctx) -> bool。"""
    amount: int

    def __call__(self, game, player, slot, ctx) -> bool:
        from ..engine import _attack_damage_amount
        b = game.state.battle
        if b is None or ctx.get("cause") != "battle_attack":
            return False
        return _attack_damage_amount(game, b) == self.amount


@dataclass(frozen=True)
class DamageBonusIfAttackTotalAtLeast:
    """攻方合計魔力達 threshold 以上時,此戰術傷害 +bonus(S-042)。簽名 fn(game, battle) -> int。"""
    threshold: int = 0
    bonus: int = 0

    def __call__(self, game, battle) -> int:
        return self.bonus if battle.data.get("attack_total", 0) >= self.threshold else 0


# ---------------------------------------------------------------- 第 3 賽季:限制、無效、傷害與負傷

class OpponentHealthyMamodo:
    """對手場上健康的魔物(M-059)。選項值為 slot UID。"""

    def options(self, game, ctx) -> list[dict]:
        opp = 1 - ctx["player"]
        return [slot_option(opp, s) for s in selectable_opponent_slots(game, ctx["player"]) if not s.injured]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        slot = game.state.slot_by_uid(1 - ctx["player"], value if isinstance(value, int) else -1)
        if slot is None or slot.injured or slot not in selectable_opponent_slots(game, ctx["player"]):
            raise IllegalCommand("choose.invalid", "須選擇對手場上健康的魔物")


class OpponentMamodoCount:
    """計數規格:對手場上魔物的數量(Ex-044 的擲幣次數)。"""

    def value(self, game, ctx) -> int:
        return len(selectable_opponent_slots(game, ctx["player"]))          # Ex-044「相手の魔物1体を選ぶ…すべてについて」


@dataclass(frozen=True)
class OpponentUsedAttrLastTurn:
    """直前的回合(上一個回合)對手宣告過 attr 屬性的戰術(Ex-043)。"""
    attr: str

    def test(self, game, ctx) -> bool:
        st = game.state
        return self.attr in st.players[1 - ctx["player"]].spell_attrs_by_turn.get(st.turn_no - 1, set())


@dataclass(frozen=True)
class OpponentIsAttacking:
    """目前的戰鬥中對手是攻方且攻擊沒有被無效;spell_only 時限以戰術攻擊(M-057 / Ex-031),non_spell 時限戰術以外。
    不要求使用效果的魔物在戰鬥中(同 M-043)。簽名同 activated 的 condition。"""
    spell_only: bool = False
    non_spell: bool = False   # 只限戰術以外的攻擊(Ex-075「術以外による攻撃」:魔物效果攻擊、場上卡的攻擊)

    def __call__(self, game, player, slot=None) -> bool:
        b = game.state.battle
        return (b is not None and b.attacker == 1 - player and not b.attack_negated
                and (not self.spell_only or b.attack_spell is not None)
                and (not self.non_spell or b.attack_spell is None))


def battle_phase_first(game, player) -> bool:
    """自己的戰鬥階段中,雙方都還沒有任何行動(PR-005「自分のバトルフェイズの一番最初に使う」)。"""
    st = game.state
    return st.turn_player == player and st.battle is None and not st.battle_phase_acted


@dataclass(frozen=True)
class AttackWithOwnBookDamageSpell:
    """攻擊時待命的條件:以這隻魔物(名稱,card-effects「『〇〇の術』的判定」)的「相手の魔本にダメージ」效果的
    戰術攻擊,且對手場上有魔物(M-055)。簽名 fn(game, standby, attack)。"""

    def __call__(self, game, sb, a) -> bool:
        from ..engine import damages_opponent_book
        spell = a.started.get("spell")
        return (a.spell_of(sb.data.get("self_mamodo"))
                and damages_opponent_book(game.db[spell])
                and bool(game.state.players[1 - sb.owner].slots))


@dataclass(frozen=True)
class AttackByFamily:
    """攻擊時待命的條件:以「mamodo」の術(card-effects「『〇〇の術』的判定」)或 mamodo 的魔物效果攻擊(P-043)。
    簽名 fn(game, standby, attack)。"""
    mamodo: str

    def __call__(self, game, sb, a) -> bool:
        return a.by(self.mamodo)


@dataclass(frozen=True)
class BoundOpponentSlotOnField:
    """選項規格:ctx[name] 綁定的對手魔物仍在場時有一個選項(P-043「かばう」的限制需要那一隻在場)。"""
    name: str = "target"

    def options(self, game, ctx) -> list:
        uid = ctx.get(self.name)
        slot = game.state.slot_by_uid(1 - ctx["player"], uid) if isinstance(uid, int) else None
        return [uid] if slot is not None else []


def opponent_has_two_or_more_mamodo(game, player) -> bool:
    """事件卡的使用條件:對手場上有 2 隻以上魔物(Ex-024)。"""
    return len(game.state.players[1 - player].slots) >= 2


@dataclass(frozen=True)
class ForceProtectWith(Effect):
    """本回合對手的魔書或魔物受傷害時,能保護就必須以 target 綁定的對手魔物保護(Ex-047)。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="forced_protector", source=ctx["source"], owner=player,
                     duration=DUR_TURN, target_player=1 - player, target_slot=ctx[self.target.name])
        return True


@dataclass(frozen=True)
class LockOpponentMamodoPerHeads(Effect):
    """對手場上的魔物依場上順序對應 ctx["results"] 的各枚硬幣,正面者被封鎖魔物效果與戰術(Ex-044)。"""
    restricts: ClassVar[tuple[str, ...]] = ("spells", "mamodo_effects")
    duration: str = DUR_UNTIL_END_NEXT_TURN

    def run(self, rt, ctx, path):
        player = ctx["player"]
        slots = list(selectable_opponent_slots(rt.game, player))
        for slot, heads in zip(slots, ctx.get("results", [])):
            if heads:
                m = add_restriction(rt.game, rt.batch, source=ctx["source"], owner=player,
                                    target_player=1 - player, flag="mamodo_locked", duration=self.duration)
                m.target_slot = slot.uid
                m.data["mamodo"] = family(rt.game, slot)   # 戰術依名稱判定(同 LockChosenOpponentMamodo)
        return True


@dataclass(frozen=True)
class UseAllInChosenOrder(Effect):
    """「次の効果のすべてを、すきな順で使う」(PR-005):由使用者逐一選下一個要使用的效果,最後一個自動使用。

    entries 為 (value, label, requires, effect):requires 為選項規格時,沒有選項就省略該效果;effect 須同步完成。
    """
    entries: tuple = ()
    prompt: str = "pick_effect"
    bind: str = "used_effects"

    def children(self):
        return tuple(e[3] for e in self.entries)

    @property
    def may_suspend(self) -> bool:
        return True

    def _remaining(self, game, ctx) -> list[tuple]:
        done = ctx.get(self.bind, [])
        return [e for e in self.entries
                if e[0] not in done and (e[2] is None or e[2].options(game, ctx))]

    def _use(self, rt, ctx, path, value) -> None:
        idx = next(i for i, e in enumerate(self.entries) if e[0] == value)
        ctx[self.bind] = ctx.get(self.bind, []) + [value]
        self.entries[idx][3].run(rt, ctx, path + (idx,))

    def run(self, rt, ctx, path):
        while True:
            remaining = self._remaining(rt.game, ctx)
            if not remaining:
                return True
            if len(remaining) == 1:
                self._use(rt, ctx, path, remaining[0][0])
                continue
            options = [{"value": e[0], "label": e[1]} for e in remaining]
            rt.game.state.pending = PendingChoice(
                kind=self.prompt, player=ctx["player"], options=options, source=ctx["source"],
                data={CHOICE_KEY: rt.cont(ctx, path)})
            rt.game.emit(rt.batch, "choice_required", kind=self.prompt, player=ctx["player"], options=options)
            return False

    def resume(self, rt, ctx, value, path, floor):
        from ..engine import IllegalCommand
        if value not in [e[0] for e in self._remaining(rt.game, ctx)]:
            raise IllegalCommand("choose.invalid", "無效的效果選擇")
        self._use(rt, ctx, path, value)
        if self.run(rt, ctx, path):
            _ascend(rt, ctx, path, floor)


@dataclass(frozen=True)
class SetBothMp(Effect):
    """雙方 MP 都設為 value(Ex-048)。依玩家 0、1 分別判斷:高於 value 的一方是「MPをへらす」效果
    (對手的部分適用 MP 保護與「減少對手 MP」的紀錄),低於 value 的一方是「MPをふやす」效果
    (使用者自己的部分在戰鬥階段中適用 P-020)。lower_only:只把高於 value 的一方降到 value(M-102)。"""
    value: int = 0
    lower_only: bool = False

    def run(self, rt, ctx, path):
        from ..engine import gain_mp
        game, user = rt.game, ctx["player"]
        for p in (0, 1):
            diff = self.value - game.state.players[p].mp
            if diff > 0 and not self.lower_only:
                gain_mp(game, rt.batch, p, diff, ctx["source"], by=user)
            elif diff < 0 and p == user:
                reduce_mp(game, rt.batch, p, -diff, ctx["source"])
            elif diff < 0:
                reduce_opponent_mp(game, rt.batch, user, -diff, ctx["source"])
        return True


@dataclass(frozen=True)
class ScheduleBattleLock(Effect):
    """[待命] 本回合下一場戰鬥以「mamodo」の術或 mamodo 的魔物效果攻擊時,該場戰鬥中對手受 flags 的限制(P-042)。"""
    mamodo: str = ""
    flags: tuple = ()

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="battle_lock", source=ctx["source"], owner=ctx["player"],
                         data={"expires": "next_battle", "mamodo": self.mamodo, "flags": list(self.flags)})
        return True


@dataclass(frozen=True)
class ScheduleOnAttack(Effect):
    """[待命] 本回合下一場戰鬥攻擊時解決 reg.on_attack 登記的效果(M-055 / P-043);
    記下使用效果的魔物與 target 綁定的對象。"""
    target: str = ""

    def run(self, rt, ctx, path):
        st = rt.game.state
        target = ctx.get(self.target) if self.target else None
        slot = st.slot_by_uid(1 - ctx["player"], target) if isinstance(target, int) else None
        own = st.slot_by_uid(ctx["player"], ctx.get("self_slot", -1))
        schedule_standby(rt.game, rt.batch, kind="on_attack", source=ctx["source"], owner=ctx["player"],
                         data={"expires": "next_battle", "slot_uid": ctx.get("self_slot"), "target": target,
                               "self_mamodo": family(rt.game, own) if own is not None else None,
                               "target_mamodo": family(rt.game, slot) if slot is not None else None})
        return True


@dataclass(frozen=True)
class AnyAttack:
    """攻擊時待命(reg.on_attack)的條件:任何攻擊都算,戰術、魔物效果、場上卡的攻擊(S-153「相手が攻撃するとき」)。"""

    def __call__(self, game, standby, attack) -> bool:
        return True


@dataclass(frozen=True)
class ScheduleOnOpponentAttack(Effect):
    """[待命] 下一個回合(對手的回合)中,對手每次宣告攻擊時解決 reg.on_attack 登記的效果(S-153
    「次のターン中に、相手が攻撃するとき」)。持續到下一個回合結束,每場攻擊各解決一次(使用者 2026-11-28)。"""

    def run(self, rt, ctx, path):
        from ..engine import effect_lock
        schedule_standby(rt.game, rt.batch, kind="on_attack", source=ctx["source"], owner=ctx["player"],
                         data={"expires": "next_turn", "opponent_attack": True,
                               "turn_lock": effect_lock(rt.game, ctx["player"], "turn_book") or ""})   # M-116
        return True


@dataclass(frozen=True)
class ContinueAttackDeclaration(Effect):
    """攻擊時的待命效果結束:回到攻擊宣告的流程(下一個待命、宣告時效果)。由 tree.register_on_attack 加在樹尾。"""

    def run(self, rt, ctx, path):
        from ..engine import _attack_declare_continue
        if rt.game.state.battle is not None:
            _attack_declare_continue(rt.game, rt.batch)
        return True


@dataclass(frozen=True)
class RedirectAttackTo(Effect):
    """這次攻擊改為對 target 綁定的對手魔物造成傷害,不對魔書造成傷害(M-055)。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is None:
            return True
        slot = rt.game.state.slot_by_uid(1 - ctx["player"], ctx[self.target.name])
        if slot is None:
            return True
        battle.data["injure_instead"] = True
        battle.data["injure_target"] = slot.uid
        rt.game.emit(rt.batch, "attack_redirected", source=ctx["source"], player=ctx["player"],
                     slot=slot.uid, card=slot.top)
        return True


@dataclass(frozen=True)
class RestrictOpponentSlotThisBattle(Effect):
    """本場戰鬥中以 flag 限制 target 綁定的對手魔物(P-043)。by_name 時(「選んだ魔物の防御の術」)
    依選定時的名稱(ctx["target_mamodo"])判定,對象已離場仍有效;否則對象已離場時沒有效果。"""
    flag: str = ""
    target: Ref = Ref("target")
    by_name: bool = False

    def run(self, rt, ctx, path):
        from ..state import DUR_BATTLE
        player = ctx["player"]
        uid = ctx.get(self.target.name)
        if not self.by_name and rt.game.state.slot_by_uid(1 - player, uid if isinstance(uid, int) else -1) is None:
            return True
        m = add_restriction(rt.game, rt.batch, source=ctx["source"], owner=player,
                            target_player=1 - player, flag=self.flag, duration=DUR_BATTLE)
        m.target_slot = uid
        if self.by_name:
            m.data["mamodo"] = ctx.get("target_mamodo")
        return True


@dataclass(frozen=True)
class InjureChosenOpponentMamodo(Effect):
    """使 target 綁定的對手健康魔物負傷;不是傷害,不經傷害管線(不能保護、不看不受傷害)(M-059)。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        player = ctx["player"]
        slot = rt.game.state.slot_by_uid(1 - player, ctx[self.target.name])
        if slot is None or slot.injured:
            return True
        slot.injured = True
        rt.game.emit(rt.batch, "mamodo_injured", player=1 - player, slot=slot.uid, card=slot.top,
                     source=ctx["source"], reason="effect")
        return True


@dataclass(frozen=True)
class DamageChosenOpponentMamodo(Effect):
    """戰鬥外對 target 綁定的對手魔物造成 1 次傷害,走一般的保護流程(Ex-024)。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        from ..engine import _start_damage
        player = ctx["player"]
        uid = ctx[self.target.name]
        if rt.game.state.slot_by_uid(1 - player, uid) is None:
            return True
        _start_damage(rt.game, rt.batch, [{"kind": "slot", "player": 1 - player, "slot_uid": uid, "amount": 1}],
                      {"cause": "effect", "source": ctx["source"], "source_player": player, "amount": 1})
        return True


@dataclass(frozen=True)
class DamageOwnMamodoThen(Effect):
    """對自己 target 綁定的魔物造成 1 次傷害,走一般的保護流程;傷害流程結束後(不論是否受到傷害)
    續行之後的節點(E-053)。"""
    target: Ref = Ref("slot")

    @property
    def may_suspend(self) -> bool:
        return True

    def run(self, rt, ctx, path):
        from ..engine import _start_damage
        player = ctx["player"]
        uid = ctx[self.target.name]
        if rt.game.state.slot_by_uid(player, uid) is None:
            return True
        _start_damage(rt.game, rt.batch, [{"kind": "slot", "player": player, "slot_uid": uid, "amount": 1}],
                      {"cause": "effect", "source": ctx["source"], "source_player": player, "amount": 1,
                       "after": "effect_tree_resume", CONT_KEY: rt.cont(ctx, path)})
        return False   # 傷害流程結束時由 effect_tree_resume 續行(同步結束時已在其中續行)

    def resume(self, rt, ctx, value, path, floor):
        _ascend(rt, ctx, path, floor)


@dataclass(frozen=True)
class GuardBookAndNamedMamodo(Effect):
    """自己的魔書與 mamodo(「」名稱完全比對)不受傷害,到 duration 為止(PR-009)。"""
    mamodo: str = ""
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="named_immune", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=player, data={"mamodo": self.mamodo, "book": True})
        return True


@dataclass(frozen=True)
class RestrictOwnNamedSpells(Effect):
    """自己不能使用 mamodo 的戰術,到 duration 為止(PR-009;「術を使えない」)。"""
    restricts: ClassVar[tuple[str, ...]] = ("spells",)
    mamodo: str = ""
    duration: str = ""

    def run(self, rt, ctx, path):
        player = ctx["player"]
        m = add_restriction(rt.game, rt.batch, source=ctx["source"], owner=player,
                            target_player=player, flag="no_named_spells", duration=self.duration)
        m.data["mamodo"] = self.mamodo
        return True


@dataclass(frozen=True)
class ScheduleEndPhaseDiscardSlot(Effect):
    """[待命] 本回合結束階段棄掉自己 target 綁定的魔物(Ex-021);已離場時沒有效果。"""
    target: Ref = Ref("slot")

    def run(self, rt, ctx, path):
        player = ctx["player"]
        schedule_standby(rt.game, rt.batch, kind="end_phase_discard", source=ctx["source"], owner=player,
                         data={"slots": [[player, ctx[self.target.name]]], "count": 1})
        return True


@dataclass(frozen=True)
class ScheduleEndPhaseDiscardAllPartners(Effect):
    """[待命] 本回合結束階段棄掉雙方場上全部的搭檔(M-061;對手受 M-049 / M-066 保護的除外)。"""

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="end_phase_discard_partners", source=ctx["source"],
                         owner=ctx["player"])
        return True


# ---------------------------------------------------------------- 第 3 賽季:從魔書放出、翻對手魔書、從魔書棄掉

@dataclass(frozen=True)
class PlayableOnOwnOpenPages:
    """自己目前翻開的頁中可放出的魔物卡或搭檔卡(依一般放出的規則 `play_block`)(E-044)。選項值為頁碼。"""

    def options(self, game, ctx) -> list[dict]:
        from ..engine import deploy_from_book_blocked, play_block
        if deploy_from_book_blocked(game, ctx):   # M-120
            return []
        player = ctx["player"]
        ps = game.state.players[player]
        return [page_option(player, p, ps.card_at(p)) for p in ps.open_pages()
                if p not in ps.consumed_pages and play_block(game, player, ps.card_at(p)) is None]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇翻開頁中可放出的魔物或搭檔卡")


@dataclass(frozen=True)
class OwnPageIsPartner:
    """自己魔書 page 綁定那頁是搭檔卡(E-044 依選到的卡分支)。"""
    page: Ref = Ref("page")

    def test(self, game, ctx) -> bool:
        return game.db[game.state.players[ctx["player"]].card_at(ctx[self.page.name])].type == PARTNER


@dataclass(frozen=True)
class OwnMamodoToDiscardKeepingField:
    """自己場上可棄掉的魔物,棄掉後場上仍要有魔物(M-062,atwiki 卡頁 FAQ Q2):只剩這 1 隻時,
    魔書中要有可放出的魔物才列入。skip 時加「不棄掉」,只在之後能放出魔物時提供。選項值為 slot UID。"""

    def options(self, game, ctx) -> list[dict]:
        player = ctx["player"]
        slots = game.state.players[player].slots          # 選來棄掉:石版状態的也可以;場上判斷算全部
        can_deploy = bool(DeployableMamodoInOwnBook().options(game, ctx))
        out = [slot_option(player, s) for s in slots if len(slots) >= 2 or _deployable_after_discard(game, ctx, s)]
        if out and can_deploy:
            out.append({"value": None, "label": "skip"})
        return out

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇自己場上的魔物")


def _deployable_after_discard(game, ctx, slot) -> bool:
    """假設 slot 已棄掉,魔書中有可放出的魔物(M-062 棄掉唯一的魔物後必須放出)。"""
    ps = game.state.players[ctx["player"]]
    index = ps.slots.index(slot)
    ps.slots.remove(slot)
    try:
        return bool(DeployableMamodoInOwnBook().options(game, ctx))
    finally:
        ps.slots.insert(index, slot)


@dataclass(frozen=True)
class DeployableAfterDiscard:
    """M-062 的第二個效果:可放出的魔物;已棄掉魔物且場上仍有魔物時才可不放出。選項值為頁碼。"""
    discarded: Ref = Ref("discard")

    def options(self, game, ctx) -> list[dict]:
        opts = DeployableMamodoInOwnBook().options(game, ctx)
        if opts and ctx.get(self.discarded.name) is not None and game.state.players[ctx["player"]].slots:
            opts = opts + [{"value": None, "label": "skip"}]
        return opts

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇魔書中可放出的魔物卡")


def can_discard_or_deploy(game, player, slot) -> bool:
    """M-062 的使用條件:兩個效果至少能用一個。"""
    ctx = {"player": player, "self_slot": slot.uid}
    return bool(OwnMamodoToDiscardKeepingField().options(game, ctx)) or bool(
        DeployableMamodoInOwnBook().options(game, ctx))


@dataclass(frozen=True)
class OpponentBookAtLastPage:
    """對手的魔書翻到最後一頁(M-063)。"""

    def __call__(self, game, player, slot) -> bool:
        return game.state.players[1 - player].pos >= 32


@dataclass(frozen=True)
class OpponentOpenPagesHaveEvent:
    """對手目前翻開的頁中有事件卡(含已使用、仍在頁上的事件卡)(Ex-045)。"""

    def test(self, game, ctx) -> bool:
        from ..cards import EVENT
        opp = game.state.players[1 - ctx["player"]]
        return any(p not in opp.consumed_pages and game.db[opp.card_at(p)].type == EVENT
                   for p in opp.open_pages())


@dataclass(frozen=True)
class DiscardThisEventFromBook(Effect):
    """把正在使用的事件卡(ctx["page"])從自己魔書移到棄牌區,該頁變成空頁(PR-007)。"""

    def run(self, rt, ctx, path):
        discard_from_book(rt.game, rt.batch, ctx["player"], ctx["page"], ctx["source"])
        return True


# ---------------------------------------------------------------- 具有限制效果的卡(E-045)
# 由效果的實作推導,不手寫卡號清單:效果樹節點的限制旗標經 RESTRICTION_KINDS 換算,不用旗標的節點以類別屬性
# `restricts` 標示,登記表(P-031 的家族禁止)另外標示。與 engine.RESTRICTION_CATEGORIES(移除與無視的分類)
# 分開:依 atwiki E-045 卡頁 FAQ,「攻撃できない」(E-039)也算,但它不能被移除。
# 守門測試(tests/test_restriction_kinds.py)以效果文的限制字樣核對推導結果。

SPELLS, PROTECT, MAMODO_EFFECTS = "spells", "protect", "mamodo_effects"

# 限制旗標 → 「術を使えない」「かばうことができない」「魔物の効果を使えない」的種類
RESTRICTION_KINDS = {
    NO_SPELLS: {SPELLS},
    NO_ATTACK_SPELL: {SPELLS},           # P-014 / P-033「術で攻撃できない」(FAQ)
    NO_ATTACK: {SPELLS},                 # E-039「攻撃できない」(FAQ)
    NO_DEFENSE_SPELL_SLOT: {SPELLS},
    NO_NAMED_SPELLS: {SPELLS},
    NO_MAMODO_EFFECTS: {MAMODO_EFFECTS},
    NO_STONE_TABLET_EFFECTS: {MAMODO_EFFECTS},           # Ex-049
    MAMODO_EFFECTS_LOCKED: {MAMODO_EFFECTS},             # M-081
    MAMODO_LOCKED: {SPELLS, MAMODO_EFFECTS},
    NO_EFFECTS_AND_SPELLS: {SPELLS, MAMODO_EFFECTS},
    ONLY_MAMODO: {SPELLS, MAMODO_EFFECTS, PROTECT},
    PROTECT_ONLY: {PROTECT},
    NO_PROTECT_SLOT: {PROTECT},
    NO_PROTECT: {PROTECT},
}


def _node_kinds(node) -> set[str]:
    kinds = set(getattr(node, "restricts", ()))
    flags = [getattr(node, "flag", None), *getattr(node, "flags", ())]
    for flag in flags:
        kinds |= RESTRICTION_KINDS.get(flag, set())
    return kinds


def _walk(node):
    yield node
    for child in node.children():
        yield from _walk(child)


def restriction_kinds(number: str) -> frozenset[str]:
    """這張卡的效果具有的限制種類;空集合表示不具有限制效果。"""
    kinds: set[str] = set()
    for effect_id, root in EFFECTS.items():
        if effect_id.split(":", 1)[0] == number:
            for node in _walk(root):
                kinds |= _node_kinds(node)
    if number in reg.BLOCK_OPPONENT_FAMILY:
        kinds.add(MAMODO_EFFECTS)          # P-031:對手的該家族不能使用「魔物の効果」
    if number in reg.LOCK_AFTER_OWN_SPELL:
        kinds.add(MAMODO_EFFECTS)          # M-075:用了它的戰術後,自己下一回合不能用它的「魔物の効果」
    return frozenset(kinds)


def standby_raises_power(sb) -> bool:
    """效果樹的待命(Standby 節點排定)觸發時會解決提升魔力的節點(E-001;Ex-070「スタンバイ」している…)。"""
    cont = sb.data.get(CONT_KEY)
    if not cont or cont.get("effect_id") not in EFFECTS:
        return False
    node = node_at(EFFECTS[cont["effect_id"]], tuple(cont["path"]))
    return any(getattr(n, "raises_power", False) and getattr(n, "amount", 0) > 0 for n in _walk(node))


@dataclass(frozen=True)
class RemovePowerUps(Effect):
    """取除雙方持續或待命中、提升魔物 / 戰術 / 合計魔力的效果,整個效果取除(Ex-070)。"""

    def run(self, rt, ctx, path):
        from ..engine import remove_power_ups
        remove_power_ups(rt.game, rt.batch, ctx["player"])
        return True


# ================================================================ 直譯器

def node_at(root: Effect, path) -> Effect:
    node = root
    for i in path:
        kids = node.children()
        if not 0 <= i < len(kids):
            raise LookupError(f"效果樹路徑無效:{tuple(path)}")
        node = kids[i]
    return node


def _ascend(rt: Run, ctx: EffectContext, path: tuple, floor: int) -> None:
    """path 指向的節點已完成:上溯,解決各層 Sequence 中其後尚未執行的兄弟節點。"""
    root = EFFECTS[rt.effect_id]
    while len(path) > floor:
        parent_path, idx = path[:-1], path[-1]
        parent = node_at(root, parent_path)
        if isinstance(parent, Sequence):
            for j in range(idx + 1, len(parent.steps)):
                if not parent.steps[j].run(rt, ctx, parent_path + (j,)):
                    return
        elif isinstance(parent, RepeatWhile):   # body 的這一輪完成:繼續迴圈
            if not parent.run(rt, ctx, parent_path):
                return
        ctx = parent.leave(ctx)
        path = parent_path
    if floor == 0:              # 越過根節點:整棵樹完成(Standby 的脫離式子樹 floor > 0,不算)
        rt.completed.append(ctx)


def _finish_run(rt: Run) -> None:
    """效果樹完成時呼叫 ctx["done"] 指定的回呼(effect-tree「效果樹的完成回呼」);在效果編號還原後呼叫。"""
    if rt.completed:
        ctx = rt.completed[-1]
        resolver = reg.CHOICE_RESOLVERS.get(ctx.get("done") or "")
        if resolver:
            resolver(rt.game, rt.batch, None, ctx)


def _in_use(game, ctx: EffectContext, fn) -> None:
    """在 ctx 的效果編號下執行 fn(沒有時配發新的);結束後還原外層的編號(game-engine「效果編號」)。"""
    st = game.state
    if ctx.get(USE_KEY) is None:
        st.use_seq += 1
        ctx[USE_KEY] = st.use_seq
    outer, st.current_use = st.current_use, ctx[USE_KEY]
    try:
        fn()
    finally:
        st.current_use = outer


def run_effect(game, batch, effect_id: str, ctx: EffectContext, done: str | None = None) -> None:
    """從根節點開始解決一個效果。ctx 至少要有 player 與 source,其他入口鍵見 EffectContext。
    done:效果樹完成時要呼叫的回呼(reg.CHOICE_RESOLVERS 的鍵名,value 帶 None、data 帶完成時的 ctx);
    存進 ctx["done"],停下時隨續體保存。走到戰鬥出口節點(BattleExit)交給傷害流程時不算完成。"""
    rt = Run(game, batch, effect_id)
    ctx = dict(ctx)
    if done is not None:
        ctx["done"] = done

    def go():
        if EFFECTS[effect_id].run(rt, ctx, ()):
            rt.completed.append(ctx)
    _in_use(game, ctx, go)
    _finish_run(rt)


def resume(game, batch, value, data: dict) -> None:
    """依 data 中的續體從停點繼續。value:Choose 為玩家選擇、Coin 為擲幣結果、Standby 無用。"""
    via_choice = CHOICE_KEY in data
    cont = data[CHOICE_KEY] if via_choice else data[CONT_KEY]
    rt = Run(game, batch, cont["effect_id"])
    path = tuple(cont["path"])
    node = node_at(EFFECTS[cont["effect_id"]], path)
    handler = node.resume_choice if via_choice else node.resume
    ctx = dict(cont["ctx"])
    _in_use(game, ctx, lambda: handler(rt, ctx, value, path, cont["floor"]))
    _finish_run(rt)


@reg.choice_resolver("effect_tree_resume")
def _effect_tree_resume(game, batch, value, data):
    holder = _INFLIGHT.get(data.get(TOKEN_KEY))
    if holder is not None:      # Coin.run 尚在執行中(同步 callback):只回填結果,由 Coin.run 就地續行
        holder["results"] = value
        return
    resume(game, batch, value, data)


# ================================================================ 註冊

# 可以使用戰鬥出口節點(BattleExit)的 rider 掛鉤:勝負後處理的佇列中由效果樹處理傷害的步驟
BATTLE_EXIT_HOOKS = ("on_win", "on_counter", "on_lose")


def contains_battle_exit(root: Effect) -> bool:
    return isinstance(root, BattleExit) or any(contains_battle_exit(c) for c in root.children())


def validate_tree(root: Effect, hook: str | None = None) -> None:
    """註冊時檢查:節點的 prompt 不可與引擎 pending kind 相同;Standby.then 不可含會停下的節點;
    戰鬥出口節點只能用在 BATTLE_EXIT_HOOKS(hook 為 rider 掛鉤名稱),而且後面不能再有節點
    (祖先 Sequence 中位於它之後的步驟、RepeatWhile 的迴圈都算,會被略過)。"""
    def walk(node: Effect, tail: bool):
        prompt = getattr(node, "prompt", None)
        if prompt is not None and (prompt in RESERVED_KINDS or prompt in reg.CHOICE_RESOLVERS):
            raise ValueError(f"{type(node).__name__}.prompt {prompt!r} 與既有 pending kind 相同")
        if isinstance(node, (Standby, NegateNextDamageThisBattle)) and node.then.may_suspend:
            raise ValueError("Standby.then 只能同步完成,不可包含 Choose / Coin")
        if isinstance(node, BattleExit):
            if hook not in BATTLE_EXIT_HOOKS:
                raise ValueError(f"戰鬥出口節點 {type(node).__name__} 只能用在 {', '.join(BATTLE_EXIT_HOOKS)}")
            if not tail:
                raise ValueError(f"戰鬥出口節點 {type(node).__name__} 後面不能再有節點")
        children = node.children()
        for i, c in enumerate(children):
            if isinstance(node, Sequence):
                walk(c, tail and i == len(children) - 1)
            elif isinstance(node, (RepeatWhile, Standby, NegateNextDamageThisBattle)):
                walk(c, False)        # 迴圈會再執行;待命的子樹不在勝負後的處理中
            else:
                walk(c, tail)
    walk(root, True)


def check_free(number: str, hook: str, legacy_taken: bool = False) -> None:
    if (number, hook) in TREE_HOOKS or legacy_taken:
        raise ValueError(f"{number} 的 {hook} 掛鉤已被註冊")


def _install(number: str, hook: str, tree: Effect, legacy_taken: bool = False) -> str:
    """先驗證樹與掛鉤未被佔用,通過後才寫入 TREE_HOOKS / EFFECTS(失敗時不留下部分狀態)。"""
    validate_tree(tree, hook.removeprefix("rider."))
    check_free(number, hook, legacy_taken)
    effect_id = f"{number}:{hook}"
    TREE_HOOKS.add((number, hook))
    EFFECTS[effect_id] = tree
    return effect_id


def register_event(number: str, tree: Effect):
    effect_id = _install(number, "event", tree, number in reg.EVENT)

    def handler(game, batch, player, page):
        run_effect(game, batch, effect_id, {"player": player, "page": page, "source": number})
    return handler


def register_spell_nonbattle(number: str, tree: Effect):
    effect_id = _install(number, "spell_nonbattle", tree, number in reg.SPELL_NONBATTLE)

    def handler(game, batch, player, user_slot=None):   # user_slot:使用這張戰術的魔物(S-136;S-140 可為 None)
        run_effect(game, batch, effect_id, {"player": player, "source": number, "user_slot": user_slot})
    return handler


def register_mp_gain_replacement(number: str, tree: Effect) -> str:
    """MP 增加的替代(reg.mp_gain_replacement);ctx:player=持有者、recipient=原本的接受者、amount。"""
    return _install(number, "mp_gain_replacement", tree)


def register_end_phase_tree(number: str, tree: Effect) -> str:
    """結束階段解決的效果樹(reg.end_phase_tree,M-092):樹尾接上 ContinueEndPhase,回到結束階段的流程。"""
    return _install(number, "end_phase_tree", Sequence(steps=(tree, ContinueEndPhase())))


def register_on_attack(number: str, tree: Effect) -> str:
    """攻擊時解決的待命效果(reg.on_attack):樹尾接上 ContinueAttackDeclaration,回到攻擊宣告流程。"""
    return _install(number, "on_attack", Sequence(steps=(tree, ContinueAttackDeclaration())))


def register_slot_hook(number: str, hook: str, tree: Effect, legacy_taken: bool = False):
    """魔物 / 搭檔卡的效果掛鉤(activated / on_play / on_discard / start_phase)。
    handler 簽名 fn(game, batch, player, slot);ctx["self_slot"] 為該卡所在魔物的 UID。
    E-010 借用的搭檔效果不在自己場上,slot 為 None(self_slot 為 None;搭檔效果都不使用它)。"""
    effect_id = _install(number, hook, tree, legacy_taken)

    def handler(game, batch, player, slot):
        run_effect(game, batch, effect_id, {"player": player, "source": number,
                                            "self_slot": slot.uid if slot is not None else None})
    return handler


def trigger_context(number: str, owner: int, slot, ev: dict) -> EffectContext:
    """事件型觸發器的 ctx:player 為該卡的持有者、self_slot 為該卡所在的魔物、event 為觸發事件。
    誘發條件(Trigger.when)與效果樹用同一份。"""
    return {"player": owner, "source": number, "self_slot": slot.uid, "event": dict(ev)}


def register_trigger(number: str, event_type: str, tree: Effect, legacy_taken: bool = False):
    """[IN PLAY] 事件型觸發器。handler 簽名 fn(game, batch, owner, slot, ev);ctx 見 trigger_context。"""
    effect_id = _install(number, f"trigger.{event_type}", tree, legacy_taken)

    def handler(game, batch, owner, slot, ev):
        run_effect(game, batch, effect_id, trigger_context(number, owner, slot, ev))
    return handler


def rider_hook(number: str, hook: str, tree: Effect):
    """hook 為 RIDER_TREE_HOOKS 之一。呼叫前須已由 spell_rider 確認該卡尚未註冊 rider。

    各掛鉤沿用引擎原本的呼叫簽名,多出來的參數寫進 ctx:
    on_declare(player, side) → ctx["side"];on_defense_damaged(defender, amount) → ctx["amount"]。
    """
    if hook not in RIDER_TREE_HOOKS:
        raise ValueError(f"rider 掛鉤 {hook!r} 不支援效果樹")
    effect_id = _install(number, f"rider.{hook}", tree)
    if hook == "on_declare":
        def on_declare(game, batch, player, side):
            run_effect(game, batch, effect_id, {"player": player, "side": side, "source": number})
        return on_declare
    if hook == "on_defense_damaged":
        def on_defense_damaged(game, batch, defender, amount, done=None):
            run_effect(game, batch, effect_id,
                       {"player": defender, "amount": amount, "source": number}, done=done)
        return on_defense_damaged

    # on_damage / on_win / on_counter / on_lose / on_protected / on_effects_end;
    # done:勝負後處理的佇列中,效果樹完成時通知引擎(game-engine「勝負後處理的佇列」)
    def handler(game, batch, player, done=None):
        run_effect(game, batch, effect_id, {"player": player, "source": number}, done=done)
    return handler


# ================================================================ 石版状態(stone-tablet-state;game-engine「石版状態」)

@dataclass(frozen=True)
class OpponentStoneTabletMamodo:
    """對手場上可被選擇的石版魔物(Ex-097;已是石版状態的依一般選擇規則不能選)。選項值為 slot UID。"""

    def options(self, game, ctx) -> list[dict]:
        from ..engine import is_stone_tablet
        player = ctx["player"]
        return [slot_option(1 - player, s) for s in selectable_opponent_slots(game, player)
                if is_stone_tablet(game, s)]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇對手場上的石版魔物")


@dataclass(frozen=True)
class OwnPetrifiedMamodo:
    """自己場上石版状態的魔物(E-060「自分の『石版状態』の魔物すべて」:指定石版状態,不經一般選擇規則)。"""

    def options(self, game, ctx) -> list[dict]:
        player = ctx["player"]
        return [slot_option(player, s) for s in game.state.players[player].slots if s.petrified]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇自己石版状態的魔物")


@dataclass(frozen=True)
class PetrifyChosenOpponentMamodo(Effect):
    """讓綁定(target)的對手魔物進入石版状態(Ex-097);對象已離場時沒有效果。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        from .primitives import petrify_slot
        opp = 1 - ctx["player"]
        slot = rt.game.state.slot_by_uid(opp, ctx.get(self.target.name))
        if slot is not None:
            petrify_slot(rt.game, rt.batch, opp, slot, ctx["source"])
        return True


@dataclass(frozen=True)
class PetrifyRememberedOpponentMamodo(Effect):
    """讓宣告時記下(battle.data[key])的對手魔物進入石版状態(S-179 攻擊獲勝時);對象已離場時沒有效果。"""
    key: str = "stone_target"

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        uid = battle.data.get(self.key) if battle is not None else None
        if uid is None:
            return True
        return PetrifyChosenOpponentMamodo(target=Ref("_remembered")).run(rt, {**ctx, "_remembered": uid}, path)


@dataclass(frozen=True)
class UnpetrifyAllOwnMamodo(Effect):
    """自己場上石版状態的魔物全部回到健康状態(E-060)。"""

    def run(self, rt, ctx, path):
        from .primitives import unpetrify_slot
        player = ctx["player"]
        for slot in [s for s in rt.game.state.players[player].slots if s.petrified]:
            unpetrify_slot(rt.game, rt.batch, player, slot, ctx["source"])
        return True


def deploy_any_number(spec, *, bind: str = "deploy", times: int = 3):
    """「何枚でも選び、場に出す」:每次選 1 張放出或選「不再放出」(OrSkip),最多 times 次(場上上限 3 體)。"""
    effect = Nothing()
    for i in reversed(range(times)):
        name = f"{bind}_{i}"
        effect = Choose(
            OrSkip(spec), bind=name, prompt="pick_mamodo_in_own_book",
            then=When(Bound(name, None), then=Nothing(), otherwise=Sequence(steps=(
                DeployMamodoFromBook(page=Ref(name)), effect))),
            auto_single=False)
    return effect


def by_choice(name: str, branches: tuple) -> Effect:
    """依 ctx[name] 的選擇執行對應的效果:branches 為 ((值, 效果), ...);沒有符合的值時不做事(「片方または両方」的分支)。"""
    effect: Effect = Nothing()
    for value, then in reversed(branches):
        effect = When(Bound(name, value), then=then, otherwise=effect)
    return effect


# ---------------------------------------------------------------- 第 5 賽季戰術第 1 批(season5-spells-basic)

@dataclass(frozen=True)
class Recall(Effect):
    """把本場戰鬥宣告時記下的 battle.data[key] 綁到 ctx[bind] 再解決 then;沒有記錄(或已不在戰鬥中)時不解決
    (S-177:宣告時選的對手魔物,獲勝時才鎖定)。"""
    key: str = ""
    bind: str = "choice"
    then: Effect = field(default_factory=Nothing)

    def children(self):
        return (self.then,)

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        value = battle.data.get(self.key) if battle is not None else None
        if value is None:
            return True
        ctx[self.bind] = value
        return self.then.run(rt, ctx, path + (0,))


@dataclass(frozen=True)
class ZeroOpponentAttrSpellPowerInBattle(Effect):
    """「このバトル中、相手が使う『attr』属性の術の魔力は0になる」(S-169):本場戰鬥中對手屬性相符的戰術,
    戰術的魔力(含加在戰術上的加成)歸 0,由 engine.side_breakdown 計算;這張戰術(ctx["side"])被無效時不適用。"""
    attr: str = ""

    def run(self, rt, ctx, path):
        battle = rt.game.state.battle
        if battle is not None:
            battle.data.setdefault("attr_spell_power_zero", []).append(
                {"player": 1 - ctx["player"], "attr": self.attr, "source": ctx["source"], "side": ctx.get("side")})
        return True


@dataclass(frozen=True)
class NegateOpponentAttacksUpTo(Effect):
    """「相手の合計魔力 threshold 以下の攻撃は無効になる」(Ex-086):對手的攻擊在魔力勝負時合計魔力不超過
    threshold 就無效,至 duration(engine._resolve_showdown 判斷;戰術與魔物效果的攻擊都算)。"""
    threshold: int = 0
    duration: str = DUR_TURN

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="negate_attack_upto", source=ctx["source"], owner=player,
                     duration=self.duration, target_player=1 - player, amount=self.threshold,
                     data={"value": self.threshold})
        return True


@dataclass(frozen=True)
class NamedSpellsCostZeroThisTurn(Effect):
    """本回合自己名稱為 names(完全相符)的戰術「コストは0になる」:最終費用為 0(S-159;不是「本来のコスト」)。"""
    names: tuple = ()

    def run(self, rt, ctx, path):
        player = ctx["player"]
        add_modifier(rt.game, rt.batch, kind="spell_cost_zero_named", source=ctx["source"], owner=player,
                     duration=DUR_TURN, target_player=player,
                     data={"names": list(self.names)})
        return True


@dataclass(frozen=True)
class DamageByAttackTotalTiers:
    """「この術のダメージは、自分の攻撃の合計魔力が…のとき n になる」(S-174):tiers 為 ((下限, 傷害), ...) 由小到大,
    取合計魔力達到的最後一段;印刷傷害為空,以此為傷害。簽名 fn(game, battle) -> int(SpellRider.damage_bonus)。"""
    tiers: tuple = ()

    def __call__(self, game, battle) -> int:
        total = battle.data.get("attack_total", 0)
        return next((damage for floor, damage in reversed(self.tiers) if total >= floor), 0)


# ---------------------------------------------------------------- 第 5 賽季的 MJ12(season5-mj12)

@dataclass(frozen=True)
class BeginFieldAttack(Effect):
    """場上卡的效果攻擊在宣告時處理完成後開始戰鬥(MJ-007 擲出正面;game-engine「場上卡的效果攻擊」)。"""

    def run(self, rt, ctx, path):
        from ..engine import begin_field_attack
        begin_field_attack(rt.game, rt.batch, ctx["player"], ctx["field_uid"])
        return True


@dataclass(frozen=True)
class FieldAttackFailed(Effect):
    """場上卡的效果攻擊的條件不成立:不攻擊、不開始戰鬥(MJ-007 擲出反面)。費用與使用次數已在戰鬥開始時計入。"""

    def run(self, rt, ctx, path):
        from ..engine import field_attack_failed
        field_attack_failed(rt.game, rt.batch, ctx["player"], ctx["source"])
        return True


@dataclass(frozen=True)
class AttrSpellPowerBonus:
    """常駐的戰術魔力加成:自己屬性為 attr 的戰術 +amount(MJ-008 / 010 / 011)。簽名 fn(game, player, spell_card) -> int。"""
    attr: str = ""
    amount: int = 0

    def __call__(self, game, player, card) -> int:
        return self.amount if card.attr_name == self.attr else 0


@dataclass(frozen=True)
class DiscardAllMj12(Effect):
    """雙方場上(獨立卡區)的 MJ12 全部棄掉(MJ-009)。"""

    def run(self, rt, ctx, path):
        from ..cards import MJ12
        from ..engine import discard_field_card
        game = rt.game
        for p in (ctx["player"], 1 - ctx["player"]):
            for fc in [f for f in game.state.players[p].field_cards if game.db[f.card].type == MJ12]:
                discard_field_card(game, rt.batch, p, fc, reason=ctx["source"])
        return True


@dataclass(frozen=True)
class Mj12PagesInOwnBook:
    """自己魔書中可放出的 MJ12(任意頁;Ex-060 作用中只有翻開的頁;同名在自己場上限 1 張)(MJ-012)。選項值為頁碼。
    discarded:以費用棄掉的這張卡(「このカードを捨て札にする→」)視為已不在場上,使用條件依支付後的場面判斷(比照 P-036)。"""
    discarded: str = ""

    def options(self, game, ctx) -> list[dict]:
        from ..cards import MJ12
        from ..engine import deploy_from_book_blocked, own_book_pages
        if deploy_from_book_blocked(game, ctx):   # M-120
            return []
        player = ctx["player"]
        ps = game.state.players[player]
        on_field = {game.db[f.card].name_ja for f in ps.field_cards if f.card != self.discarded}
        return [page_option(player, p, ps.card_at(p)) for p in own_book_pages(game, player)
                if game.db[ps.card_at(p)].type == MJ12 and game.db[ps.card_at(p)].name_ja not in on_field]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇魔書中可放出的 MJ12 卡")


@dataclass(frozen=True)
class DeployMj12FromBook(Effect):
    """把自己魔書 page 綁定的 MJ12 放到獨立卡區(MJ-012)。"""
    page: Ref = Ref("page")

    def run(self, rt, ctx, path):
        from ..state import FieldCard
        game = rt.game
        player = ctx["player"]
        page = ctx[self.page.name]
        ps = game.state.players[player]
        number = ps.card_at(page)
        ps.consumed_pages.add(page)
        fc = FieldCard(uid=game.state.next_uid(), card=number)
        ps.field_cards.append(fc)
        game.emit(rt.batch, "card_played", player=player, card=number, zone="field", field_uid=fc.uid)
        return True


@dataclass(frozen=True)
class ScheduleMj12Assault(Effect):
    """[待命] 使用時起算的下一個對手回合的結束階段,自己場上有 count 張以上 MJ12 時對手魔書翻 leaves 張(P-054)。
    自己的回合使用 → 下一回合;對手的回合使用 → 再下一個對手回合(game-engine「指定回合的結束階段待命」)。"""
    count: int = 12
    leaves: int = 12

    def run(self, rt, ctx, path):
        st = rt.game.state
        player = ctx["player"]
        turn = st.turn_no + (1 if st.turn_player == player else 2)
        schedule_standby(rt.game, rt.batch, kind="end_phase_mj12_assault", source=ctx["source"], owner=player,
                         data={"end_turn": turn, "expires": "end_turn", "count": self.count, "leaves": self.leaves})
        return True


# ================================================================ 第 5 賽季事件卡(season5-events)

@dataclass(frozen=True)
class OpponentMamodoWithoutPartner:
    """可選的對手魔物中沒有裝搭檔的(E-055)。選項值為 slot UID。"""

    def options(self, game, ctx) -> list[dict]:
        opp = 1 - ctx["player"]
        return [slot_option(opp, s) for s in selectable_opponent_slots(game, ctx["player"]) if not s.partners]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇對手沒有搭檔的魔物")


@dataclass(frozen=True)
class OpponentStackedMamodo:
    """可選的對手魔物中疊了 2 張以上卡的(E-057「2枚以上のカードが重なった魔物」;搭檔不算)。"""

    def options(self, game, ctx) -> list[dict]:
        opp = 1 - ctx["player"]
        return [slot_option(opp, s) for s in selectable_opponent_slots(game, ctx["player"]) if len(s.stack) >= 2]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇對手疊了 2 張以上的魔物")


@dataclass(frozen=True)
class DiscardUpperCards(Effect):
    """把 target 綁定的對手魔物最下面以外的卡由上而下逐張棄掉(E-057);搭檔與負傷等狀態留著。"""
    target: Ref = Ref("choice")

    def run(self, rt, ctx, path):
        from ..engine import _detach_top
        opp = 1 - ctx["player"]
        slot = rt.game.state.slot_by_uid(opp, ctx[self.target.name])
        while slot is not None and len(slot.stack) >= 2 and slot in rt.game.state.players[opp].slots:
            _detach_top(rt.game, rt.batch, opp, slot, reason=ctx["source"])
        return True


@dataclass(frozen=True)
class NoTailsYet:
    """E-058「ウラが出るまで投げ続ける」:還沒擲出反面(TallyCoin 記在 ctx)。"""

    def test(self, game, ctx) -> bool:
        return not ctx.get("tails_seen")


@dataclass(frozen=True)
class TallyCoin(Effect):
    """把這次擲幣(ctx["results"])累計到 ctx["heads_total"],擲出反面時記下 tails_seen(E-058)。"""

    def run(self, rt, ctx, path):
        results = ctx.get("results", [])
        ctx["heads_total"] = ctx.get("heads_total", 0) + sum(results)
        if not all(results):
            ctx["tails_seen"] = True
        return True


@dataclass(frozen=True)
class TalliedHeadsAtLeast:
    count: int = 1

    def test(self, game, ctx) -> bool:
        return ctx.get("heads_total", 0) >= self.count


@dataclass(frozen=True)
class GainMpPerTalliedHeads(Effect):
    """依累計的正面數為自己增加 MP(E-058:每正面 +2)。"""
    per_head: int = 0

    def run(self, rt, ctx, path):
        from ..engine import gain_mp
        gain_mp(rt.game, rt.batch, ctx["player"], ctx.get("heads_total", 0) * self.per_head, ctx["source"],
                by=ctx["player"])
        return True


@dataclass(frozen=True)
class GiveMpThenScheduleReturn(Effect):
    """E-059:自己 MP 減 give、對手 MP 增加同數;兩者都實際發生時(「そうしたなら」,使用者確認)排定下一回合
    結束階段的待命 end_phase_present(engine._resolve_end_phase_effect:對手 MP take 以上且能被減少時
    對手 -take、自己 +take,否則翻對手魔書 leaves 張)。"""
    give: int = 1
    take: int = 3
    leaves: int = 1

    def run(self, rt, ctx, path):
        from ..engine import gain_mp
        game, player = rt.game, ctx["player"]
        st = game.state
        reduced = reduce_mp(game, rt.batch, player, self.give, ctx["source"])
        before = st.players[1 - player].mp
        gain_mp(game, rt.batch, 1 - player, reduced, ctx["source"], by=player)
        if reduced == self.give and st.players[1 - player].mp - before == self.give:
            schedule_standby(game, rt.batch, kind="end_phase_present", source=ctx["source"], owner=player,
                             data={"end_turn": st.turn_no + 1, "expires": "end_turn", "take": self.take,
                                   "leaves": self.leaves})
        return True


@dataclass(frozen=True)
class AnyInjuredMamodo:
    """雙方場上的負傷魔物(Ex-093);只用來判斷有沒有。"""

    def options(self, game, ctx) -> list[dict]:
        return [slot_option(p, s) for p in (0, 1) for s in game.state.players[p].slots if s.injured]


@dataclass(frozen=True)
class HealAllMamodoBothSides(Effect):
    """雙方「負傷状態」的魔物全部回到健康(Ex-093)。"""

    def run(self, rt, ctx, path):
        for p in (ctx["player"], 1 - ctx["player"]):
            for s in list(rt.game.state.players[p].slots):
                if s.injured:
                    heal_slot(rt.game, rt.batch, p, s, ctx["source"])
        return True


@dataclass(frozen=True)
class MamodoDiscardedThisTurn:
    """自己棄牌區中本回合進入、可放出的魔物卡(Ex-094)。同卡號有多張時,只有本回合進入的張數(從後面數)可選。
    放出規則同 E-012:W 魔物要有底(場上已滿也可以,底會被棄掉);其他魔物場上未滿、要疊放的卡需要對象、
    不與場上同名;M-085、Ex-053 照常。選項值為棄牌區索引。"""

    @staticmethod
    def _targets(game, player) -> list[dict]:
        from ..cards import MAMODO
        from ..engine import (MAX_FIELD_MAMODO, deploy_requirement_unmet, discard_return_blocked,
                              name_deploy_blocked, same_name_in_play, w_place_block)
        ps = game.state.players[player]
        if discard_return_blocked(game, player):
            return []
        full = len(ps.slots) >= MAX_FIELD_MAMODO
        quota = {}
        for n in ps.discarded_this_turn:
            quota[n] = quota.get(n, 0) + 1
        out = []
        for i in range(len(ps.discard) - 1, -1, -1):
            number = ps.discard[i]
            if not quota.get(number):
                continue
            quota[number] -= 1
            card = game.db[number]
            if card.type != MAMODO or name_deploy_blocked(game, player, card):
                continue
            if card.w_names:                             # W 魔物:要有底(fix-ex094-w-mamodo)
                if w_place_block(game, player, card) is None:
                    out.append(discard_option(player, i, number))
                continue
            if full or deploy_requirement_unmet(game, player, number):   # M-126
                continue
            if number in reg.STACK_ON:
                if stack_base(game, player, number) is None:
                    continue
            elif same_name_in_play(game, player, card):
                continue
            out.append(discard_option(player, i, number))
        return sorted(out, key=lambda o: o["value"])

    def options(self, game, ctx) -> list[dict]:
        return self._targets(game, ctx["player"])

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇本回合進入棄牌區、可放出的魔物卡")

    def __call__(self, game, player, slot=None) -> bool:
        return bool(self._targets(game, player))


@dataclass(frozen=True)
class OwnDiscardMamodoNamed:
    """自己棄牌區中名稱為 name(完全相符)、可放出的魔物卡(M-092「自分の捨て札の『キャンチョメ』」)。
    放出規則同 Ex-094:場上未滿、要疊放的卡需要對象、不與場上同名;M-085、Ex-053 照常。選項值為棄牌區索引。"""
    name: str = ""

    def options(self, game, ctx) -> list[dict]:
        from ..cards import MAMODO
        from ..engine import (MAX_FIELD_MAMODO, deploy_requirement_unmet, discard_return_blocked,
                              name_deploy_blocked, same_name_in_play)
        player = ctx["player"]
        ps = game.state.players[player]
        if discard_return_blocked(game, player) or len(ps.slots) >= MAX_FIELD_MAMODO:
            return []
        out = []
        for i, number in enumerate(ps.discard):
            card = game.db[number]
            if card.type != MAMODO or card.name_ja != self.name or name_deploy_blocked(game, player, card):
                continue
            if deploy_requirement_unmet(game, player, number):   # M-126
                continue
            if number in reg.STACK_ON:
                if stack_base(game, player, number) is None:
                    continue
            elif same_name_in_play(game, player, card):
                continue
            out.append(discard_option(player, i, number))
        return out

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇棄牌區中可放出的魔物卡")


@dataclass(frozen=True)
class ScheduleEndPhaseTree(Effect):
    """[待命] 本回合的結束階段解決這張卡以 reg.end_phase_tree 登記的效果樹(M-092)。"""

    def run(self, rt, ctx, path):
        schedule_standby(rt.game, rt.batch, kind="end_phase_tree", source=ctx["source"], owner=ctx["player"],
                         data={"effect_id": f"{ctx['source']}:end_phase_tree"})
        return True


@dataclass(frozen=True)
class ContinueEndPhase(Effect):
    """結束階段的效果樹結束:回到結束階段,解決下一個效果。由 tree.register_end_phase_tree 加在樹尾。"""

    def run(self, rt, ctx, path):
        from ..engine import _resolve_end_phase_effects
        _resolve_end_phase_effects(rt.game, rt.batch)
        return True


@dataclass(frozen=True)
class DeployMamodoFromDiscard(Effect):
    """把自己棄牌區 index 綁定的魔物卡放到場上;要疊放的卡疊到對象上(Ex-094)。"""
    index: Ref = Ref("card")
    place_w: Effect = PLACE_W

    def children(self):
        return (self.place_w,)

    def run(self, rt, ctx, path):
        from ..state import MamodoSlot, place_slot
        game, player = rt.game, ctx["player"]
        ps = game.state.players[player]
        idx = ctx[self.index.name]
        if not 0 <= idx < len(ps.discard):
            return True
        number = ps.discard.pop(idx)
        if game.db[number].w_names:
            ctx["w_number"], ctx["w_event"] = number, {"from_discard": True}
            return self.place_w.run(rt, ctx, path + (0,))
        if number in reg.STACK_ON:
            stack_card(game, rt.batch, player, stack_base(game, player, number), number, from_discard=True)
            return True
        slot = MamodoSlot(uid=game.state.next_uid(), stack=[number])
        place_slot(ps.slots, slot)
        game.emit(rt.batch, "card_played", player=player, card=number, slot=slot.uid,
                  zone="mamodo", from_discard=True)
        run_on_play(game, rt.batch, player, slot, number)
        return True


def own_three_stone_tablets(game, player, slot=None) -> bool:
    """自己場上有 3 體以上石版魔物(Ex-095);石版状態的不算(game-engine「石版状態與魔物數量」)。"""
    return sum(1 for s in active_slots(game.state.players[player].slots) if game.db[s.top].stone_tablet) >= 3


@dataclass(frozen=True)
class OwnMpAmounts:
    """0 到自己目前 MP 的數(Ex-098「好きなだけ」)。"""

    def options(self, game, ctx) -> list[dict]:
        return [{"value": n, "label": "mp_amount", "amount": n} for n in range(game.state.players[ctx["player"]].mp + 1)]

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if not isinstance(value, int) or isinstance(value, bool) or value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇 0 到自己 MP 的數")


@dataclass(frozen=True)
class ReduceOwnThenOpponentMp(Effect):
    """自己 MP 減少 amount 綁定的數,對手 MP 減少實際減少的數(Ex-098);0 時沒有效果。"""
    amount: Ref = Ref("amount")

    def run(self, rt, ctx, path):
        actual = reduce_mp(rt.game, rt.batch, ctx["player"], ctx[self.amount.name], ctx["source"])
        if actual:
            reduce_opponent_mp(rt.game, rt.batch, ctx["player"], actual, ctx["source"])
        return True


@dataclass(frozen=True)
class GuardChosenPartnerThisGame(Effect):
    """PR-014:target 綁定的自己魔物身上那張搭檔,這場遊戲中不會被對手的效果棄掉(partner_guard,
    primitives.partner_discard_guarded 查詢;那張搭檔離場時由 discard_attached_partner 移除)。"""
    target: Ref = Ref("slot")

    def run(self, rt, ctx, path):
        from ..state import DUR_GAME
        slot, card = chosen_partner(rt.game, ctx["player"], ctx[self.target.name])
        if slot is None:
            return True
        add_modifier(rt.game, rt.batch, kind="partner_guard", source=ctx["source"], owner=ctx["player"],
                     duration=DUR_GAME, target_player=ctx["player"], target_slot=slot.uid,
                     data={"card": card})
        return True


@dataclass(frozen=True)
class SwappableOwnMamodo(ReturnableOwnMamodo):
    """PR-016 可放回魔書的自己魔物:同 S-146(空頁數不少於疊放張數);場上只有 1 隻時,牠放回後魔書中
    還要有可放出的其他魔物(不能自己讓場上變成 0 體,no-self-empty-field)。"""

    def _ok(self, game, player, slot) -> bool:
        if not super()._ok(game, player, slot):
            return False
        ps = game.state.players[player]
        if len(ps.slots) > 1:
            return True
        idx = ps.slots.index(slot)
        ps.slots.remove(slot)
        try:
            return bool(DeployableMamodoInOwnBook._targets(game, player))
        finally:
            ps.slots.insert(idx, slot)

    def __call__(self, game, player, slot=None) -> bool:
        return bool(self.options(game, {"player": player}))


# ================================================================ 第 5 賽季魔物 C1(season5-mamodo-c1)

@dataclass(frozen=True)
class OwnAttackOngoing:
    """目前的戰鬥是自己攻擊、且攻擊沒有被無效(M-096「このバトルの、自分の攻撃を無効にする」)。"""

    def __call__(self, game, player, slot=None) -> bool:
        b = game.state.battle
        return b is not None and b.attacker == player and not b.attack_negated


@dataclass(frozen=True)
class RefundAttackCost(Effect):
    """M-096「攻撃のコストとしてへらしていた自分のMPはもどってくる」:退回這場戰鬥攻擊時支付的 MP(含追加費用)。
    比照 E-052 的退費:不是 MP 增加(不受 P-044 擋、不算效果使 MP 增加)。"""

    def run(self, rt, ctx, path):
        from ..engine import refund_mp
        b = rt.game.state.battle
        if b is None or b.attacker != ctx["player"] or not b.attack_negated:
            return True
        usage = b.data.get("attack_usage") or {}
        mp = usage.get("mp", 0)
        if mp:
            usage["mp"] = 0
            refund_mp(rt.game, rt.batch, ctx["player"], mp)
        return True


def own_mp_reduced_by_opponent(game, player, slot=None) -> bool:
    """本回合自己的 MP 被對手的效果實際減少過(M-100「相手の効果で自分のMPがへらされていれば」)。"""
    return game.state.players[player].mp_reduced_by_opponent > 0


@dataclass(frozen=True)
class OwnBookDamageAtLeast:
    """本回合自己魔書實際受到的傷害合計 amount 以上(Ex-076)。"""
    amount: int = 3

    def __call__(self, game, player, slot=None) -> bool:
        return game.state.players[player].book_damage_this_turn >= self.amount


# ================================================================ 第 5 賽季魔物 C1 後半(season5-mamodo-c1b)

def opponent_field_card_count(game, player) -> int:
    """對手場上的卡的張數(M-087「相手の場のカード」):疊放的魔物整疊算 1 張(使用者 2026-11-29),搭檔與獨立卡區的卡各 1 張;
    石版状態的魔物不數(規則書「魔物の数を数えるときは、石版状態の魔物の数は数えません」),牠的搭檔照數。"""
    ps = game.state.players[1 - player]
    return (sum((0 if s.petrified else 1) + len(s.partners) for s in ps.slots)
            + len(ps.field_cards))


@dataclass(frozen=True)
class OpponentFieldCardsAtLeast:
    count: int = 6

    def __call__(self, game, player, slot=None) -> bool:
        return opponent_field_card_count(game, player) >= self.count


@dataclass(frozen=True)
class OpponentDiscardableFieldCards:
    """M-087 可選來棄掉的對手場上的卡:可被選的魔物(石版状態的除外)、搭檔(受「相手の効果では捨て札にならない」
    保護的除外)、獨立卡區的卡。選項值為 "{玩家}:{zone}:{uid}",附位置供前端在盤面點選。"""

    def options(self, game, ctx) -> list[dict]:
        player = ctx["player"]
        opp = 1 - player
        ps = game.state.players[opp]
        selectable = {s.uid for s in selectable_opponent_slots(game, player, discard=True)}
        out = []
        for s in ps.slots:
            if s.uid in selectable and not s.petrified:
                out.append({"value": f"{opp}:mamodo:{s.uid}", "card": s.top, "zone": "slot", "player": opp,
                            "slot": s.uid})
            for card in s.partner_cards:
                if not partner_discard_guarded(game, opp, s, card):
                    out.append({"value": field_partner_value(opp, s, card), "card": card, "zone": "slot",
                                "player": opp, "slot": s.uid})
        for fc in ps.field_cards:
            out.append({"value": f"{opp}:field:{fc.uid}", "card": fc.card, "zone": "field", "player": opp,
                        "uid": fc.uid})
        return out

    def validate(self, game, ctx, value) -> None:
        from ..engine import IllegalCommand
        if value not in {o["value"] for o in self.options(game, ctx)}:
            raise IllegalCommand("choose.invalid", "須選擇對手場上可棄掉的卡")


@dataclass(frozen=True)
class AddPowerToOpponentSide(Effect):
    """對手全部魔物魔力 +amount(負值為減),之後放出的也算(power_all;《見はり》)。
    與 AddPowerToAllOpponentMamodo(S-033,只給使用當時在場的魔物)不同。"""
    amount: int = 0
    duration: str = DUR_TURN

    def run(self, rt, ctx, path):
        add_modifier(rt.game, rt.batch, kind="power_all", source=ctx["source"], owner=ctx["player"],
                     duration=self.duration, target_player=1 - ctx["player"], amount=self.amount)
        return True


@dataclass(frozen=True)
class DamageOpponentMamodoWithPowerZero(Effect):
    """《見はり》「相手の、魔力0の魔物すべてを選び、その魔物にダメージをあたえる」:使用當下魔力 0、可被選的對手魔物
    各受 1 次傷害(可保護,多項時受方決定順序)。"""

    def run(self, rt, ctx, path):
        from ..engine import _start_damage, slot_power
        game, player = rt.game, ctx["player"]
        items = [{"kind": "slot", "player": 1 - player, "slot_uid": s.uid, "amount": 1}
                 for s in selectable_opponent_slots(game, player) if slot_power(game, 1 - player, s) == 0]
        if items:
            _start_damage(game, rt.batch, items, {"cause": "effect", "source": ctx["source"], "source_player": player,
                                                  "amount": 1})
        return True


# ================================================================ 「相手は〇〇効果を使えない」的效果類別(season6-mamodo-b)

def _always(game, player) -> bool:
    return True


def _restricted_part(node) -> tuple | None:
    """節點屬於哪一類效果(reg.EFFECT_CATEGORIES):(類別, 目前算不算 fn(game, player));不屬於時 None。
    新增會減對手 MP、翻對手魔書或回翻自己魔書的節點時要列在這裡(tests/test_season6_mamodo_b.py 會檢查)。
    E-059(GiveMpThenScheduleReturn)不算:效果文自己寫了 MP 不能減少時的處理,可以使用。"""
    if isinstance(node, ZeroBothPlayersMp):      # ※MPが1以上のとき
        return "reduce_mp", lambda game, player: game.state.players[1 - player].mp >= 1
    if isinstance(node, SetBothMp):              # ※MPが5以上のとき
        return "reduce_mp", lambda game, player: game.state.players[1 - player].mp > node.value
    if isinstance(node, (ReduceOpponentMp, ReduceOpponentMpUnlessReducedLastTurn, StealOpponentMp, ReduceOwnThenOpponentMp,
                         ReduceOpponentMpPerPageTurnedBack, ReduceOpponentMpByStartGain)):
        return "reduce_mp", _always
    if isinstance(node, (TurnOpponentPagesTurnedByOpponent, TurnOpponentPagesPerMamodoCardDiscarded,
                         ScheduleEndPhaseTurnOpponent, ScheduleMj12Assault, ScheduleThunderBookFlip)) \
            or (isinstance(node, TurnPagesForward) and node.target == "opponent"):
        return "turn_book", _always
    if isinstance(node, (TurnPagesBack, TurnOwnPagesBackOncePerTurn)):
        return "turn_back", _always
    return None


@functools.cache
def restricted_parts(effect_id: str) -> tuple:
    """效果樹含有的效果類別:((類別, 目前算不算 fn(game, player)), …)。「次の効果の1つを使う」的各項不算在內,
    由 EffectOptions 的條件(EffectUsable)逐項排除。"""
    out = []

    def walk(node):
        part = _restricted_part(node)
        if part is not None:
            out.append(part)
        if isinstance(node, Choose) and isinstance(node.target, EffectOptions):
            return
        for child in node.children():
            walk(child)

    root = EFFECTS.get(effect_id)
    if root is not None:
        walk(root)
    return tuple(out)
