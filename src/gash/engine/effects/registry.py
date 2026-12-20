"""卡片效果註冊表:引擎透過這些掛鉤呼叫各卡效果,各卡 handler 於 effects 子模組註冊。

香草戰術卡(效果僅「攻/防獲勝→對魔書傷害N」)完全由卡片資料驅動,不需註冊。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, NamedTuple

# fn(game, batch, player, slot) — 魔物/搭檔進場時
ON_PLAY: dict[str, Callable] = {}

# fn(game, batch, player, slot) — 該卡被棄掉時(M-009)
ON_DISCARD: dict[str, Callable] = {}
# 「このカードが捨て札になるとき、下の…を場に残す」的常駐效果(M-097):留下下層後執行的效果
KEEP_UNDER_ON_DISCARD: dict[str, Callable] = {}

# fn(game, player, slot) -> int — 常在魔力加成(此卡在場上)
STATIC_POWER: dict[str, Callable] = {}

# fn(game, batch, player, slot) — 回合玩家開始階段的常在效果(M-002)
START_PHASE: dict[str, Callable] = {}

# 結束階段觸發的常駐效果(PR-011):fn(game, batch, player, slot);與結束階段的待命一起由回合玩家定序。
# END_PHASE_WHEN:觸發條件(條件型,test(game, ctx));不成立時不列入結束階段的效果
END_PHASE: dict[str, Callable] = {}
END_PHASE_WHEN: dict[str, Any] = {}
# END_PHASE_BOTH_TURNS:「このターンのエンドフェイズに」也在對手回合適用的卡(Ex-082);其餘只在持有者的回合
END_PHASE_BOTH_TURNS: set[str] = set()

# 常駐的戰術魔力加成(PR-004):fn(game, player, spell_card) -> int
STATIC_SPELL_POWER: dict[str, Callable] = {}

# 常駐的合計魔力加成(Ex-036):fn(game, player, slot) -> int;slot 為該方戰鬥中的魔物
STATIC_TOTAL_POWER: dict[str, Callable] = {}


@dataclass
class Activated:
    """啟動型效果(場上卡)。mode: declare(宣告使用)/ mp(MP減少N)/ discard(將此卡棄掉)"""
    mode: str
    handler: Callable                     # fn(game, batch, player, slot)
    mp_cost: int = 0
    timing: str = "any"                   # any / battle / nonbattle
    own_turn: bool = False                # 只能在自己的回合使用(M-018)
    per_game: bool = False
    condition: Callable | None = None     # fn(game, player, slot) -> bool


ACTIVATED: dict[str, Activated] = {}

# 事件卡 handler: fn(game, batch, player, page)
EVENT: dict[str, Callable] = {}

# 事件卡使用前置條件: fn(game, player) -> bool(於支付費用前檢查)
EVENT_CONDITION: dict[str, Callable] = {}

# 非香草戰術卡的附加效果
@dataclass
class SpellRider:
    on_declare: Callable | None = None    # 宣告時(擲硬幣等) fn(game, batch, player, side)
    # 勝負後處理的佇列中執行的掛鉤(RESOLUTION_HOOKS)一律以效果樹登記,handler 為 fn(game, batch, player, done=None)
    on_win: Callable | None = None        # 攻擊方獲勝時;效果樹含 BattleExit 時由它處理傷害(on_win_handles_damage)
    on_damage: Callable | None = None     # 造成傷害後 fn(game, batch, player)
    counter: bool = False                 # 【反擊】防方獲勝時仍解決
    no_book_damage: bool = False          # 獲勝時不造成魔書傷害(改由 on_win 處理)
    damage_cap: int | None = None         # 傷害上限(S-032/S-034)
    injure_instead: bool = False          # 獲勝時負傷對手魔物代替魔書傷害(S-058)
    chooses_damage_target: bool = False   # 傷害對象由使用者選擇效果時決定,S-057 不改變(S-070)
    targets_opponent_mamodo: bool = False # 攻擊宣告時要選對手 1 隻魔物,選不到時不能宣告(S-179;injure_instead 的也是)
    on_defense_damaged: Callable | None = None  # 以此戰術防禦卻被造成傷害後 fn(game, batch, defender, amount)
    damage_bonus: Callable | None = None  # 依合計魔力調整傷害 fn(game, battle) -> int(S-042)
    damage_regardless: bool = False       # 不論魔力勝負都造成攻擊的傷害(攻擊被無效時除外)(S-100)
    extra_cost: tuple | None = None       # 宣告時的追加費用 (step, max, power, damage):每 step 魔力 +power、傷害 +damage(S-067 / S-097)
    counter_damage_from_attack: bool = False  # 【反擊】傷害等於對手攻擊的傷害(S-061)
    fixed_total: dict | None = None       # 合計魔力固定值 {"attack": n, "defense": n},不加其他加成(S-087)
    on_counter: Callable | None = None    # 【反擊】防方獲勝時取代預設的反擊傷害 fn(game, batch, defender)(S-109)
    on_protected: Callable | None = None  # 此戰術攻擊的傷害被保護後 fn(game, batch, attacker)(S-112)
    # 以此戰術防禦時,於「効果の使用」的最後(雙方都 pass、魔力勝負前)解決的防禦效果;防禦已被無效時
    # 不執行。宣告時的擲幣結果由 on_declare 以 RememberInBattle 記下 fn(game, batch, defender)(S-025 等)
    on_effects_end: Callable | None = None
    power_per_count: tuple | None = None
    declare_condition: Any = None         # 宣告時的使用條件(條件規格,ctx 含 slot / side);不成立 spell.condition(S-146)
    once_per_turn: bool = False           # 「この術は1ターンに1回だけ使える」:同名戰術每回合 1 次(S-146)
    # 攻擊戰術:魔力勝負攻擊失敗(防禦方獲勝、攻擊沒被無效)時;與防禦方的【カウンター】同時發生時由回合玩家選順序
    # fn(game, batch, attacker)(S-185;game-engine「攻擊失敗時的效果」)
    on_lose: Callable | None = None
    extra_cost_effect: str | None = None  # 追加費用改變效果時的選項文字種類(Ex-063)  # 戰術的魔力 = (計數規格, 每單位魔力):魔力勝負時依當下計數計算(S-143)


SPELL_RIDERS: dict[str, SpellRider] = {}

# 非戰鬥戰術卡 handler(自分/相手のターン、不經戰鬥流程直接使用): fn(game, batch, player)
SPELL_NONBATTLE: dict[str, Callable] = {}

# 非戰鬥戰術使用前置條件: fn(game, player) -> bool(於支付費用前檢查;不成立拒絕 spell.condition)
SPELL_NONBATTLE_CONDITION: dict[str, Callable] = {}

# 「この術は、自分の場に『X』がいなくても使える」的非戰鬥戰術:場上沒有對應魔物時不需要使用魔物(S-140)
SPELL_NO_USER: set[str] = set()


def spell_no_user(number: str) -> None:
    SPELL_NO_USER.add(number)

# 疊放魔物(變身後): 卡號 -> 變身前魔物卡號集合
STACK_ON: dict[str, set[str]] = {}

# 依家族疊放(M-047「自分の『ガッシュ・ベル』に重ねる」): 卡號 -> 家族名;疊在該家族、非疊放型的魔物上
STACK_ON_FAMILY: dict[str, str] = {}

# 場上時視為另一個魔物(M-047「『ガッシュ・ベル』としてあつかう」): 卡號 -> 名稱(名稱與家族判定都用它)
TREATED_AS: dict[str, str] = {}

# 「1アクションを使って…捨て札にできる」(M-046 / P-020): 卡號 -> "top"(棄掉疊放的上層)/ "partner"(棄掉搭檔)
ACTION_DISCARD: dict[str, str] = {}

# 獨立卡區的「自分のMPが相手の効果でへらされたとき、相手のMPを同じだけへらす」(MJ-006)
MP_COUNTER: set[str] = set()

# 只能經卡片效果疊放、不可自對頁直接放出(M-027 需經傑貝爾戰術)
SPELL_ONLY_STACK: set[str] = set()

# 疊放頂層單獨入墓、下層保留(M-027);分離時發出 stack_detached 事件供觸發器使用
DETACH_KEEP_UNDER: set[str] = set()

# 專用規則(《》以外的文字,不是效果,不受「使えない」影響;game-engine「專用規則不是效果」)
# 放出時的規則: 卡號 -> fn(game, batch, player, slot)(M-047 的定時離場)
RULE_ON_PLAY: dict[str, Callable] = {}
# 放出時排定之後棄掉自己的卡(M-047 的定時離場):P-048 作用中不能放出(game-engine「不能棄掉自己的魔物」)
SCHEDULES_OWN_DISCARD: set[str] = set()
# 戰術相容的規則: 場上魔物卡號 -> fn(game, player, slot, spell_card) -> bool(M-029「この魔物で『ザケル』を使える」)
RULE_SPELL_COMPAT: dict[str, Callable] = {}

# 放出的條件「自分の魔物N体がいるとき場に出せる」(M-126): 卡號 -> 自己場上需要的魔物數(石版状態的不算)
PLAY_REQUIRES_MAMODO: dict[str, int] = {}

# 同名魔物同場上限(未註冊=1;M-024=2)
MAX_COPIES: dict[str, int] = {}
MAX_PARTNERS: dict[str, int] = {}   # 魔物可裝的搭檔張數(預設 1;M-131「2枚までパートナーカードをつけられる」)

class Trigger(NamedTuple):
    """一張卡的事件型觸發器。when.test(game, ctx):這個事件是否使它誘發(收集時判斷,不執行效果);
    handler(game, batch, owner, slot, ev):解決效果。"""
    number: str
    when: Any
    handler: Callable


# [IN PLAY] 事件型觸發器: 事件型別 -> [Trigger]
TRIGGERS: dict[str, list[Trigger]] = {}
# 效果樹會停下(Choose / Coin)的觸發器卡號(game-engine「誘發效果的中途決策」)
SUSPENDING_CARDS: set[str] = set()

# 查詢型 hook(驗證/結算時查詢場上卡)
# 傷害/負傷免疫: 卡號 -> fn(game, player, slot, ctx) -> bool(True=免疫)
DAMAGE_IMMUNITY: dict[str, Callable] = {}
# 戰術相容性擴充: 場上魔物卡號 -> fn(game, player, slot, spell_card) -> bool(True=可為其出此戰術)
SPELL_COMPAT: dict[str, Callable] = {}

# ジャマー(妨礙者):場上魔物卡號 -> {"mp_cost": int, "discard_self": bool, "on": "mamodo_effect" | "event"};
# 對手完成對應的動作(使用魔物的啟動效果 M-026 / 使用事件卡 M-032)後立即詢問是否使其無效
JAMMER: dict[str, dict] = {}

# 戰術卡每張每回合可用次數: 場上魔物卡號 -> fn(game, player, spell_card) -> int | None(None=不影響;M-024)
SPELL_USE_LIMIT: dict[str, Callable] = {}

# 擲幣重擲(M-012 / M-019 / Ex-026): 場上魔物卡號 -> "self"(重擲自己擲的硬幣)/ "opponent"(令對手重擲);
# 只在擲硬幣子階段(primitives.flip_coins)中詢問,不能主動宣告
COIN_REFLIP: dict[str, str] = {}
# 擲幣重擲的費用與每回合次數: 卡號 -> (mp_cost, per_turn)(Ex-026 為 (1, 2);未登記為 (0, 1))
COIN_REFLIP_COST: dict[str, tuple[int, int]] = {}

# 把自己擲的 1 枚硬幣改成正面(M-034 魔物、P-039 搭檔,棄掉這張卡);只在擲硬幣子階段中詢問
COIN_SET_HEADS: set[str] = set()

# 魔物效果攻擊(M-027): 卡號 -> {"mp_cost": int, "power": int, "damage": int}
MAMODO_ATTACK: dict[str, dict] = {}
# 場上卡的效果攻擊(MJ-007):卡號 -> {mp_cost, power, damage, declare(效果樹 id 或 None)}
FIELD_ATTACK: dict[str, dict] = {}

# 魔物效果防禦(M-039): 卡號 -> {"mp_cost": int, "power": int}
MAMODO_DEFENSE: dict[str, dict] = {}

# 此魔物身上的搭檔不會被對手的效果棄掉(M-049)
PARTNER_DISCARD_GUARD: set[str] = set()

# 此卡在場上時,對手不能使用指定家族魔物的「魔物の効果」與指定名稱的事件卡(P-031): 卡號 -> (家族, 事件卡名)
BLOCK_OPPONENT_FAMILY: dict[str, tuple[str, str]] = {}

# 此搭檔在場上時,戰鬥階段中持有者的 MP 不因對手的效果減少、不因自己的效果增加(P-020)
BATTLE_PHASE_MP_LOCK: set[str] = set()

# 此搭檔在場上時,持有者的戰鬥階段中對手不能使用事件卡(P-038)
OPPONENT_EVENT_LOCK: set[str] = set()

# 攻擊時解決的待命(「このターン中の次のバトルで、…攻撃したとき」M-055 / P-043):
# 卡號 -> (效果樹 id, 條件 fn(game, standby, attack) -> bool);待命種類 on_attack,由 tree.ScheduleOnAttack 排定
ON_ATTACK: dict[str, tuple[str, Callable]] = {}

# 「術を使えない」時仍可使用「這隻魔物の術」(M-038;engine.spell_block 依名稱判定)
IGNORE_SPELL_BLOCK: set[str] = set()

# 不能保護的魔物(「かばうことができる」時也不能;M-051)
CANNOT_PROTECT: set[str] = set()

# 卡片規則「自分は、この魔物の術を使えない」:在場時不能使用「這隻魔物の術」(M-058;engine.spell_block 依名稱判定)
NO_OWN_SPELLS: set[str] = set()

# 此卡在場上時,對手使用事件卡的費用增加量(M-040)
OPPONENT_EVENT_COST: dict[str, int] = {}
OPPONENT_EVENT_COST_OWN_BATTLE: set[str] = set()   # 上面的增加只在持有者的戰鬥階段(M-111)

# 此卡在場上時,持有者看得到對手翻開的頁(P-024)
REVEAL_OPPONENT_PAGES: set[str] = set()
BLOCK_DISCARD_RETURN: set[str] = set()      # 對手不能把棄牌區的卡放回場上或魔書(M-085)
START_PHASE_MP_CAP: dict[str, int] = {}     # 對手在對手的開始階段增加的 MP 合計上限(M-076)
# 「相手のMPがふえるとき…相手のMPではなく自分のMPがふえる」(M-089):卡號 → 效果樹 id(game-engine「MP 增加的替代」)
MP_GAIN_REPLACEMENT: dict[str, str] = {}
MP_CAP: dict[str, int] = {}                 # 雙方的 MP 不會超過的上限(M-102)
UNSELECTABLE: dict[str, dict] = {}          # 雙方都不能選這隻魔物(M-075;Ex-099 alone)
LOCK_AFTER_OWN_SPELL: set[str] = set()      # 使用這隻魔物的戰術後,下一回合它的魔物效果不能用(M-075)
LAST_PAGE_LOCK: set[str] = set()            # 持有者魔書在最後一頁時,對手不能用事件卡與搭檔效果(Ex-051)
BLOCK_DISCARDED_NAMES: set[str] = set()     # 對手不能放出與本回合進棄牌區的卡同名的卡(Ex-053)
BOOK_HIDDEN: set[str] = set()               # 持有者的魔書不能被對手看(M-079)
BLOCK_OWN_MAMODO_DISCARD: set[str] = set()  # 對手不能棄掉自己場上的魔物(P-048)
BLOCK_TURN_BACK: set[str] = set()           # 對手在戰鬥階段不能回翻自己的魔書(P-049)
BLOCK_EFFECT_PAGE_TURN: set[str] = set()    # 戰鬥階段中雙方不能因傷害以外的效果翻魔書(PR-012)
OUTSIDE_PAGE_LOCK: set[str] = set()         # 對手不能使用 / 放出 / 棄掉 / 移動自己魔書今のページ以外的卡(Ex-060)
ATTACK_LOST_MP: dict[str, int] = {}         # 這隻魔物攻擊、魔力勝負攻擊失敗時自己 MP 增加(M-071)
COIN_THROWN_MP: dict[str, int] = {}         # 自己每擲 1 枚硬幣 MP 增加(M-072)
COIN_SET_HEADS_USER: dict[str, str] = {}    # 改成正面只適用於這個家族使用的戰術擲的硬幣(P-045)
ATTACK_SPELL_COST_DOWN: dict[str, tuple[tuple, int, int]] = {}  # 攻擊時使用的這些名稱的戰術費用減少(PR-015)
FAMILY_ATTR_SPELLS: dict[str, tuple[str, str, int]] = {}  # 自己的這個家族能用所有該屬性的戰術,本来のコスト增減(P-052)
BLOCK_OPPONENT_BOOK_DAMAGE: set[str] = set()  # 對手不能用自己場上卡「傷害對手魔書」的效果(含攻擊)(P-053)
BLOCK_OPPONENT_COIN_CHANGE: set[str] = set()  # 對手不能用重擲、改成正面 / 反面的效果(Ex-084)
BLOCK_TURN_BACK_EFFECTS: set[str] = set()   # 戰鬥階段中雙方不能使用回翻魔書的效果(M-086)
MP_ZERO_BONUS: dict[str, int] = {}          # 自己的效果使對手 MP 從 1 以上變 0 時,自己 MP 增加(M-094)
OPPONENT_FREE_EVENT_COST: dict[str, int] = {}  # 對手以費用 0 使用的事件卡費用變成此值(M-098)
FREE_EVENTS_AT_ZERO_MP: dict[str, int] = {}    # 自己 MP 0 時,費用此值以下的事件卡費用 0(M-101)

# 常駐效果自身的使用條件「この効果は…のとき使える」(M-115 等): 卡號 -> fn(game, player, slot);engine._field_cards 檢查
IN_PLAY_WHEN: dict[str, Callable] = {}
# 「相手は〇〇効果を使えない」(M-115 / M-116 / M-117): 卡號 -> 效果類別(EFFECT_CATEGORIES;判斷見 engine.effect_lock)
EFFECT_LOCK: dict[str, str] = {}
EFFECT_CATEGORIES = ("reduce_mp", "turn_book", "turn_back")   # 減對手 MP / 翻對手的魔書 / 回翻自己的魔書
BLOCK_DEPLOY_FROM_BOOK: set[str] = set()       # 對手不能以自己卡的效果從魔書放出卡(M-120)
PROTECT_ANYWAY: set[str] = set()               # 「かばうことができない」時自己的魔物仍可保護(M-119)
BLOCK_FREE_EVENTS: set[str] = set()            # 對手不能使用費用 0 的事件卡(M-110)

# pending choice 的解決器: key -> fn(game, batch, choice_value, data)
CHOICE_RESOLVERS: dict[str, Callable] = {}


def _slot_hook(table: dict, number: str, hook: str, effect):
    """on_play / on_discard / start_phase 共用:effect= 註冊效果樹,否則回傳裝飾器。"""
    if effect is not None:
        from . import tree
        table[number] = tree.register_slot_hook(number, hook, effect, number in table)
        return None

    def deco(fn):
        if _tree_claimed(number, hook):
            raise ValueError(f"{number} 的 {hook} 掛鉤已以效果樹註冊")
        table[number] = fn
        return fn
    return deco


def on_play(number: str, *, effect=None):
    return _slot_hook(ON_PLAY, number, "on_play", effect)


def on_discard(number: str, *, effect=None):
    if effect is not None and effect.may_suspend:   # 和場上的誘發效果一起解決(Game.emit_together),停下時要有快照
        SUSPENDING_CARDS.add(number)
    return _slot_hook(ON_DISCARD, number, "on_discard", effect)


def keep_under_on_discard(number: str, *, effect):
    """「このカードが場にある→このカードが捨て札になるとき、下の…を場に残す。そうしたなら…」(M-097):
    疊放頂層的 number 被棄掉時只棄它、留下下層,再執行 effect;被「使えない」擋下時照一般規則整疊棄掉。"""
    if effect.may_suspend:
        SUSPENDING_CARDS.add(number)
    return _slot_hook(KEEP_UNDER_ON_DISCARD, number, "keep_under_on_discard", effect)


def start_phase(number: str, *, effect=None):
    return _slot_hook(START_PHASE, number, "start_phase", effect)


def _value_hook(table: dict, number: str, hook: str, value):
    """查詢型掛鉤(回傳數值 / 真假,不是效果):value= 直接登記可呼叫的規格物件,否則回傳裝飾器。"""
    if value is not None:
        if number in table:
            raise ValueError(f"{number} 的 {hook} 已註冊")
        table[number] = value
        return None

    def deco(fn):
        table[number] = fn
        return fn
    return deco


def end_phase(number: str, *, effect, when=None, both_turns: bool = False):
    """自己的結束階段觸發的常駐效果(PR-011);when 為觸發條件。both_turns 時對手回合的結束階段也觸發(Ex-082)。"""
    if when is not None:
        END_PHASE_WHEN[number] = when
    if both_turns:
        END_PHASE_BOTH_TURNS.add(number)
    return _slot_hook(END_PHASE, number, "end_phase", effect)


def static_spell_power(number: str, *, value=None):
    """常駐的戰術魔力加成 fn(game, player, spell_card) -> int(PR-004)。"""
    return _value_hook(STATIC_SPELL_POWER, number, "static_spell_power", value)


def static_total_power(number: str, *, value=None):
    """常駐的合計魔力加成 fn(game, player, slot) -> int(Ex-036)。"""
    return _value_hook(STATIC_TOTAL_POWER, number, "static_total_power", value)


def static_power(number: str, *, value=None):
    """常駐魔力加成 fn(game, player, slot) -> int。value= 通常是 tree.PowerBonus(number, spec)。"""
    if value is not None:
        from . import tree
        value = tree.PowerBonus(number, value)
    return _value_hook(STATIC_POWER, number, "static_power", value)


def activated(number: str, *, effect=None, **kwargs):
    """啟動型效果。effect= 註冊效果樹(mode / mp_cost / timing / per_game / condition 照舊由引擎檢查);
    否則回傳裝飾器。任何檢查失敗時,註冊表保持不變。"""
    if effect is not None:
        from . import tree
        Activated(handler=_no_handler, **kwargs)      # 先驗證參數,失敗不留痕跡
        handler = tree.register_slot_hook(number, "activated", effect, number in ACTIVATED)
        ACTIVATED[number] = Activated(handler=handler, **kwargs)
        return None

    def deco(fn):
        if _tree_claimed(number, "activated"):
            raise ValueError(f"{number} 的 activated 掛鉤已以效果樹註冊")
        ACTIVATED[number] = Activated(handler=fn, **kwargs)
        return fn
    return deco


def _no_handler(game, batch, player, slot):
    raise AssertionError("僅供驗證參數用")


def _tree_claimed(number: str, hook: str) -> bool:
    from . import tree
    return (number, hook) in tree.TREE_HOOKS


def event(number: str, condition: Callable | None = None, *, effect=None, when: Callable | None = None):
    """事件卡註冊。裝飾器形式註冊 handler;`effect=<效果樹>` 形式直接註冊效果樹(`when` 為使用前置條件)。"""
    if effect is not None:
        from . import tree
        EVENT[number] = tree.register_event(number, effect)
        if when is not None:
            EVENT_CONDITION[number] = when
        return None

    def deco(fn):
        if _tree_claimed(number, "event"):
            raise ValueError(f"{number} 的 event 掛鉤已以效果樹註冊")
        EVENT[number] = fn
        if condition is not None:
            EVENT_CONDITION[number] = condition
        return fn
    return deco


def spell_rider(number: str, **kwargs):
    """戰術卡附加效果,每張卡只能註冊一次(整筆記錄,不做部分更新)。

    on_declare / on_damage / on_win / on_defense_damaged 可傳可呼叫物件或效果樹。
    任何檢查失敗時,註冊表保持不變。
    """
    from . import tree
    if number in SPELL_RIDERS:
        raise ValueError(f"{number} 的戰術卡附加效果已註冊,每張卡只能註冊一次")
    misplaced = [k for k, v in kwargs.items()
                 if isinstance(v, tree.Effect) and k not in tree.RIDER_TREE_HOOKS]
    if misplaced:
        raise ValueError(f"{number} 的 {', '.join(misplaced)} 不是效果掛鉤,不能傳效果樹")
    trees = {h: kwargs[h] for h in tree.RIDER_TREE_HOOKS
             if isinstance(kwargs.get(h), tree.Effect)}
    legacy = [h for h in RESOLUTION_HOOKS if kwargs.get(h) is not None and h not in trees]
    if legacy:   # 勝負後的處理以效果樹完成通知引擎(game-engine「勝負後處理的佇列」),不接受一般函式
        raise ValueError(f"{number} 的 {', '.join(legacy)} 須以效果樹登記")
    for hook, root in trees.items():        # 先驗證樹與掛鉤是否被佔用
        tree.validate_tree(root, hook)
        tree.check_free(number, f"rider.{hook}")
    # 用佔位值試建構,確認 kwargs 對 SpellRider 合法(拼錯的關鍵字在此就被拒絕)——
    # 此時尚未寫入 TREE_HOOKS / EFFECTS,失敗不留下任何痕跡。
    SpellRider(**{**kwargs, **{h: None for h in trees}})
    for hook, root in trees.items():        # 通過後才真正安裝樹,換成包裝後的 handler
        kwargs[hook] = tree.rider_hook(number, hook, root)
    SPELL_RIDERS[number] = SpellRider(**kwargs)
    if "on_win" in trees and tree.contains_battle_exit(trees["on_win"]):
        ON_WIN_DAMAGE.add(number)
    return SPELL_RIDERS[number]


# 勝負後處理的佇列中執行的 rider 掛鉤(效果樹以 done 通知完成)
RESOLUTION_HOOKS = ("on_win", "on_counter", "on_lose", "on_damage", "on_protected", "on_defense_damaged")

# on_win 的效果樹含戰鬥出口節點(BattleExit)的卡:由效果樹處理攻擊的傷害,引擎不再造成預設的魔書傷害
ON_WIN_DAMAGE: set[str] = set()


def on_win_handles_damage(number: str | None) -> bool:
    return number in ON_WIN_DAMAGE


def spell_nonbattle(number: str, *, effect=None, when: Callable | None = None):
    """非戰鬥戰術註冊。裝飾器形式註冊 handler;`effect=<效果樹>` 形式直接註冊效果樹。
    `when` 為使用前置條件(例如選得到對象),與事件卡的 `when` 相同介面。"""
    if when is not None:
        SPELL_NONBATTLE_CONDITION[number] = when
    if effect is not None:
        from . import tree
        SPELL_NONBATTLE[number] = tree.register_spell_nonbattle(number, effect)
        return None

    def deco(fn):
        if _tree_claimed(number, "spell_nonbattle"):
            raise ValueError(f"{number} 的 spell_nonbattle 掛鉤已以效果樹註冊")
        SPELL_NONBATTLE[number] = fn
        return fn
    return deco


def choice_resolver(key: str):
    def deco(fn):
        CHOICE_RESOLVERS[key] = fn
        return fn
    return deco


def trigger(number: str, event_type: str, *, when, effect=None):
    """[IN PLAY] 事件型觸發器:該卡在場上、事件發生而且 when 成立時誘發。effect= 註冊效果樹(ctx 含 event)。
    when 是效果文「…とき」「…たびに」的情況;擲硬幣、選擇等解決的內容寫在 effect,不放進 when
    (引擎靠 when 知道哪些效果同時誘發,game-engine「同時誘發的順序」)。"""
    if not callable(getattr(when, "test", None)):
        raise ValueError(f"{number} 的 trigger.{event_type} 須以條件物件提供 when")
    if effect is not None:
        from . import tree
        legacy = any(t.number == number for t in TRIGGERS.get(event_type, []))
        handler = tree.register_trigger(number, event_type, effect, legacy)
        TRIGGERS.setdefault(event_type, []).append(Trigger(number, when, handler))
        if effect.may_suspend:   # 解決途中會停下等決策:對局含這張卡時,指令要存快照(engine._suspend_snapshot)
            SUSPENDING_CARDS.add(number)
        return None

    def deco(fn):
        if _tree_claimed(number, f"trigger.{event_type}"):
            raise ValueError(f"{number} 的 trigger.{event_type} 掛鉤已以效果樹註冊")
        TRIGGERS.setdefault(event_type, []).append(Trigger(number, when, fn))
        return fn
    return deco


def orderable_cards() -> set[str]:
    """可能和其他效果同時誘發、要排順序的卡:事件型觸發器與入墓時的效果(game-engine「同時誘發的順序」)。"""
    return {t.number for regs in TRIGGERS.values() for t in regs} | ON_DISCARD.keys() | KEEP_UNDER_ON_DISCARD.keys()


def damage_immunity(number: str, *, check=None):
    """傷害 / 負傷免疫查詢 fn(game, player, slot, ctx) -> bool。"""
    return _value_hook(DAMAGE_IMMUNITY, number, "damage_immunity", check)


def spell_use_limit(number: str, *, value=None):
    """此卡在場上時,戰術卡每張每回合可用次數的查詢 fn(game, player, spell_card) -> int | None。"""
    return _value_hook(SPELL_USE_LIMIT, number, "spell_use_limit", value)


def spell_compat(number: str, *, check=None):
    """戰術相容性擴充查詢 fn(game, player, slot, spell_card) -> bool。"""
    return _value_hook(SPELL_COMPAT, number, "spell_compat", check)


# 常駐效果(「このカードが場にある→」,持續中或之後仍可能發動)所在的登記表;快照據此列出失效中的效果。
# ON_PLAY(出場時已解決)與 IGNORE_SPELL_BLOCK(M-038「使えないときにも使える」)不在內。
PASSIVE_TABLES = ("START_PHASE", "END_PHASE", "STATIC_POWER", "STATIC_SPELL_POWER", "STATIC_TOTAL_POWER", "ON_DISCARD", "SPELL_COMPAT", "SPELL_USE_LIMIT", "DAMAGE_IMMUNITY",
                  "OPPONENT_EVENT_COST", "REVEAL_OPPONENT_PAGES", "BLOCK_DISCARD_RETURN", "START_PHASE_MP_CAP", "UNSELECTABLE", "LOCK_AFTER_OWN_SPELL", "LAST_PAGE_LOCK",
                  "BLOCK_DISCARDED_NAMES", "BOOK_HIDDEN", "BLOCK_OWN_MAMODO_DISCARD", "BLOCK_TURN_BACK", "BLOCK_EFFECT_PAGE_TURN", "OUTSIDE_PAGE_LOCK", "ATTACK_LOST_MP", "COIN_THROWN_MP", "PARTNER_DISCARD_GUARD", "BATTLE_PHASE_MP_LOCK",
                  "BLOCK_OPPONENT_FAMILY", "OPPONENT_EVENT_LOCK", "FAMILY_ATTR_SPELLS", "ATTACK_SPELL_COST_DOWN", "BLOCK_OPPONENT_BOOK_DAMAGE",
                  "BLOCK_OPPONENT_COIN_CHANGE", "BLOCK_TURN_BACK_EFFECTS", "MP_ZERO_BONUS", "OPPONENT_FREE_EVENT_COST",
                  "FREE_EVENTS_AT_ZERO_MP", "BLOCK_FREE_EVENTS", "EFFECT_LOCK", "BLOCK_DEPLOY_FROM_BOOK",
                  "PROTECT_ANYWAY", "KEEP_UNDER_ON_DISCARD", "MP_CAP", "MP_GAIN_REPLACEMENT")


def has_passive(number: str | None) -> bool:
    """number 有常駐效果(PASSIVE_TABLES 或事件型觸發器)。"""
    if number is None:
        return False
    tables = globals()
    return (any(number in tables[name] for name in PASSIVE_TABLES)
            or any(t.number == number for regs in TRIGGERS.values() for t in regs))


# ---------------------------------------------------------------- 純資料登記(不是效果)

# 戰術卡自身的每回合次數(「この術を1ターンに2回まで使える」;PR-026 / PR-027,S-210 / S-216 共用):卡號 -> fn(game, player) -> int。
# 卡片的規則文字,不受「使えない」影響;與場上卡給的上限(SPELL_USE_LIMIT,M-024)取大者
SPELL_SELF_USE_LIMIT: dict[str, Callable] = {}
# 「2回目に使うとき、この術のコストは0になる」:同頁本回合第 2 次使用時最終費用為 0(S-210)
SECOND_USE_FREE: set[str] = set()
# 兩用戰術(game-engine「兩用戰術」):攻擊戰術另可當作自己回合的非戰鬥戰術使用(PR-026 / PR-027)
SPELL_DUAL_MODE: set[str] = set()
# 攻擊「この効果は1ターンに1回しか使えない」的戰術(以頁計;PR-026 / PR-027)
ATTACK_ONCE_PER_TURN: set[str] = set()


def spell_self_use_limit(number: str, *, value):
    """戰術卡自身的每回合次數 fn(game, player) -> int。"""
    return _value_hook(SPELL_SELF_USE_LIMIT, number, "spell_self_use_limit", value)


def spell_dual_mode(number: str, *, effect, when: Callable | None = None):
    """兩用戰術:攻擊照常宣告,非戰鬥使用時執行 effect(登記為非戰鬥戰術)。"""
    SPELL_DUAL_MODE.add(number)
    spell_nonbattle(number, effect=effect, when=when)


def second_use_free(number: str):
    """「2回目に使うとき、この術のコストは0になる」(S-210)。"""
    SECOND_USE_FREE.add(number)


def attack_once_per_turn(number: str):
    """以攻擊使用每頁每回合 1 次。"""
    ATTACK_ONCE_PER_TURN.add(number)


def rule_on_play(number: str, *, effect):
    """放出時執行的專用規則(效果樹);與 on_play 不同,不受「使えない」影響。"""
    _slot_hook(RULE_ON_PLAY, number, "rule_on_play", effect)


def schedules_own_discard(number: str):
    """放出時會排定之後棄掉自己(M-047);P-048 在放出的時點判斷,已排定的離場照常執行。"""
    SCHEDULES_OWN_DISCARD.add(number)


def rule_spell_compat(number: str, *, check):
    """戰術相容的專用規則 fn(game, player, slot, spell_card) -> bool;與 spell_compat 不同,不受「使えない」影響。"""
    _value_hook(RULE_SPELL_COMPAT, number, "rule_spell_compat", check)


def stack_on(number: str, *, base=(), family: str | None = None, spell_only: bool = False,
             detach_keep_under: bool = False):
    """number 為疊放魔物,可疊在 base(卡號組)或 family(家族名;頂層是其他型態也可以,卡名完全相同除外)上;
    spell_only=只能經卡片效果疊放;detach_keep_under=單獨入墓時下層保留(發出 stack_detached)。"""
    if number in STACK_ON:
        raise ValueError(f"{number} 的 stack_on 已登記")
    if not base and not family:
        raise ValueError(f"{number} 的 stack_on 須指定 base 或 family")
    STACK_ON[number] = set(base)
    if family:
        STACK_ON_FAMILY[number] = family
    if spell_only:
        SPELL_ONLY_STACK.add(number)
    if detach_keep_under:
        DETACH_KEEP_UNDER.add(number)


def max_copies(number: str, n: int):
    """同名魔物同場上限(未登記 = 1)。"""
    if number in MAX_COPIES:
        raise ValueError(f"{number} 的 max_copies 已登記")
    MAX_COPIES[number] = n


def max_partners(number: str, n: int):
    """魔物可裝的搭檔張數(未登記 = 1;M-131)。是卡片的規則文字(不是《》效果),不受「使えない」影響。"""
    if number in MAX_PARTNERS:
        raise ValueError(f"{number} 的 max_partners 已登記")
    MAX_PARTNERS[number] = n


def jammer(number: str, *, mp_cost: int = 0, discard_self: bool = False, on: str = "mamodo_effect",
           per_turn: int | None = 1, coin: bool = False, redo_cost: int | None = None, in_battle: bool = False,
           opponent_turn: bool = False):
    """ジャマー效果:對手完成 on 的動作後立即詢問是否使用(支付 mp_cost;discard_self 時把這張卡棄掉)使其無效。
    on:mamodo_effect 使用「魔物的效果」(啟動型)/ event 使用事件卡 / mp_reduced 對手的行動使自己的 MP 實際減少(M-065)
    / field_discard 對手的行動使自己場上的卡因傷害以外的原因被棄掉(Ex-096)。
    事件卡(Ex-096)登記時從持有者魔書可使用的頁提供,費用為事件卡的費用(mp_cost 不用)。
    per_turn 為每回合次數(None 不限,M-065);coin 為擲硬幣正面才無效(M-065);redo_cost 為不無效、改為還原後
    對手追加支付再重新解決(Ex-034)。魔物卡與搭檔卡都可以;不能主動宣告(不登記為 activated)。
    in_battle:效果文明寫戰鬥中可用時才為 True;否則依規則頁「バトル中には…アイコンが付いた効果しか使えません」,
    戰鬥中不能使用(game-engine「ジャマー效果」;目前的ジャマー都是 False)。
    opponent_turn:只在對手是回合玩家時(M-080《乱入》「相手のバトルフェイズに」)。"""
    if on not in ("mamodo_effect", "event", "mp_reduced", "field_discard"):
        raise ValueError(f"{number} 的 jammer on 須為 mamodo_effect / event / mp_reduced / field_discard")
    if number in JAMMER:
        raise ValueError(f"{number} 的 jammer 已登記")
    JAMMER[number] = {"mp_cost": mp_cost, "discard_self": discard_self, "on": on, "per_turn": per_turn,
                      "coin": coin, "redo_cost": redo_cost, "in_battle": in_battle, "opponent_turn": opponent_turn}


def coin_reflip(number: str, *, coins: str, mp_cost: int = 0, per_turn: int = 1):
    """擲幣重擲(「魔物の効果」):coins="self" 重擲自己擲的 1 枚,"opponent" 令對手重擲,"either" 兩者皆可
    (M-103「自分か相手が投げたコイン1個をふりなおす」,兩種用法合計計次);每次支付 mp_cost,
    每回合 per_turn 次(Ex-026「MPを1へらす→…1ターンに2回まで」)。
    擲幣後由引擎在擲硬幣子階段中詢問,不能主動宣告(不登記為 activated)。"""
    if coins not in ("self", "opponent", "either"):
        raise ValueError(f"{number} 的 coin_reflip coins 須為 self / opponent / either")
    if number in COIN_REFLIP:
        raise ValueError(f"{number} 的 coin_reflip 已登記")
    COIN_REFLIP[number] = coins
    COIN_REFLIP_COST[number] = (mp_cost, per_turn)


def coin_set_heads(number: str, *, spell_user: str | None = None):
    """把自己擲的 1 枚硬幣改成正面(棄掉這張卡);擲幣後由引擎在擲硬幣子階段中詢問。魔物卡(M-034)為
    「魔物の効果」,搭檔卡(P-039)為「パートナーの効果」。spell_user 指定時只適用於自己的該家族魔物使用的
    戰術擲的硬幣(P-045「ドンポッチョ」)。"""
    COIN_SET_HEADS.add(number)
    if spell_user:
        COIN_SET_HEADS_USER[number] = spell_user


def treated_as(number: str, name: str):
    """此卡在場上時視為名為 name 的魔物(名稱、家族判定)(M-047)。"""
    TREATED_AS[number] = name


def mp_counter(number: str):
    """獨立卡區的卡:持有者的 MP 因對手的效果實際減少時,對手減少同樣數量(MJ-006)。"""
    MP_COUNTER.add(number)


def action_discard(number: str, what: str):
    """「1アクションを使って…捨て札にできる」:what="top" 棄掉疊放的上層、"partner" 棄掉搭檔。"""
    if what not in ("top", "partner"):
        raise ValueError(f"{number} 的 action_discard 須為 top / partner")
    ACTION_DISCARD[number] = what


def mamodo_defense(number: str, *, mp_cost: int, power: int):
    """魔物效果防禦規格:支付 mp_cost,以合計魔力 power 防禦(M-039)。"""
    if number in MAMODO_DEFENSE:
        raise ValueError(f"{number} 的 mamodo_defense 已登記")
    MAMODO_DEFENSE[number] = {"mp_cost": mp_cost, "power": power}


def partner_discard_guard(number: str):
    """此魔物身上的搭檔不會被對手的效果棄掉(M-049)。"""
    PARTNER_DISCARD_GUARD.add(number)


def block_opponent_family(number: str, *, family: str, event_name: str):
    """此卡在場上時,對手不能使用 family 魔物的「魔物の効果」與名為 event_name 的事件卡(P-031)。"""
    BLOCK_OPPONENT_FAMILY[number] = (family, event_name)


def battle_phase_mp_lock(number: str):
    """戰鬥階段中持有者的 MP 不因對手的效果減少、不因自己的效果增加(P-020)。"""
    BATTLE_PHASE_MP_LOCK.add(number)


def opponent_event_lock(number: str):
    """此搭檔在場上時,持有者的戰鬥階段中對手不能使用事件卡(P-038)。"""
    OPPONENT_EVENT_LOCK.add(number)


def end_phase_tree(number: str, *, effect):
    """待命 end_phase_tree(ScheduleEndPhaseTree 排定)在結束階段解決的效果樹,可建立決策(M-092)。"""
    from . import tree
    tree.register_end_phase_tree(number, effect)


def mp_gain_replacement(number: str, *, effect):
    """場上的這張卡:戰鬥階段中持有者的對手 MP 增加時執行 effect(效果樹,ctx 含 recipient / amount);
    效果樹以 ReplaceMpGainRecipient 表示「改成持有者的 MP 增加」(M-089)。可停下(擲硬幣子階段)。"""
    from . import tree
    MP_GAIN_REPLACEMENT[number] = tree.register_mp_gain_replacement(number, effect)
    if effect.may_suspend:
        SUSPENDING_CARDS.add(number)


def on_attack(number: str, *, effect, when: Callable):
    """攻擊時解決的待命效果:下一場戰鬥開始時 when(game, standby, attack) 成立才在防禦宣告前執行 effect
    (效果樹,可建立決策);不成立時待命隨該戰鬥結束而消失。"""
    from . import tree
    effect_id = tree.register_on_attack(number, effect)
    ON_ATTACK[number] = (effect_id, when)


def mamodo_attack(number: str, *, mp_cost: int, power: int, damage: int, per_turn: int = 1, condition=None):
    """魔物效果攻擊規格:支付 mp_cost,以合計魔力 power 攻擊,造成 damage 點傷害;
    每回合可用 per_turn 次(效果文明示次數時,如 M-068「1ターンに2回まで」)。
    condition(game, player, slot) 為使用條件(Ex-052「この魔物に『リィエン』がついていれば」)。"""
    if number in MAMODO_ATTACK:
        raise ValueError(f"{number} 的 mamodo_attack 已登記")
    MAMODO_ATTACK[number] = {"mp_cost": mp_cost, "power": power, "damage": damage, "per_turn": per_turn}
    if condition is not None:
        MAMODO_ATTACK[number]["condition"] = condition


def field_attack(number: str, *, mp_cost: int, power: int, damage: int, declare=None):
    """場上卡(獨立卡區)的效果攻擊(game-engine「場上卡的效果攻擊」;MJ-007):支付 mp_cost,以合計魔力 power 攻擊,
    造成 damage 點傷害;每回合 1 次(以卡號計)。declare 為戰鬥開始(宣告時點)要先解決的效果樹(MJ-007 的擲幣),
    樹中以 tree.BeginFieldAttack 開始戰鬥;沒有時直接開始。"""
    from . import tree
    if number in FIELD_ATTACK:
        raise ValueError(f"{number} 的 field_attack 已登記")
    effect_id = tree._install(number, "field_attack", declare) if declare is not None else None
    FIELD_ATTACK[number] = {"mp_cost": mp_cost, "power": power, "damage": damage, "declare": effect_id}


def ignore_spell_block(number: str):
    """「術を使えない」時,「這隻魔物の術」(名稱,含其他魔物使用的與這隻使用的戰術)仍可使用(M-038)。"""
    IGNORE_SPELL_BLOCK.add(number)


def no_own_spells(number: str):
    """卡片規則「自分は、この魔物の術を使えない」(M-058):不是限制效果,「魔物の効果を使えない」時仍適用。"""
    NO_OWN_SPELLS.add(number)


def cannot_protect(number: str):
    """這隻魔物不能保護,任何效果都不能使它保護(M-051)。"""
    CANNOT_PROTECT.add(number)


def opponent_event_cost(number: str, amount: int, *, own_battle_phase: bool = False):
    """此卡在場上時,對手使用事件卡的費用 +amount(M-040);own_battle_phase 時只在持有者的戰鬥階段(M-111)。"""
    if number in OPPONENT_EVENT_COST:
        raise ValueError(f"{number} 的 opponent_event_cost 已登記")
    OPPONENT_EVENT_COST[number] = amount
    if own_battle_phase:
        OPPONENT_EVENT_COST_OWN_BATTLE.add(number)


def reveal_opponent_pages(number: str):
    """此卡在場上時,持有者看得到對手翻開的頁(P-024)。"""
    REVEAL_OPPONENT_PAGES.add(number)


def block_discard_return(number: str):
    """「このカードが場にある→」此卡在場上時,持有者的對手不能把棄牌區的卡放回場上或魔書(M-085)。"""
    BLOCK_DISCARD_RETURN.add(number)


def attack_lost_mp(number: str, amount: int):
    """「このカードが場にある→」自分がこの魔物で攻撃したバトルの魔力勝負で負けたとき、MP を amount 増加(M-071)。"""
    ATTACK_LOST_MP[number] = amount


def coin_thrown_mp(number: str, amount: int):
    """「このカードが場にある→」自分がコイン1個を投げるごとに MP を amount 増加(M-072)。"""
    COIN_THROWN_MP[number] = amount


def unselectable(number: str, *, alone: bool = False):
    """「このカードが場にある→」自分も相手も、カードを選ぶとき、この魔物を選ぶことができない(M-075);
    alone=自分の場にこの魔物以外の魔物がいないとき(Ex-099)。"""
    UNSELECTABLE[number] = {"alone": alone}


def lock_after_own_spell(number: str):
    """「このカードが場にある→」自分がこの魔物の術を使ったとき、次のターン中、この魔物の「魔物の効果」を使えない(M-075)。"""
    LOCK_AFTER_OWN_SPELL.add(number)


def last_page_lock(number: str):
    """「このカードが場にある→」自分の魔本が最後のページのとき、相手はイベントカードやパートナーカードの効果を使えない(Ex-051)。"""
    LAST_PAGE_LOCK.add(number)


def block_discarded_names(number: str):
    """「このカードが場にある→」相手は、このターン中に捨て札にしたカードと同名のカードを場に出せない(Ex-053)。"""
    BLOCK_DISCARDED_NAMES.add(number)


def book_hidden(number: str):
    """「このカードが場にある→」自分の魔本は相手に見られない;相手は魔本を見なければ使えない効果を使えない(M-079)。"""
    BOOK_HIDDEN.add(number)


def block_own_mamodo_discard(number: str):
    """「このカードが場にある→」相手は、相手自身の場の魔物を捨て札にできない(P-048)。"""
    BLOCK_OWN_MAMODO_DISCARD.add(number)


def family_attr_spells(number: str, *, mamodo: str, attr: str, cost_delta: int = 0):
    """「このカードが場にある→」自分は、「mamodo」で、「attr」属性の術すべてを、本来より1低いコストで使うことができる(P-052)。"""
    FAMILY_ATTR_SPELLS[number] = (mamodo, attr, cost_delta)


def attack_spell_cost_down(number: str, *, names: tuple, amount: int, floor: int):
    """「このカードが場にある→」自分が攻撃で使う names の術のコストは、amount へる(結果が floor 未満にはならない;
    PR-015「1以下にはならない」は floor=2)。其他費用增減都算完後套用(engine._spell_cost_items)。"""
    ATTACK_SPELL_COST_DOWN[number] = (tuple(names), amount, floor)


def block_opponent_book_damage(number: str):
    """「このカードが場にある→」相手は、相手の場のカードの「相手の魔本にダメージをあたえる」効果(攻撃を含む)を使えない(P-053)。"""
    BLOCK_OPPONENT_BOOK_DAMAGE.add(number)


def block_opponent_coin_change(number: str):
    """「このカードが場にある→」相手は、投げたコインをふりなおす / オモテにする / ウラにする効果を使えない(Ex-084)。"""
    BLOCK_OPPONENT_COIN_CHANGE.add(number)


def block_turn_back_effects(number: str):
    """「このカードが場にある→」バトルフェイズ中、自分も相手も、魔本をもどす効果を使えない(M-086)。"""
    BLOCK_TURN_BACK_EFFECTS.add(number)


def mp_zero_bonus(number: str, amount: int):
    """「このカードが場にある→」自分が使ったカードの効果で、相手のMPが1以上から0になったとき、自分のMPをふやす(M-094)。"""
    MP_ZERO_BONUS[number] = amount


def opponent_free_event_cost(number: str, cost: int):
    """「このカードが場にある→」相手がコスト0で使うイベントカードのコストは cost になる(M-098)。"""
    OPPONENT_FREE_EVENT_COST[number] = cost


def free_events_at_zero_mp(number: str, max_cost: int):
    """「このカードが場にある→」自分のMPが0のとき、コスト max_cost までのイベントカードをコスト0で使える(M-101)。"""
    FREE_EVENTS_AT_ZERO_MP[number] = max_cost


def block_free_events(number: str):
    """「このカードが場にある→」相手は、コスト0で使うイベントカードを使えない(M-110);以實際使用的費用判斷。"""
    BLOCK_FREE_EVENTS.add(number)


def in_play_when(number: str, condition: Callable):
    """常駐效果的使用條件「この効果は…のとき使える」:不成立時效果不生效(由 engine._field_cards 查詢的登記表適用)。"""
    IN_PLAY_WHEN[number] = condition


def effect_lock(number: str, category: str):
    """「このカードが場にある→」相手は category 類的効果を使えない(M-115 / M-116 / M-117)。"""
    if category not in EFFECT_CATEGORIES:
        raise ValueError(f"{number} 的 effect_lock 須為 {EFFECT_CATEGORIES}")
    EFFECT_LOCK[number] = category


def block_deploy_from_book(number: str):
    """「このカードが場にある→」相手は相手のカードの効果で、魔本からカードを場に出すことはできない(M-120)。"""
    BLOCK_DEPLOY_FROM_BOOK.add(number)


def protect_anyway(number: str):
    """「このカードが場にある→」「かばうことができない」ときでも、自分の魔物で「かばう」ことができる(M-119)。"""
    PROTECT_ANYWAY.add(number)


def play_requires_mamodo(number: str, count: int):
    """「自分の魔物 count 体がいるとき場に出せる」(M-126):卡片的規則文字,以效果放出時也要符合
    (判斷見 engine.deploy_requirement_unmet)。"""
    PLAY_REQUIRES_MAMODO[number] = count


def block_turn_back(number: str):
    """「このカードが場にある→」相手は、バトルフェイズ中、相手自身の魔本をもどすことができない(P-049)。"""
    BLOCK_TURN_BACK.add(number)


def block_effect_page_turn(number: str):
    """「このカードが場にある→」自分も相手も、バトルフェイズに、ダメージ以外の効果で、魔本をめくることはできない(PR-012)。"""
    BLOCK_EFFECT_PAGE_TURN.add(number)


def outside_page_lock(number: str):
    """「このカードが場にある→」相手は、相手自身の魔本の今のページ以外のページのカードを使う効果を使えず、
    相手自身の魔本の今のページ以外のページのカードを場に出したり、捨て札にしたり、ページを移動させることができない(Ex-060)。"""
    OUTSIDE_PAGE_LOCK.add(number)


def mp_cap(number: str, cap: int):
    """「このカードが場にある→自分も相手も、MPが cap より上にならない」(M-102)。"""
    MP_CAP[number] = cap


def start_phase_mp_cap(number: str, cap: int):
    """「このカードが場にある→」對手在對手的開始階段「ふやせるMPの数」為 cap 以下(M-076)。"""
    START_PHASE_MP_CAP[number] = cap


def has_discard_cost_effect(number: str | None) -> bool:
    """卡片有「このカードを捨て札にする→」的效果:啟動效果 mode="discard"、干擾 discard_self、擲幣改正面(E-054)。"""
    if not number:
        return False
    spec = ACTIVATED.get(number)
    jam = JAMMER.get(number)
    return bool((spec and spec.mode == "discard") or (jam and jam["discard_self"]) or number in COIN_SET_HEADS)
