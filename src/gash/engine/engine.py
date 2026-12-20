"""遊戲引擎:指令進 → 驗證 → 狀態轉移 → 事件列表出。

規則依據 ref/raw/rule3.md。所有非法指令拋出 IllegalCommand(code),狀態不變。
"""

from __future__ import annotations

import copy
import functools
import pickle
import re
from dataclasses import dataclass
import random
from typing import Callable

from .cards import EVENT, MAMODO, MJ12, PARTNER, SPELL, CardDef, card_db
from .effects import registry as reg
from .effects.primitives import (
    add_spell_power, can_stack_on, discard_from_book, empties_own_field, family, mamodo_name, page_option, run_on_play, selectable_opponent_slots, slot_option,
    spell_names, unselectable_by,
    stack_base, stack_card, families, names_of, shares_name,
)
from .state import (
    BATTLE, BOOK_SIZE, END, active_slots, DUR_BATTLE, DUR_NEXT_TURN, DUR_TURN, DUR_UNTIL_END_NEXT_TURN,
    DUR_UNTIL_END_OWN_NEXT_TURN, GAME_OVER, MAMODO_LOCKED, MAX_FIELD_MAMODO, NO_ATTACK_SPELL, NO_DEFENSE,
    NO_ATTACK, NO_DEFENSE_SPELL_SLOT, NO_EFFECTS_AND_SPELLS, NO_EVENTS, NO_MAMODO_EFFECTS, NO_NAMED_SPELLS,
    ATTACK_ONCE, EFFECTS_LOCKED, FIELD_LOCKED, MAMODO_EFFECTS_LOCKED, NO_PARTNER_ATTACH, PARTNER_LOCKED, NO_DISCARD_COST_EFFECTS, NO_MP_GAIN, PARTNER_NO_DISCARD, NO_STONE_TABLET_EFFECTS, NO_PARTNER_EFFECTS, NO_PROTECT, NO_PROTECT_SLOT, NO_SPELLS, ONLY_MAMODO, PROTECT_ONLY, SETUP, START, STEP_DEFENSE, STEP_EFFECTS,
    BattleState, DamageContext, DamageItem, FieldCard, Game, GameState, MamodoSlot, Modifier, PartnerCard, PendingChoice, PlayerState, Standby,
    TapeRng, Triggered, TriggerSuspended,
    free_column, place_slot, slot_columns,
)


class IllegalCommand(Exception):
    def __init__(self, code: str, message: str = ""):
        super().__init__(f"{code}{': ' + message if message else ''}")
        self.code = code


# ---------------------------------------------------------------- 建立對局

def new_game(deck_pages: list[str] | tuple[str, ...], seed: int | None = None,
             db: dict[str, CardDef] | None = None,
             decks: tuple[list[str], list[str]] | None = None, first_player: int | None = None,
             first_player_reason: str = "local") -> Game:
    """準備階段:雙方放出第 1 頁魔物、翻開第 2-3 頁(MP+2)、擲硬幣決定先攻。
    first_player 指定時不擲硬幣(自由調查時間固定玩家 1 先攻)。"""
    db = db or card_db()
    books = decks or (list(deck_pages), list(deck_pages))
    players = [PlayerState(book=list(b)) for b in books]
    game = Game(state=GameState(players=players), rng=random.Random(seed), db=db)
    batch: list[dict] = []
    game.emit(batch, "game_started")

    for p in (0, 1):
        ps = players[p]
        number = ps.card_at(1)
        slot = MamodoSlot(uid=game.state.next_uid(), stack=[number])
        place_slot(ps.slots, slot)
        ps.consumed_pages.add(1)
        game.emit(batch, "card_played", player=p, card=number, slot=slot.uid, zone="mamodo")
        run_on_play(game, batch, p, slot, number)
    for p in (0, 1):
        players[p].pos = 2
        players[p].mp = 2
        game.emit(batch, "pages_flipped", player=p, count=1, pos=2, mp_gained=2)

    if first_player is None:
        first = game.rng.randint(0, 1)
        game.emit(batch, "coin_flipped", player=first, result="first_player", source="setup")
    else:
        first = first_player
        game.emit(batch, "first_player_set", player=first, reason=first_player_reason)   # local / tutorial
    game.state.turn_player = first
    game.state.phase = START
    game.emit(batch, "turn_started", turn=1, player=first)
    return game


# ---------------------------------------------------------------- 共用查詢

def slot_power(game: Game, player: int, slot: MamodoSlot) -> int:
    return power_breakdown(game, player, slot)[0]


def _item(kind: str, source: str | None, amount: int) -> dict:
    return {"kind": kind, "source": source, "amount": amount}


def power_breakdown(game: Game, player: int, slot: MamodoSlot, _visited: frozenset = frozenset(),
                    _raw: bool = False) -> tuple[int, list[dict]]:
    """魔物魔力與逐項明細;各項 amount 加總恆等於魔力(「設為 X」「不低於 0」寫成調整項)。
    「魔力を X にする」(P-011 / M-035,modifier kind="power_set"):最後發動的仍有效者勝出,完全不計加減;
    M-035 的 X 隨時取對象當下的魔力,複製關係繞回已走過的魔物時取那隻不計設定的魔力。"""
    st = game.state
    items = [_item("mamodo", slot.top, game.db[slot.top].power_base or 0)]
    for number, fn in reg.STATIC_POWER.items():
        for s in st.players[player].slots:
            # 同卡號多張在場(同名上限有例外時)各自生效;被「使えない」擋下的那張不計
            if s.top == number and not card_effect_blocked(game, player, s, number):
                amount = fn(game, player, slot)
                if amount:
                    items.append(_item("static", number, amount))
    for m in st.modifiers:
        if (m.kind == "power" and m.active(st.turn_no)
                and m.target_player == player and m.target_slot == slot.uid
                and (m.data.get("when") != "attacking" or _attacking_with(game, player, slot))):
            items.append(_item("modifier", m.source, m.amount))
        # E-023:所有裝有搭檔的魔物 +N
        if (m.kind == "power_partnered" and m.active(st.turn_no)
                and m.target_player == player and slot.partners):
            items.append(_item("partnered", m.source, m.amount))
        # E-048:所有魔物 +N × 當下自己場上的魔物數(每次查詢重算)
        if m.kind == "power_per_own_mamodo" and m.active(st.turn_no) and m.target_player == player:
            items.append(_item("per_mamodo", m.source, m.amount * len(active_slots(st.players[player].slots))))
        # 《見はり》(Ex-078〜080)/ S-033:對手全部魔物 ±N(target_slot 為 None,之後放出的也算)
        if (m.kind == "power_all" and m.active(st.turn_no) and m.target_player == player
                and not (m.data.get("selects") and (slot.petrified or unselectable_by(game, m.owner, player, slot)))):
            items.append(_item("all_mamodo", m.source, m.amount))   # S-033「選び」:選不到的不算
        # Ex-069:自己的石版魔物 +N(之後放出的也加,比照 E-048)
        if (m.kind == "power_stone_tablet" and m.active(st.turn_no) and m.target_player == player
                and is_stone_tablet(game, slot)):
            items.append(_item("stone_tablet", m.source, m.amount))
    raw = sum(i["amount"] for i in items)
    if not _raw:
        visited = _visited | {(player, slot.uid)}
        sets = [m for m in st.modifiers
                if m.kind == "power_set" and m.active(st.turn_no)
                and m.target_player == player and m.target_slot == slot.uid]
        for m in reversed(sets):
            value = _power_set_value(game, m, visited)
            if value is None:
                continue   # M-035 的對象已離場:這個設定失效
            items.append(_item("power_set", m.source, value - raw))
            return value, items
    if raw < 0:  # S-033 等減值效果不使魔力低於 0
        items.append(_item("mamodo_floor", None, -raw))
    return max(0, raw), items


def _power_set_value(game: Game, m: Modifier, visited: frozenset) -> int | None:
    """「設為 X」的 X:固定值(P-011),或對象魔物當下的魔力(M-035;對象離場時 None)。"""
    if "copy_slot" not in m.data:
        return m.data.get("value", 0)
    owner, uid = m.data["copy_player"], m.data["copy_slot"]
    target = game.state.slot_by_uid(owner, uid)
    if target is None:
        return None
    if (owner, uid) in visited:   # 繞回已走過的魔物:取那隻不計設定的魔力
        return power_breakdown(game, owner, target, _raw=True)[0]
    return power_breakdown(game, owner, target, visited)[0]


def _attacking_with(game: Game, player: int, slot: MamodoSlot) -> bool:
    """目前戰鬥是 player 以這隻魔物攻擊(M-052「この魔物で攻撃するバトル中」)。"""
    b = game.state.battle
    return b is not None and b.attacker == player and b.attack_slot == slot.uid


def restriction_live(game: Game, m) -> bool:
    """限制 modifier 目前是否作用:「このバトル中…使えない」(S-117 / S-131)在來源戰術那一方被無效後解除
    (game-engine「戰鬥中的禁止於宣告時生效」)。"""
    if m.data and m.data.get("phase") == "battle" and game.state.phase != BATTLE:
        return False                     # Ex-054「このターンのバトルフェイズ中」
    side = m.data.get("lift_side") if m.data else None
    if side is None:
        return True
    battle = game.state.battle
    return battle is not None and not (battle.attack_negated if side == "attack" else battle.defense_negated)


def partner_discard_blocked(game: Game, player: int) -> bool:
    """M-107:player 場上的搭檔不會被棄掉、player 也不能棄掉搭檔(魔物入墓時搭檔照樣一起棄,不經這裡)。"""
    return restricted(game, player, PARTNER_NO_DISCARD)


def restricted(game: Game, player: int, flag: str) -> bool:
    return any(
        m.kind == "restriction" and m.flag == flag and m.target_player == player
        and m.active(game.state.turn_no) and restriction_live(game, m)
        for m in game.state.modifiers
    )


def slot_restricted(game: Game, player: int, flag: str, slot_uid: int) -> bool:
    """指定魔物槽的禁止旗標(E-024 mamodo_locked)。"""
    return any(
        m.kind == "restriction" and m.flag == flag and m.target_player == player
        and m.target_slot == slot_uid and m.active(game.state.turn_no) and restriction_live(game, m)
        for m in game.state.modifiers
    )


# ---------------------------------------------------------------- 限制的分類(card-effects「限制效果的分類」)

# restriction 旗標 → 分類;無視與移除(M-038、M-042 / E-031、P-034、E-036)都依這張表
RESTRICTION_CATEGORIES = {
    NO_SPELLS: {"spells"},
    NO_ATTACK_SPELL: {"spells"},
    NO_MAMODO_EFFECTS: {"mamodo_effects"},
    NO_STONE_TABLET_EFFECTS: {"mamodo_effects"},       # Ex-049
    MAMODO_EFFECTS_LOCKED: {"mamodo_effects"},         # M-081
    MAMODO_LOCKED: {"spells", "mamodo_effects"},
    NO_EFFECTS_AND_SPELLS: {"spells", "mamodo_effects"},
    ONLY_MAMODO: {"spells", "mamodo_effects", "protect"},
    PROTECT_ONLY: {"protect"},
    NO_DEFENSE_SPELL_SLOT: {"spells"},
    NO_NAMED_SPELLS: {"spells"},
    NO_PROTECT_SLOT: {"protect"},
}
# 待命種類 → 分類(作用於待命擁有者的對手);待命也可在 data["restricts"] 自帶分類(S-074)
STANDBY_CATEGORIES = {"no_protect": {"protect"}, "no_protect_spell": {"protect"}}


def _restrictions(game: Game, player: int):
    st = game.state
    return [m for m in st.modifiers
            if m.kind == "restriction" and m.target_player == player and m.active(st.turn_no)
            and restriction_live(game, m)]


def _spell_block_ignored(game: Game, player: int, names: frozenset) -> bool:
    """M-105【ステイ】:持續中、目標魔物仍在場上,且戰術屬於該魔物的名稱(同 M-038 的範圍)。"""
    st = game.state
    for m in st.modifiers:
        if m.kind == "ignore_spell_block" and m.target_player == player and m.active(st.turn_no):
            slot = st.slot_by_uid(player, m.target_slot)
            if slot is not None and families(game, slot) & names:
                return True
    return False


def spell_block(game: Game, player: int, slot: MamodoSlot | None, *, attack: bool = False,
                card: CardDef | None = None, defense: bool = False) -> str | None:
    """「術を使えない」:player 以 slot 使用戰術 card 被擋時回傳錯誤碼,否則 None。
    限定魔物的限制以名稱判定(card-effects「『〇〇の術』的判定」):戰術屬於該名稱,或由該名稱的魔物使用;
    card 未指定時只看使用者。「M-038 的戰術」(reg.IGNORE_SPELL_BLOCK)與 M-105【ステイ】的魔物的戰術
    (`ignore_spell_block` 修正)不受限。defense 時另看 P-043。
    M-058 的卡片規則(reg.NO_OWN_SPELLS)不是限制效果,不受「魔物の効果を使えない」影響。"""
    names = spell_names(game, card, slot)
    if any(s.top in reg.NO_OWN_SPELLS and families(game, s) & names for s in game.state.players[player].slots):
        return "spell.restricted"                                         # M-058 的卡片規則
    if any(s.top in reg.IGNORE_SPELL_BLOCK and families(game, s) & names for s in game.state.players[player].slots):
        return None
    if _spell_block_ignored(game, player, names):
        return None
    for m in _restrictions(game, player):
        named = bool(names_of(m.data.get("mamodo")) & names)
        if m.flag == NO_EFFECTS_AND_SPELLS or (m.flag == NO_SPELLS and (m.target_slot is None or named)):
            return "spell.restricted"                                     # E-047:限選定魔物的名稱
        if m.flag == NO_NAMED_SPELLS and named:                           # PR-009
            return "spell.restricted"
        if m.flag == NO_DEFENSE_SPELL_SLOT and defense and named:         # P-043
            return "spell.restricted"
        if m.flag == NO_ATTACK_SPELL and attack and (m.target_slot is None or named):
            return "spell.attack_restricted"   # P-033:target_slot 指定時只限那隻魔物的名稱
        if (m.flag == MAMODO_LOCKED and named) or (m.flag == ONLY_MAMODO and names & _other_names(game, player, m)):
            return "spell.mamodo_locked"
    return None


def _other_names(game: Game, player: int, m) -> set[str]:
    """E-043「選んだ魔物以外の魔物」:目前在場、選定的那一隻以外的魔物的名稱。"""
    return {n for s in game.state.players[player].slots if s.uid != m.target_slot for n in families(game, s)}


def is_stone_tablet(game: Game, slot: MamodoSlot) -> bool:
    """場上的魔物是石版魔物:以最上層的卡判斷(game-engine「石版魔物」)。"""
    return game.db[slot.top].stone_tablet


def discard_return_blocked(game: Game, player: int) -> bool:
    """player 不能把棄牌區的卡放回場上或魔書:對手場上有未被「使えない」擋下的 M-085 類常駐效果
    (game-engine「不能放回棄牌區的卡」)。"""
    opp = 1 - player
    return any(s.top in reg.BLOCK_DISCARD_RETURN and not card_effect_blocked(game, opp, s, s.top)
               for s in game.state.players[opp].slots)


def _mamodo_effect_blocks(game: Game, player: int, slot: MamodoSlot) -> list[tuple[str, str]]:
    """擋下這隻魔物「魔物の効果」的所有(錯誤碼, 來源卡號):P-031 家族禁止、全體限制、只限這隻 / 選定以外的限制。"""
    fam = family(game, slot)
    out = [("petrified", slot.top)] if slot.petrified else []   # 石版状態:「魔物の効果」は使えません
    out += [("mamodo_restricted", number) for number, (blocked, _) in _opponent_family_blocks(game, player)
           if shares_name(blocked, fam)]   # P-031:常駐效果,不是限制,不能被移除
    for m in _restrictions(game, player):
        if m.flag in (NO_MAMODO_EFFECTS, NO_EFFECTS_AND_SPELLS) or (
                m.flag == NO_STONE_TABLET_EFFECTS and is_stone_tablet(game, slot)):
            out.append(("mamodo_restricted", m.source))
        elif (m.flag in (MAMODO_LOCKED, EFFECTS_LOCKED, MAMODO_EFFECTS_LOCKED) and m.target_slot == slot.uid
              and m.data.get("top", slot.top) == slot.top) or (   # E-056:綁在選定時的頂層卡
                m.flag == ONLY_MAMODO and m.target_slot != slot.uid):
            out.append(("mamodo_locked", m.source))
    return out


def mamodo_effect_block(game: Game, player: int, slot: MamodoSlot) -> str | None:
    """「魔物の効果を使えない」:被擋時回傳 "mamodo_restricted"(全體或家族)/ "mamodo_locked"(這隻),否則 None。"""
    blocks = _mamodo_effect_blocks(game, player, slot)
    return blocks[0][0] if blocks else None


def effect_block_sources(game: Game, player: int, slot: MamodoSlot, number: str) -> list[str]:
    """「このカードが場にある→」的效果被「使えない」擋下時,造成限制的來源卡號(依限制的建立順序、去重);
    沒被擋時為空。number 是 slot 的搭檔時看「パートナーの効果を使えない」,否則看這隻魔物的「魔物の効果を使えない」。"""
    if number in slot.partner_cards:
        sources = partner_effect_block_sources(game, player, slot, number)
    else:
        sources = [source for _, source in _mamodo_effect_blocks(game, player, slot)]
    return list(dict.fromkeys(sources))


def note_effect_blocked(game: Game, batch: list[dict], player: int, slot: MamodoSlot, number: str, when: str) -> bool:
    """一次性時點(出場、入墓、開始階段、傷害免疫)的常駐效果被「使えない」擋下時發出 effect_blocked,回傳是否被擋。"""
    sources = effect_block_sources(game, player, slot, number)
    if sources:
        game.emit(batch, "effect_blocked", player=player, card=number, slot=slot.uid, by=sources, when=when)
    return bool(sources)


def partner_effect_block_sources(game: Game, player: int, slot: MamodoSlot | None,
                                 card: str | None = None) -> list[str]:
    """「パートナーの効果を使えない」:擋下 slot 身上搭檔 card 的效果的限制來源卡號——整個玩家的 NO_PARTNER_EFFECTS,
    加上這隻魔物的 EFFECTS_LOCKED(Ex-071;限制綁在魔物上,之後才裝上的搭檔也算,2 張都算)與綁在 card 的
    PARTNER_LOCKED(Ex-054)。slot 為 None 時只看玩家層級。"""
    out = [m.source for m in _restrictions(game, player)
           if m.flag == NO_PARTNER_EFFECTS or (m.flag == EFFECTS_LOCKED and slot is not None
                                               and m.target_slot == slot.uid)
           or (m.flag == PARTNER_LOCKED and slot is not None and m.target_slot == slot.uid
               and card is not None and m.data.get("card") == card)]   # Ex-054:選定時裝著的那張搭檔
    if slot is not None and slot.petrified:                # 石版状態の魔物についたパートナーの効果は使えません
        out.append(slot.top)
    return out + last_page_lock_sources(game, player)     # Ex-051


def last_page_lock_sources(game: Game, player: int) -> list[str]:
    """Ex-051:對手的魔書在最後一頁時,對手場上未被擋下的這類卡使 player 不能用事件卡與搭檔的效果。"""
    opp = 1 - player
    if game.state.players[opp].pos < BOOK_SIZE:
        return []
    return [number for number, _s in _field_cards(game, opp, reg.LAST_PAGE_LOCK)]


def book_hidden(game: Game, owner: int) -> bool:
    """M-079:owner 的魔書不能被對手看(owner 場上有未被擋下的這類卡)。"""
    return bool(_field_cards(game, owner, reg.BOOK_HIDDEN))


_VIEW_BOOK_RE = re.compile(r"相手の魔本(の今のページ)?を見")


def views_opponent_book(card: CardDef) -> bool:
    """效果文含「相手の魔本(の今のページ)を見」:要看對手魔書才能使用的效果(M-079 整張卡不能用,使用者決定)。"""
    return bool(_VIEW_BOOK_RE.search(card.effect_ja or ""))


def outside_page_locked(game: Game, player: int) -> bool:
    """Ex-060:player 不能使用、放出、棄掉、移動自己魔書今のページ(翻開的兩頁)以外的卡
    (對手場上有未被擋下的這類卡)。"""
    return bool(_field_cards(game, 1 - player, reg.OUTSIDE_PAGE_LOCK))


def book_page_reachable(game: Game, player: int, page: int) -> bool:
    """player 的效果能否動到自己魔書的 page(Ex-060 作用中只有翻開的兩頁)。"""
    return page in game.state.players[player].open_pages() or not outside_page_locked(game, player)


def own_book_pages(game: Game, player: int) -> list[int]:
    """player 的效果能選的自己魔書頁(卡片仍在魔書中):平常是全部,Ex-060 作用中只有翻開的兩頁。"""
    ps = game.state.players[player]
    if outside_page_locked(game, player):
        return ps.open_pages()
    return [p for p in range(1, BOOK_SIZE + 1) if p not in ps.consumed_pages]


@functools.cache
def uses_other_pages(number: str) -> bool:
    """卡片的效果樹含「允許從今のページ以外使用卡片」的待命(Ex-060「今のページ以外のページのカードを使う効果」,
    以卡為單位;P-015、P-025、P-037、PR-006、M-037、S-145、Ex-037)。"""
    from .effects import tree as T
    kinds = (T.ScheduleSpellFromAnyPage, T.ScheduleAnyPageUse, T.ScheduleEventFromChosenPage,
             T.ScheduleSpellFromNextSpreads)

    def walk(node) -> bool:
        return isinstance(node, kinds) or any(walk(c) for c in node.children())

    return any(walk(root) for key, root in T.EFFECTS.items() if key.split(":", 1)[0] == number)


def other_pages_blocked(game: Game, player: int, number: str) -> bool:
    """Ex-060:player 不能使用 number 的效果(使用其他頁卡片的效果)。"""
    return uses_other_pages(number) and outside_page_locked(game, player)


def book_damage_effects_blocked(game: Game, player: int) -> str | None:
    """P-053:player 不能使用自己場上卡「傷害對手魔書」的效果(含攻擊);擋下的卡號,沒有時 None。"""
    return next((number for number, _s in _field_cards(game, 1 - player, reg.BLOCK_OPPONENT_BOOK_DAMAGE)), None)


@functools.cache
def deals_opponent_book_damage(effect_id: str) -> bool:
    """效果樹含傷害對手魔書的節點(P-053 擋下的啟動效果:MJ-001 等)。"""
    from .effects import tree as T
    kinds = (T.DamageOpponentBook, T.DamageOpponentBookOutsideBattle)

    def walk(node) -> bool:
        return isinstance(node, kinds) or any(walk(c) for c in node.children())

    root = T.EFFECTS.get(effect_id)
    return root is not None and walk(root)


@functools.cache
def turns_book_back(effect_id: str) -> bool:
    """效果樹含回翻魔書的節點(M-086「魔本をもどす効果」:E-005、P-018、PR-007)。"""
    from .effects import tree as T
    kinds = (T.TurnPagesBack, T.TurnOwnPagesBackOncePerTurn)

    def walk(node) -> bool:
        return isinstance(node, kinds) or any(walk(c) for c in node.children())

    root = T.EFFECTS.get(effect_id)
    return root is not None and walk(root)


def turn_back_effects_blocked(game: Game) -> str | None:
    """M-086:戰鬥階段中,雙方場上有未被擋下的這類卡時,雙方都不能使用回翻魔書的效果;擋下的卡號。"""
    if game.state.phase != BATTLE:
        return None
    return next((number for p in (0, 1) for number, _s in _field_cards(game, p, reg.BLOCK_TURN_BACK_EFFECTS)), None)


def effect_lock(game: Game, player: int, category: str) -> str | None:
    """「相手は〇〇効果を使えない」(M-115 / M-116 / M-117):player 不能使用 category 類的效果時,回傳擋下的卡號。"""
    return next((n for n, _s in _field_cards(game, 1 - player, reg.EFFECT_LOCK) if reg.EFFECT_LOCK[n] == category), None)


def locked_effect_category(game: Game, player: int, effect_id: str) -> str | None:
    """effect_id 的效果內容含 player 目前不能使用的類別時,回傳該類別(整個效果不能使用,比照 M-086)。
    類別由效果樹的節點推導,見 tree.restricted_parts。"""
    from .effects.tree import restricted_parts
    return next((category for category, counts in restricted_parts(effect_id)
                 if counts(game, player) and effect_lock(game, player, category)), None)


EFFECT_LOCK_MESSAGES = {
    "reduce_mp": "對手的效果使你不能使用減少對手 MP 的效果",
    "turn_book": "對手的效果使你不能使用翻對手魔書的效果",
    "turn_back": "對手的效果使你不能使用回翻自己魔書的效果",
}


def deploy_from_book_blocked(game: Game, ctx: dict) -> bool:
    """M-120:ctx["player"] 不能以自己的卡的效果從魔書放出卡。對手的效果使他放出時(E-027)不擋。"""
    return not ctx.get("as_opponent") and bool(_field_cards(game, 1 - ctx["player"], reg.BLOCK_DEPLOY_FROM_BOOK))


def own_mamodo_discard_blocked(game: Game, player: int) -> bool:
    """P-048:player 不能棄掉自己場上的魔物(對手場上有未被擋下的這類卡)。"""
    return bool(_field_cards(game, 1 - player, reg.BLOCK_OWN_MAMODO_DISCARD))


def schedule_own_discard_blocked(game: Game, player: int, number: str) -> bool:
    """P-048:player 不能放出會排定之後棄掉自己的卡(M-047);在放出的時點判斷(使用者 2026-11-29)。"""
    return number in reg.SCHEDULES_OWN_DISCARD and own_mamodo_discard_blocked(game, player)


def name_deploy_blocked(game: Game, player: int, card: CardDef) -> bool:
    """Ex-053:player 不能放出與本回合進自己棄牌區的卡同名的卡(對手場上有未被擋下的這類卡)。"""
    if not _field_cards(game, 1 - player, reg.BLOCK_DISCARDED_NAMES):
        return False
    return any(game.db[n].name_ja == card.name_ja for n in game.state.players[player].discarded_this_turn)


def field_card_locked(game: Game, player: int, fc) -> bool:
    """Ex-054:獨立卡區的這張卡(MJ12)被選定,這回合戰鬥階段中不能用效果。"""
    return fc is not None and any(m.flag == FIELD_LOCKED and m.data.get("field_uid") == fc.uid
                                  for m in _restrictions(game, player))


def partner_effects_blocked(game: Game, player: int, slot: MamodoSlot | None, card: str | None = None) -> bool:
    return bool(partner_effect_block_sources(game, player, slot, card))


def card_effect_blocked(game: Game, player: int, slot: MamodoSlot, number: str) -> bool:
    """「このカードが場にある→」的效果被「使えない」擋下(官方規則書第 42 頁)。專用規則不經過這裡。"""
    return bool(effect_block_sources(game, player, slot, number))


def _opponent_family_blocks(game: Game, player: int) -> list[tuple[str, tuple[str, str]]]:
    """對手場上(搭檔或魔物)有 P-031 類卡、且其效果沒被禁止時:[(該卡號, (被禁止的家族, 事件卡名))]。"""
    opp = 1 - player
    out = []
    for s in game.state.players[opp].slots:
        for card in s.partner_cards:
            if card in reg.BLOCK_OPPONENT_FAMILY and not partner_effects_blocked(game, opp, s, card):
                out.append((card, reg.BLOCK_OPPONENT_FAMILY[card]))
    return out


def _opponent_event_locks(game: Game, player: int) -> list[str]:
    """對手的戰鬥階段中,對手場上使 player 不能使用事件卡的搭檔(P-038;常駐效果,被「使えない」擋下時不算)。"""
    st = game.state
    opp = 1 - player
    if st.phase != BATTLE or st.turn_player != opp:
        return []
    return [card for s in st.players[opp].slots for card in s.partner_cards
            if card in reg.OPPONENT_EVENT_LOCK and not card_effect_blocked(game, opp, s, card)]


def attack_undefendable(game: Game, battle: BattleState) -> bool:
    """此攻擊不能被防禦:旗標(S-019 / P-001 等),或 M-048 的待命且攻擊的合計魔力達門檻(宣告時確定)。"""
    if battle.attack_undefendable:
        return True
    return any(sb.kind == "undefendable_at_total" and sb.owner == battle.attacker
               and sb.data.get("slot_uid") == battle.attack_slot
               and _side_total(game, battle, "attack") >= sb.data.get("min_total", 0)
               for sb in game.state.standby)


def forbid_protection(battle: BattleState, player: int) -> None:
    """本場戰鬥中 player 不能保護魔書與魔物受到的傷害(E-013 / S-035 類「かばうことができない」)。"""
    players = battle.data.setdefault("no_protect", [])
    if player not in players:
        players.append(player)


def damages_opponent_book(card) -> bool:
    """效果文有「相手の魔本にダメージ」的戰術(M-055 的「『相手の魔本にダメージをあたえる』効果の術」)。"""
    return "相手の魔本にダメージ" in (card.effect_ja or "")


def spell_has_untargeted_damage(card) -> bool:
    """S-057 會改變的傷害:沒有指定對象的「相手の魔本にダメージ」。已指定對象的(S-036 / S-101「選んだ魔物すべて」、
    S-058 / S-064「相手の魔物1体を選び」、選擇效果時已選了對象的 S-070)與沒有傷害的(S-019 / S-020,卡頁 FAQ A2)不算。"""
    rider = reg.SPELL_RIDERS.get(card.number)
    return damages_opponent_book(card) and not (rider and rider.chooses_damage_target)


def _protect_anyway(game: Game, player: int, slot: MamodoSlot, item: DamageItem | None = None) -> bool:
    """M-042 / E-031:「かばうことができない」時仍可以這隻魔物保護。限定範圍的(S-155,data["family"])
    只對自己魔書與自己該家族魔物受到的傷害有效,保護者限該家族以外的魔物。"""
    st = game.state

    def covers(m) -> bool:
        fam = m.data.get("mamodo")
        if fam is None:
            return True
        if item is None or shares_name(fam, family(game, slot)):
            return False
        if item["kind"] == "book":
            return True
        target = st.slot_by_uid(item["player"], item.get("slot_uid"))
        return target is not None and shares_name(fam, family(game, target))

    if _field_cards(game, player, reg.PROTECT_ANYWAY):   # M-119
        return True
    return any(m.kind == "protect_anyway" and m.target_player == player and m.active(st.turn_no)
               and m.target_slot in (None, slot.uid) and covers(m) for m in st.modifiers)


def remove_restrictions(game: Game, batch: list[dict], player: int, categories: set, whose: str) -> list[str]:
    """移除持續或待命中、屬於 categories 的限制(整個效果移除)。whose:"self"=只移除作用於 player 的,
    "both"=雙方。回傳被移除效果的來源卡(P-034 / E-036)。"""
    st = game.state
    targets = {player} if whose == "self" else {0, 1}
    removed = [m for m in st.modifiers
               if m.kind == "restriction" and m.target_player in targets
               and RESTRICTION_CATEGORIES.get(m.flag, set()) & categories]
    standbys = [sb for sb in st.standby
                if 1 - sb.owner in targets
                and (STANDBY_CATEGORIES.get(sb.kind, set()) | set(sb.data.get("restricts", ()))) & categories]
    st.modifiers = [m for m in st.modifiers if m not in removed]
    st.standby = [sb for sb in st.standby if sb not in standbys]
    sources = [m.source for m in removed] + [sb.source for sb in standbys]
    game.emit(batch, "restrictions_removed", player=player, sources=sources)
    return sources


# Ex-070「魔物の魔力を上げる」「術の魔力を上げる」「合計魔力を上げる」:持續效果與待命的種類 → 是否提升魔力。
# 新增加魔力的持續效果 / 待命種類時在此加一列(card-effects「取除提升魔力的效果」)。
# 減魔力(amount < 0)、「設為某值」(power_set:M-035 / P-011)不算。
POWER_UP_MODIFIERS = {
    "power": lambda m: m.amount > 0,
    "power_partnered": lambda m: m.amount > 0,                 # E-023
    "power_per_own_mamodo": lambda m: m.amount > 0,            # E-048
    "power_stone_tablet": lambda m: m.amount > 0,              # Ex-069
    "power_all": lambda m: m.amount > 0,                       # Ex-078〜080(減值,不算)
    "attr_power": lambda m: m.amount > 0,                      # S-062
    "spell_named": lambda m: m.data.get("power", 0) > 0,       # PR-010
    "side_power": lambda m: m.amount > 0,                      # MJ-002 / MJ-005
}
POWER_UP_STANDBYS = {
    "spell_bonus": lambda sb: sb.data.get("power_delta", 0) > 0,           # P-007 / P-023(M-008 為減)
    "attack_spell_boost": lambda sb: sb.data.get("power", 0) > 0,          # PR-006
    "spell_page_boost": lambda sb: sb.data.get("power", 0) > 0,            # PR-026 / PR-027
    "attack_power_from_mamodo": lambda sb: True,                           # S-089
    "after_battle": lambda sb: sb.data.get("action") == "attr_power",      # S-062(戰鬥結束時才開始)
}


def raises_power(entry) -> bool:
    """持續效果(Modifier)或待命(Standby)是否為提升魔力的效果(Ex-070)。"""
    from .effects.tree import standby_raises_power
    if isinstance(entry, Modifier):
        test = POWER_UP_MODIFIERS.get(entry.kind)
        return bool(test and test(entry))
    test = POWER_UP_STANDBYS.get(entry.kind)
    return bool(test(entry)) if test else standby_raises_power(entry)


def remove_power_ups(game: Game, batch: list[dict], player: int) -> list[str]:
    """取除雙方持續或待命中的提升魔力效果;同一個效果編號的其他紀錄一併取除(整個效果取除,
    game-engine「效果編號」)。回傳被取除效果的來源卡(Ex-070)。"""
    st = game.state
    hits = [e for e in (*st.modifiers, *st.standby) if raises_power(e)]
    uses = {e.use_id for e in hits if e.use_id is not None}

    def removed(e) -> bool:
        return any(e is h for h in hits) or (e.use_id is not None and e.use_id in uses)

    gone = [e for e in (*st.modifiers, *st.standby) if removed(e)]
    st.modifiers = [m for m in st.modifiers if not removed(m)]
    st.standby = [sb for sb in st.standby if not removed(sb)]
    sources = list(dict.fromkeys(e.source for e in gone))
    game.emit(batch, "power_ups_removed", player=player, sources=sources)
    return sources


def event_limit(game: Game, player: int) -> int:
    """本回合可使用的事件卡張數:1,或效果提高後的張數(E-029:含自己 3 張)。"""
    st = game.state
    return max([1] + [m.amount for m in st.modifiers
                      if m.kind == "event_limit" and m.target_player == player and m.active(st.turn_no)])


def event_cost_breakdown(game: Game, player: int, card: CardDef, any_page_delta: int = 0,
                         any_page_source: str | None = None) -> tuple[int, list[dict]]:
    """事件卡的費用與逐項明細:卡面費用 + 對手場上 M-040 / M-111 等的加成(效果被禁的不算)+ 從其他頁使用的增減(Ex-037);
    之後自己 MP 0 時 M-101 使費用 1 以下的變 0,最後對手的 M-098 使費用 0 的變 2(card-effects「事件卡的費用調整」)。"""
    items = [_item("card", card.number, card.cost or 0)]
    for s in game.state.players[1 - player].slots:
        amount = reg.OPPONENT_EVENT_COST.get(s.top, 0)
        if s.top in reg.OPPONENT_EVENT_COST_OWN_BATTLE and not (
                in_battle_phase(game) and game.state.turn_player == 1 - player):   # M-111:持有者的戰鬥階段
            continue
        if amount and not card_effect_blocked(game, 1 - player, s, s.top):
            items.append(_item("opponent_event", s.top, amount))
    if any_page_delta:
        items.append(_item("any_page_cost", any_page_source, any_page_delta))
    cost = sum(i["amount"] for i in items)
    if cost > 0 and game.state.players[player].mp == 0:
        free = next((n for n, _s in _field_cards(game, player, reg.FREE_EVENTS_AT_ZERO_MP)
                     if cost <= reg.FREE_EVENTS_AT_ZERO_MP[n]), None)
        if free is not None:                              # M-101
            items.append(_item("cost_zero", free, -cost))
            cost = 0
    if cost == 0:
        up = next((n for n, _s in _field_cards(game, 1 - player, reg.OPPONENT_FREE_EVENT_COST)), None)
        if up is not None:                                # M-098
            items.append(_item("opponent_event", up, reg.OPPONENT_FREE_EVENT_COST[up]))
            cost = reg.OPPONENT_FREE_EVENT_COST[up]
    return cost, items


def event_cost(game: Game, player: int, card: CardDef, any_page_delta: int = 0) -> int:
    """事件卡的費用(見 event_cost_breakdown)。"""
    return event_cost_breakdown(game, player, card, any_page_delta)[0]


def reveals_open_pages(game: Game, viewer, player: int) -> bool:
    """viewer 看得到 player 翻開的頁(P-024 在 viewer 場上)。"""
    if viewer not in (0, 1) or viewer == player or book_hidden(game, player):   # M-079
        return False
    return any(number in reg.REVEAL_OPPONENT_PAGES and not card_effect_blocked(game, viewer, s, number)
               for s in game.state.players[viewer].slots for number in (s.top, *s.partner_cards))


def _full_immune(game: Game, player: int) -> str | None:
    """S-037/038/041:自己魔書與所有魔物本回合不受傷害與負傷;生效時回傳來源卡號,否則 None。"""
    return next((m.source for m in game.state.modifiers if m.kind == "full_immune" and m.target_player == player
                 and m.active(game.state.turn_no)), None)


def _named_immune(game: Game, item: DamageItem) -> str | None:
    """PR-009:受傷害的是持有者的魔書(data["book"])或指定家族的魔物時,回傳來源卡號,否則 None。"""
    st = game.state
    player = item["player"]
    slot = st.slot_by_uid(player, item["slot_uid"]) if item["kind"] == "slot" else None
    for m in st.modifiers:
        if m.kind == "named_immune" and m.target_player == player and m.active(st.turn_no):
            if (m.data.get("book") and item["kind"] == "book") or (
                    slot is not None and shares_name(mamodo_name(game, slot), m.data.get("mamodo"))):
                return m.source
    return None


def spell_cost(game: Game, player: int, page: int, card: CardDef, slot: MamodoSlot | None = None,
               *, discount: bool = True, attack: bool = False) -> int:
    """戰術卡費用。「某魔物的戰術」類的費用效果(P-005 / M-008)依 card-effects「『〇〇の術』的判定」:
    戰術屬於該魔物,或由該魔物使用。slot 為使用的魔物;未指定時(畫面顯示、非戰鬥戰術)取自己場上可使用此戰術的魔物中最低的費用。
    discount=False 時不計可選的減費(M-008「1低いコストで使うことができる」選擇不使用時)。
    attack=True:攻擊時使用(PR-015「自分が攻撃で使う…の術」)。"""
    return spell_cost_breakdown(game, player, page, card, slot, discount=discount, attack=attack)[0]


def display_attack(game: Game, player: int, card: CardDef) -> bool:
    """畫面與 NPC 的費用是否以攻擊時計算:可以攻擊的戰術在自己的回合(攻擊只在自己的回合、防禦只在對手的回合)。"""
    return card.can_attack() and game.state.turn_player == player


def spell_cost_breakdown(game: Game, player: int, page: int, card: CardDef, slot: MamodoSlot | None = None,
                         *, discount: bool = True, attack: bool = False) -> tuple[int, list[dict]]:
    """戰術卡費用與逐項明細(各項加總等於費用);使用魔物的取法同 spell_cost,未指定時取費用最低的那隻。"""
    if slot is not None:
        return _spell_cost_items(game, player, page, card, slot, discount, attack)
    users = [s for s in game.state.players[player].slots
             if card.is_command_spell or _spell_usable_by(game, player, s, card)]
    free = [s for s in users if not spell_block(game, player, s, card=card)]
    users = free or users   # 被封鎖的魔物不能使用;全被封鎖時只作顯示
    if not users:
        return _spell_cost_items(game, player, page, card, None, discount, attack)
    return min((_spell_cost_items(game, player, page, card, s, discount, attack) for s in users),
               key=lambda r: r[0])


def _base_spell_cost_items(game: Game, player: int, page: int, card: CardDef,
                           slot: MamodoSlot | None) -> list[dict]:
    """「本来のコスト」的明細:印刷費用,經最後一頁(ADV)與 S-088 / P-005 / Ex-007 類「本来のコストを0にする」調整
    (有多個時以最後一個寫成一項調整),再加上本來費用的增減(PR-010 / Ex-035,不低於 0)。"""
    ps = game.state.players[player]
    printed = card.cost or 0
    names = spell_names(game, card, slot)
    zero = None   # (kind, source)
    if page == BOOK_SIZE and ps.pos == BOOK_SIZE:
        zero = ("last_page", None)  # ADV:最後一頁的戰術本來費用為 0
    for sb in game.state.standby:
        if sb.kind == "spell_base_cost_zero" and sb.owner == player:
            zero = ("base_zero", sb.source)  # S-088:本回合下一場戰鬥自己的戰術本来のコスト為 0
    for m in game.state.modifiers:
        if (m.kind == "spell_cost_zero" and m.target_player == player
                and m.active(game.state.turn_no) and names_of(m.data.get("mamodo")) & names):
            zero = ("base_zero", m.source)
    deltas = []
    for sb in _spell_bonus_standbys(game, player, card, slot):   # Ex-007 類:下一場戰鬥中「某魔物の術」1 張
        if sb.data.get("base_zero"):
            zero = ("base_zero", sb.source)
        elif sb.data.get("base_delta"):
            deltas.append(_item("base_delta", sb.source, sb.data["base_delta"]))
    deltas += [_item("base_delta", m.source, m.data["cost"])
               for m in _spell_named_modifiers(game, player, card) if m.data.get("cost")]
    items = [_item("card", card.number, printed)]
    if zero and printed:
        items.append(_item(zero[0], zero[1], -printed))
    base = sum(i["amount"] for i in items)
    for d in deltas:
        if base + d["amount"] < 0:   # 本来のコストは 0 より小さくはならない
            d = dict(d, amount=-base)
        if d["amount"]:
            items.append(d)
            base += d["amount"]
    return items


def _base_spell_cost_by(game: Game, player: int, page: int, card: CardDef, slot: MamodoSlot | None) -> int:
    """「本来のコスト」:印刷費用,經最後一頁(ADV)與 P-005「本来のコストを0にする」調整。"""
    return sum(i["amount"] for i in _base_spell_cost_items(game, player, page, card, slot))


def _spell_bonus_standbys(game: Game, player: int, card: CardDef, slot: MamodoSlot | None) -> list[Standby]:
    """作用於「某魔物的戰術」的費用待命(M-008、Ex-007 類):card 由 slot 使用時算是該魔物的戰術者。"""
    names = spell_names(game, card, slot)
    return [sb for sb in game.state.standby
            if sb.kind == "spell_bonus" and sb.owner == player and names_of(sb.data.get("mamodo")) & names]


def _spell_cost_items(game: Game, player: int, page: int, card: CardDef, slot: MamodoSlot | None,
                      discount: bool = True, attack: bool = False) -> tuple[int, list[dict]]:
    items = _base_spell_cost_items(game, player, page, card, slot)
    base = sum(i["amount"] for i in items)
    lowered = False   # 「本来より1低いコスト」(M-008 / P-052):同時時仍是本来 -1
    for sb in _spell_bonus_standbys(game, player, card, slot):
        delta = sb.data.get("cost_delta", 0)
        if delta and (discount or not sb.data.get("optional")):
            items.append(_item("cost_bonus", sb.source, delta))
            lowered = lowered or (delta < 0 and sb.data.get("optional"))
    for number, delta in _family_attr_sources(game, player, slot, card):
        amount = max(delta, -base)                        # 本来為 0 時沒有作用
        if amount and not lowered:
            items.append(_item("cost_bonus", number, amount))
            lowered = True
    cost = sum(i["amount"] for i in items)
    if cost < 0:  # 費用不低於 0
        items.append(_item("cost_floor", None, -cost))
        cost = 0
    sb = _opponent_spell_cost_up(game, player)
    if sb is not None:                                    # P-056:對手下一張戰術費用 +N
        items.append(_item("cost_bonus", sb.source, sb.data["amount"]))
        cost += sb.data["amount"]
    if attack:                                            # PR-015:其他增減(含 P-056)都算完後,不低於 floor
        for number, (names, amount, floor) in _attack_spell_cost_down(game, player, card, slot):
            down = min(amount, max(0, cost - floor))
            if down:
                items.append(_item("cost_bonus", number, -down))
                cost -= down
    st = game.state
    named = next((m for m in st.modifiers if m.kind == "spell_cost_zero_named" and m.target_player == player
                  and m.active(st.turn_no) and card.name_ja in m.data.get("names", ())), None)
    if named is not None and cost > 0:   # S-159「コストは0になる」:最終費用為 0
        items.append(_item("cost_zero", named.source, -cost))
        cost = 0
    if (card.number in reg.SECOND_USE_FREE and cost > 0
            and st.players[player].spell_page_uses.get(page, 0) == 1):   # S-210「2回目に使うとき…コストは0」
        items.append(_item("cost_zero", card.number, -cost))
        cost = 0
    return max(0, cost), items


def _family_attr_sources(game: Game, player: int, slot: MamodoSlot | None, card: CardDef) -> list[tuple[str, int]]:
    """P-052:player 場上未被擋下、使 slot 的家族能用 card 屬性戰術的常駐效果 [(卡號, 本来のコスト增減)]。"""
    if slot is None or slot.petrified or not card.attr_name:
        return []
    fam = family(game, slot)
    return [(number, reg.FAMILY_ATTR_SPELLS[number][2])
            for number, _s in _field_cards(game, player, reg.FAMILY_ATTR_SPELLS)
            if shares_name(reg.FAMILY_ATTR_SPELLS[number][0], fam) and reg.FAMILY_ATTR_SPELLS[number][1] == card.attr_name]


def _attack_spell_cost_down(game: Game, player: int, card: CardDef, slot: MamodoSlot | None) -> list:
    """PR-015:player 場上未被擋下、對 card(由 slot 使用)適用的攻擊減費 [(卡號, (names, amount, floor))]。
    名稱判定同「某魔物的戰術」(spell_names)。"""
    names = spell_names(game, card, slot)
    return [(number, reg.ATTACK_SPELL_COST_DOWN[number])
            for number, _s in _field_cards(game, player, reg.ATTACK_SPELL_COST_DOWN)
            if frozenset(reg.ATTACK_SPELL_COST_DOWN[number][0]) & names]


def _opponent_spell_cost_up(game: Game, player: int) -> Standby | None:
    """P-056:對手設定、使 player 下一張使用的戰術卡費用增加的待命。"""
    return next((sb for sb in game.state.standby
                 if sb.kind == "opponent_spell_cost_up" and sb.owner == 1 - player), None)


def _consume_spell_cost_up(game: Game, batch: list[dict], player: int) -> None:
    """player 使用戰術卡(付費)時消耗 P-056 的待命;之後被無效也算用過。"""
    for sb in _consume_standby(game, "opponent_spell_cost_up", lambda s: s.owner == 1 - player):
        game.emit(batch, "standby_resolved", card=sb.source, kind=sb.kind)


def _spell_cost_by(game: Game, player: int, page: int, card: CardDef, slot: MamodoSlot | None,
                   discount: bool = True, attack: bool = False) -> int:
    return _spell_cost_items(game, player, page, card, slot, discount, attack)[0]


def _optional_discount(game: Game, player: int, page: int, card: CardDef, slot: MamodoSlot) -> bool:
    """M-008:使用的魔物有可選的減費待命,且「本来のコスト」至少 1(本来為 0 時無法「1低いコスト」)。"""
    return (any(sb.data.get("optional") for sb in _spell_bonus_standbys(game, player, card, slot))
            and _base_spell_cost_by(game, player, page, card, slot) >= 1)


def pay_mp(game: Game, batch: list[dict], player: int, amount: int, reason: str) -> None:
    if amount == 0:
        return
    ps = game.state.players[player]
    ps.mp -= amount
    game.emit(batch, "mp_changed", player=player, delta=-amount, mp=ps.mp, reason=reason)


def gain_mp(game: Game, batch: list[dict], player: int, amount: int, reason: str, by: int | None = None) -> None:
    """player 的 MP 增加。by 為造成增加的效果擁有者(None = 非效果);戰鬥階段中自己的效果
    不能使有 P-020 的玩家 MP 增加。"""
    if amount == 0:
        return
    if amount > 0:
        player, by = _replace_mp_gain(game, batch, player, amount, by)
    from .effects.primitives import battle_phase_mp_lock
    if by == player and amount > 0 and battle_phase_mp_lock(game, player):
        game.emit(batch, "mp_gain_prevented", player=player, source=reason)
        return
    amount = _allowed_mp_gain(game, batch, player, amount)
    if amount == 0:
        return
    ps = game.state.players[player]
    ps.mp += amount
    game.emit(batch, "mp_changed", player=player, delta=amount, mp=ps.mp, reason=reason)


def in_battle_phase(game: Game) -> bool:
    """「バトルフェイズ中」:phase 為戰鬥階段(結束階段是 END,不算)。"""
    return game.state.phase == BATTLE


MAX_MP_GAIN_REPLACEMENTS = 100   # 安全上限:不是規則(來回替代每輪都要擲出正面),超過代表引擎有誤


def _replace_mp_gain(game: Game, batch: list[dict], player: int, amount: int, by: int | None) -> tuple[int, int | None]:
    """game-engine「MP 增加的替代」:戰鬥階段中 player 的 MP 增加 amount 之前,player 的對手場上的替代效果
    (M-089)依魔物槽順序判斷;成立時改成持有者增加(算持有者自己的效果),再讓新接受者的對手判斷,直到沒有成立。
    回傳 (實際的接受者, 造成增加的效果擁有者)。替代效果的擲硬幣可以停下(_settle_nested_choices)。"""
    from .effects.tree import run_effect
    st = game.state
    if not reg.MP_GAIN_REPLACEMENT or not in_battle_phase(game):
        return player, by
    for _ in range(MAX_MP_GAIN_REPLACEMENTS):
        owner = 1 - player
        replaced = False
        for slot in list(st.players[owner].slots):
            number = slot.top
            if number not in reg.MP_GAIN_REPLACEMENT or card_effect_blocked(game, owner, slot, number):
                continue
            game.mp_gain_replaced_by = None
            before = st.pending
            run_effect(game, batch, reg.MP_GAIN_REPLACEMENT[number],
                       {"player": owner, "source": number, "self_slot": slot.uid,
                        "recipient": player, "amount": amount})
            game._settle_nested_choices(batch, before)
            if game.mp_gain_replaced_by == owner:
                game.mp_gain_replaced_by = None
                game.emit(batch, "mp_gain_replaced", from_player=player, to_player=owner, amount=amount,
                          source=number)
                player, by, replaced = owner, owner, True
                break
        if not replaced or st.phase == GAME_OVER:
            return player, by
    raise RuntimeError(f"MP 增加的替代超過 {MAX_MP_GAIN_REPLACEMENTS} 次")


def mp_cap(game: Game) -> tuple[int, str] | None:
    """雙方場上生效中的 MP 上限(M-102)中最小的 (上限, 來源卡);沒有時 None。"""
    caps = [(cap, s.top) for p in (0, 1) for s in game.state.players[p].slots
            if (cap := reg.MP_CAP.get(s.top)) is not None and not card_effect_blocked(game, p, s, s.top)]
    return min(caps) if caps else None


def refund_mp(game: Game, batch: list[dict], player: int, amount: int) -> None:
    """退回費用(E-052、M-096 等):不是效果使 MP 增加(P-044 擋不住、不計紀錄),但不超過 M-102 的上限。"""
    ps = game.state.players[player]
    cap = mp_cap(game)
    if cap is not None:
        amount = min(amount, max(0, cap[0] - ps.mp))
    if amount <= 0:
        return
    ps.mp += amount
    game.emit(batch, "mp_changed", player=player, delta=amount, mp=ps.mp, reason=REFUND_REASON)


def _allowed_mp_gain(game: Game, batch: list[dict], player: int, amount: int) -> int:
    """game-engine「MP 增加的限制」:P-044「MPをふやせない」擋下全部;M-076 使對手開始階段增加的合計不超過上限。
    回傳實際可增加的量(擋下的部分發 mp_gain_prevented),並累計開始階段增加的 MP。"""
    if amount <= 0:
        return amount
    st = game.state
    ps = st.players[player]
    blocker = next((m.source for m in _restrictions(game, player) if m.flag == NO_MP_GAIN), None)
    allowed = 0 if blocker else amount
    why, cap_value = "no_gain", None   # 紀錄文字依擋下的原因(P-044 / M-076 / M-102)
    if allowed and st.phase == START and player == st.turn_player:
        caps = [(cap, s.top) for s in st.players[1 - player].slots
                if (cap := reg.START_PHASE_MP_CAP.get(s.top)) is not None
                and not card_effect_blocked(game, 1 - player, s, s.top)]
        if caps:
            cap, start_blocker = min(caps)
            limited = min(allowed, max(0, cap - ps.start_phase_mp_total))
            if limited < allowed:
                allowed, blocker, why, cap_value = limited, start_blocker, "start_cap", cap
    if allowed and (limit := mp_cap(game)) is not None and ps.mp + allowed > limit[0]:
        allowed = max(0, limit[0] - ps.mp)
        (cap_value, blocker), why = limit, "cap"
    if allowed < amount:
        game.emit(batch, "mp_gain_prevented", player=player, source=blocker, why=why,
                  **({"cap": cap_value} if cap_value is not None else {}))
    if st.phase == START and player == st.turn_player:
        ps.start_phase_mp_total += allowed
    return allowed


def flip_coin(game: Game, batch: list[dict], player: int, source: str) -> bool:
    result = game.rng.random() < 0.5
    game.emit(batch, "coin_flipped", player=player, result="heads" if result else "tails", source=source)
    return result


def mamodo_in_play_count(game: Game, player: int) -> int:
    return len(game.state.players[player].slots)


def same_name_copies(game: Game, player: int, card: CardDef) -> int:
    """場上與 card 同名的魔物(視為另一魔物的卡依其視為的名稱,M-047)或搭檔數。魔物以去掉 ( ) 的名稱(家族)比對,
    ( ) 內不同也算同名(game-engine「場上卡片的放出與上限」);場上有 ( ) 內不同的同名魔物時,同名上限的例外
    (M-024)不適用,回傳值至少為 card 的上限。"""
    slots = game.state.players[player].slots
    if card.type == MAMODO:
        same = [s for s in slots if shares_name(family(game, s), card.related_mamodo)]   # W 魔物:任一名稱重疊
        if any(mamodo_name(game, s) != card.name_ja for s in same):
            return max(len(same), reg.MAX_COPIES.get(card.number, 1))
        return len(same)
    return sum(1 for s in slots for p in s.partner_cards if game.db[p].name_ja == card.name_ja)


def same_name_in_play(game: Game, player: int, card: CardDef) -> bool:
    return same_name_copies(game, player, card) > 0


def to_discard(ps: PlayerState, number: str) -> None:
    """入墓統一入口:同時記錄「本回合入墓」(E-022 等效果查詢)。"""
    ps.discard.append(number)
    ps.discarded_this_turn.append(number)


def discard_field_card(game: Game, batch: list[dict], player: int, fc: FieldCard, reason: str,
                       source: str | None = None) -> str:
    """把 player 獨立卡區的 fc 棄掉(MJ12 的「このカードを捨て札にする」、Ex-074)。"""
    ps = game.state.players[player]
    ps.field_cards = [f for f in ps.field_cards if f.uid != fc.uid]
    to_discard(ps, fc.card)
    game.emit(batch, "card_discarded", player=player, card=fc.card, zone="field", reason=reason, field_uid=fc.uid,
              **({"source": source} if source else {}))
    return fc.card


def discard_attached_partner(game: Game, batch: list[dict] | None, player: int, slot: MamodoSlot, card: str,
                             reason: str, source: str | None = None) -> str:
    """把 player 的 slot 所裝的搭檔 card 棄掉,進持有者的捨て札(M-058 借來的搭檔進對手的,
    game-engine「場上卡片的持有者」)。batch 為 None 時不發事件(還原時補回,事件已在當時發出)。"""
    pc = slot.partner_of(card)
    number = pc.card
    owner = player if pc.owner is None else pc.owner
    slot.partners.remove(pc)
    game.state.modifiers = [m for m in game.state.modifiers   # PR-014:保護綁在那張搭檔,離場就結束
                            if not (m.kind == "partner_guard" and m.target_slot == slot.uid
                                    and m.data.get("card") == number)]
    to_discard(game.state.players[owner], number)
    if batch is not None:
        game.emit(batch, "card_discarded", player=player, card=number, zone="partner", reason=reason,
                  slot=slot.uid, owner=owner, **({"source": source} if source else {}))
    return number


# ---------------------------------------------------------------- 指令入口

def submit(game: Game, command: dict) -> list[dict]:
    if game.suspended is not None:
        return _answer_suspended(game, command)
    snapshot = _suspend_snapshot(game)
    if snapshot is None:
        batch = _submit(game, command)
        _after_command(game, batch)
        if command.get("type") != "choose":
            _record_action(game, batch, command)
        return batch
    return _run_replayable(game, command, snapshot, answers=[], tape=[], published=0)


# ---------------------------------------------------------------- 誘發效果的中途決策(快照重跑)

def _suspend_snapshot(game: Game) -> bytes | None:
    """這個指令可能因誘發的效果停下時,存指令開始前的快照;否則 None(不錄亂數)。雙方的魔書、場上與棄牌區
    有可停下的誘發卡,或有 2 種以上要排順序的卡(同時誘發時要詢問)時存。
    大部分的快照用不到(NPC 試算時每個指令都存),所以先以 pickle 存成位元組(比 deepcopy 快很多),
    停下時才由 _load_snapshot 還原成物件。"""
    cards: set[str] = set()
    for ps in game.state.players:
        cards.update(ps.book, ps.discard)
        for s in ps.slots:
            cards.update(s.stack, s.partner_cards)
    if not cards & reg.SUSPENDING_CARDS and len(cards & reg.orderable_cards()) < 2:
        return None
    return pickle.dumps({"state": game.state, "jammer": game.jammer, "jammer_coin": game.jammer_coin,
                         "events_len": len(game.events)}, pickle.HIGHEST_PROTOCOL)


def _load_snapshot(snapshot: bytes | dict) -> dict:
    """_suspend_snapshot 的位元組還原成 game.suspended["snapshot"] 的內容;重跑時已經是物件,原樣回傳。"""
    return pickle.loads(snapshot) if isinstance(snapshot, bytes) else snapshot


def _restore_snapshot(game: Game, snapshot: dict) -> None:
    """就地還原到快照(GameState 物件本身不換,外部持有的參照照常可用;其下的物件換成快照的副本)。"""
    game.state.__dict__.update(copy.deepcopy(snapshot["state"]).__dict__)
    game.jammer = copy.deepcopy(snapshot["jammer"])
    game.jammer_coin = copy.deepcopy(snapshot["jammer_coin"])
    del game.events[snapshot["events_len"]:]


def _run_replayable(game: Game, command: dict, snapshot: bytes | dict, *, answers: list, tape: list,
                    published: int) -> list[dict]:
    """在快照之上執行(或重跑)command:亂數先回放 tape,誘發效果的決策依序套用 answers。
    中止時保留執行到一半的盤面並記錄 game.suspended;回傳 published 之後的事件。"""
    rng = TapeRng(game.rng, tape)
    game.rng, game.replay_answers = rng, list(answers)
    batch: list[dict] = []
    try:
        _submit(game, command, batch)
        _after_command(game, batch)
        suspended = False
    except TriggerSuspended:
        suspended = True
    finally:
        game.rng = rng.inner
        left, game.replay_answers = game.replay_answers, None
    if left:
        raise RuntimeError(f"重跑不一致:還有 {len(left)} 個答案沒有用到")
    if rng.replay:
        raise RuntimeError("重跑不一致:錄下的亂數沒有用完")
    if suspended:
        game.suspended = {"snapshot": _load_snapshot(snapshot), "command": command, "answers": answers,
                          "tape": rng.tape, "published": len(batch)}
    else:
        game.suspended = None
        if command.get("type") != "choose":
            _record_action(game, batch, command)
    return batch[published:]


def _answer_suspended(game: Game, command: dict) -> list[dict]:
    """回答中止中的誘發效果的決策:還原快照,帶著目前為止的答案重跑原本的指令。
    回答不合法時恢復中止時的盤面並保留決策。"""
    st, sus = game.state, game.suspended
    if command.get("type") != "choose" or command.get("player") != st.pending.player:
        raise IllegalCommand("choice.required", "等待玩家決策中")
    partial = {"state": copy.deepcopy(st), "jammer": copy.deepcopy(game.jammer),
               "jammer_coin": copy.deepcopy(game.jammer_coin), "events_len": len(game.events)}
    partial_events = game.events[sus["snapshot"]["events_len"]:]
    _restore_snapshot(game, sus["snapshot"])
    try:
        return _run_replayable(game, sus["command"], sus["snapshot"], answers=sus["answers"] + [command.get("value")],
                               tape=sus["tape"], published=sus["published"])
    except IllegalCommand:
        _restore_snapshot(game, {**partial, "events_len": sus["snapshot"]["events_len"]})
        game.events.extend(partial_events)
        game.suspended = sus
        raise


def _after_command(game: Game, batch: list[dict]) -> None:
    """指令處理完、沒有待決事項與待詢問的ジャマー時:M-077 的「このバトルフェイズを終了する」。"""
    if game.state.pending is None and game.jammer is None and game.state.phase != GAME_OVER:
        _end_battle_phase_by_effect(game, batch)


def _record_action(game: Game, batch: list[dict], command: dict) -> None:
    """行動(非 choose 的指令)處理完:累計 action_seq,並記下行動者這次以效果使自己增加的 MP(Ex-025「直後」)。
    開始階段的翻頁與開始階段效果不是行動的效果,不記。"""
    st = game.state
    st.action_seq += 1
    player = command.get("player")
    if command.get("type") == "flip_pages" or player not in (0, 1):
        return
    gain = sum(e["delta"] for e in batch if e["type"] == "mp_changed" and e["player"] == player and e["delta"] > 0
               and e.get("reason") != REFUND_REASON)
    if gain > 0:
        st.players[player].last_effect_mp_gain = {"amount": gain, "seq": st.action_seq}


def opponent_just_gained_mp(game: Game, player: int) -> int:
    """對手上一個行動以效果使自己增加的 MP;那之後已有其他行動時為 0(Ex-025)。"""
    rec = game.state.players[1 - player].last_effect_mp_gain
    return rec["amount"] if rec and rec["seq"] == game.state.action_seq else 0


def _end_battle_phase_by_effect(game: Game, batch: list[dict]) -> None:
    """M-077「このバトルフェイズを終了する」:效果與干擾的詢問都解決後(干擾無效時待命已隨快照消失)進入結束階段。"""
    st = game.state
    sb = next((s for s in st.standby if s.kind == "end_battle_phase"), None)
    if sb is None or st.phase != BATTLE or st.battle is not None or st.battle_in is not None:
        return
    st.standby.remove(sb)
    game.emit(batch, "standby_resolved", card=sb.source, kind=sb.kind)
    _end_phase(game, batch)


def _submit(game: Game, command: dict, batch: list[dict] | None = None) -> list[dict]:
    st = game.state
    if st.phase == GAME_OVER:
        raise IllegalCommand("game.over", "對局已結束")
    ctype = command.get("type")
    player = command.get("player")
    if player not in (0, 1):
        raise IllegalCommand("command.player", "指令須帶 player 欄位(0/1)")
    batch = [] if batch is None else batch

    if st.pending is not None:
        if ctype != "choose" or player != st.pending.player:
            raise IllegalCommand("choice.required", "等待玩家決策中")
        _handle_choose(game, batch, command)
        _offer_jammer_if_ready(game, batch)
        return batch

    if ctype == "choose":
        raise IllegalCommand("choice.none", "目前沒有待決策事項")

    if st.phase == START:
        if ctype != "flip_pages":
            raise IllegalCommand("phase.start", "開始階段只能翻頁(flip_pages 0-3)")
        _flip_pages(game, batch, player, command)
        return batch

    if st.phase != BATTLE:
        raise IllegalCommand("phase.invalid", f"目前階段 {st.phase} 不可行動")

    # --- 戰鬥中 ---
    if st.battle is not None:
        _battle_command(game, batch, player, command)
        return batch

    # --- 進入戰鬥確認中:僅非回合玩家可回應 ---
    if st.battle_in is not None:
        _battle_in_response(game, batch, player, command)
        return batch

    # --- 非戰鬥中 ---
    if player != st.action_player:
        raise IllegalCommand("priority.other", "現在不是你的行動時機")
    if ctype == "pass":
        st.consecutive_passes += 1
        game.emit(batch, "passed", player=player)
        if st.consecutive_passes >= 2:
            _end_phase(game, batch)
        else:
            st.action_player = 1 - player
        return batch
    _do_action(game, batch, player, command)
    st.consecutive_passes = 0
    st.battle_phase_acted = True   # PR-005:行動成功執行後(單純 pass 不算)
    # 行動後優先權交替(宣告攻擊除外;pending 決策不影響輪替,決策期間指令本就被擋)
    if st.battle_in is None and st.battle is None:
        st.action_player = 1 - player
    return batch


# ---------------------------------------------------------------- 開始階段

def _flip_pages(game: Game, batch: list[dict], player: int, command: dict) -> None:
    st = game.state
    if player != st.turn_player:
        raise IllegalCommand("priority.turn", "只有回合玩家能在開始階段翻頁")
    count = command.get("count")
    if not isinstance(count, int) or not 0 <= count <= 3:
        raise IllegalCommand("flip.count", "開始階段最多翻 3 張")
    ps = st.players[player]
    if ps.pos + 2 * count > BOOK_SIZE:
        raise IllegalCommand("flip.too_far", "不能翻超過魔書最後一頁")
    if count:
        ps.pos += 2 * count
        gained = 0 if st.turn_no == 1 else 2 * count   # 大會規則:先攻の1ターン目はページをめくってもMPを増やせない
        gained = _allowed_mp_gain(game, batch, player, gained)   # P-044 / M-076
        ps.mp += gained
        game.emit(batch, "pages_flipped", player=player, count=count, pos=ps.pos, mp_gained=gained)
    # 開始階段效果解決(翻頁之後)
    for number, fn in list(reg.START_PHASE.items()):
        for slot in list(ps.slots):
            if slot.top == number and not note_effect_blocked(game, batch, player, slot, number, "start_phase"):
                fn(game, batch, player, slot)
    for sb in [s for s in st.standby if s.kind == "start_phase" and s.created_turn < st.turn_no
               and (not s.data.get("own_start") or s.owner == player)]:   # M-067:擁有者的開始階段
        st.standby.remove(sb)
        reg.CHOICE_RESOLVERS[sb.data["callback"]](game, batch, None, sb.data)
    st.phase = BATTLE
    st.action_player = st.turn_player
    st.consecutive_passes = 0
    st.battle_phase_acted = False
    game.emit(batch, "phase_changed", phase=BATTLE, turn=st.turn_no)


# ---------------------------------------------------------------- 非戰鬥行動

def _do_action(game: Game, batch: list[dict], player: int, command: dict) -> None:
    ctype = command.get("type")
    if ctype == "play_card":
        _play_card(game, batch, player, command)
    elif ctype == "use_field_ability":
        _use_field_ability(game, batch, player, command, in_battle=False)
    elif ctype == "use_borrowed_effect":
        _use_borrowed_effect(game, batch, player, in_battle=False)
    elif ctype == "use_book_card":
        _use_book_card(game, batch, player, command)
    elif ctype == "declare_attack":
        _declare_attack(game, batch, player, command)
    elif ctype == "use_action_effect":
        _use_action_effect(game, batch, player, command)
    else:
        raise IllegalCommand("command.unknown", f"未知指令 {ctype}")


def _use_action_effect(game: Game, batch: list[dict], player: int, command: dict) -> None:
    """「1アクションを使って…捨て札にできる」(M-046 / P-020):戰鬥階段的非戰鬥中以 1 個行動棄掉自己的卡
    (規則頁「1アクションを使って」)。不是「使用效果」,不受效果限制、不觸發ジャマー。"""
    st = game.state
    zone = command.get("zone")
    slot = st.slot_by_uid(player, command.get("slot_uid", -1))
    if zone not in ("mamodo", "partner") or slot is None:
        raise IllegalCommand("action_effect.target", "找不到指定的場上卡片")
    number = slot.top if zone == "mamodo" else command_partner(slot, command, "action_effect")
    what = reg.ACTION_DISCARD.get(number) if number else None
    if what is None or (what == "top") != (zone == "mamodo") or (what == "top" and len(slot.stack) < 2):
        raise IllegalCommand("action_effect.none", "這張卡沒有以 1 個行動使用的效果")
    if what == "top" and own_mamodo_discard_blocked(game, player):
        raise IllegalCommand("action_effect.own_discard_blocked", "對手的效果使你不能棄掉自己場上的魔物")   # P-048
    if what == "partner" and partner_discard_blocked(game, player):
        _raise_ability_block("partner_no_discard")                                                  # M-107
    game.emit(batch, "action_effect_used", player=player, card=number, slot=slot.uid, zone=zone)
    if what == "top":
        _detach_top(game, batch, player, slot, reason="action")
    else:
        discard_attached_partner(game, batch, player, slot, number, reason="action")


def _require_open_page(game: Game, player: int, page) -> str:
    ps = game.state.players[player]
    if not isinstance(page, int) or page not in ps.open_pages():
        raise IllegalCommand("page.not_open", "該頁未翻開或卡片已不在魔書中")
    return ps.card_at(page)


PLAY_BLOCK_MESSAGES = {
    "spell_only": "此卡只能經由指定戰術卡疊放",
    "no_base": "場上沒有可疊放的變身前魔物",
    "field_full": "場上魔物已達 3 隻",
    "same_name": "同名的卡已達同場上限",
    "no_mamodo": "對應魔物不在自己場上",
    "partner_exists": "該魔物已裝有搭檔卡",
    "mamodo_petrified": "石版状態的魔物不能裝上搭檔",
    "not_field_card": "只能放出魔物、搭檔或 MJ12 卡",
    "discarded_name": "對手的效果使你不能放出與本回合棄掉的卡同名的卡",
    "own_discard_blocked": "對手的效果使你不能棄掉自己場上的魔物,不能放出 W 魔物",
    "needs_mamodo": "自己場上的魔物數量不足,不能放出這張卡",
}


def w_base(game: Game, player: int, card) -> tuple[MamodoSlot | None, str | None]:
    """W 魔物(card.w_names)的底:自己場上名稱屬於其中一方的魔物(依家族,含 W 魔物本身)。回傳 (底, None),
    或擋下的原因 (None, "no_base" / "same_name"):沒有;或兩方分別由不同的魔物占著(game-engine「W魔物的放出」)。"""
    names = frozenset(card.w_names)
    hits = [s for s in game.state.players[player].slots if families(game, s) & names]
    if not hits:
        return None, "no_base"
    if len(hits) > 1:
        return None, "same_name"
    return hits[0], None


def w_place_block(game: Game, player: int, card) -> str | None:
    """放出 W 魔物被擋時的原因(底、P-048),否則 None。場上已滿不擋:底會被棄掉。"""
    _base, reason = w_base(game, player, card)
    if reason:
        return reason
    if own_mamodo_discard_blocked(game, player):
        return "own_discard_blocked"   # P-048 照字面:規則處理的棄掉也擋(使用者 2026-11-28)
    return None


def partner_limit(game: Game, top: str) -> int:
    """最上層為 top 的魔物可裝的搭檔張數(game-engine「裝 2 張搭檔的魔物」;預設 1,M-131 為 2)。"""
    return reg.MAX_PARTNERS.get(top, 1)


def has_partner_room(game: Game, slot: MamodoSlot) -> bool:
    return len(slot.partners) < partner_limit(game, slot.top)


def command_partner(slot: MamodoSlot, command: dict, prefix: str) -> str | None:
    """指令指定的搭檔(battle-api「魔物槽的搭檔清單」):有 card 時須在 slot 上;沒有時只裝 1 張才可省略。"""
    card = command.get("card")
    if card is not None:
        if slot.partner_of(card) is None:
            raise IllegalCommand(f"{prefix}.target", "找不到指定的場上卡片")
        return card
    if len(slot.partners) > 1:
        raise IllegalCommand(f"{prefix}.partner_ambiguous", "這隻魔物裝著 2 張搭檔,須指定是哪一張")
    return slot.partners[0].card if slot.partners else None


def w_keep_options(game: Game, base: MamodoSlot, number: str) -> list[str]:
    """放出 W 魔物 number 時,底 base 的搭檔中對應 number 的;超過 number 的上限時要由持有者選擇留下哪張。"""
    return [p.card for p in base.partners if game.db[p.card].related_mamodo in game.db[number].w_names]


def w_keep_choice_needed(game: Game, player: int, number: str) -> list[str]:
    """放出 W 魔物時須由持有者選擇留下的搭檔:回傳可選的搭檔卡號(不需選時為空)。"""
    base, _ = w_base(game, player, game.db[number])
    if base is None:
        return []
    options = w_keep_options(game, base, number)
    return options if len(options) > partner_limit(game, number) else []


def w_kept_partners(game: Game, base: MamodoSlot, number: str, keep_partner: str | None) -> list:
    """W 魔物繼承的搭檔:對應的搭檔;超過上限時只留 keep_partner(呼叫端已詢問,上限為 1)。"""
    options = w_keep_options(game, base, number)
    if len(options) > partner_limit(game, number):
        options = [keep_partner] if keep_partner in options else options[:partner_limit(game, number)]
    return [p for p in base.partners if p.card in options]


def _ask_w_keep_partner(game: Game, batch: list[dict], player: int, number: str, options: list[str],
                        command: dict) -> None:
    """放出 W 魔物時,底的搭檔中對應的超過上限:由持有者選擇留下哪張(使用者確認 2026-12-05),選完重新執行放出。"""
    base, _ = w_base(game, player, game.db[number])
    opts = [{"value": c, "card": c, "player": player, "zone": "partner", "slot": base.uid} for c in options]
    game.state.pending = PendingChoice(kind="pick_partner_to_keep", player=player, source=number, options=opts,
                                       data={"command": dict(command), "player": player})
    game.emit(batch, "choice_required", kind="pick_partner_to_keep", player=player, options=opts)


def _w_keep_partner_resolver(game: Game, batch: list[dict], value, data) -> None:
    if not any(o["value"] == value for o in game.state.pending.options):
        raise IllegalCommand("choose.invalid", "須選擇要留下的搭檔")
    game.state.pending = None
    _play_card(game, batch, data["player"], {**data["command"], "keep_partner": value})


reg.CHOICE_RESOLVERS["pick_partner_to_keep"] = _w_keep_partner_resolver   # 效果樹的同名決策(E-027)走樹


def place_w_mamodo(game: Game, batch: list[dict], player: int, number: str, keep_partner: str | None = None,
                   **event) -> MamodoSlot:
    """放出 W 魔物(game-engine「W魔物的放出」「W魔物不繼承效果與狀態」):底整疊棄掉(規則處理,底的
    「捨て札になったとき」照常),搭檔對應 W 魔物時由它繼承、不對應時一起棄掉;W 魔物以健康狀態放到底的欄位。
    呼叫端已確認 w_place_block 為 None。"""
    card = game.db[number]
    ps = game.state.players[player]
    base, _ = w_base(game, player, card)
    index, column = ps.slots.index(base), base.column
    keep = w_kept_partners(game, base, number, keep_partner)
    base.partners = [p for p in base.partners if p not in keep]
    _discard_slot(game, batch, player, base, reason="w_mamodo", whole=True)
    slot = MamodoSlot(uid=game.state.next_uid(), stack=[number], column=column, partners=keep)
    ps.slots.insert(min(index, len(ps.slots)), slot)
    game.emit(batch, "card_played", player=player, card=number, slot=slot.uid, zone="mamodo",
              w_base=base.uid, **event)
    run_on_play(game, batch, player, slot, number)
    return slot


def partner_targets(game: Game, player: int, card) -> list[MamodoSlot]:
    """搭檔卡可裝備的魔物:對應(家族依視為的名稱,M-047)且尚未裝搭檔;E-055 選定的魔物不能裝。"""
    return [s for s in game.state.players[player].slots
            if card.related_mamodo in families(game, s) and has_partner_room(game, s) and not s.petrified
            and not partner_attach_blocked(game, player, s)]


def partner_attach_blocked(game: Game, player: int, slot: MamodoSlot) -> bool:
    """E-055:player 不能為這隻魔物裝上搭檔卡(這場遊戲中,綁在那隻魔物上)。"""
    return any(m.flag == NO_PARTNER_ATTACH and m.target_slot == slot.uid for m in _restrictions(game, player))


def deploy_requirement_unmet(game: Game, player: int, number: str, extra: int = 0) -> bool:
    """「自分の魔物N体がいるとき場に出せる」的條件不成立(M-126)。所有放出魔物的路徑共用;石版状態的不算
    (game-engine「石版状態與魔物數量」)。extra 為判斷時要多算的魔物數(Ex-046 先放出的第 1 隻)。"""
    need = reg.PLAY_REQUIRES_MAMODO.get(number, 0)
    return len(active_slots(game.state.players[player].slots)) + extra < need


def play_block(game: Game, player: int, number: str) -> str | None:
    """放出 number 被擋時回傳錯誤碼(不含 "play." 前綴),否則 None。只看卡片與場面,不含時機;
    play_card 指令與快照共用(battle-api「魔書中卡片的放出可否」)。"""
    ps = game.state.players[player]
    card = game.db[number]
    if name_deploy_blocked(game, player, card):
        return "discarded_name"                     # Ex-053
    if card.type == MAMODO:
        if card.w_names:
            return w_place_block(game, player, card)
        if number in reg.STACK_ON:
            if number in reg.SPELL_ONLY_STACK:
                return "spell_only"
            if schedule_own_discard_blocked(game, player, number):
                return "own_discard_blocked"        # P-048(M-047)
            return None if stack_base(game, player, number) is not None else "no_base"
        if deploy_requirement_unmet(game, player, number):
            return "needs_mamodo"                   # M-126
        if len(ps.slots) >= MAX_FIELD_MAMODO:
            return "field_full"
        if same_name_copies(game, player, card) >= reg.MAX_COPIES.get(number, 1):
            return "same_name"
        return None
    if card.type == PARTNER:
        if not any(card.related_mamodo in families(game, s) for s in ps.slots):
            return "no_mamodo"
        if not partner_targets(game, player, card):
            free = [s for s in ps.slots if card.related_mamodo in families(game, s) and has_partner_room(game, s)]
            if free and all(s.petrified for s in free):
                return "mamodo_petrified"           # 石版状態の魔物に、新たにパートナーをつけることはできません
            if free and all(s.petrified or partner_attach_blocked(game, player, s) for s in free):
                return "partner_blocked"            # E-055
            return "partner_exists"
        if same_name_in_play(game, player, card):
            return "same_name"
        return None
    if card.type == MJ12:   # 獨立卡區:張數不限,同名在自己場上限 1 張
        if any(game.db[f.card].name_ja == card.name_ja for f in ps.field_cards):
            return "same_name"
        return None
    return "not_field_card"


def _play_card(game: Game, batch: list[dict], player: int, command: dict) -> None:
    st = game.state
    ps = st.players[player]
    number = _require_open_page(game, player, command.get("page"))
    card = game.db[number]
    target = None
    if card.type == PARTNER and command.get("slot_uid") is not None:   # 指定的裝備對象先驗證(兩隻對應魔物時由玩家選)
        target = next((s for s in ps.slots if s.uid == command["slot_uid"]
                       and card.related_mamodo in families(game, s)), None)
        if target is None:
            raise IllegalCommand("play.no_mamodo", PLAY_BLOCK_MESSAGES["no_mamodo"])
        if not has_partner_room(game, target):
            raise IllegalCommand("play.partner_exists", PLAY_BLOCK_MESSAGES["partner_exists"])
    block = play_block(game, player, number)
    if block:
        raise IllegalCommand(f"play.{block}", PLAY_BLOCK_MESSAGES[block])
    if card.type == MAMODO:
        if card.w_names:
            options = w_keep_choice_needed(game, player, number)
            keep = command.get("keep_partner")
            if options and keep not in options:
                _ask_w_keep_partner(game, batch, player, number, options, command)
                return
            ps.consumed_pages.add(command["page"])
            place_w_mamodo(game, batch, player, number, keep_partner=keep)
            return
        if number in reg.STACK_ON:
            ps.consumed_pages.add(command["page"])
            stack_card(game, batch, player, stack_base(game, player, number), number)
            return
        slot = MamodoSlot(uid=st.next_uid(), stack=[number])
        place_slot(ps.slots, slot)
        ps.consumed_pages.add(command["page"])
        game.emit(batch, "card_played", player=player, card=number, slot=slot.uid, zone="mamodo")
        run_on_play(game, batch, player, slot, number)
    elif card.type == MJ12:
        fc = FieldCard(uid=st.next_uid(), card=number)
        ps.field_cards.append(fc)
        ps.consumed_pages.add(command["page"])
        game.emit(batch, "card_played", player=player, card=number, zone="field", field_uid=fc.uid)
    elif card.type == PARTNER:
        target = target or partner_targets(game, player, card)[0]   # 未指定取第一隻可裝備的
        target.partners.append(PartnerCard(number))
        ps.consumed_pages.add(command["page"])
        game.emit(batch, "card_played", player=player, card=number, slot=target.uid, zone="partner")
        run_on_play(game, batch, player, target, number)


_ABILITY_ERRORS = {
    "partner_restricted": lambda: IllegalCommand("ability.partner_restricted", "搭檔卡效果目前失效"),
    "discard_cost_restricted": lambda: IllegalCommand("ability.discard_cost_restricted",
                                                      "對手的效果使你不能使用「このカードを捨て札にする→」的效果"),
    "mamodo_locked": lambda: IllegalCommand("ability.mamodo_locked", "此魔物的效果目前不能使用"),
    "mamodo_restricted": lambda: IllegalCommand("ability.mamodo_restricted", "此魔物的效果目前不能使用"),
    "petrified": lambda: IllegalCommand("ability.petrified", "石版状態的魔物不能使用效果"),
    "timing_battle": lambda: IllegalCommand("ability.timing", "此效果只能在戰鬥中使用"),
    "timing_nonbattle": lambda: IllegalCommand("ability.timing", "此效果不能在戰鬥中使用"),
    "own_turn": lambda: IllegalCommand("ability.timing", "此效果只能在自己的回合使用"),
    "used": lambda: IllegalCommand("ability.used", "此效果本回合已使用過"),
    "per_game": lambda: IllegalCommand("ability.per_game", "此效果一場遊戲只能使用 1 次"),
    "mp": lambda: IllegalCommand("ability.mp", "MP 不足"),
    "condition": lambda: IllegalCommand("ability.condition", "不符合此效果的使用條件"),
    "book_hidden": lambda: IllegalCommand("ability.book_hidden", "對手的魔書不能被看(M-079)"),
    "other_pages": lambda: IllegalCommand("ability.other_pages", "不能使用今のページ以外的卡的效果(Ex-060)"),
    "own_discard_blocked": lambda: IllegalCommand("ability.own_discard_blocked", "對手的效果使你不能棄掉自己場上的魔物"),
    "last_mamodo": lambda: IllegalCommand("ability.last_mamodo", "不能讓自己場上變成 0 體"),
    "field_locked": lambda: IllegalCommand("ability.field_locked", "這張卡的效果目前不能使用"),
    "turn_back_blocked": lambda: IllegalCommand("ability.turn_back_blocked",
                                                "戰鬥階段中不能使用回翻魔書的效果(M-086)"),
    "book_damage_blocked": lambda: IllegalCommand("ability.book_damage_blocked",
                                                  "對手的效果使你不能使用傷害對手魔書的效果(P-053)"),
    "partner_no_discard": lambda: IllegalCommand("ability.partner_no_discard", "這回合不能棄掉搭檔(M-107)"),
    **{f"{c}_locked": lambda c=c: IllegalCommand(f"ability.{c}_locked", EFFECT_LOCK_MESSAGES[c])   # M-115〜M-117
       for c in reg.EFFECT_CATEGORIES},
}


def ability_block(game: Game, player: int, zone: str, slot: MamodoSlot | None, number: str | None,
                  *, in_battle: bool | None = None) -> str | None:
    """場上卡(zone "mamodo" / "partner")或借用的搭檔效果("borrowed",slot 為 None)的啟動效果目前不能使用的原因代碼;
    可以使用或沒有啟動效果時為 None。順序與指令的檢查相同,不含行動權。in_battle 省略時依目前是否在戰鬥中。"""
    spec = reg.ACTIVATED.get(number) if number else None
    if spec is None:
        return None
    st = game.state
    ps = st.players[player]
    if in_battle is None:
        in_battle = st.battle is not None
    # 獨立卡區(MJ12)的效果不是魔物 / 搭檔的效果,這兩類的「使えない」不擋
    if zone in ("partner", "borrowed") and partner_effects_blocked(game, player, slot if zone == "partner" else None,
                                                                number if zone == "partner" else None):
        return "partner_restricted"
    if spec.mode == "discard" and restricted(game, player, NO_DISCARD_COST_EFFECTS):
        return "discard_cost_restricted"        # S-144:「このカードを捨て札にする→」(魔物、搭檔、MJ12、借用)
    if zone == "partner" and spec.mode == "discard" and partner_discard_blocked(game, player):
        return "partner_no_discard"             # M-107:不能棄掉搭檔
    if zone == "mamodo":
        block = mamodo_effect_block(game, player, slot)
        if block:
            return block
        if spec.mode == "discard" and own_mamodo_discard_blocked(game, player):
            return "own_discard_blocked"        # P-048
    if zone == "field" and field_card_locked(game, player, slot):
        return "field_locked"                   # Ex-054
    if (zone in ("mamodo", "partner", "field") and deals_opponent_book_damage(f"{number}:activated")
            and book_damage_effects_blocked(game, player)):
        return "book_damage_blocked"            # P-053
    if turns_book_back(f"{number}:activated") and turn_back_effects_blocked(game):
        return "turn_back_blocked"              # M-086
    category = locked_effect_category(game, player, f"{number}:activated")
    if category:
        return f"{category}_locked"             # M-115 / M-116 / M-117
    if views_opponent_book(game.db[number]) and book_hidden(game, 1 - player):
        return "book_hidden"                    # M-079
    if other_pages_blocked(game, player, number):
        return "other_pages"                    # Ex-060
    if spec.timing == "battle" and not in_battle:
        return "timing_battle"
    if spec.timing == "nonbattle" and in_battle:
        return "timing_nonbattle"
    if spec.own_turn and player != st.turn_player:
        return "own_turn"
    if zone != "borrowed":   # 借用的效果有自己的使用標記
        if f"{zone}:{number}" in ps.used_abilities:
            return "used"
        if spec.per_game and number in ps.used_per_game:
            return "per_game"
    if ps.mp < spec.mp_cost:
        return "mp"
    if zone == "mamodo" and spec.mode == "discard" and empties_own_field(game, player, slot):
        return "last_mamodo"                    # 不能自己讓場上變成 0 體(規則書第 32 頁),比照使用條件
    if spec.condition and not spec.condition(game, player, slot):
        return "condition"
    return None


def _raise_ability_block(code: str | None) -> None:
    if code:
        raise _ABILITY_ERRORS[code]()


def _use_field_ability(game: Game, batch: list[dict], player: int, command: dict, in_battle: bool) -> None:
    st = game.state
    zone = command.get("zone")
    if zone == "field":
        _use_field_card_ability(game, batch, player, command, in_battle)
        return
    slot = st.slot_by_uid(player, command.get("slot_uid", -1))
    if zone not in ("mamodo", "partner") or slot is None:
        raise IllegalCommand("ability.target", "找不到指定的場上卡片")
    number = slot.top if zone == "mamodo" else command_partner(slot, command, "ability")
    if number is None:
        raise IllegalCommand("ability.target", "該魔物未裝搭檔卡")
    spec = reg.ACTIVATED.get(number)
    if spec is None:
        raise IllegalCommand("ability.none", f"{number} 沒有可啟動的效果")
    _raise_ability_block(ability_block(game, player, zone, slot, number, in_battle=in_battle))
    key = f"{zone}:{number}"   # 以卡號為 key:棄掉後重新放出相同編號的卡,該回合仍不可使用其效果
    st.players[player].used_abilities.add(key)
    if spec.per_game:
        st.players[player].used_per_game.add(number)
    pay_mp(game, batch, player, spec.mp_cost, f"ability:{number}")
    usage = usage_record(number, "ability", spec.mp_cost, {"ability": key, "per_game": spec.per_game and number},
                         [_discard_return(game, player, slot, zone, number)] if spec.mode == "discard" else None)
    if spec.mode == "discard":
        if zone == "partner":
            discard_attached_partner(game, batch, player, slot, number, reason="cost")
        else:   # 魔物卡「このカードを捨て札にする」:此魔物(連同疊放與搭檔)入墓(M-033)
            _discard_slot(game, batch, player, slot, reason="cost")
    game.emit(batch, "ability_used", player=player, card=number, slot=slot.uid, zone=zone)
    # ジャマー(M-026):對手可能在此效果結束後使其無效 → 先存效果解決前的快照(費用已付)
    # M-065:任何效果使對手 MP 減少時也可能回應
    ons = ("mamodo_effect",) if zone == "mamodo" else ()
    snapshot = _jammer_snapshot(game, player, ons)
    start = len(batch)
    spec.handler(game, batch, player, slot)
    _check_victory(game, batch)
    _queue_action_jammer(game, batch, player, number, snapshot, ons, start, usage=usage)


def _use_field_card_ability(game: Game, batch: list[dict], player: int, command: dict, in_battle: bool) -> None:
    """獨立卡區的卡(MJ12)的效果:每個效果每回合 1 次(以卡號記錄),「このカードを捨て札にする」先棄掉再解決。
    不是魔物 / 搭檔的效果:不經魔物效果的ジャマー(M-026);目前沒有ジャマー回應 MJ12 的效果(design D2)。"""
    st = game.state
    fc = st.field_card_by_uid(player, command.get("field_uid", -1))
    if fc is None:
        raise IllegalCommand("ability.target", "找不到指定的場上卡片")
    number = fc.card
    spec = reg.ACTIVATED.get(number)
    if spec is None:
        raise IllegalCommand("ability.none", f"{number} 沒有可啟動的效果")
    _raise_ability_block(ability_block(game, player, "field", fc, number, in_battle=in_battle))   # fc:Ex-054 / E-056
    st.players[player].used_abilities.add(f"field:{number}")
    if spec.per_game:
        st.players[player].used_per_game.add(number)
    pay_mp(game, batch, player, spec.mp_cost, f"ability:{number}")
    if spec.mode == "discard":
        discard_field_card(game, batch, player, fc, reason="cost")
    game.emit(batch, "ability_used", player=player, card=number, zone="field", field_uid=fc.uid)
    spec.handler(game, batch, player, None)
    _check_victory(game, batch)


def _use_borrowed_effect(game: Game, batch: list[dict], player: int, in_battle: bool) -> None:
    """E-010:使用本回合借用的對手搭檔卡效果(以卡號記錄,該搭檔離場仍可用)。
    使用者付費、不棄任何卡、不計入自己的 used_abilities;時機與搭檔效果失效限制依該搭檔效果。"""
    st = game.state
    borrows = [m for m in st.modifiers
               if m.kind == "borrow_partner" and m.owner == player and m.active(st.turn_no)]
    if not borrows:
        raise IllegalCommand("ability.none", "本回合沒有借用的搭檔效果")
    borrow = next((m for m in borrows if not m.data.get("used")), None)
    if borrow is None:
        raise IllegalCommand("ability.used", "借用的效果本回合已使用過")
    number = borrow.data["card"]
    spec = reg.ACTIVATED.get(number)
    if spec is None:
        raise IllegalCommand("ability.none", f"{number} 沒有可啟動的效果")
    _raise_ability_block(ability_block(game, player, "borrowed", None, number, in_battle=in_battle))
    pay_mp(game, batch, player, spec.mp_cost, f"ability:{number}")
    borrow.data["used"] = True
    game.emit(batch, "ability_used", player=player, card=number, slot=None, zone="borrowed",
              via=borrow.source)
    snapshot = _jammer_snapshot(game, player, ())   # M-065:借用的搭檔效果使對手 MP 減少時
    start = len(batch)
    spec.handler(game, batch, player, None)
    _queue_action_jammer(game, batch, player, number, snapshot, (), start,
                         usage=usage_record(number, "borrowed", spec.mp_cost, {"borrowed": borrow.source}))
    _check_victory(game, batch)


def _battle_icon_event(game: Game, player: int, page) -> bool:
    """page 是 player 魔書中有戰鬥圖示的事件卡(game-engine「戰鬥中使用魔書的事件卡」);
    是否翻開、能否使用由 _use_book_card 判斷。"""
    if not isinstance(page, int) or not 1 <= page <= BOOK_SIZE:
        return False
    card = game.db[game.state.players[player].card_at(page)]
    return card.type == EVENT and card.effect_icon == "battle"


def event_use_block(game: Game, player: int, number: str, any_page: Standby | None = None) -> tuple[str, str] | None:
    """player 使用事件卡 number 的條件(一般使用與事件卡的干擾 Ex-096 共用):不能使用時回傳 (錯誤碼, 訊息)。
    any_page 為允許從其他頁使用的待命(P-037 / Ex-037),費用依它的增減。"""
    st = game.state
    card = game.db[number]
    if card.effect_icon == "battle" and (st.battle is None or st.battle.step != STEP_EFFECTS):
        return "event.timing", "有戰鬥圖示的事件卡只能在戰鬥中的「効果の使用」使用"
    if st.players[player].events_used_this_turn >= event_limit(game, player):
        return "event.limit", "本回合已達事件卡的使用上限"
    if card.ad == "A" and player != st.turn_player:
        return "event.timing", "此事件卡只能在自己的回合使用"
    if card.ad == "D" and player == st.turn_player:
        return "event.timing", "此事件卡只能在對手的回合使用"
    if any(card.name_ja == name for _, (_, name) in _opponent_family_blocks(game, player)):
        return "event.restricted", "對手的效果使你不能使用此事件卡"
    if restricted(game, player, NO_EVENTS) or _opponent_event_locks(game, player) \
            or last_page_lock_sources(game, player):   # Ex-051
        return "event.restricted", "對手的效果使你不能使用事件卡"
    if views_opponent_book(card) and book_hidden(game, 1 - player):
        return "event.book_hidden", "對手的魔書不能被看(M-079)"
    if other_pages_blocked(game, player, number):
        return "event.other_pages", "不能使用今のページ以外的卡的效果(Ex-060)"
    if number not in reg.EVENT and number not in reg.JAMMER:
        return "event.not_implemented", f"{number} 尚未實作"
    if turns_book_back(f"{number}:event") and turn_back_effects_blocked(game):
        return "event.turn_back_blocked", "戰鬥階段中不能使用回翻魔書的效果(M-086)"
    category = locked_effect_category(game, player, f"{number}:event")
    if category:                                    # M-115 / M-116 / M-117
        return f"event.{category}_locked", EFFECT_LOCK_MESSAGES[category]
    condition = reg.EVENT_CONDITION.get(number)
    if condition and not condition(game, player):
        return "event.condition", "不符合此事件卡的使用條件"
    cost = event_cost(game, player, card, any_page.data.get("cost_delta", 0) if any_page else 0)
    if cost == 0 and _field_cards(game, 1 - player, reg.BLOCK_FREE_EVENTS):
        return "event.free_cost_blocked", "對手的效果使你不能使用費用 0 的事件卡"   # M-110
    if st.players[player].mp < cost:
        return "event.mp", "MP 不足"
    return None


def _use_book_card(game: Game, batch: list[dict], player: int, command: dict) -> None:
    st = game.state
    page = command.get("page")
    any_page = None
    if isinstance(page, int) and page not in st.players[player].open_pages():
        kind = game.db[st.players[player].card_at(page)].type if 1 <= page <= BOOK_SIZE else None
        any_page = _spell_any_page_standby(game, player, page, use="event" if kind == EVENT else "nonbattle")
    number = st.players[player].card_at(page) if any_page else _require_open_page(game, player, page)
    card = game.db[number]
    if card.type == EVENT:
        if number in reg.JAMMER:   # Ex-096:干擾圖示的事件卡只能在對手的行動之後回應使用
            raise IllegalCommand("event.jammer_only", "此事件卡只能在對手的行動之後當作干擾使用")
        block = event_use_block(game, player, number, any_page)
        if block is not None:
            raise IllegalCommand(*block)
        handler = reg.EVENT[number]
        cost = event_cost(game, player, card, any_page.data.get("cost_delta", 0) if any_page else 0)
        if any_page:
            _consume_any_page(game, batch, player, page, use="event")   # P-037 / Ex-037:從其他頁使用
        st.players[player].events_used_this_turn += 1
        pay_mp(game, batch, player, cost, f"event:{number}")
        game.emit(batch, "book_card_used", player=player, card=number, page=page)
        # ジャマー(M-032):對手可能在此事件卡結束後使其無效 → 先存解決前的快照(費用與使用次數已記)
        snapshot = _jammer_snapshot(game, player, ("event",))
        start = len(batch)
        handler(game, batch, player, page)
        _check_victory(game, batch)
        _queue_action_jammer(game, batch, player, number, snapshot, ("event",), start, page=page,
                             usage=usage_record(number, "event", cost, {"events": 1}))
    elif card.type == SPELL:
        if not nonbattle_usable(card):
            raise IllegalCommand("spell.not_nonbattle", "此戰術卡沒有非戰鬥圖示")
        dual = card.number in reg.SPELL_DUAL_MODE
        if views_opponent_book(card) and book_hidden(game, 1 - player):
            raise IllegalCommand("spell.book_hidden", "對手的魔書不能被看(M-079)")
        if other_pages_blocked(game, player, number):
            raise IllegalCommand("spell.other_pages", "不能使用今のページ以外的卡的效果(Ex-060)")
        if card.ad == "A" and player != st.turn_player:
            raise IllegalCommand("spell.timing", "此非戰鬥戰術只能在自己的回合使用")
        if card.ad == "D" and player == st.turn_player:
            raise IllegalCommand("spell.timing", "此非戰鬥戰術只能在對手的回合使用")
        user = _nonbattle_spell_user(game, player, page, card, command.get("slot_uid"))
        if any_page and _spell_any_page_standby(game, player, page, user, "nonbattle") is None:
            raise IllegalCommand("page.not_open", "該頁未翻開或卡片已不在魔書中")
        reuse = (st.players[player].spell_page_uses.get(page, 0) >= spell_use_limit(game, player, card) if dual
                 else page in st.players[player].used_nonbattle_pages)   # 兩用戰術:與攻擊共用該頁的次數
        if reuse and _reuse_standby(game, player, page) is None:
            raise IllegalCommand("spell.used", "此非戰鬥戰術本回合已使用過")
        handler = reg.SPELL_NONBATTLE.get(number)
        if handler is None:
            raise IllegalCommand("spell.not_implemented", f"{number} 尚未實作")
        category = locked_effect_category(game, player, f"{number}:spell_nonbattle")
        if category:                                # M-115 / M-116 / M-117
            raise IllegalCommand(f"spell.{category}_locked", EFFECT_LOCK_MESSAGES[category])
        condition = reg.SPELL_NONBATTLE_CONDITION.get(number)
        if condition and not condition(game, player):
            raise IllegalCommand("spell.condition", "不符合此戰術的使用條件(沒有可選的對象)")
        cost = 0 if reuse else spell_cost(game, player, page, card, slot=user)
        free = None if reuse else _free_spell_standby(game, player, card, user, cost, "nonbattle")
        if st.players[player].mp < cost and free is None:
            raise IllegalCommand("spell.mp", "MP 不足")
        if free is not None and command.get("free") is None:
            if st.players[player].mp >= cost:   # 付得起原價時詢問是否以費用 0 使用(PR-001)
                _ask_free_nonbattle(game, batch, player, command, free)
                return
            command = {**command, "free": True}
        if command.get("free") and free is not None:
            _consume_free_spell(game, batch, player, card, user, cost, "nonbattle")
            cost = 0
        if reuse:
            _consume_reuse(game, batch, player, page)   # S-098:費用 0 再用一次
        if any_page:
            _consume_any_page(game, batch, player, page, user, "nonbattle")   # P-025:從任意頁使用
        st.players[player].used_nonbattle_pages.add(page)
        if dual:
            st.players[player].spell_page_uses[page] = st.players[player].spell_page_uses.get(page, 0) + 1
        _record_spell_attr(game, player, card)
        _lock_after_own_spell(game, batch, player, user)   # M-075
        _consume_spell_cost_up(game, batch, player)        # P-056
        pay_mp(game, batch, player, cost, f"spell:{number}")
        game.emit(batch, "book_card_used", player=player, card=number, page=page,
                  mamodo=user.top if user else None)
        snapshot = _jammer_snapshot(game, player, ())   # M-065:非戰鬥戰術使對手 MP 減少時
        start = len(batch)
        handler(game, batch, player, user.uid if user else None)
        _check_victory(game, batch)
        _queue_action_jammer(game, batch, player, number, snapshot, (), start,
                             usage=usage_record(number, "nonbattle_spell", cost,
                                                {"nonbattle_page": page, "spell_name": card.name_ja,
                                                 "spell_attr": card.attr_name,
                                                 **({"spell_page": page} if dual else {})}))
    else:
        raise IllegalCommand("book.not_usable", "此卡不能留在魔書中使用")


# ---------------------------------------------------------------- 進入戰鬥確認

def _spell_any_page_standby(game: Game, player: int, page, slot: MamodoSlot | None = None,
                            use: str | None = None) -> Standby | None:
    """允許自魔書任意頁使用卡片的待命(各一次)。use:"attack" / "defense" / "nonbattle"(戰術)、"event",
    None 為畫面顯示用(不限用途)。slot 為使用戰術的魔物,未定時依場上可能的使用者判斷。
    - spell_name:指定名稱的戰術(P-015 / P-025);spell_names:其中一個名稱(Ex-083);
    - mamodo + pages:指定頁範圍內該魔物的戰術(M-037,看對應魔物);
    - mamodo + by_name:「X の術」依名稱判定(card-effects「『〇〇の術』的判定」),exclude_last 排除最後一頁,
      events 也允許事件卡(P-037);
    - event_page:選定那一頁的事件卡(Ex-037,cost_delta 為費用增減);
    - any_spell + attack_only:任何攻擊戰術(PR-006)。"""
    ps = game.state.players[player]
    if not isinstance(page, int) or not 1 <= page <= BOOK_SIZE or page in ps.consumed_pages:
        return None
    if outside_page_locked(game, player):
        return None                             # Ex-060:不能從今のページ以外使用卡片(既有待命也是)
    card = game.db[ps.card_at(page)]
    return next((sb for sb in game.state.standby
                 if sb.kind == "spell_any_page" and sb.owner == player
                 and _any_page_allows(game, player, sb.data, card, page, slot, use)), None)


def _any_page_allows(game: Game, player: int, d: dict, card: CardDef, page: int,
                     slot: MamodoSlot | None, use: str | None) -> bool:
    if d.get("spell_name"):
        return card.type == SPELL and card.name_ja == d["spell_name"]
    if d.get("spell_names"):
        return card.type == SPELL and card.name_ja in d["spell_names"]   # Ex-083
    if d.get("event_page") is not None:
        return card.type == EVENT and page == d["event_page"] and use in (None, "event")
    if d.get("exclude_last") and page == BOOK_SIZE:
        return False
    if card.type == EVENT:
        return bool(d.get("events")) and use in (None, "event")
    if card.type != SPELL or use == "event":
        return False
    if d.get("attack_only") and use not in (None, "attack"):
        return False
    if d.get("defense_only") and use not in (None, "defense"):
        return False
    if d.get("any_spell"):
        return page in d["pages"] if "pages" in d else True     # S-145:翻開頁之後 4 個對頁內
    name = d.get("mamodo")
    if not name:
        return False
    if not d.get("by_name"):
        return name in spell_names(game, card, slot) and page in d.get("pages", ())
    # 「X の術」只看所屬(card-effects「『〇〇の術』的判定」):不論使用的魔物是否已定,都依戰術卡的對應魔物
    return name in spell_names(game, card, slot)


def _consume_any_page(game: Game, batch: list[dict], player: int, page: int,
                      slot: MamodoSlot | None = None, use: str | None = None) -> None:
    sb = _spell_any_page_standby(game, player, page, slot, use)
    if sb is not None:
        game.state.standby.remove(sb)
        game.emit(batch, "standby_resolved", card=sb.source, kind=sb.kind)
        if sb.data.get("discard_after_battle") and game.state.battle is not None:   # M-073:那場戰鬥後棄掉
            game.state.battle.data.setdefault("discard_after_battle", []).append([player, page, sb.source])


def _reuse_standby(game: Game, player: int, page: int) -> Standby | None:
    """S-098 的重用待命:使用時選定的那一頁可再用一次(費用 0)。"""
    return next((sb for sb in game.state.standby
                 if sb.kind == "spell_reuse" and sb.owner == player and sb.data.get("page") == page), None)


def _consume_reuse(game: Game, batch: list[dict], player: int, page: int) -> bool:
    sb = _reuse_standby(game, player, page)
    if sb is None:
        return False
    game.state.standby.remove(sb)
    game.emit(batch, "standby_resolved", card=sb.source, kind=sb.kind)
    return True


def spell_use_limit(game: Game, player: int, card: CardDef) -> int:
    """戰術卡每張每回合可用次數:預設 1;場上有登記 SPELL_USE_LIMIT 的卡時取其最大值(M-024 二身一体);
    卡片自身的上限(SPELL_SELF_USE_LIMIT,PR-026「1ターンに2回まで」)也取大者(game-engine「戰術卡自身的每回合次數」)。"""
    self_limit = reg.SPELL_SELF_USE_LIMIT.get(card.number)
    limit = max(1, self_limit(game, player)) if self_limit else 1
    for number, fn in reg.SPELL_USE_LIMIT.items():
        if any(s.top == number and not card_effect_blocked(game, player, s, number)
               for s in game.state.players[player].slots):
            value = fn(game, player, card)
            if value is not None:
                limit = max(limit, value)
    return limit


def nonbattle_usable(card: CardDef) -> bool:
    """可以當作非戰鬥戰術使用:非戰鬥圖示,或兩用戰術(game-engine「兩用戰術」)。"""
    return card.type == SPELL and (card.effect_icon == "nonbattle" or card.number in reg.SPELL_DUAL_MODE)


def attack_used_this_turn(game: Game, player: int, page: int, card: CardDef) -> bool:
    """攻擊每回合 1 次的戰術(PR-026)本回合已以這一頁攻擊過。"""
    return card.number in reg.ATTACK_ONCE_PER_TURN and page in game.state.players[player].attacked_spell_pages


def exhausted_spell_pages(game: Game, player: int) -> set[int]:
    """本回合已達可用次數、不能再用的戰術卡頁(依目前場面判斷)。"""
    ps = game.state.players[player]
    return {page for page, uses in ps.spell_page_uses.items()
            if uses >= spell_use_limit(game, player, game.db[ps.card_at(page)])
            and _reuse_standby(game, player, page) is None}


# ---------------------------------------------------------------- 使用紀錄與被無效的效果(game-engine「被無效的效果」)

def usage_record(card: str, kind: str, mp: int, undo: dict, returns: list | None = None) -> dict:
    """一次可被無效的使用:實際支付的 MP、當作費用棄掉的卡的原位(returns)、要重設的使用紀錄(undo)。"""
    return {"card": card, "kind": kind, "mp": mp, "returns": list(returns or []), "undo": dict(undo)}


def _spell_usage(card: CardDef, kind: str, page: int, mp: int) -> dict:
    return usage_record(card.number, kind, mp, {"spell_page": page, "spell_name": card.name_ja,
                                                "spell_attr": card.attr_name})


def _discard_return(game: Game, player: int, slot: MamodoSlot, zone: str, card: str | None = None) -> dict:
    """當作費用棄掉前記下原位:魔物為整疊(含搭檔、負傷狀態、欄位),搭檔為原本裝的魔物。"""
    if zone == "partner":
        pc = slot.partner_of(card)
        return {"zone": "partner", "card": pc.card, "slot_uid": slot.uid, "partner_owner": pc.owner}
    column = slot_columns(game.state.players[player].slots).get(slot.uid)
    return {"zone": "mamodo", "uid": slot.uid, "stack": list(slot.stack),
            "partners": [(p.card, p.owner) for p in slot.partners],
            "injured": slot.injured, "petrified": slot.petrified, "column": column}


def record_negated(game: Game, player: int, usage: dict | None) -> None:
    """player 的使用被對手無效:記進這回合被無效的效果(配發選項用的編號)。"""
    if usage is None:
        return
    rec = copy.deepcopy(usage)
    rec["id"] = game.state.next_uid()
    game.state.players[player].negated_this_turn.append(rec)


def undo_negated_effect(game: Game, batch: list[dict], player: int, rec_id) -> None:
    """E-052:把這回合被無效的效果當作沒有使用過(card-effects「第 4 賽季事件卡 E-052」)。
    退回費用 MP(「もどってくる」不是「ふやす」:不受「MPをふやせない」限制,也不算效果使 MP 增加)、
    費用棄掉的卡回到原位(回不到時留在棄牌區;回場不算「場に出た」)、重設使用紀錄。"""
    st = game.state
    ps = st.players[player]
    rec = next((r for r in ps.negated_this_turn if r["id"] == rec_id), None)
    if rec is None:
        return
    ps.negated_this_turn.remove(rec)
    if rec["mp"]:
        refund_mp(game, batch, player, rec["mp"])
    returned = [card for r in rec["returns"] for card in _return_cost_card(game, player, r)]
    undo = rec["undo"]
    if undo.get("events"):
        ps.events_used_this_turn = max(0, ps.events_used_this_turn - undo["events"])
    if undo.get("ability"):
        ps.used_abilities.discard(undo["ability"])
    if undo.get("per_game"):
        ps.used_per_game.discard(undo["per_game"])
    if undo.get("borrowed"):
        for m in st.modifiers:
            if m.kind == "borrow_partner" and m.owner == player and m.source == undo["borrowed"] and m.data.get("used"):
                m.data["used"] = False
                break
    if undo.get("nonbattle_page") is not None:
        ps.used_nonbattle_pages.discard(undo["nonbattle_page"])
    page = undo.get("spell_page")
    if page is not None and ps.spell_page_uses.get(page):
        ps.spell_page_uses[page] -= 1
        if not ps.spell_page_uses[page]:
            del ps.spell_page_uses[page]
    for key, records in (("spell_name", ps.spell_names_by_turn), ("spell_attr", ps.spell_attrs_by_turn)):
        used = records.get(st.turn_no, [])
        if undo.get(key) in used:
            used.remove(undo[key])
    game.emit(batch, "effect_undone", player=player, card=rec["card"], kind=rec["kind"], mp=rec["mp"],
              returned=returned)


REFUND_REASON = "refund"   # E-052 退回的費用:不是效果使 MP 增加(_record_action 不計)


def _return_cost_card(game: Game, player: int, r: dict) -> list[str]:
    """費用棄掉的卡回到原位;回不到時(含 M-085「捨て札のカードを、場…にもどすことができない」)留在棄牌區。
    回傳回來的卡。"""
    st = game.state
    ps = st.players[player]
    if discard_return_blocked(game, player):
        return []
    if r["zone"] == "partner":
        owner = st.players[r["partner_owner"] if r["partner_owner"] is not None else player]
        target = st.slot_by_uid(player, r["slot_uid"])
        if target is None or not has_partner_room(game, target) or r["card"] not in owner.discard:
            return []
        owner.discard.remove(r["card"])
        target.partners.append(PartnerCard(r["card"], r["partner_owner"]))
        return [r["card"]]
    top = r["stack"][-1]
    if (len(ps.slots) >= MAX_FIELD_MAMODO or same_name_copies(game, player, game.db[top]) >= reg.MAX_COPIES.get(top, 1)
            or not all(n in ps.discard for n in r["stack"])):
        return []
    for n in r["stack"]:
        ps.discard.remove(n)
    partners = []
    for card, owner in r["partners"]:
        p_owner = st.players[owner if owner is not None else player]
        if card in p_owner.discard:
            p_owner.discard.remove(card)
            partners.append(PartnerCard(card, owner))
    slot = MamodoSlot(uid=r["uid"], stack=list(r["stack"]), injured=r["injured"], partners=partners)
    used = set(slot_columns(ps.slots).values())
    slot.column = r["column"] if r["column"] is not None and r["column"] not in used else free_column(ps.slots)
    ps.slots.append(slot)
    return list(r["stack"]) + [p.card for p in partners]


def _lock_after_own_spell(game: Game, batch: list[dict], player: int, slot: MamodoSlot | None) -> None:
    """M-075:以這隻魔物使用戰術時,下一回合它的「魔物の効果」不能用(待命到下一回合開始、下一回合中作用;
    「このカードが場にある→」,被「使えない」擋下時不作用)。"""
    from .effects.primitives import add_restriction
    if slot is None or slot.top not in reg.LOCK_AFTER_OWN_SPELL or card_effect_blocked(game, player, slot, slot.top):
        return
    m = add_restriction(game, batch, source=slot.top, owner=player, target_player=player,
                        flag=MAMODO_EFFECTS_LOCKED, duration=DUR_NEXT_TURN)
    m.target_slot = slot.uid


def _record_spell_use(game: Game, player: int, page: int) -> None:
    st = game.state
    ps = st.players[player]
    ps.spell_page_uses[page] = ps.spell_page_uses.get(page, 0) + 1
    _record_spell_attr(game, player, game.db[ps.card_at(page)])


def _record_spell_attr(game: Game, player: int, card: CardDef) -> None:
    """記錄本回合宣告過的戰術屬性(Ex-043);以宣告為準,之後被無效也算。只保留本回合與前一回合。"""
    st = game.state
    ps = st.players[player]
    ps.spell_attrs_by_turn = {t: a for t, a in ps.spell_attrs_by_turn.items() if t >= st.turn_no - 1}
    if card.attr_name:
        ps.spell_attrs_by_turn.setdefault(st.turn_no, []).append(card.attr_name)
    ps.spell_names_by_turn = {t: n for t, n in ps.spell_names_by_turn.items() if t >= st.turn_no - 1}
    ps.spell_names_by_turn.setdefault(st.turn_no, []).append(card.name_ja)
    if not card.is_command_spell:   # Ex-082「コマンド以外の術」
        ps.noncommand_spell_turns = {t for t in ps.noncommand_spell_turns if t >= st.turn_no - 1} | {st.turn_no}


def _spell_usable_by(game: Game, player: int, slot: MamodoSlot, card: CardDef) -> bool:
    """此戰術卡是否可由場上這隻魔物使用(家族相符或戰術相容性擴充,如 M-023/M-029)。石版状態的魔物不能使用戰術。"""
    if slot.petrified:
        return False
    if spell_names(game, card, slot) & families(game, slot):   # W 魔物:兩方的戰術都能用;多魔物戰術:列出的任一隻
        return True
    rule = reg.RULE_SPELL_COMPAT.get(slot.top)   # 專用規則(M-029)
    if rule and rule(game, player, slot, card):
        return True
    compat = reg.SPELL_COMPAT.get(slot.top)
    if compat and not card_effect_blocked(game, player, slot, slot.top) and compat(game, player, slot, card):
        return True
    st = game.state
    fam = family(game, slot)
    if _family_attr_sources(game, player, slot, card):
        return True                                       # P-052
    return any(m.kind == "spell_compat_attr" and m.target_player == player and m.active(st.turn_no)
               and shares_name(m.data.get("mamodo"), fam) and card.attr_name == m.data.get("attr")
               for m in st.modifiers)


def _nonbattle_spell_user(game: Game, player: int, page: int, card: CardDef, slot_uid) -> MamodoSlot | None:
    """非戰鬥戰術的使用魔物:指定時須能使用且未被 E-024 封鎖;未指定時取未被封鎖者中費用最低的第一隻。
    E-024「その魔物の…術を使えない」不分戰鬥與非戰鬥。"""
    st = game.state
    usable = [s for s in st.players[player].slots
              if card.is_command_spell or _spell_usable_by(game, player, s, card)]
    if not usable and card.number in reg.SPELL_NO_USER and slot_uid is None:
        block = spell_block(game, player, None, card=card)   # S-140:沒有使用魔物,仍受整個玩家的「術を使えない」
        if block:
            raise IllegalCommand(block, "目前不能使用此戰術")
        return None
    if slot_uid is not None:
        slot = st.slot_by_uid(player, slot_uid)
        if slot is None or slot not in usable:
            raise IllegalCommand("spell.no_mamodo", "指定的魔物不能使用此戰術")
        block = spell_block(game, player, slot, card=card)
        if block:
            raise IllegalCommand(block, "目前不能使用此戰術")
        return slot
    if not usable:
        raise IllegalCommand("spell.no_mamodo", "對應此戰術的魔物不在自己場上")
    free = [s for s in usable if not spell_block(game, player, s, card=card)]
    if not free:
        raise IllegalCommand(spell_block(game, player, usable[0], card=card), "目前不能使用此戰術")
    # 未指定:未被封鎖者中費用最低的第一隻(依場上順序),記在使用事件中
    return min(free, key=lambda s: spell_cost(game, player, page, card, slot=s))


def _validate_spell_declaration(game: Game, player: int, page, slot_uid, *, attack: bool,
                                discount: bool = True) -> tuple[str, MamodoSlot]:
    st = game.state
    ps = st.players[player]
    use = "attack" if attack else "defense"
    any_page = (isinstance(page, int) and page not in ps.open_pages()
                and _spell_any_page_standby(game, player, page, use=use) is not None)
    if any_page:
        number = ps.card_at(page)  # 待命允許的任意頁戰術卡
    else:
        number = _require_open_page(game, player, page)
    card = game.db[number]
    if card.type != SPELL:
        raise IllegalCommand("spell.not_spell", "指定的卡不是戰術卡")
    if attack and not card.can_attack():
        raise IllegalCommand("spell.no_attack_icon", "此戰術沒有攻擊圖示")
    if not attack and not card.can_defend():
        raise IllegalCommand("spell.no_defense_icon", "此戰術沒有防禦圖示")
    if views_opponent_book(card) and book_hidden(game, 1 - player):
        raise IllegalCommand("spell.book_hidden", "對手的魔書不能被看(M-079)")
    if other_pages_blocked(game, player, number):
        raise IllegalCommand("spell.other_pages", "不能使用今のページ以外的卡的效果(Ex-060)")
    if (st.players[player].spell_page_uses.get(page, 0) >= spell_use_limit(game, player, card)
            and _reuse_standby(game, player, page) is None):
        raise IllegalCommand("spell.used", "此戰術卡本回合已使用過")
    if attack and attack_used_this_turn(game, player, page, card):
        raise IllegalCommand("spell.attack_used", "這一頁的攻擊本回合已使用過(1ターンに1回)")
    if card.is_command_spell:
        slot = st.slot_by_uid(player, slot_uid if slot_uid is not None else -1)
        if slot is None:
            if len(st.players[player].slots) == 1:
                slot = st.players[player].slots[0]
            else:
                raise IllegalCommand("spell.need_slot", "指令戰術須指定使用的魔物")
    else:
        explicit = st.slot_by_uid(player, slot_uid) if slot_uid is not None else None
        if explicit is not None and _spell_usable_by(game, player, explicit, card):
            slot = explicit
        else:   # 未指定:可使用的魔物中優先不受限制者(M-038 在「術を使えない」時仍可使用)
            usable = [s for s in st.players[player].slots if _spell_usable_by(game, player, s, card)]
            slot = next((s for s in usable
                         if not spell_block(game, player, s, attack=attack, card=card, defense=not attack)),
                        usable[0] if usable else None)
        if slot is None:
            raise IllegalCommand("spell.no_mamodo", "對應此戰術的魔物不在自己場上")
    if any_page and _spell_any_page_standby(game, player, page, slot, use) is None:
        raise IllegalCommand("page.not_open", "該頁未翻開或卡片已不在魔書中")
    rider = reg.SPELL_RIDERS.get(number)
    if rider and rider.once_per_turn and card.name_ja in ps.spell_names_by_turn.get(st.turn_no, set()):
        raise IllegalCommand("spell.used", "此戰術每回合只能使用 1 次")     # S-146「1ターンに1回だけ使える」
    if rider and rider.declare_condition and not rider.declare_condition.test(
            game, {"player": player, "slot": slot.uid, "side": use, "source": number}):
        raise IllegalCommand("spell.condition", "不符合此戰術的使用條件")   # S-146「〜とき使える」
    if attack and not attack_target_condition_ok(game, player, card):
        raise IllegalCommand("spell.condition", "不符合此戰術的使用條件(沒有可選的對手魔物)")
    block = spell_block(game, player, slot, attack=attack, card=card, defense=not attack)
    if block:
        raise IllegalCommand(block, "目前不能使用此戰術")
    cost = spell_cost(game, player, page, card, slot=slot, discount=discount, attack=attack)
    if (st.players[player].mp < cost
            and _free_spell_standby(game, player, card, slot, cost, "attack" if attack else "defense") is None):
        raise IllegalCommand("spell.mp", "MP 不足")
    return number, slot


def attack_target_condition_ok(game: Game, player: int, card: CardDef) -> bool:
    """以此戰術攻擊時,要選對手 1 隻魔物的戰術選得到對象(card-effects「攻防效果的宣告時確定」;選不到時不能宣告):
    S-058 / S-064(injure_instead)、S-179,以及 S-057 待命改成「相手の魔物1体を選び」的攻擊
    (P-022 已指定仍在場的對象時不再選)。快照的 condition_ok 共用此函式。"""
    st = game.state
    rider = reg.SPELL_RIDERS.get(card.number)
    if rider and (rider.injure_instead or rider.targets_opponent_mamodo):
        needs = True
    else:
        mine = [sb for sb in st.standby if sb.owner == player]
        names = spell_names(game, card, None)
        needs = (spell_has_untargeted_damage(card) and any(sb.kind == "injure_instead" for sb in mine)
                 and not any(sb.kind == "redirect_damage" and names_of(sb.data.get("mamodo")) & names
                             and st.slot_by_uid(1 - player, sb.data["slot_uid"]) is not None for sb in mine))
    return not needs or bool(selectable_opponent_slots(game, player))


def _ask_spell_discount(game: Game, batch: list[dict], side: str, decl: dict) -> bool:
    """宣告戰術時,M-008 的減費可用且付得起原價 → 詢問是否使用(回傳 True,待決策後續行);
    只付得起減費後的費用時直接使用。決定記在 decl["discount"]。"""
    player = decl["player"]
    page, card = decl["page"], game.db[decl["spell"]]
    slot = game.state.slot_by_uid(player, decl["slot"])
    decl["discount"] = _optional_discount(game, player, page, card, slot)
    if not decl["discount"] or game.state.players[player].mp < spell_cost(
            game, player, page, card, slot=slot, discount=False, attack=side == "attack"):
        return False
    sb = next(sb for sb in _spell_bonus_standbys(game, player, card, slot) if sb.data.get("optional"))
    # 減多少與魔力的變化由選項帶出,標題保持通用(對話框另外顯示來源卡)
    options = [{"value": True, "label": "spell_discount_use", "cost": -sb.data.get("cost_delta", 0),
                "power": sb.data.get("power_delta", 0)}, {"value": None, "label": "skip"}]
    game.state.pending = PendingChoice(kind="spell_discount", player=player, source=sb.source, options=options,
                                       data={"side": side, "decl": decl})
    game.emit(batch, "choice_required", kind="spell_discount", player=player, options=options)
    return True


def _free_spell_standby(game: Game, player: int, card: CardDef, slot: MamodoSlot | None, cost: int,
                        side: str):
    """PR-001「この魔物のコスト3までの術1つを、コスト0で使える」的待命:戰術是「名稱 の術」(依名稱判定,
    card-effects「『〇〇の術』的判定」),實際費用(不含追加費用)在上限以下(max_cost 為 None 時不限)。
    data["side"] 指定時只在那個用途適用(M-088「防御で使う」)。side 為 "attack" / "defense" / "nonbattle"。
    沒有時 None。"""
    if slot is None:
        return None
    names = spell_names(game, card, slot)
    return next((sb for sb in game.state.standby
                 if sb.kind == "spell_free" and sb.owner == player and names_of(sb.data["mamodo"]) & names
                 and sb.data.get("side", side) == side
                 and (sb.data["max_cost"] is None or cost <= sb.data["max_cost"])), None)


def _consume_free_spell(game: Game, batch: list[dict], player: int, card: CardDef, slot, cost: int,
                        side: str) -> bool:
    sb = _free_spell_standby(game, player, card, slot, cost, side)
    if sb is None:
        return False
    game.state.standby.remove(sb)
    game.emit(batch, "standby_resolved", card=sb.source, kind=sb.kind)
    return True


def _ask_spell_free(game: Game, batch: list[dict], side: str, decl: dict) -> bool:
    """宣告戰術時,PR-001 的費用 0 可用 → 詢問是否使用(付不起原價時直接使用)。決定記在 decl["free"]。"""
    player, card = decl["player"], game.db[decl["spell"]]
    slot = game.state.slot_by_uid(player, decl["slot"])
    cost = spell_cost(game, player, decl["page"], card, slot=slot, discount=decl.get("discount", False),
                      attack=side == "attack")
    sb = _free_spell_standby(game, player, card, slot, cost, side)
    if sb is None:
        decl["free"] = False
        return False
    if game.state.players[player].mp < cost:
        decl["free"] = True
        return False
    options = [{"value": True, "label": "spell_free_use"}, {"value": None, "label": "skip"}]
    game.state.pending = PendingChoice(kind="spell_free", player=player, source=sb.source, options=options,
                                       data={"side": side, "decl": decl, "free": True})
    game.emit(batch, "choice_required", kind="spell_free", player=player, options=options)
    return True


def _ask_free_nonbattle(game: Game, batch: list[dict], player: int, command: dict, sb: Standby) -> None:
    options = [{"value": True, "label": "spell_free_use"}, {"value": None, "label": "skip"}]
    game.state.pending = PendingChoice(kind="spell_free", player=player, source=sb.source, options=options,
                                       data={"side": "nonbattle", "player": player, "command": dict(command)})
    game.emit(batch, "choice_required", kind="spell_free", player=player, options=options)


def _spell_discount_resolver(game: Game, batch: list[dict], value, data) -> None:
    if value is not True and value is not None:
        raise IllegalCommand("choose.invalid", "須選擇是否使用")
    if data["side"] == "nonbattle":   # PR-001:非戰鬥戰術,決定後重新執行使用
        game.state.pending = None
        _use_book_card(game, batch, data["player"], {**data["command"], "free": value is True})
        return
    decl = data["decl"]
    decl["free" if data.get("free") else "discount"] = value is True
    _proceed_declaration(game, batch, data["side"], decl)
    if data["side"] == "attack":
        game.state.action_player = decl["player"]


reg.CHOICE_RESOLVERS["spell_discount"] = _spell_discount_resolver
reg.CHOICE_RESOLVERS["spell_free"] = _spell_discount_resolver   # PR-001:是否以費用 0 使用


def _proceed_declaration(game: Game, batch: list[dict], side: str, decl: dict) -> None:
    """減費之後:費用 0(PR-001)與追加費用(S-067 / S-097)的詢問,之後開始同意進入戰鬥確認(攻擊)或完成防禦宣告。"""
    if "free" not in decl and _ask_spell_free(game, batch, side, decl):
        return
    if "extra" not in decl and _ask_extra_cost(game, batch, side, decl):
        return
    if side == "attack":
        _open_battle_in(game, batch, decl)
    else:
        _finish_defense_declaration(game, batch, decl)


def _extra_cost_options(game: Game, player: int, card: CardDef, cost: int) -> list[int]:
    rider = reg.SPELL_RIDERS.get(card.number)
    if not rider or not rider.extra_cost:
        return [0]
    step, most = rider.extra_cost[0], rider.extra_cost[1]
    mp = game.state.players[player].mp
    return [v for v in range(0, most + 1, step) if cost + v <= mp]


def _ask_extra_cost(game: Game, batch: list[dict], side: str, decl: dict) -> bool:
    """宣告時詢問追加費用;只列付得起的量,只有 0 時不詢問。"""
    player, card = decl["player"], game.db[decl["spell"]]
    slot = game.state.slot_by_uid(player, decl["slot"])
    cost = 0 if decl.get("free") else spell_cost(game, player, decl["page"], card, slot=slot,
                                                discount=decl.get("discount", False), attack=side == "attack")
    values = _extra_cost_options(game, player, card, cost)
    if len(values) <= 1:
        decl["extra"] = 0
        return False
    rider = reg.SPELL_RIDERS[card.number]
    step, _, power, damage = rider.extra_cost
    if side == "defense" and not rider.counter:        # 非反擊的防禦用不到傷害:不列出,只加傷害時不詢問(S-183)
        damage = 0
        if not power and not rider.extra_cost_effect:
            decl["extra"] = 0
            return False
    options = [{"value": v, "label": "extra_cost", "amount": v, "power": power * v // step,
                "damage": damage * v // step} for v in values]
    if rider.extra_cost_effect:                        # Ex-063:追加改變的是效果,不是魔力 / 傷害
        for o in options:
            if o["amount"]:
                o["effect"] = rider.extra_cost_effect
    game.state.pending = PendingChoice(kind="spell_extra_cost", player=player, source=card.number,
                                       options=options, data={"side": side, "decl": decl})
    game.emit(batch, "choice_required", kind="spell_extra_cost", player=player)
    return True


def _spell_extra_cost_resolver(game: Game, batch: list[dict], value, data) -> None:
    if value not in {o["value"] for o in game.state.pending.options}:
        raise IllegalCommand("choose.invalid", "無效的追加費用")
    decl = data["decl"]
    decl["extra"] = value
    game.state.pending = None
    _proceed_declaration(game, batch, data["side"], decl)
    if data["side"] == "attack":
        game.state.action_player = decl["player"]


reg.CHOICE_RESOLVERS["spell_extra_cost"] = _spell_extra_cost_resolver


def _affordable_extra(game: Game, player: int, cost: int, extra: int, card: CardDef) -> int:
    """實際支付時的追加費用:宣告後 MP 可能已改變,取付得起的最大量。"""
    if not extra:
        return 0
    return max(v for v in _extra_cost_options(game, player, card, cost) if v <= extra)


def _extra_cost_data(side: str, number: str, extra: int) -> dict:
    """追加費用的加成寫進 battle.data:戰術魔力明細與攻擊傷害加值。"""
    rider = reg.SPELL_RIDERS.get(number)
    if not extra or not rider or not rider.extra_cost:
        return {}
    step, _, power, damage = rider.extra_cost
    data = {f"{side}_spell_power": [{"kind": "spell_bonus", "source": number, "amount": power * extra // step}]}
    if side == "attack" and damage:
        data["attack_damage_delta"] = damage * extra // step
    return data


def uses_this_turn(ps, key: str) -> int:
    """本回合已使用的次數:第 1 次記為 key,之後記為 key#2、key#3…(used_abilities 是集合)。"""
    return sum(1 for k in ps.used_abilities if k == key or k.startswith(key + "#"))


def _mark_used(ps, key: str) -> str:
    """記下 1 次使用,回傳實際記入的 key(E-052 還原時移除它)。"""
    n = uses_this_turn(ps, key)
    used = key if n == 0 else f"{key}#{n + 1}"
    ps.used_abilities.add(used)
    return used


def _granted_fighting(game: Game, player: int, slot: MamodoSlot):
    """S-113 賦予的「魔物の効果」《格闘》:作用中的 granted_fighting modifier 中,家族與這隻魔物相同的第一筆
    (以當下的家族判斷,期間中上場的也算;多張不疊加)。"""
    st = game.state
    fam = family(game, slot)
    return next((m for m in st.modifiers if m.kind == "granted_fighting" and m.target_player == player
                 and m.active(st.turn_no) and shares_name(m.data.get("mamodo"), fam)), None)


def _granted_attacks(game: Game, player: int, slot: MamodoSlot) -> list:
    """S-165 / S-171 / S-207 / S-208 / M-114 賦予、只能攻擊的「魔物の効果」:作用中的 granted_attack modifier 中
    對象符合這隻魔物的(家族,或 M-114 的石版魔物;以當下判斷,期間中上場的也算),依來源卡號各取第一筆
    (同一張卡賦予的是同一效果、不疊加;不同卡的是不同效果,M-114 FAQ Q2 / Q3)。"""
    st = game.state
    fam = family(game, slot)
    out, seen = [], set()
    for m in st.modifiers:
        if m.kind != "granted_attack" or m.target_player != player or not m.active(st.turn_no) or m.source in seen:
            continue
        if m.data.get("stone_tablet"):
            if not is_stone_tablet(game, slot):
                continue
        elif not shares_name(m.data.get("mamodo"), fam):
            continue
        seen.add(m.source)
        out.append(m)
    return out


def mamodo_attack_specs(game: Game, player: int, slot: MamodoSlot) -> list[dict]:
    """這隻魔物的全部魔物效果攻擊規格:卡號登記的(M-027 等)、S-113 的《格闘》、各張卡賦予的攻擊,依此順序。
    每項含使用次數的鍵 key(也是宣告時指定用的 ability)與來源 source(game-engine「魔物效果攻擊」)。"""
    out = []
    spec = reg.MAMODO_ATTACK.get(slot.top)
    if spec is not None:
        key = f"mamodo_attack:{slot.top}"
        out.append({**spec, "key": key, "ability": key, "source": slot.top})
    m = _granted_fighting(game, player, slot)
    if m is not None:
        key = f"fighting:{m.source}:{slot.uid}"
        out.append({"mp_cost": 0, "power": m.data["power"], "damage": m.data["damage"], "per_turn": 1,
                    "key": key, "ability": key, "source": m.source, "granted_by": m.source})
    for m in _granted_attacks(game, player, slot):
        key = f"granted_attack:{m.source}:{slot.uid}"
        out.append({"mp_cost": m.data.get("mp_cost", 0), "power": m.data["power"], "damage": m.data["damage"],
                    "per_turn": 1, "key": key, "ability": key, "source": m.source, "granted_by": m.source})
    return out


def mamodo_attack_spec(game: Game, player: int, slot: MamodoSlot, ability: str | None = None) -> dict | None:
    """這隻魔物的魔物效果攻擊規格:指定 ability 時取那一個,否則取第一個;沒有時 None。"""
    specs = mamodo_attack_specs(game, player, slot)
    if ability is None:
        return specs[0] if specs else None
    return next((s for s in specs if s["ability"] == ability), None)


def mamodo_defense_spec(game: Game, player: int, slot: MamodoSlot) -> dict | None:
    """這隻魔物的魔物效果防禦規格(M-039 等,或 S-113 賦予;攻防共用使用次數的鍵)。"""
    spec = reg.MAMODO_DEFENSE.get(slot.top)
    if spec is not None:
        return {**spec, "key": f"mamodo_defense:{slot.top}"}
    m = _granted_fighting(game, player, slot)
    if m is None:
        return None
    return {"mp_cost": 0, "power": m.data["power"], "key": f"fighting:{m.source}:{slot.uid}", "granted_by": m.source}


def _validate_mamodo_attack(game: Game, player: int, slot_uid, ability: str | None = None) -> tuple[MamodoSlot, dict]:
    """魔物效果攻擊(M-027):驗證魔物有指定的魔物效果攻擊(只有一個時可省略)且可支付費用。"""
    st = game.state
    slot = st.slot_by_uid(player, slot_uid if slot_uid is not None else -1)
    if slot is None:
        raise IllegalCommand("attack.no_slot", "找不到指定的場上魔物")
    specs = mamodo_attack_specs(game, player, slot)
    if ability is None and len(specs) > 1:
        raise IllegalCommand("attack.ability_required", "這隻魔物有多個魔物效果攻擊,要指定用哪一個")
    spec = mamodo_attack_spec(game, player, slot, ability)
    if spec is None:
        raise IllegalCommand("attack.no_mamodo_attack", "此魔物不能以魔物效果攻擊")
    block = mamodo_effect_block(game, player, slot)
    if block:
        raise IllegalCommand(f"attack.{block}", "此魔物的效果目前不能使用")
    if not mamodo_attack_condition_ok(game, player, slot, spec):
        raise IllegalCommand("attack.condition", "不符合此效果的使用條件")   # Ex-052 / Ex-055
    if book_damage_effects_blocked(game, player):
        raise IllegalCommand("attack.book_damage_blocked", "對手的效果使你不能使用傷害對手魔書的效果(P-053)")
    if uses_this_turn(st.players[player], spec["key"]) >= spec["per_turn"]:
        if _ability_reuse_standby(game, player, slot) is None:
            raise IllegalCommand("attack.used", "此效果本回合已使用過")   # 「１つの効果は、１ターンに１回だけ」(M-068 為 2 次)
        spec = {**spec, "mp_cost": 0, "reuse": True}                       # Ex-061:費用 0 再用 1 次
    if st.players[player].mp < spec["mp_cost"]:
        raise IllegalCommand("attack.mp", "MP 不足")
    return slot, spec


def mamodo_attack_condition_ok(game: Game, player: int, slot: MamodoSlot, spec: dict) -> bool:
    """魔物效果攻擊的使用條件(Ex-052「この魔物に『リィエン』がついていれば」)。"""
    cond = spec.get("condition")
    return cond is None or cond(game, player, slot)


def _ability_reuse_standby(game: Game, player: int, slot: MamodoSlot) -> Standby | None:
    """Ex-061:本回合可把這隻魔物(家族相符)已用過的魔物效果以費用 0 再用 1 次的待命。"""
    fam = family(game, slot)
    return next((sb for sb in game.state.standby if sb.kind == "reuse_ability" and sb.owner == player
                 and shares_name(sb.data.get("mamodo"), fam)), None)


def field_attack_spec(game: Game, player: int, fc) -> dict | None:
    """獨立卡區的卡的效果攻擊規格(含使用次數的鍵 key);沒有時 None。"""
    spec = reg.FIELD_ATTACK.get(fc.card)
    return None if spec is None else {**spec, "key": f"field_attack:{fc.card}"}


def field_attack_block(game: Game, player: int, fc) -> str | None:
    """場上卡的效果攻擊目前不能宣告的原因代碼(不含回合與攻擊限制;快照與指令共用);可以時 None。"""
    spec = field_attack_spec(game, player, fc)
    if spec is None:
        return "no_field_attack"
    if field_card_locked(game, player, fc):
        return "field_locked"                   # Ex-054
    if book_damage_effects_blocked(game, player):
        return "book_damage_blocked"            # P-053
    if uses_this_turn(game.state.players[player], spec["key"]) >= 1:
        return "used"
    if game.state.players[player].mp < spec["mp_cost"]:
        return "mp"
    return None


def _validate_field_attack(game: Game, player: int, field_uid):
    fc = next((f for f in game.state.players[player].field_cards if f.uid == field_uid), None)
    if fc is None:
        raise IllegalCommand("attack.no_field_card", "找不到指定的獨立卡區的卡")
    block = field_attack_block(game, player, fc)
    if block:
        raise IllegalCommand(f"attack.{block}", "目前不能以這張卡攻擊")
    return fc, field_attack_spec(game, player, fc)


def _consume_ability_reuse(game: Game, batch: list[dict], player: int, slot: MamodoSlot) -> None:
    sb = _ability_reuse_standby(game, player, slot)
    if sb is not None:
        game.state.standby.remove(sb)
        game.emit(batch, "standby_resolved", card=sb.source, kind=sb.kind)


def _declare_attack(game: Game, batch: list[dict], player: int, command: dict) -> None:
    st = game.state
    if player != st.turn_player:
        raise IllegalCommand("attack.not_turn_player", "只有回合玩家能攻擊")
    if restricted(game, player, NO_ATTACK):
        raise IllegalCommand("attack.restricted", "本回合不能攻擊")
    if restricted(game, player, ATTACK_ONCE) and st.players[player].attacks_this_turn >= 1:
        raise IllegalCommand("attack.limit", "本回合不能再攻擊(M-093)")
    if command.get("mode") == "mamodo":
        slot, spec = _validate_mamodo_attack(game, player, command.get("slot_uid"), command.get("ability"))
        st.interrupted_attack = None
        # granted_by:效果賦予的攻擊的來源卡(舞台與記錄顯示賦予的效果名稱用)
        granted = {"granted_by": spec["granted_by"]} if spec.get("granted_by") else {}
        st.battle_in = {"attacker": player, "mamodo_attack": True, "slot": slot.uid, "ability": spec["ability"],
                        **granted}
        game.emit(batch, "battle_in_check", attacker=player, spell=None,
                  mamodo=slot.top, slot=slot.uid, **granted)
        return
    if command.get("mode") == "field":       # 場上卡的效果攻擊(MJ-007)
        fc, _spec = _validate_field_attack(game, player, command.get("field_uid"))
        st.interrupted_attack = None
        st.battle_in = {"attacker": player, "field_attack": True, "field_uid": fc.uid, "card": fc.card, "slot": None}
        game.emit(batch, "battle_in_check", attacker=player, spell=None, card=fc.card, field_uid=fc.uid)
        return
    number, slot = _validate_spell_declaration(
        game, player, command.get("page"), command.get("slot_uid"), attack=True)
    st.interrupted_attack = None
    decl = {"player": player, "page": command["page"], "spell": number, "slot": slot.uid}
    if not _ask_spell_discount(game, batch, "attack", decl):
        _proceed_declaration(game, batch, "attack", decl)


def _open_battle_in(game: Game, batch: list[dict], decl: dict) -> None:
    st = game.state
    st.battle_in = {"attacker": decl["player"], "page": decl["page"], "spell": decl["spell"],
                    "slot": decl["slot"], "discount": decl["discount"], "extra": decl.get("extra", 0),
                    "free": decl.get("free", False)}
    game.emit(batch, "battle_in_check", attacker=decl["player"], spell=decl["spell"], slot=decl["slot"])


def interrupted_attack(game: Game, player: int) -> dict | None:
    """player 被插入行動打斷、仍可重新宣告的攻擊:同一回合,且戰術頁仍是 player 翻開的頁。"""
    rec = game.state.interrupted_attack
    if rec is None or rec["attacker"] != player or rec["turn_no"] != game.state.turn_no:
        return None
    if not (rec["mamodo_attack"] or rec.get("field_attack")) and rec["page"] not in game.state.players[player].open_pages():
        return None
    return rec


def _battle_in_response(game: Game, batch: list[dict], player: int, command: dict) -> None:
    st = game.state
    bi = st.battle_in
    if player != 1 - bi["attacker"]:
        raise IllegalCommand("battle_in.not_defender", "等待非回合玩家回應進入戰鬥確認")
    ctype = command.get("type")
    if ctype in ("battle_in_response", "pass"):
        st.battle_in = None
        _start_battle(game, batch, bi)
        return
    if ctype in ("play_card", "use_field_ability", "use_borrowed_effect", "use_book_card", "use_action_effect"):
        if ctype == "use_book_card" and _battle_icon_event(game, player, command.get("page")):
            raise IllegalCommand("event.timing", "有戰鬥圖示的事件卡只能在戰鬥中的「効果の使用」使用")
        st.battle_in = None
        st.interrupted_attack = {"attacker": bi["attacker"], "page": bi.get("page"),
                                 "mamodo_attack": bool(bi.get("mamodo_attack")), "slot": bi["slot"],
                                 "ability": bi.get("ability"),
                                 "field_attack": bool(bi.get("field_attack")), "field_uid": bi.get("field_uid"),
                                 "turn_no": st.turn_no}
        game.emit(batch, "battle_in_voided", attacker=bi["attacker"])
        _do_action(game, batch, player, command)
        st.action_player = bi["attacker"]
        st.consecutive_passes = 0
        return
    raise IllegalCommand("battle_in.invalid", "只能同意進入戰鬥或插入 1 個行動")


# ---------------------------------------------------------------- 戰鬥

def _consume_standby(game: Game, kind: str, predicate) -> list[Standby]:
    hits = [s for s in game.state.standby if s.kind == kind and predicate(s)]
    for s in hits:
        game.state.standby.remove(s)
    return hits


def _arm_next_battle_standbys(game: Game) -> None:
    """「このターン中の次のバトル」的待命(P-001 / P-007 / M-008 / S-019 / S-026):戰鬥開始時綁定到
    這場戰鬥;條件不符沒有生效的,在戰鬥結束時與「このバトル中」的待命一起移除,不留到之後的戰鬥。"""
    for s in game.state.standby:
        if s.data.get("expires") == "next_battle":
            s.data["expires"] = "battle"


@dataclass
class AttackStart:
    """攻擊來源準備好的戰鬥初始內容(戰術攻擊 / 魔物效果攻擊),交給共用的戰鬥開始流程。"""
    battle: dict                      # BattleState 的初始參數(attack_page / attack_spell / attack_slot)
    data: dict                        # battle.data 的初始內容
    started: dict                     # battle_started 事件的欄位
    is_spell: bool                    # 以戰術攻擊(「術」相關的待命只適用於戰術)
    spell_names: frozenset = frozenset()   # 攻擊戰術算是哪些魔物的戰術(card-effects「『〇〇の術』的判定」)
    discount: bool = False            # 選擇使用 M-008 的可選減費
    untargeted_damage: bool = False   # 攻擊戰術有沒有指定對象的傷害(S-057 會改變)
    slot_uid: int | None = None       # 攻擊的魔物
    family: str | None = None         # 攻擊的魔物的家族,魔物效果攻擊也有(P-042「『ダニー』の術や『魔物の効果』」)

    def spell_of(self, name: str | None) -> bool:
        """以「name」の術攻擊;name 為 None(不限定)時任何戰術攻擊。name 可為 W 魔物的合併名稱(任一方的戰術)。"""
        return self.is_spell and (name is None or bool(names_of(name) & self.spell_names))

    def by(self, name: str) -> bool:
        """以「name」の術或 name 的「魔物の効果」攻擊(P-042 / P-043)。W 魔物以戰術攻擊時看戰術的所屬,
        以魔物效果攻擊時兩個名稱都算(game-engine「W魔物以哪一方行動」)。"""
        return self.spell_of(name) or (not self.is_spell and shares_name(self.family, name))


def _prepare_spell_attack(game: Game, batch: list[dict], bi: dict) -> AttackStart:
    """戰術攻擊:再驗證(插入行動可能已改變盤面)、P-015 類任意頁待命、記錄頁、依使用魔物付費。"""
    st = game.state
    attacker, page, number, slot_uid = bi["attacker"], bi["page"], bi["spell"], bi["slot"]
    card = game.db[number]
    discount = bi.get("discount", False)
    _, using_slot = _validate_spell_declaration(game, attacker, page, slot_uid, attack=True,
                                                discount=discount)
    cost = spell_cost(game, attacker, page, card, slot=using_slot, discount=discount, attack=True)
    if (st.players[attacker].spell_page_uses.get(page, 0) >= spell_use_limit(game, attacker, card)
            and _consume_reuse(game, batch, attacker, page)):
        cost = 0                                         # S-098:已用過的戰術費用 0 再用一次
    if page not in st.players[attacker].open_pages():  # 經 P-015 類待命自任意頁使用
        _consume_any_page(game, batch, attacker, page, using_slot, "attack")
    if bi.get("free") and _consume_free_spell(game, batch, attacker, card, using_slot, cost, "attack"):
        cost = 0                                         # PR-001:費用 0(追加費用照付)
    extra = _affordable_extra(game, attacker, cost, bi.get("extra", 0), card)
    _record_spell_use(game, attacker, page)
    st.players[attacker].attacked_spell_pages.add(page)
    _lock_after_own_spell(game, batch, attacker, using_slot)   # M-075
    _consume_spell_cost_up(game, batch, attacker)              # P-056
    pay_mp(game, batch, attacker, cost + extra, f"spell:{number}")
    slot = st.slot_by_uid(attacker, slot_uid)
    return AttackStart(
        battle={"attack_page": page, "attack_spell": number, "attack_slot": slot_uid},
        data={**_extra_cost_data("attack", number, extra),
              "attack_usage": _spell_usage(card, "attack", page, cost + extra)}, started={"spell": number, "slot": slot_uid}, is_spell=True,
        spell_names=spell_names(game, card, using_slot), discount=discount,
        untargeted_damage=spell_has_untargeted_damage(card),
        slot_uid=slot_uid, family=family(game, slot) if slot else None)


def _prepare_mamodo_attack(game: Game, batch: list[dict], bi: dict) -> AttackStart:
    """魔物效果攻擊(M-027):合計魔力與傷害為卡片指定固定值,費用為固定 MP。"""
    attacker, slot_uid = bi["attacker"], bi["slot"]
    slot, spec = _validate_mamodo_attack(game, attacker, slot_uid, bi.get("ability"))  # 插入行動可能已改變盤面
    ps = game.state.players[attacker]
    if spec.get("reuse"):
        _consume_ability_reuse(game, batch, attacker, slot)
    key = _mark_used(ps, spec["key"])
    pay_mp(game, batch, attacker, spec["mp_cost"], spec["key"])
    return AttackStart(
        battle={"attack_page": None, "attack_spell": None, "attack_slot": slot_uid},
        # 固定魔力的來源:賦予的攻擊為賦予它的卡(S-207 等),舞台與明細據此顯示
        data={"attack_fixed_power": spec["power"], "attack_fixed_source": spec.get("granted_by") or slot.top,
              "attack_fixed_damage": spec["damage"],
              **({"attack_granted_by": spec["granted_by"]} if spec.get("granted_by") else {}),
              "attack_usage": usage_record(slot.top, "attack", spec["mp_cost"], {"ability": key})},
        started={"spell": None, "mamodo": slot.top, "slot": slot_uid,
                 **({"granted_by": spec["granted_by"]} if spec.get("granted_by") else {})}, is_spell=False,
        slot_uid=slot_uid, family=family(game, slot))


def _apply_spell_bonus(game, battle, sb):
    add_spell_power(battle, "attack", sb.source, sb.data.get("power_delta", 0))


def _apply_undefendable(game, battle, sb):
    battle.attack_undefendable = True


def _apply_no_protect(game, battle, sb):
    forbid_protection(battle, 1 - sb.owner)


def _apply_attack_spell_boost(game, battle, sb):
    add_spell_power(battle, "attack", sb.source, sb.data.get("power", 0))
    battle.data["attack_damage_delta"] = battle.data.get("attack_damage_delta", 0) + sb.data.get("damage", 0)


def _apply_injure_instead(game, battle, sb):
    battle.data["injure_instead"] = True


def _apply_redirect_damage(game, battle, sb):
    battle.data["injure_instead"] = True
    battle.data["injure_target"] = sb.data["slot_uid"]


def _apply_battle_lock(game, battle, sb):
    from .effects.primitives import add_restriction
    for flag in sb.data.get("flags", ()):
        add_restriction(game, [], source=sb.source, owner=sb.owner, target_player=1 - sb.owner,
                        flag=flag, duration=DUR_BATTLE)


# 戰鬥開始時消耗的「下一場戰鬥」待命:(種類, 適用條件(待命, 攻擊), 套用)。依此順序消耗。
# 「術」相關的待命(效果文寫「術」)只適用於戰術攻擊;限定魔物的待命要「該魔物の術」(card-effects「『〇〇の術』的判定」)。
# 新增作用於下一場戰鬥的待命時在此加一列(見 game-engine/design.md「戰鬥開始與待命表」)。
BATTLE_START_STANDBYS = (
    # M-008 減費減魔力(選擇使用時才套用)/ P-007 加魔力
    ("spell_bonus",
     lambda sb, a: a.spell_of(sb.data.get("mamodo"))
     and (a.discount or not sb.data.get("optional")),
     _apply_spell_bonus),
    # 攻擊不可被防禦:S-019 / S-026 不限定;P-001 限「ガッシュ・ベル」の術で攻撃;M-054 限這隻魔物(名稱)的戰術
    ("attack_undefendable",
     lambda sb, a: sb.data.get("mamodo") is None or a.spell_of(sb.data["mamodo"]),
     _apply_undefendable),
    # P-042:以「指定魔物の術」或該魔物的魔物效果攻擊時,本場戰鬥對手的限制
    ("battle_lock", lambda sb, a: a.by(sb.data.get("mamodo")), _apply_battle_lock),
    # PR-006:下一場戰鬥的攻擊戰術(不論來自哪一頁)魔力與傷害加成;魔物效果攻擊不適用
    ("attack_spell_boost", lambda sb, a: a.is_spell, _apply_attack_spell_boost),
    # PR-026 / PR-027:以選定的那一頁攻擊時魔力與傷害加成
    ("spell_page_boost", lambda sb, a: a.is_spell and a.battle.get("attack_page") == sb.data.get("spell_page"),
     _apply_attack_spell_boost),
    # E-013:本場戰鬥中,使用者的對手不能保護(魔書與魔物的傷害)
    ("no_protect", lambda sb, a: True, _apply_no_protect),
    # M-091:以「この魔物の術」(使用時的名稱)攻擊時,對手不能保護攻擊的傷害(同 S-060 的做法)
    ("no_protect_spell", lambda sb, a: a.spell_of(sb.data["mamodo"]), _apply_no_protect),
    # S-057:下一場戰鬥的攻擊戰術,沒有指定對象的傷害改為傷害對手 1 隻魔物(已指定對象與沒有傷害的不改變)
    ("injure_instead", lambda sb, a: a.untargeted_damage, _apply_injure_instead),
    # P-022:以「指定魔物の術」攻擊時,傷害改給指定的對手魔物
    ("redirect_damage", lambda sb, a: a.spell_of(sb.data.get("mamodo")),
     _apply_redirect_damage),
)


def _start_battle(game: Game, batch: list[dict], bi: dict) -> None:
    """戰鬥開始:準備攻擊來源(戰術 / 魔物效果攻擊),之後共用建立戰鬥、啟用待命、發出事件與消耗待命。"""
    st = game.state
    attacker = bi["attacker"]
    if bi.get("field_attack"):
        _start_field_attack(game, batch, bi)
        return
    prepare = _prepare_mamodo_attack if bi.get("mamodo_attack") else _prepare_spell_attack
    _begin_battle(game, batch, bi, prepare(game, batch, bi))


def _start_field_attack(game: Game, batch: list[dict], bi: dict) -> None:
    """場上卡的效果攻擊(MJ-007):戰鬥開始(宣告時點)付費、記使用次數,再解決效果文的宣告時處理(擲幣);
    由 tree.BeginFieldAttack 建立戰鬥,條件不成立時不建立戰鬥(begin_field_attack / field_attack_failed)。"""
    attacker = bi["attacker"]
    fc, spec = _validate_field_attack(game, attacker, bi["field_uid"])   # 插入行動可能已改變盤面
    _mark_used(game.state.players[attacker], spec["key"])
    pay_mp(game, batch, attacker, spec["mp_cost"], spec["key"])
    game.emit(batch, "field_attack_declared", player=attacker, card=fc.card, field_uid=fc.uid)
    if spec["declare"] is None:
        begin_field_attack(game, batch, attacker, fc.uid)
        return
    from .effects.tree import run_effect
    run_effect(game, batch, spec["declare"], {"player": attacker, "source": fc.card, "field_uid": fc.uid,
                                               "side": "attack"})


def begin_field_attack(game: Game, batch: list[dict], attacker: int, field_uid: int) -> None:
    """場上卡的攻擊開始戰鬥:合計魔力與傷害為卡片指定的固定值,沒有攻擊的魔物。卡已離場時不攻擊。"""
    fc = next((f for f in game.state.players[attacker].field_cards if f.uid == field_uid), None)
    if fc is None:
        field_attack_failed(game, batch, attacker, None)
        return
    spec = field_attack_spec(game, attacker, fc)
    a = AttackStart(
        battle={"attack_page": None, "attack_spell": None, "attack_slot": None},
        data={"attack_fixed_power": spec["power"], "attack_fixed_source": fc.card,
              "attack_fixed_damage": spec["damage"], "attack_field_card": fc.card,
              "attack_usage": usage_record(fc.card, "attack", spec["mp_cost"], {"ability": spec["key"]})},
        started={"spell": None, "mamodo": None, "slot": None, "card": fc.card, "field_uid": fc.uid},
        is_spell=False)
    _begin_battle(game, batch, {"attacker": attacker, "field_attack": True}, a)


def field_attack_failed(game: Game, batch: list[dict], attacker: int, card: str | None) -> None:
    """場上卡的攻擊條件不成立(MJ-007 擲出反面):不開始戰鬥,行動權回到回合玩家(同戰鬥結束後)。"""
    st = game.state
    game.emit(batch, "field_attack_failed", player=attacker, card=card)
    st.action_player = st.turn_player
    st.consecutive_passes = 0


def is_mamodo_effect_attack(battle: BattleState) -> bool:
    """這場攻擊是「魔物の効果」的攻擊:不是戰術、也不是場上卡(MJ-007)的攻擊。"""
    return battle.attack_spell is None and not battle.data.get("attack_field_card")


def _begin_battle(game: Game, batch: list[dict], bi: dict, a: AttackStart) -> None:
    """建立戰鬥、啟用待命、發出事件與消耗待命,之後續行宣告時效果(戰術 / 魔物效果 / 場上卡的攻擊共用)。"""
    st = game.state
    attacker = bi["attacker"]
    battle = BattleState(attacker=attacker, step=STEP_DEFENSE, **a.battle)
    battle.data.update(a.data)
    st.battle = battle
    _arm_next_battle_standbys(game)
    ps = st.players[attacker]
    ps.attacks_this_turn += 1          # M-093
    ps.attacked_slots_by_turn = {t: u for t, u in ps.attacked_slots_by_turn.items() if t >= st.turn_no - 2}
    ps.attacked_slots_by_turn.setdefault(st.turn_no, []).append(battle.attack_slot)   # M-088
    game.emit(batch, "battle_started", attacker=attacker, **a.started)
    for kind, applies, apply in BATTLE_START_STANDBYS:
        for sb in _consume_standby(game, kind, lambda s, applies=applies: s.owner == attacker and applies(s, a)):
            apply(game, battle, sb)
            game.emit(batch, "standby_resolved", card=sb.source, kind=sb.kind)
    # 攻擊時解決的待命(M-055 / P-043):條件在戰鬥開始時判斷,成立者在宣告時效果之前依序執行
    for sb in game.state.standby:
        if sb.kind != "on_attack":
            continue
        if sb.data.get("opponent_attack"):   # S-153:持有者的對手的回合中,每場攻擊各解決一次
            sb.data["armed"] = (sb.owner == 1 - attacker and sb.created_turn < st.turn_no
                                and reg.ON_ATTACK[sb.source][1](game, sb, a))
        elif sb.owner == attacker and reg.ON_ATTACK[sb.source][1](game, sb, a):
            sb.data["armed"] = True
    # 魔物效果攻擊是「魔物の効果」:防方的ジャマー(M-026)可使攻擊無效,詢問結束後才續行宣告時效果
    if bi.get("mamodo_attack") and _offer_battle_jammer(game, batch, "attack", 1 - attacker, a.started["mamodo"]):
        return
    _attack_declare_continue(game, batch)


def _attack_declare_continue(game: Game, batch: list[dict]) -> None:
    # 攻擊時的待命(M-055 / P-043)先執行(可建立決策;效果樹最後以 ContinueAttackDeclaration 回到這裡),
    # 之後宣告時確定:改為傷害對手魔物的攻擊先選對象,再來是宣告時效果(擲硬幣等)
    if _run_next_on_attack(game, batch):
        return
    if _ask_injure_target(game, batch):
        return
    _attack_declare_effects(game, batch)


def _run_next_on_attack(game: Game, batch: list[dict]) -> bool:
    """執行下一個攻擊時的待命(戰鬥開始時記下的);有執行時回傳 True(效果樹結束時會再呼叫
    _attack_declare_continue)。攻擊已被無效時不再執行(M-055 反面)。"""
    from .effects.tree import run_effect
    st = game.state
    battle = st.battle
    sb = next((s for s in st.standby if s.kind == "on_attack" and s.data.get("armed")), None)
    if sb is None or battle.attack_negated:
        return False
    if sb.data.get("opponent_attack"):
        sb.data["armed"] = False             # 持續到下一個回合結束,不移除(S-153)
    else:
        st.standby.remove(sb)
    game.emit(batch, "standby_resolved", card=sb.source, kind=sb.kind)
    run_effect(game, batch, reg.ON_ATTACK[sb.source][0],
               {"player": sb.owner, "source": sb.source, "self_slot": sb.data.get("slot_uid"),
                "target": sb.data.get("target"), "target_mamodo": sb.data.get("target_mamodo"),
                "standby_turn_lock": sb.data.get("turn_lock", "")})   # M-116 在排定時判斷(S-153)
    return True


def _attack_declare_effects(game: Game, batch: list[dict]) -> None:
    battle = game.state.battle
    if _ask_attack_power_from(game, batch):
        return
    rider = reg.SPELL_RIDERS.get(battle.attack_spell) if battle.attack_spell else None
    if rider and rider.on_declare:
        rider.on_declare(game, batch, battle.attacker, "attack")


def _ask_attack_power_from(game: Game, batch: list[dict]) -> bool:
    """S-089 的待命:攻擊宣告時由攻擊方選擇自己場上攻擊魔物以外的 1 隻魔物,存入
    battle.data["attack_power_from"];魔力勝負時加上它當下的魔力。只有 1 隻時自動,沒有時不生效。
    建立決策時回傳 True,選擇後續行宣告時效果。"""
    st = game.state
    battle = st.battle
    if "attack_power_from" in battle.data:
        return False
    sb = next((s for s in st.standby if s.kind == "attack_power_from_mamodo" and s.owner == battle.attacker), None)
    if sb is None:
        return False
    others = [s for s in st.players[battle.attacker].slots if s.uid != battle.attack_slot and not s.petrified]
    battle.data["attack_power_from"] = {"source": sb.source, "slot": others[0].uid if len(others) == 1 else None}
    if len(others) <= 1:
        return False
    st.pending = PendingChoice(kind="attack_power_from", player=battle.attacker, source=sb.source,
                               options=[slot_option(battle.attacker, s) for s in others])
    game.emit(batch, "choice_required", kind="attack_power_from", player=battle.attacker)
    return True


def _attack_power_from_resolver(game: Game, batch: list[dict], value, data) -> None:
    st = game.state
    battle = st.battle
    if value not in {o["value"] for o in st.pending.options}:
        raise IllegalCommand("choose.invalid", "須選擇攻擊魔物以外的自己魔物")
    st.pending = None
    battle.data["attack_power_from"]["slot"] = value
    _attack_declare_effects(game, batch)


reg.CHOICE_RESOLVERS["attack_power_from"] = _attack_power_from_resolver


def _ask_injure_target(game: Game, batch: list[dict]) -> bool:
    """S-058 / S-057 待命:攻擊宣告時由攻擊方選擇對手的魔物,存入 battle.data["injure_target"]
    (game-engine「戰鬥流程五步驟」:對象於宣告時選擇)。建立決策時回傳 True,選擇後續行宣告時效果。"""
    st = game.state
    battle = st.battle
    rider = reg.SPELL_RIDERS.get(battle.attack_spell) if battle.attack_spell else None
    if not ((rider and rider.injure_instead) or battle.data.get("injure_instead")):
        return False
    if "injure_target" in battle.data:   # P-022 已指定對象:仍在場就不詢問,已離場則照常打魔書
        if st.slot_by_uid(battle.defender, battle.data["injure_target"]) is None:
            battle.data.pop("injure_target")
            battle.data.pop("injure_instead", None)
        return False
    targets = selectable_opponent_slots(game, battle.attacker)    # S-121 保護的除外
    if len(targets) <= 1:
        battle.data["injure_target"] = targets[0].uid if targets else None
        return False
    st.pending = PendingChoice(
        kind="injure_instead_target", player=battle.attacker, source=battle.attack_spell,
        options=[slot_option(battle.defender, s) for s in targets], data={"declare": True})
    game.emit(batch, "choice_required", kind="injure_instead_target", player=battle.attacker)
    return True


def _battle_command(game: Game, batch: list[dict], player: int, command: dict) -> None:
    st = game.state
    battle = st.battle
    ctype = command.get("type")
    if battle.step == STEP_DEFENSE:
        if player != battle.defender:
            raise IllegalCommand("defense.not_defender", "等待防禦方宣告")
        if ctype == "no_defense" or (ctype == "pass"):
            battle.defense_declared = True
            game.emit(batch, "no_defense", player=player)
            _enter_effects_step(game, batch)
            return
        if ctype == "declare_defense":
            if attack_undefendable(game, battle):
                raise IllegalCommand("defense.undefendable", "此攻擊不可被防禦")
            if restricted(game, player, NO_DEFENSE):
                raise IllegalCommand("defense.restricted", "目前不能防禦")
            if command.get("mode") == "mamodo":
                _declare_mamodo_defense(game, batch, player, command.get("slot_uid"))
                return
            number, slot = _validate_spell_declaration(
                game, player, command.get("page"), command.get("slot_uid"), attack=False)
            decl = {"player": player, "page": command["page"], "spell": number, "slot": slot.uid}
            if not _ask_spell_discount(game, batch, "defense", decl):
                _proceed_declaration(game, batch, "defense", decl)
            return
        raise IllegalCommand("defense.invalid", "防禦方只能宣告防禦或不防禦")

    if battle.step == STEP_EFFECTS:
        if player != battle.data.get("effect_turn"):
            raise IllegalCommand("priority.other", "現在不是你使用戰鬥中效果的時機")
        if ctype == "pass":
            battle.effect_passes += 1
            game.emit(batch, "passed", player=player)
            if battle.effect_passes >= 2:
                _resolve_showdown(game, batch)
            else:
                battle.data["effect_turn"] = 1 - player
            return
        if ctype in ("use_field_ability", "use_borrowed_effect") or (
                ctype == "use_book_card" and _battle_icon_event(game, player, command.get("page"))):
            if ctype == "use_field_ability":
                _use_field_ability(game, batch, player, command, in_battle=True)
            elif ctype == "use_book_card":   # 有戰鬥圖示的事件卡(E-053)
                _use_book_card(game, batch, player, command)
            else:
                _use_borrowed_effect(game, batch, player, in_battle=True)
            battle.effect_passes = 0
            if st.battle is not None:
                if st.pending is None:
                    battle.data["effect_turn"] = 1 - player
                else:
                    battle.data["pending_flip"] = player  # 決策解決後再輪替
            return
        raise IllegalCommand("battle.invalid", "戰鬥中只能使用帶戰鬥圖示的效果或 pass")
    raise IllegalCommand("battle.step", "戰鬥狀態異常")


def _declare_mamodo_defense(game: Game, batch: list[dict], player: int, slot_uid) -> None:
    """魔物效果防禦(M-039):支付固定 MP,以卡片指定的合計魔力防禦(不加魔物魔力、不吃戰術加成)。"""
    st = game.state
    battle = st.battle
    slot = st.slot_by_uid(player, slot_uid if slot_uid is not None else -1)
    if slot is None:
        raise IllegalCommand("defense.no_slot", "找不到指定的場上魔物")
    spec = mamodo_defense_spec(game, player, slot)
    if spec is None:
        raise IllegalCommand("defense.no_mamodo_defense", "此魔物不能以魔物效果防禦")
    block = mamodo_effect_block(game, player, slot)
    if block:
        raise IllegalCommand(f"defense.{block}", "此魔物的效果目前不能使用")
    reuse = spec["key"] in st.players[player].used_abilities
    if reuse:
        if _ability_reuse_standby(game, player, slot) is None:
            raise IllegalCommand("defense.used", "此效果本回合已使用過")
        spec = {**spec, "mp_cost": 0}                                      # Ex-061:費用 0 再用 1 次
    if st.players[player].mp < spec["mp_cost"]:
        raise IllegalCommand("defense.mp", "MP 不足")
    if reuse:
        _consume_ability_reuse(game, batch, player, slot)
    st.players[player].used_abilities.add(spec["key"])
    pay_mp(game, batch, player, spec["mp_cost"], spec["key"])
    battle.data["defense_usage"] = usage_record(slot.top, "defense", spec["mp_cost"], {"ability": spec["key"]})
    battle.defense_slot = slot.uid
    battle.defense_declared = True
    battle.data["defense_fixed_power"] = spec["power"]
    battle.data["defense_fixed_source"] = slot.top
    game.emit(batch, "defense_declared", player=player, spell=None, mamodo=slot.top, slot=slot.uid)
    # 魔物效果防禦是「魔物の効果」:攻方的ジャマー(M-026)可使防禦無效
    if _offer_battle_jammer(game, batch, "defense", battle.attacker, slot.top):
        return
    _enter_effects_step(game, batch)


def _defended(battle: BattleState) -> bool:
    """防方有宣告防禦(戰術或魔物效果)。"""
    return bool(battle.defense_spell) or "defense_fixed_power" in battle.data


def _finish_defense_declaration(game: Game, batch: list[dict], decl: dict) -> None:
    st = game.state
    battle = st.battle
    player, page, number, discount = decl["player"], decl["page"], decl["spell"], decl["discount"]
    slot = st.slot_by_uid(player, decl["slot"])
    card = game.db[number]
    cost = spell_cost(game, player, page, card, slot=slot, discount=discount)
    if (st.players[player].spell_page_uses.get(page, 0) >= spell_use_limit(game, player, card)
            and _consume_reuse(game, batch, player, page)):
        cost = 0                                         # S-098
    if page not in st.players[player].open_pages():
        _consume_any_page(game, batch, player, page, slot, "defense")
    if decl.get("free") and _consume_free_spell(game, batch, player, card, slot, cost, "defense"):
        cost = 0                                         # PR-001 / M-088
    extra = _affordable_extra(game, player, cost, decl.get("extra", 0), card)
    _record_spell_use(game, player, page)
    _lock_after_own_spell(game, batch, player, slot)   # M-075
    _consume_spell_cost_up(game, batch, player)        # P-056
    pay_mp(game, batch, player, cost + extra, f"spell:{number}")
    battle.data["defense_usage"] = _spell_usage(card, "defense", page, cost + extra)
    for k, v in _extra_cost_data("defense", number, extra).items():
        battle.data.setdefault(k, [] if isinstance(v, list) else 0)
        battle.data[k] = battle.data[k] + v
    if extra:
        battle.data["defense_extra_cost"] = extra       # Ex-063:追加費用改變效果(on_effects_end 讀取)
    battle.defense_page = page
    battle.defense_spell = number
    battle.defense_slot = slot.uid
    battle.defense_declared = True
    game.emit(batch, "defense_declared", player=player, spell=number, slot=slot.uid)
    names = spell_names(game, game.db[number], slot)
    for sb in _consume_standby(game, "spell_bonus",
                               lambda s: s.owner == player and (
                                   s.data.get("mamodo") is None or names_of(s.data["mamodo"]) & names)
                               and (discount or not s.data.get("optional"))):
        add_spell_power(battle, "defense", sb.source, sb.data.get("power_delta", 0))
        game.emit(batch, "standby_resolved", card=sb.source, kind=sb.kind)
    rider = reg.SPELL_RIDERS.get(number)
    if rider and rider.on_declare:
        rider.on_declare(game, batch, player, "defense")
    _enter_effects_step(game, batch)


def _enter_effects_step(game: Game, batch: list[dict]) -> None:
    battle = game.state.battle
    battle.step = STEP_EFFECTS
    battle.effect_passes = 0
    battle.data["effect_turn"] = battle.attacker  # 攻方先使用效果
    game.emit(batch, "battle_effects_step", attacker=battle.attacker)


def _side_total(game: Game, battle: BattleState, side: str) -> int:
    return side_breakdown(game, battle, side)[0]


def side_breakdown(game: Game, battle: BattleState, side: str) -> tuple[int, list[dict]]:
    """一方(attack / defense)的合計魔力與逐項明細;各項 amount 加總恆等於合計。
    不防禦時明細為空、合計 0;被無效化時以「無效化」調整項把合計歸 0。"""
    if side == "attack":
        negated, negated_by = battle.attack_negated, battle.data.get("attack_negated_by")
        if battle.attack_spell is None:  # 魔物效果攻擊:固定合計魔力
            total = battle.data.get("attack_fixed_power", 0)
            items = [_item("fixed", battle.data.get("attack_fixed_source"), total)]
            total, items = _static_total(game, battle.attacker, battle.attack_slot, total, items)
            total, items = _attack_power_from(game, battle, total, items)
            total, items = _side_power(game, battle.attacker, "attack", total, items)
            return _negate(total, items, negated, negated_by)
        player, slot_uid, spell = battle.attacker, battle.attack_slot, battle.attack_spell
    else:
        if not _defended(battle):
            return 0, []
        negated, negated_by = battle.defense_negated, battle.data.get("defense_negated_by")
        if not battle.defense_spell:  # 魔物效果防禦:固定合計魔力
            total = battle.data["defense_fixed_power"]
            total, items = _static_total(game, battle.defender, battle.defense_slot, total,
                                         [_item("fixed", battle.data.get("defense_fixed_source"), total)])
            total, items = _side_power(game, battle.defender, "defense", total, items)
            return _negate(total, items, negated, negated_by)
        player, slot_uid, spell = battle.defender, battle.defense_slot, battle.defense_spell
    card = game.db[spell]
    rider = reg.SPELL_RIDERS.get(spell)
    if rider and rider.fixed_total and side in rider.fixed_total:   # S-087:合計魔力固定,不加其他加成
        total = rider.fixed_total[side]
        return _negate(total, [_item("fixed", spell, total)], negated, negated_by)
    slot = game.state.slot_by_uid(player, slot_uid)
    mamodo, items = power_breakdown(game, player, slot) if slot else (0, [])
    # 戰術的魔力(特殊為 0),加上戰術自身的加值與待命 / 效果的加成(S-016 / S-017 / S-040 / M-008 / P-007)
    spell_items = [_item("spell", spell, 0 if card.power_special else (card.power_bonus or 0))]
    spell_items += [dict(i) for i in battle.data.get(f"{side}_spell_power", [])]
    if rider and rider.power_per_count:                     # S-143:依當下計數的戰術魔力
        spec, per = rider.power_per_count
        spell_items.append(_item("spell_count", spell, spec.value(game, {"player": player}) * per))
    st = game.state
    spell_items += [_item("attr_power", m.source, m.amount) for m in st.modifiers   # S-062:雙方的屬性加成
                    if m.kind == "attr_power" and m.active(st.turn_no) and m.data.get("attr") == card.attr_name]
    spell_items += [_item("static_spell", number, amount)                             # PR-004:常駐的戰術加成
                    for number, s in _field_cards(game, player, reg.STATIC_SPELL_POWER)
                    if (amount := reg.STATIC_SPELL_POWER[number](game, player, card))]
    spell_items += [_item("static_spell", f.card, amount)                             # MJ-008 / 010 / 011:獨立卡區
                    for f in game.state.players[player].field_cards
                    if f.card in reg.STATIC_SPELL_POWER and not field_card_locked(game, player, f)
                    and (amount := reg.STATIC_SPELL_POWER[f.card](game, player, card))]
    spell_items += [_item("spell_named", m.source, m.data.get("power", 0))           # PR-010:依戰術名稱的加成
                    for m in _spell_named_modifiers(game, player, card) if m.data.get("power")]
    spell_pw = sum(i["amount"] for i in spell_items)
    if spell_pw < 0:  # 戰術的魔力加減不低於 0(M-008「0より小さくはならない」)
        spell_items.append(_item("spell_floor", None, -spell_pw))
    zero = next((z for z in battle.data.get("attr_spell_power_zero", ())   # S-169:對手的該屬性戰術魔力為 0
                 if z["player"] == player and z["attr"] == card.attr_name and not _side_negated(battle, z["side"])), None)
    if zero and max(0, spell_pw):
        spell_items.append(_item("attr_zero", zero["source"], -max(0, spell_pw)))
        spell_pw = 0
    total, items = mamodo + max(0, spell_pw), items + spell_items
    total, items = _static_total(game, player, slot_uid, total, items)
    if side == "attack":
        total, items = _attack_power_from(game, battle, total, items)
    total, items = _side_power(game, player, side, total, items)
    return _negate(total, items, negated, negated_by)


def _side_negated(battle: BattleState, side: str | None) -> bool:
    return battle.attack_negated if side == "attack" else battle.defense_negated if side == "defense" else False


def spell_power_preview(game: Game, player: int, slot: MamodoSlot, number: str, side: str) -> tuple[int, list[dict]]:
    """player 以 slot 使用戰術 number 宣告攻擊(side "attack")或防禦("defense")時的預估合計魔力與明細。
    以不掛到狀態上的假設戰鬥呼叫 side_breakdown:與魔力勝負同一個計算,含戰術自身在宣告前就能確定的
    宣告時加成(_declare_bonus_preview),不含擲硬幣與戰鬥中的效果(戰鬥開始時才生效的待命加成、
    追加費用、對手的效果)。"""
    if side == "attack":
        battle = BattleState(attacker=player, step=STEP_DEFENSE, attack_page=None, attack_spell=number,
                             attack_slot=slot.uid)
    else:
        battle = BattleState(attacker=1 - player, step=STEP_EFFECTS, attack_page=None, attack_spell=None,
                             attack_slot=-1, defense_spell=number, defense_slot=slot.uid, defense_declared=True)
    _declare_bonus_preview(game, battle, player, number, side)
    return side_breakdown(game, battle, side)


def _declare_bonus_preview(game: Game, battle: BattleState, player: int, number: str, side: str) -> None:
    """戰術 number 的宣告時效果樹中,宣告前就能確定的自身魔力加成,照實戰寫進假設戰鬥的明細。
    只求值依公開狀態的條件(SideIs、OpponentUsedAttrLastTurn、OwnUsedSpellNamedLastTurn);擲硬幣、選擇等節點與其下的效果不走,
    不認得的節點略過——最多少算(回到不含宣告時效果的預估),不會多算。"""
    from .effects import tree as T
    root = T.EFFECTS.get(f"{number}:rider.on_declare")
    ctx = {"player": player, "side": side, "source": number}

    def walk(node) -> None:
        if isinstance(node, T.Sequence):
            for step in node.steps:
                walk(step)
        elif isinstance(node, T.When):
            if isinstance(node.cond, (T.SideIs, T.OpponentUsedAttrLastTurn, T.OwnUsedSpellNamedLastTurn)):
                walk(node.then if node.cond.test(game, ctx) else node.otherwise)
        elif isinstance(node, T.AddAttackSelfBonus):      # 與各節點的 run 相同的明細項
            add_spell_power(battle, "attack", number, node.amount)
        elif isinstance(node, T.AddDefenseSelfBonus):
            add_spell_power(battle, "defense", number, node.amount, kind="defense_self")
        elif isinstance(node, T.AddSpellSelfBonus):
            add_spell_power(battle, side, number, node.amount)

    if root is not None:
        walk(root)


def _field_cards(game: Game, player: int, table: dict) -> list[tuple[str, MamodoSlot]]:
    """player 場上(魔物頂層與搭檔)登記在 table 的常駐效果卡:[(卡號, 所在 slot)];同卡號多張各列一次,
    被「使えない」擋下的、自身的使用條件(reg.in_play_when)不成立的不列。"""
    out = []
    for s in game.state.players[player].slots:
        for number in (s.top, *s.partner_cards):
            if number in table and not card_effect_blocked(game, player, s, number) \
                    and (number not in reg.IN_PLAY_WHEN or reg.IN_PLAY_WHEN[number](game, player, s)):
                out.append((number, s))
    return out


def _static_total(game: Game, player: int, slot_uid, total: int, items: list[dict]) -> tuple[int, list[dict]]:
    """Ex-036:場上效果對合計魔力的加成(戰術、魔物效果攻擊與防禦都適用)。"""
    slot = game.state.slot_by_uid(player, slot_uid) if slot_uid is not None else None
    if slot is None:
        return total, items
    for number, _s in _field_cards(game, player, reg.STATIC_TOTAL_POWER):
        amount = reg.STATIC_TOTAL_POWER[number](game, player, slot)
        if amount:
            total, items = total + amount, items + [_item("static_total", number, amount)]
    return total, items


def _side_power(game: Game, player: int, side: str, total: int, items: list[dict]) -> tuple[int, list[dict]]:
    """MJ-002 / MJ-005:本回合自己所有防禦 / 攻擊的合計魔力 +N(戰術與魔物效果的攻防都適用)。"""
    st = game.state
    for m in st.modifiers:
        if (m.kind == "side_power" and m.active(st.turn_no) and m.target_player == player
                and m.data.get("side") == side):
            total, items = total + m.amount, items + [_item("side_power", m.source, m.amount)]
    return total, items


def _spell_named_modifiers(game: Game, player: int, card: CardDef) -> list[Modifier]:
    """PR-010:本回合作用於某魔物名稱完全相符之戰術的持續效果。"""
    st = game.state
    return [m for m in st.modifiers
            if m.kind == "spell_named" and m.active(st.turn_no) and m.target_player == player
            and any(shares_name(n, m.data.get("mamodo")) for n in spell_names(game, card, None))
            and card.name_ja == m.data.get("name")]


def _attack_power_from(game: Game, battle: BattleState, total: int, items: list[dict]) -> tuple[int, list[dict]]:
    """S-089:攻擊的合計魔力加上宣告時選定的自己魔物當下的魔力(已離場則沒有)。"""
    info = battle.data.get("attack_power_from")
    slot = game.state.slot_by_uid(battle.attacker, info["slot"]) if info and info.get("slot") is not None else None
    if slot is None:
        return total, items
    amount = slot_power(game, battle.attacker, slot)
    return total + amount, items + [_item("mamodo_bonus", info["source"], amount)]


def _negate(total: int, items: list[dict], negated: bool, source: str | None) -> tuple[int, list[dict]]:
    if not negated:
        return total, items
    return 0, items + [_item("negated", source, -total)]


def attack_spell_names(game: Game, battle: BattleState) -> frozenset:
    """攻擊戰術算是哪些魔物的戰術(card-effects「『〇〇の術』的判定」);魔物效果攻擊為空。"""
    if battle.attack_spell is None:
        return frozenset()
    return spell_names(game, game.db[battle.attack_spell], game.state.slot_by_uid(battle.attacker, battle.attack_slot))


def _attack_damage_amount(game: Game, battle: BattleState) -> int:
    if battle.attack_spell is None:  # 魔物效果攻擊:固定傷害
        base = battle.data.get("attack_fixed_damage", 0)
    else:
        base = game.db[battle.attack_spell].damage or 0
    delta = battle.data.get("attack_damage_delta", 0)
    doubled = battle.data.get("attack_damage_double", False)
    names = attack_spell_names(game, battle)
    for m in game.state.modifiers:
        if not m.active(game.state.turn_no) or m.target_player != battle.attacker:
            continue
        if m.data.get("mamodo") is not None:   # M-005:該名稱的戰術,或這隻魔物的魔物效果攻擊
            if not (names_of(m.data["mamodo"]) & names or (is_mamodo_effect_attack(battle) and m.target_slot == battle.attack_slot)):
                continue
        elif m.target_slot not in (None, battle.attack_slot):
            continue
        if m.kind == "damage_delta":
            delta += m.amount
        elif m.kind == "damage_double":
            doubled = True
    total = base + delta
    if doubled:
        total *= 2
    total += own_damage_bonus(game, battle.attacker)        # M-033:自己使用的魔物效果與戰術
    total += attr_damage_delta(game, battle.attacker, battle.attack_spell)   # M-095
    total += battle.data.get("defense_damage_delta", 0)  # S-027 減傷
    rider = reg.SPELL_RIDERS.get(battle.attack_spell) if battle.attack_spell else None
    if rider and rider.damage_bonus is not None:  # 依合計魔力調整傷害(S-042)
        total += rider.damage_bonus(game, battle)
    if rider and rider.damage_cap is not None:  # 傷害上限(S-032/S-034)
        total = min(total, rider.damage_cap)
    return max(0, total)


def own_damage_bonus(game: Game, player: int) -> int:
    """player 本回合使用的「魔物の効果」與戰術的傷害加值(M-033)。"""
    st = game.state
    return sum(m.amount for m in st.modifiers
               if m.kind == "own_damage_bonus" and m.target_player == player and m.active(st.turn_no))


def _resolve_showdown(game: Game, batch: list[dict]) -> None:
    st = game.state
    battle = st.battle
    # 防禦戰術的效果(宣告時擲幣 / 選對象確定)於「効果の使用」的最後解決;防禦已被無效時不解決
    # (規則頁「バトル」②防御「防御の効果はここではまだ解決しません」、「攻撃や防御の無効化」)
    d_rider = reg.SPELL_RIDERS.get(battle.defense_spell) if battle.defense_spell else None
    if d_rider and d_rider.on_effects_end and not battle.defense_negated:
        d_rider.on_effects_end(game, batch, battle.defender)
        if st.phase == GAME_OVER or st.battle is None:
            return
    att, att_items = side_breakdown(game, battle, "attack")
    # Ex-086:「相手の合計魔力 N 以下の攻撃は無効になる」,魔力勝負時判斷
    upto = next((m for m in st.modifiers if m.kind == "negate_attack_upto" and m.target_player == battle.attacker
                 and m.active(st.turn_no) and att <= m.amount), None)
    if upto is not None and not battle.attack_negated:
        battle.attack_negated = True
        battle.data["attack_negated_by"] = upto.source
        battle.data["attack_negated_owner"] = upto.owner   # 被無效的效果(E-052)只算對手的無效
        game.emit(batch, "attack_negated", source=upto.source, player=upto.owner)
        att, att_items = side_breakdown(game, battle, "attack")
    deff, def_items = side_breakdown(game, battle, "defense")
    battle.data["attack_total"] = att  # 供傷害免疫等查詢型 hook 使用(M-031)
    battle.data["defense_total"] = deff
    attacker_wins = (not battle.attack_negated) and att > deff
    a_slot = st.slot_by_uid(battle.attacker, battle.attack_slot)
    d_slot = st.slot_by_uid(battle.defender, battle.defense_slot) if _defended(battle) else None
    showdown = game.emit(
        batch, "showdown", attacker=battle.attacker, attacker_total=att, defender_total=deff,
        winner="attacker" if attacker_wins else "defender",
        attack_negated=battle.attack_negated,
        attacker_breakdown=att_items, defender_breakdown=def_items,
        # 對峙的卡(宣告時已公開):魔物取最上面的卡;不防禦時防禦方為空
        attack_mamodo=a_slot.top if a_slot else None, attack_spell=battle.attack_spell,
        defense_mamodo=d_slot.top if d_slot else None,
        defense_spell=battle.defense_spell or None)
    # M-071:這隻魔物攻擊的戰鬥,魔力勝負攻擊失敗(防禦方較大或相同、攻擊被無效)時 MP 增加。只在這時判斷一次
    lost_mp = []
    if not attacker_wins and a_slot is not None and a_slot.top in reg.ATTACK_LOST_MP \
            and not card_effect_blocked(game, battle.attacker, a_slot, a_slot.top):
        lost_mp = [{"step": "attack_lost_mp", "player": battle.attacker, "card": a_slot.top,
                    "amount": reg.ATTACK_LOST_MP[a_slot.top], "announce": True}]
    rider = reg.SPELL_RIDERS.get(battle.attack_spell) if battle.attack_spell else None
    # S-100「魔力勝負の勝敗にかかわらず」:防方獲勝也照攻擊方獲勝解決(攻擊被無效時除外);勝負事件照實際結果
    if attacker_wins or (rider and rider.damage_regardless and not battle.attack_negated):
        steps = [{"step": "on_win"}] if rider and rider.on_win else []
        if not (rider and (rider.no_book_damage or reg.on_win_handles_damage(battle.attack_spell))):
            steps.append({"step": "attack_damage"})
        _start_battle_steps(game, batch, lost_mp + steps)   # 這裡的傷害是攻擊本身的解決,不和 M-071 排順序
        return
    # 防方獲勝(或攻擊無效):攻方效果無效;僅攻擊失敗時的效果(M-071、S-185)與【カウンター】解決,三者同時發生
    effects = list(lost_mp)
    if rider and rider.on_lose and not battle.attack_negated:
        effects.append({"step": "on_lose", "player": battle.attacker, "card": battle.attack_spell})
    if _has_counter(game, battle):
        effects.append({"step": "counter", "player": battle.defender, "card": battle.defense_spell})
    _start_battle_steps(game, batch, [{"step": "attack_lost", "effects": effects, "cause": dict(showdown)}])


# 攻擊失敗時的效果:步驟 → 順序決策的選項值
ATTACK_LOST_VALUES = {"attack_lost_mp": "attack_lost_mp", "on_lose": "lose", "counter": "counter"}


def _next_attack_lost_effect(game: Game, batch: list[dict], step: dict) -> None:
    """攻擊失敗時同時發生的效果(game-engine「攻擊失敗時的效果」):剩 2 個以上時由回合玩家選下一個(規則書第 47 頁),
    否則直接進行。詢問時把 step 留在佇列最前面,由 _effect_order_resolver 取出選中的效果。"""
    st = game.state
    steps = st.battle.data["steps"]
    if len(step["effects"]) < 2:
        steps[:0] = step["effects"]
        _next_battle_step(game, batch)
        return
    steps.insert(0, step)
    options = [{"value": ATTACK_LOST_VALUES[e["step"]], "label": "end_phase_effect", "card": e["card"]}
               for e in step["effects"]]
    st.pending = PendingChoice(kind="effect_order", player=st.turn_player, options=options,
                               info={"cause": step["cause"]})
    game.emit(batch, "choice_required", kind="effect_order", player=st.turn_player, options=options)


def _effect_order_resolver(game: Game, batch: list[dict], value, data) -> None:
    """選中的效果排到最前面,其餘留在同一步等它處理完;問過順序的效果解決前都先聚焦來源卡(announce)。"""
    steps = game.state.battle.data["steps"]
    effects = steps[0]["effects"]
    chosen = next((e for e in effects if ATTACK_LOST_VALUES[e["step"]] == value), None)
    if chosen is None:
        raise IllegalCommand("choose.invalid", "須選擇要先解決的效果")
    game.state.pending = None
    rest = [{**e, "announce": True} for e in effects if e is not chosen]
    steps[:1] = [{**chosen, "announce": True}, {**steps[0], "effects": rest}]
    _next_battle_step(game, batch)


reg.CHOICE_RESOLVERS["effect_order"] = _effect_order_resolver


# ---------------------------------------------------------------- 勝負後處理的佇列(game-engine「勝負後處理的佇列」)
# battle.data["steps"]:魔力勝負之後尚未解決的效果與傷害(純資料),一步完成才進行下一步,空了才結束戰鬥。
# 一步完成的訊號:效果樹完成(run_effect 的 done="battle_step_done"),或交出去的戰鬥傷害處理完(_finish_battle_damage)。

def _start_battle_steps(game: Game, batch: list[dict], steps: list[dict]) -> None:
    game.state.battle.data["steps"] = steps
    _next_battle_step(game, batch)


def _battle_step_done(game: Game, batch: list[dict], value=None, data=None) -> None:
    """一步完成:進行下一步。遊戲已結束或戰鬥已不在時不做事。"""
    _next_battle_step(game, batch)


reg.CHOICE_RESOLVERS["battle_step_done"] = _battle_step_done


def _next_battle_step(game: Game, batch: list[dict]) -> None:
    st = game.state
    battle = st.battle
    if battle is None or st.phase == GAME_OVER:
        return
    steps = battle.data.get("steps") or []
    if not steps:
        _end_battle(game, batch)
        return
    step = steps.pop(0)
    kind = step["step"]
    a_rider = reg.SPELL_RIDERS.get(battle.attack_spell) if battle.attack_spell else None
    d_rider = reg.SPELL_RIDERS.get(battle.defense_spell) if battle.defense_spell else None
    done = "battle_step_done"
    if step.get("announce"):
        game.emit(batch, "trigger_resolving", player=step["player"], card=step["card"])
    if kind == "attack_lost":
        _next_attack_lost_effect(game, batch, step)
    elif kind == "attack_lost_mp":
        gain_mp(game, batch, step["player"], step["amount"], step["card"], by=step["player"])
        _battle_step_done(game, batch)
    elif kind == "on_win":
        a_rider.on_win(game, batch, battle.attacker, done=done)
    elif kind == "on_lose":
        a_rider.on_lose(game, batch, battle.attacker, done=done)
    elif kind == "counter" and d_rider.on_counter:          # S-109:獲勝時才擲幣,由效果決定是否造成傷害
        d_rider.on_counter(game, batch, battle.defender, done=done)
    elif kind in ("on_protected", "on_damage"):             # 攻擊傷害處理完(_finish_battle_damage 排入)
        getattr(reg.SPELL_RIDERS[step["source"]], kind)(game, batch, step["player"], done=done)
    elif kind == "on_defense_damaged":
        d_rider.on_defense_damaged(game, batch, battle.defender, step["amount"], done=done)
    else:
        if kind == "attack_damage":
            # 獲勝時負傷代替魔書傷害(S-058 / S-057 待命旗標)
            started = (_injure_instead_of_damage(game, batch)
                       if (a_rider and a_rider.injure_instead) or battle.data.get("injure_instead")
                       else attack_book_damage(game, batch))
        else:                                                # counter:預設的反擊傷害
            started = counter_book_damage(game, batch)
        if not started:
            _battle_step_done(game, batch)


def _has_counter(game: Game, battle: BattleState) -> bool:
    """防禦方獲勝(或攻擊被無效)後要解決【カウンター】:防禦戰術是【カウンター】且防禦沒被無效。"""
    d_rider = reg.SPELL_RIDERS.get(battle.defense_spell) if battle.defense_spell else None
    return bool(d_rider and d_rider.counter and not battle.defense_negated)


def counter_book_damage(game: Game, batch: list[dict]) -> bool:
    """【反擊】的結算:防方以魔力勝負獲勝時,以防禦戰術的傷害對攻方魔書造成傷害。
    開始傷害時回傳 True(完成由 _finish_battle_damage 通知);傷害為 0 時不做事、回傳 False。"""
    battle = game.state.battle
    d_rider = reg.SPELL_RIDERS.get(battle.defense_spell)
    amount = game.db[battle.defense_spell].damage or 0
    if d_rider and d_rider.counter_damage_from_attack:   # S-061:等於對手攻擊的傷害
        amount = _attack_damage_amount(game, battle)
    amount = counter_damage_amount(game, battle, amount)
    if amount <= 0:
        return False
    _start_damage(game, batch,
                  [{"kind": "book", "player": battle.attacker, "amount": amount}],
                  {"cause": "battle_counter", "source": battle.defense_spell,
                   "source_player": battle.defender})
    return True


def counter_damage_attacking_mamodo(game: Game, batch: list[dict]) -> bool:
    """S-157 / S-181 / S-219:防方以魔力勝負獲勝時,對攻擊用的魔物造成反擊傷害(可保護);開始傷害時回傳 True,
    那隻魔物已離場時不做事、回傳 False。魔物受到傷害與傷害量無關,不看防禦戰術的傷害欄與加值(與攻擊打魔物時一樣帶 1)。"""
    battle = game.state.battle
    slot = game.state.slot_by_uid(battle.attacker, battle.attack_slot)
    if slot is None:
        return False
    _start_damage(game, batch,
                  [{"kind": "slot", "player": battle.attacker, "slot_uid": slot.uid, "amount": 1}],
                  {"cause": "battle_counter", "source": battle.defense_spell, "source_player": battle.defender})
    return True


def counter_damage_amount(game: Game, battle: BattleState, amount: int) -> int:
    """反擊傷害的合計:戰術的傷害(或 S-061 的攻擊傷害)有傷害時,加上 M-033 與這隻魔物の術的加值;
    再加減 M-095 的木屬性增減(不低於 0)。S-157 的反擊傷害也用。"""
    if amount > 0:
        amount += own_damage_bonus(game, battle.defender) + _counter_damage_delta(game, battle)
        amount += attr_damage_delta(game, battle.defender, battle.defense_spell)
    return max(0, amount)


def attr_damage_delta(game: Game, player: int, spell: str | None) -> int:
    """M-095:本場戰鬥中 player 使用的指定屬性戰術的傷害增減(modifier attr_damage_delta,target_player 為那一方)。"""
    if spell is None or not game.db[spell].damage:   # 沒有傷害的戰術不因 +1 產生傷害
        return 0
    st = game.state
    attr = game.db[spell].attr_name
    return sum(m.amount for m in st.modifiers
               if m.kind == "attr_damage_delta" and m.target_player == player and m.active(st.turn_no)
               and m.data.get("attr") == attr)


def _counter_damage_delta(game: Game, battle: BattleState) -> int:
    """防禦方「這隻魔物の術」的傷害加值(M-005):名稱在防禦戰術的「〇〇の術」判定中的 damage_delta。"""
    st = game.state
    names = spell_names(game, game.db[battle.defense_spell], st.slot_by_uid(battle.defender, battle.defense_slot))
    return sum(m.amount for m in st.modifiers
               if m.kind == "damage_delta" and m.target_player == battle.defender and m.active(st.turn_no)
               and names_of(m.data.get("mamodo")) & names)


def attack_book_damage(game: Game, batch: list[dict]) -> bool:
    """攻擊方獲勝的預設結算:以攻擊的傷害對防方魔書造成傷害;S-069 / S-070 的效果也用。
    開始傷害時回傳 True(完成由 _finish_battle_damage 通知);傷害為 0 時不做事、回傳 False。"""
    battle = game.state.battle
    amount = _attack_damage_amount(game, battle)
    if amount <= 0:
        return False
    _start_damage(game, batch,
                  [{"kind": "book", "player": battle.defender, "amount": amount}],
                  {"cause": "battle_attack", "source": battle.attack_spell,
                   "source_player": battle.attacker, "amount": amount})
    return True


def _injure_instead_of_damage(game: Game, batch: list[dict]) -> bool:
    """獲勝時對宣告時選定的對手魔物(battle.data["injure_target"])造成傷害代替魔書傷害;開始傷害時回傳 True,
    沒有對象或對象已離場時沒有這份傷害、回傳 False。"""
    st = game.state
    battle = st.battle
    target = st.slot_by_uid(battle.defender, battle.data.get("injure_target", -1)) \
        if battle.data.get("injure_target") is not None else None
    if target is None:
        return False
    _start_damage(game, batch,
                  [{"kind": "slot", "player": battle.defender, "slot_uid": target.uid, "amount": 1}],
                  {"cause": "battle_attack", "source": battle.attack_spell, "source_player": battle.attacker})
    return True


def _damage_order_option(index: int, item: DamageItem) -> dict:
    """受傷順序的選項:魔物項標示所在的魔物槽;魔書項維持按鈕。"""
    opt = {"index": index, "item": item}
    if item["kind"] == "slot":
        opt.update(zone="slot", player=item["player"], slot=item["slot_uid"])
    return opt


def _injure_instead_resolver(game: Game, batch: list[dict], value, data) -> None:
    """攻擊宣告時選擇的對手魔物:記下後續行宣告時效果。"""
    st = game.state
    battle = st.battle
    slot = st.slot_by_uid(battle.defender, value) if battle else None
    if slot is None or slot not in selectable_opponent_slots(game, battle.attacker):
        raise IllegalCommand("choose.invalid", "無效的負傷對象")
    st.pending = None
    battle.data["injure_target"] = slot.uid
    _attack_declare_effects(game, batch)


reg.CHOICE_RESOLVERS["injure_instead_target"] = _injure_instead_resolver


# ---------------------------------------------------------------- ジャマー(M-026《裏切り者》)
# 對手用完「魔物的效果」(啟動型)後,持有可用ジャマー的一方立即被詢問是否使其無效。
# 無效 = 把效果造成的變化還原到效果解決前(對手支付的費用與「本回合已使用」照算);
# 輪到誰行動、pass 次數、戰鬥中的效果輪替等流程狀態維持目前的值。

def jammer_key(number: str, zone: str) -> str:
    """干擾的使用次數 key:同一張卡另有啟動效果時(M-080《乱入》與《バトル乱入》)分開計次。"""
    return f"{zone}:{number}:jammer" if number in reg.ACTIVATED else f"{zone}:{number}"


def _jammer_holder(game: Game, player: int, on: str = "mamodo_effect"):
    """player 場上可用、回應 on 動作(mamodo_effect / event / mp_reduced)的ジャマー:(卡號, slot, spec);
    沒有則 None。魔物卡受「魔物の効果を使えない」、搭檔卡(Ex-034)受「パートナーの効果を使えない」限制;
    spec 附 zone("mamodo" / "partner")。"""
    return next(_jammer_holders(game, player, on), None)


def _jammer_holders(game: Game, player: int, on: str, offer: dict | None = None):
    """player 所有可用、回應 on 動作的ジャマー (卡號, slot, spec):場上的依場上順序,之後是魔書中的事件卡
    (slot 為 None,spec 的 zone 為 "book")。offer 為這次的詢問(field_discard 判斷留下選項用)。"""
    ps = game.state.players[player]
    for slot in ps.slots:
        for zone, number in (("mamodo", slot.top), *(("partner", c) for c in slot.partner_cards)):
            spec = reg.JAMMER.get(number) if number else None
            if spec is None or spec["on"] != on:
                continue
            if game.state.battle is not None and not spec.get("in_battle"):
                continue                              # 戰鬥中只能使用帶戰鬥圖示的效果(規則頁「アイコン」)
            if spec.get("opponent_turn") and game.state.turn_player == player:
                continue                              # M-080《乱入》「相手のバトルフェイズに」
            if spec["per_turn"] is not None and uses_this_turn(ps, jammer_key(number, zone)) >= spec["per_turn"]:
                continue
            if ps.mp < spec["mp_cost"]:
                continue
            if (mamodo_effect_block(game, player, slot) if zone == "mamodo"
                    else partner_effects_blocked(game, player, slot, number)):
                continue
            if spec["discard_self"] and restricted(game, player, NO_DISCARD_COST_EFFECTS):
                continue                              # S-144(M-032 / Ex-034)
            if spec["discard_self"] and zone == "partner" and partner_discard_blocked(game, player):
                continue                              # M-107:不能棄掉搭檔(P-046)
            if spec["discard_self"] and zone == "mamodo" and own_mamodo_discard_blocked(game, player):
                continue                              # P-048:不能棄掉自己場上的魔物
            if spec["discard_self"] and zone == "mamodo" and empties_own_field(game, player, slot):
                continue                              # 不能自己讓場上變成 0 體
            yield number, slot, {**spec, "zone": zone}
    yield from _book_jammer_holders(game, player, on, offer)


def _book_jammer_pages(game: Game, player: int) -> list[tuple[int, Standby | None]]:
    """player 魔書中可以使用事件卡的頁:翻開的頁,以及 P-037 / Ex-037 等待命允許的其他頁(附該待命)。"""
    ps = game.state.players[player]
    pages = [(p, None) for p in ps.open_pages()]
    if any(sb.kind == "spell_any_page" and sb.owner == player for sb in game.state.standby):
        opened = {p for p, _ in pages}
        for p in range(1, BOOK_SIZE + 1):
            if p in opened or game.db[ps.card_at(p)].type != EVENT:
                continue
            sb = _spell_any_page_standby(game, player, p, use="event")
            if sb is not None:
                pages.append((p, sb))
    return pages


def _book_jammer_holders(game: Game, player: int, on: str, offer: dict | None):
    """魔書中帶干擾圖示的事件卡(Ex-096):符合一般事件卡的使用條件(張數、限制、費用)才列出;
    field_discard 有 2 張以上要處理時,還要有合法的留下選項(card-effects「無效棄掉自己場上的卡的效果」)。"""
    st = game.state
    if st.battle is not None:
        return                                        # 戰鬥中只能使用帶戰鬥圖示的效果(目前沒有帶戰鬥圖示的事件卡干擾)
    ps = st.players[player]
    for page, sb in _book_jammer_pages(game, player):
        number = ps.card_at(page)
        spec = reg.JAMMER.get(number)
        if spec is None or spec["on"] != on or game.db[number].type != EVENT:
            continue
        if event_use_block(game, player, number, sb) is not None:
            continue
        if on == "field_discard" and offer is not None:
            discarded = offer.get("discarded") or []
            if not discarded:
                continue
            if len(discarded) >= 2 and not _keep_options_on(game, offer["snapshot"], player, discarded):
                continue                              # P-048 / 不能讓場上沒有魔物:沒有合法的留下選項
        cost = event_cost(game, player, game.db[number], sb.data.get("cost_delta", 0) if sb else 0)
        yield number, None, {**spec, "zone": "book", "page": page, "any_page": sb is not None, "mp_cost": cost}


def _offered_jammers(game: Game, offer: dict) -> list:
    """這次可提供的ジャマー:offer 的各種回應(ons)的持有者,依種類、場上順序;同一卡號只列一次。"""
    out, seen = [], set()
    for on in offer.get("ons") or [offer.get("on", "mamodo_effect")]:
        for holder in _jammer_holders(game, offer["player"], on, offer):
            if holder[0] not in seen:
                seen.add(holder[0])
                out.append(holder)
    return out


def _jammer_snapshot(game: Game, player: int, ons: tuple[str, ...]):
    """player 的行動開始前:對手有可能回應(ons 或 mp_reduced)的ジャマー時存快照(費用已付),否則 None。"""
    if any(_jammer_holder(game, 1 - player, on) for on in (*ons, "mp_reduced", "field_discard")):
        return copy.deepcopy(game.state)
    return None


def _queue_action_jammer(game: Game, batch: list[dict], player: int, number: str, snapshot,
                         ons: tuple[str, ...], start: int, **extra) -> None:
    """player 的行動(number)解決後:依序提供對手回應 ons 的ジャマー;這個行動使對手的 MP 實際減少時
    (batch[start:] 中有對手的 mp_changed 負值)再加 mp_reduced(M-065)。"""
    if snapshot is None:
        return
    reduced = any(e["type"] == "mp_changed" and e["player"] == 1 - player and e["delta"] < 0
                  for e in batch[start:])
    ons = tuple(ons) + (("mp_reduced",) if reduced else ())
    # Ex-096:自己場上的卡被棄掉要等行動的選擇都完成後才知道 → 記下行動開始時的事件位置,詢問時再判斷
    events_start = len(game.events) - (len(batch) - start)
    _queue_jammer(game, batch, 1 - player, number, snapshot, ons=ons, field_events=events_start, **extra)


def _queue_jammer(game: Game, batch: list[dict], player: int, negated: str, snapshot,
                  on: str = "mamodo_effect", ons: tuple[str, ...] | None = None, **extra) -> None:
    """排定ジャマー的詢問:ons 依序嘗試(前一個沒有可用的持有者或玩家選擇不使用時,換下一個)。"""
    st = game.state
    if st.phase == GAME_OVER or (snapshot.battle is None) != (st.battle is None):
        return  # 遊戲結束,或效果使戰鬥開始 / 結束:不提供無效化(避免復活已結束的戰鬥)
    ons = list(ons if ons is not None else (on,))
    game.jammer = {"player": player, "negated": negated, "snapshot": snapshot,
                   "on": ons[0] if ons else "field_discard", "ons": ons, **extra}
    _offer_jammer_if_ready(game, batch)


def _offer_jammer_if_ready(game: Game, batch: list[dict]) -> None:
    """待決事項都解決(對手效果的選擇完成)後,才詢問ジャマー。"""
    st = game.state
    if game.jammer is None or st.pending is not None:
        return
    offer = game.jammer
    if "field_events" in offer:   # 對手的行動(含選擇)結束:判斷自己場上的卡是否被棄掉(Ex-096)
        discarded = field_discards(game.events[offer.pop("field_events"):], offer["player"])
        if discarded:
            offer["discarded"] = discarded
            offer["ons"] = [*offer["ons"], "field_discard"]
            offer["on"] = offer["ons"][0]
    holders = [] if st.phase == GAME_OVER else _offered_jammers(game, game.jammer)
    if not holders:
        offer, game.jammer = game.jammer, None
        if "battle_side" in offer and st.phase != GAME_OVER:
            _battle_jammer_done(game, batch, offer["battle_side"])
        return
    # 多張可用時同時提供(使用者 2026-11-01):每張一個選項,值為卡號;只有一張時對話框的來源卡為它
    player, negated = game.jammer["player"], game.jammer["negated"]
    options = [{"value": None, "label": "skip"}] + [
        {"value": number, "label": "jammer_use", "card": negated, "jammer": number, "named": len(holders) > 1,
         "cost": spec["mp_cost"], "discard": spec["discard_self"], "coin": spec["coin"], "redo": spec["redo_cost"],
         "event": spec["zone"] == "book"}
        for number, _slot, spec in holders]
    st.pending = PendingChoice(kind="jammer_negate", player=player,
                               source=holders[0][0] if len(holders) == 1 else None,
                               options=options, data={"negated": negated})
    game.emit(batch, "choice_required", kind="jammer_negate", player=player, options=options)


def _restore_effect_state(st: GameState, snap: GameState) -> None:
    """把遊戲內容還原到 snap,流程狀態(行動權、pass 次數、戰鬥輪替)維持目前的值。"""
    st.players = snap.players
    st.modifiers = snap.modifiers
    st.standby = snap.standby
    if snap.battle is not None and st.battle is not None:
        b, cur = snap.battle, st.battle
        b.step = cur.step
        b.effect_passes = cur.effect_passes
        for key in ("effect_turn", "pending_flip"):
            if key in cur.data:
                b.data[key] = cur.data[key]
            else:
                b.data.pop(key, None)
        st.battle = b
    st._uid_seq = max(st._uid_seq, snap._uid_seq)


def _discard_jammer_silently(state: GameState, player: int, slot_uid: int) -> None:
    """在快照上支付「このカードを捨て札にする」的費用(不發事件;M-032 的連鎖快照用)。"""
    ps = state.players[player]
    slot = next((s for s in ps.slots if s.uid == slot_uid), None)
    if slot is None:
        return
    ps.slots.remove(slot)
    for number in slot.stack + slot.partner_cards:
        to_discard(ps, number)


def _offer_battle_jammer(game: Game, batch: list[dict], side: str, player: int, negated: str,
                         negate: bool = True) -> bool:
    """魔物效果攻擊 / 魔物效果防禦(魔物の効果)後,player 有可用的ジャマー時詢問是否使該側無效(官方規則書第 42 頁:
    「無効にする」包括取消戰鬥中使用的攻擊與防禦,所以不還原盤面,以攻擊 / 防禦無效處理)。
    negate=False 為連鎖:使上一次的無效化失效。建立詢問時回傳 True,詢問結束後由 _battle_jammer_done 續行。"""
    if _jammer_holder(game, player) is None:
        return False
    game.jammer = {"player": player, "negated": negated, "battle_side": side, "negate": negate}
    _offer_jammer_if_ready(game, batch)
    return True


def _battle_jammer_done(game: Game, batch: list[dict], side: str) -> None:
    """戰鬥中攻防的ジャマー詢問結束:續行魔物效果攻擊的宣告時效果,或進入魔物效果防禦後的效果步驟。"""
    game.jammer = None
    if game.state.battle is None or game.state.phase == GAME_OVER:
        return
    if side == "attack":
        _attack_declare_continue(game, batch)
    else:
        _enter_effects_step(game, batch)


def _battle_jammer_use(game: Game, batch: list[dict], offer: dict) -> None:
    st = game.state
    player, side = offer["player"], offer["battle_side"]
    number, slot, spec = _jammer_holder(game, player)
    st.players[player].used_abilities.add(jammer_key(number, "mamodo"))
    pay_mp(game, batch, player, spec["mp_cost"], f"ability:{number}")
    if spec["discard_self"]:
        _discard_slot(game, batch, player, slot, reason="cost")
    game.emit(batch, "ability_used", player=player, card=number, slot=slot.uid, zone="mamodo")
    battle = st.battle
    setattr(battle, f"{side}_negated", offer["negate"])
    if offer["negate"]:
        battle.data[f"{side}_negated_by"] = number
        battle.data[f"{side}_negated_owner"] = player
    else:
        battle.data.pop(f"{side}_negated_by", None)
    game.emit(batch, "effect_negated", player=player, source=number, negated=offer["negated"])
    # 連鎖:無效化本身也是魔物的效果,被無效的一方可再以ジャマー使它失效
    if not _offer_battle_jammer(game, batch, side, 1 - player, number, negate=not offer["negate"]):
        _battle_jammer_done(game, batch, side)


def _jammer_resolver(game: Game, batch: list[dict], value, data) -> None:
    offer = game.jammer
    if value is not None and offer is not None and "battle_side" not in offer:
        # 選項值為ジャマー的卡號;True 為第一個可用的(相容舊的指令)
        holders = _offered_jammers(game, offer)
        chosen = holders[0] if value is True and holders else next((h for h in holders if h[0] == value), None)
        if chosen is None:
            raise IllegalCommand("choose.invalid", "無效的ジャマー選擇")
        offer["on"] = chosen[2]["on"]
        offer["chosen"] = chosen[0]
    elif value is not True and value is not None and (offer is None or "battle_side" not in offer):
        raise IllegalCommand("choose.invalid", "須選擇是否使用")
    if offer is not None and "battle_side" in offer:
        if value is None:
            _battle_jammer_done(game, batch, offer["battle_side"])
        elif _jammer_holder(game, offer["player"]) is None:
            raise IllegalCommand("choose.invalid", "目前無法使用此效果")
        else:
            _battle_jammer_use(game, batch, offer)
        return
    if value is None or offer is None:
        game.jammer = None
        return
    player = offer["player"]
    holder = next((h for h in _offered_jammers(game, offer) if h[0] == offer.get("chosen")), None)
    if holder is None:
        raise IllegalCommand("choose.invalid", "目前無法使用此效果")
    number, slot, spec = holder
    if spec["zone"] == "book":
        _event_jammer_use(game, batch, offer, number, spec)
        return
    if spec["coin"] or spec["redo_cost"] is not None:
        _special_jammer_use(game, batch, offer, number, slot, spec)
        return
    st = game.state
    slot_uid = slot.uid
    # 連鎖:無效化本身是「魔物の効果」,對手可再以回應魔物效果的ジャマー(M-026)使它失效
    # → 以「已支付本次費用、尚未還原」的狀態當快照
    chain = None
    zone = spec["zone"]
    key = jammer_key(number, zone)
    own_usage = usage_record(number, "jammer", spec["mp_cost"], {"ability": key},
                             [_discard_return(game, player, slot, zone, number)] if spec["discard_self"] else None)
    # 搭檔的干擾(P-046)是「パートナーの効果」,M-026(回應「魔物の効果」)不能連鎖
    if zone == "mamodo" and _jammer_holder(game, 1 - player) is not None:
        chain = copy.deepcopy(st)
        chain.players[player].mp -= spec["mp_cost"]
        chain.players[player].used_abilities.add(key)
        if spec["discard_self"]:
            _discard_jammer_silently(chain, player, slot_uid)
    _restore_effect_state(st, offer["snapshot"])
    game.jammer = None
    st.players[player].used_abilities.add(key)
    pay_mp(game, batch, player, spec["mp_cost"], f"ability:{number}")
    if spec["discard_self"]:   # M-032 / P-046:費用為棄掉自己(在還原之後支付,不會被還原回場上)
        restored = st.slot_by_uid(player, slot_uid)
        if restored is not None and zone == "partner" and restored.partner_of(number):
            discard_attached_partner(game, batch, player, restored, number, reason="cost")
        elif restored is not None:
            _discard_slot(game, batch, player, restored, reason="cost")
    game.emit(batch, "ability_used", player=player, card=number, slot=slot_uid, zone=zone)
    game.emit(batch, "effect_negated", player=player, source=number, negated=offer["negated"])
    record_negated(game, 1 - player, offer.get("usage"))
    _jammer_action_taken(game, player)
    if chain is not None:
        game.jammer = {"player": 1 - player, "negated": number, "snapshot": chain, "on": "mamodo_effect",
                       "usage": own_usage}


reg.CHOICE_RESOLVERS["jammer_negate"] = _jammer_resolver


def _jammer_action_taken(game: Game, player: int) -> None:
    """非戰鬥中使用ジャマー是使用者自己的行動(官方規則書第 39 頁「その直後の自分のアクションでジャマー効果を使い」):
    用完後行動權換給對手,連續 pass 歸零。戰鬥中的ジャマー在攻防宣告的流程裡,不改行動輪替。"""
    st = game.state
    if st.battle is None:
        st.action_player = 1 - player
        st.consecutive_passes = 0


def _special_jammer_use(game: Game, batch: list[dict], offer: dict, number: str, slot: MamodoSlot,
                        spec: dict) -> None:
    """擲硬幣的ジャマー(M-065)與重新解決的ジャマー(Ex-034)。"""
    st = game.state
    player, zone = offer["player"], spec["zone"]
    game.jammer = None
    if spec["per_turn"] is not None:
        _mark_used(st.players[player], jammer_key(number, zone))
    pay_mp(game, batch, player, spec["mp_cost"], f"ability:{number}")
    game.emit(batch, "ability_used", player=player, card=number, slot=slot.uid, zone=zone)
    _jammer_action_taken(game, player)
    if spec["redo_cost"] is not None:
        _redo_event(game, batch, offer, number, slot.uid, spec)
        return
    # M-065:擲硬幣;快照放在 game.jammer_coin,擲硬幣子階段的消耗記在 journal,還原後補回
    from .effects.primitives import flip_coins
    game.jammer_coin = offer
    # 正面時會還原到對手行動之前:干擾自己付的 MP 與使用次數記在 journal,還原後補回(M-090 要付 MP 2)
    journal = [["mp", player, -spec["mp_cost"]]] if spec["mp_cost"] else []
    if spec["per_turn"] is not None:
        journal.append(["used", player, jammer_key(number, zone)])
    flip_coins(game, batch, player, 1, number, "jammer_coin", data={"journal": journal})


def _jammer_coin_resolver(game: Game, batch: list[dict], results, data) -> None:
    """M-065 擲幣的結果:正面時使對手的行動無效(還原到行動之前,補回擲硬幣子階段的消耗)。"""
    offer, game.jammer_coin = game.jammer_coin, None
    if offer is None or not any(results):
        return
    st = game.state
    player = offer["player"]
    number = data["source"]
    # 連鎖:無效化本身是「魔物の効果」,對手可再以 M-026 使它失效 → 以目前(未還原)的狀態當快照
    chain = copy.deepcopy(st) if _jammer_holder(game, 1 - player) is not None else None
    _restore_effect_state(st, offer["snapshot"])
    _replay_coin_journal(game, data.get("journal", ()))
    game.emit(batch, "effect_negated", player=player, source=number, negated=offer["negated"])
    record_negated(game, 1 - player, offer.get("usage"))
    if chain is not None:   # M-065 的費用 0、每回合不限次數:沒有要重設的使用紀錄
        game.jammer = {"player": 1 - player, "negated": number, "snapshot": chain, "on": "mamodo_effect",
                       "usage": usage_record(number, "jammer", reg.JAMMER[number]["mp_cost"], {})}


reg.CHOICE_RESOLVERS["jammer_coin"] = _jammer_coin_resolver


def _replay_coin_journal(game: Game, journal) -> None:
    """還原後補回擲硬幣子階段的消耗(重擲的使用次數與 MP、改成正面時棄掉的卡);事件已在當時發出,不再發。"""
    st = game.state
    for entry in journal:
        kind, player = entry[0], entry[1]
        ps = st.players[player]
        if kind == "used":
            _mark_used(ps, entry[2])
        elif kind == "mp":
            ps.mp += entry[2]
        elif kind == "discard_slot":
            _discard_jammer_silently(st, player, entry[2])
        elif kind == "discard_partner":
            slot = st.slot_by_uid(player, entry[2])
            if slot is not None and slot.partner_of(entry[3]):
                discard_attached_partner(game, None, player, slot, entry[3], reason="coin")


def _redo_event(game: Game, batch: list[dict], offer: dict, number: str, slot_uid: int, spec: dict) -> None:
    """Ex-034:還原到事件卡解決之前,對手再支付 redo_cost 並重新解決(不再詢問ジャマー);付不起時無效、MP 變 0。"""
    st = game.state
    player = offer["player"]
    opp = 1 - player
    if "field_keep" in offer and st.players[opp].mp >= spec["redo_cost"]:
        _redo_field_keep(game, batch, offer, number, slot_uid, spec)
        return
    _restore_effect_state(st, offer["snapshot"])
    restored = st.slot_by_uid(player, slot_uid)
    if spec["discard_self"] and restored is not None:   # 費用在還原之後支付,不會被還原回場上
        if spec["zone"] == "partner":
            from .effects.primitives import discard_partner
            discard_partner(game, batch, player, restored, number, number)
        else:
            _discard_slot(game, batch, player, restored, reason="cost")
    ps = st.players[opp]
    if ps.mp >= spec["redo_cost"]:
        pay_mp(game, batch, opp, spec["redo_cost"], f"ability:{number}")
        game.emit(batch, "effect_redone", player=player, source=number, card=offer["negated"])
        reg.EVENT[offer["negated"]](game, batch, opp, offer.get("page"))
        _check_victory(game, batch)
        return
    if ps.mp:
        delta, ps.mp = -ps.mp, 0
        game.emit(batch, "mp_changed", player=opp, delta=delta, mp=0, reason=f"ability:{number}")
    game.emit(batch, "effect_negated", player=player, source=number, negated=offer["negated"])
    record_negated(game, opp, offer.get("usage"))


# ---------------------------------------------------------------- 事件卡的干擾(Ex-096 大切な人)
# 對手的行動使自己場上的卡因傷害以外的原因被棄掉:還原整個行動;被棄掉的自己的卡 2 張以上時,
# 由持有者選 1 張留下,其餘由 Ex-096 棄掉(card-effects「無效棄掉自己場上的卡的效果(Ex-096)」)。

FIELD_DISCARD_DAMAGE_REASONS = frozenset({"damage"})   # 傷害造成的入墓(_finish_damage、S-031 的「捨て札になる」)
KEEP_FIELD_CARD = "pick_field_card_to_keep"


def field_discards(events: list[dict], player: int) -> list[dict]:
    """events 中 player 場上的卡因傷害以外的原因被棄掉的紀錄,一筆算 1 張(一疊魔物算 1 張,stack-counts-as-one):
    slot(整隻)、partner(搭檔;attached 為隨魔物離場)、field(獨立卡區)、layers(同一隻魔物分離的上層,
    E-057 分離多張也合起來算 1 張,使用者 2026-11-30)。魔書中的卡(zone book)不算。隨傷害入墓的魔物離場的搭檔也不算。"""
    damaged = {e["slot"] for e in events if e["type"] == "mamodo_discarded" and e["player"] == player
               and e.get("reason") in FIELD_DISCARD_DAMAGE_REASONS}
    out = []
    for e in events:
        if e.get("player") != player or e.get("reason") in FIELD_DISCARD_DAMAGE_REASONS:
            continue
        if e["type"] == "mamodo_discarded":
            out.append({"kind": "slot", "slot": e["slot"], "cards": list(e["cards"])})
        elif e["type"] == "card_discarded":
            zone = e.get("zone")
            if zone == "partner":
                attached = e.get("reason") == "attached"
                if attached and e.get("slot") in damaged:
                    continue
                out.append({"kind": "partner", "slot": e.get("slot"), "card": e["card"], "attached": attached})
            elif zone == "field":
                out.append({"kind": "field", "uid": e["field_uid"], "card": e["card"]})
            elif zone == "mamodo" and e.get("slot") is not None:
                group = next((o for o in out if o["kind"] == "layers" and o["slot"] == e["slot"]), None)
                if group is None:
                    out.append({"kind": "layers", "slot": e["slot"], "cards": [e["card"]]})
                else:
                    group["cards"].append(e["card"])   # 由上而下分離的順序
    return out


def _keep_value(player: int, entry: dict) -> str:
    kind = entry["kind"]
    if kind == "slot":
        return f"{player}:mamodo:{entry['slot']}"
    if kind == "partner":
        return f"{player}:partner:{entry['slot']}"
    if kind == "field":
        return f"{player}:field:{entry['uid']}"
    return f"{player}:layers:{entry['slot']}"


def ex096_keep_options(game: Game, player: int, discarded: list[dict]) -> list[dict]:
    """Ex-096 留下的卡的合法選項(以目前的狀態判斷,解決時已還原到對手行動之前):
    - 搭檔只有在牠的魔物不在 discarded 中時才能選;
    - 其餘棄掉後自己場上沒有魔物的不能選(不能自己讓場上變成 0 體);
    - 對手的 P-048 作用中,其餘含自己的魔物卡(整隻或分離的上層)的不能選(P-048 擋產生棄牌的選擇,使用者 2026-11-29)。"""
    ps = game.state.players[player]
    discarded_slots = {e["slot"] for e in discarded if e["kind"] == "slot"}
    p048 = own_mamodo_discard_blocked(game, player)
    out = []
    for i, keep in enumerate(discarded):
        if keep["kind"] == "partner" and keep["slot"] in discarded_slots:
            continue
        rest = [e for j, e in enumerate(discarded) if j != i]
        if p048 and any(e["kind"] in ("slot", "layers") for e in rest):
            continue
        gone = {e["slot"] for e in rest if e["kind"] == "slot"}
        if ps.slots and not any(s.uid not in gone for s in ps.slots):
            continue
        card = keep.get("card") or (keep["cards"][0] if keep["kind"] == "layers" else keep["cards"][-1])   # 最上面的卡
        opt = {"value": _keep_value(player, keep), "card": card, "player": player}
        if keep["kind"] == "field":
            opt.update(zone="field", uid=keep["uid"])
        else:
            opt.update(zone="slot", slot=keep["slot"])
        out.append(opt)
    return out


def _keep_options_on(game: Game, state: GameState, player: int, discarded: list[dict]) -> list[dict]:
    """在 state(對手行動之前的快照)上計算留下選項(唯讀;詢問前判斷是否有合法選項)。"""
    saved, game.state = game.state, state
    try:
        return ex096_keep_options(game, player, discarded)
    finally:
        game.state = saved


def _event_jammer_use(game: Game, batch: list[dict], offer: dict, number: str, spec: dict) -> None:
    """使用魔書中的事件卡干擾(Ex-096):還原到對手行動之前,再支付事件卡的費用、計入張數(同其他干擾「還原後支付」);
    2 張以上時詢問留下的卡。Ex-096 是事件卡:對手可再以回應事件卡的干擾回應(連鎖快照為還原前、已付費用的狀態)。"""
    st = game.state
    player, page, cost = offer["player"], spec["page"], spec["mp_cost"]
    any_page = _spell_any_page_standby(game, player, page, use="event") if spec["any_page"] else None
    chain = None
    if _jammer_holder(game, 1 - player, "event") is not None:
        chain = copy.deepcopy(st)
        cp = chain.players[player]
        cp.mp -= cost
        cp.events_used_this_turn += 1
        if any_page is not None:
            chain.standby.pop(st.standby.index(any_page))
    _restore_effect_state(st, offer["snapshot"])
    game.jammer = None
    if any_page is not None:
        _consume_any_page(game, batch, player, page, use="event")
    st.players[player].events_used_this_turn += 1
    pay_mp(game, batch, player, cost, f"event:{number}")
    game.emit(batch, "book_card_used", player=player, card=number, page=page)
    game.emit(batch, "effect_negated", player=player, source=number, negated=offer["negated"])
    record_negated(game, 1 - player, offer.get("usage"))
    _jammer_action_taken(game, player)
    discarded = offer.get("discarded") or []
    if chain is not None:
        game.jammer = {"player": 1 - player, "negated": number, "snapshot": chain, "on": "event", "ons": ["event"],
                       "page": page, "usage": usage_record(number, "event", cost, {"events": 1}),
                       "field_keep": {"base": copy.deepcopy(st), "discarded": discarded, "source": number}}
    _ask_keep_field_card(game, player, number, discarded)


def _ask_keep_field_card(game: Game, player: int, source: str, discarded: list[dict]) -> None:
    if len(discarded) < 2:
        return
    options = ex096_keep_options(game, player, discarded)
    if options:
        game.state.pending = PendingChoice(kind=KEEP_FIELD_CARD, player=player, source=source, options=options,
                                           data={"discarded": discarded})


def _keep_field_card_resolver(game: Game, batch: list[dict], value, data) -> None:
    st = game.state
    player, source = st.pending.player, st.pending.source
    discarded = data["discarded"]
    if value not in {o["value"] for o in ex096_keep_options(game, player, discarded)}:
        raise IllegalCommand("choose.invalid", "須選擇要留下的卡")
    st.pending = None
    _discard_rest(game, batch, player, source, [e for e in discarded if _keep_value(player, e) != value])


reg.CHOICE_RESOLVERS[KEEP_FIELD_CARD] = _keep_field_card_resolver


def _discard_rest(game: Game, batch: list[dict], player: int, source: str, rest: list[dict]) -> None:
    """Ex-096「そのカードを残して残りのカードを捨て札にする」:自己的效果棄掉其餘的卡(依原本被棄掉的方式)。"""
    st = game.state
    rest_slots = {e["slot"] for e in rest if e["kind"] == "slot"}
    for e in rest:
        kind = e["kind"]
        if kind == "field":
            fc = st.field_card_by_uid(player, e["uid"])
            if fc is not None:
                discard_field_card(game, batch, player, fc, reason="effect", source=source)
            continue
        slot = st.slot_by_uid(player, e["slot"]) if e.get("slot") is not None else None
        if slot is None:
            continue
        if kind == "slot":
            _discard_slot(game, batch, player, slot, reason="effect", source=source, whole=True)
        elif kind == "partner":
            if e["slot"] not in rest_slots and slot.partner_of(e["card"]):   # 魔物也要棄掉時隨魔物離場
                discard_attached_partner(game, batch, player, slot, e["card"], reason="effect", source=source)
        elif kind == "layers":   # 依原本分離的順序由上而下再分離
            for card in e["cards"]:
                if len(slot.stack) > 1 and slot.top == card:
                    _detach_top(game, batch, player, slot, "effect")


def _redo_field_keep(game: Game, batch: list[dict], offer: dict, number: str, slot_uid: int, spec: dict) -> None:
    """Ex-034 重新解決 Ex-096:回到 Ex-096 剛解決(已還原對手的行動、已付 Ex-096 的費用)的狀態,
    Ex-034 的費用與追加的 redo_cost 在那之上支付,再重新選擇留下的卡(重新解決不再詢問干擾)。"""
    st = game.state
    player = offer["player"]
    opp = 1 - player
    keep = offer["field_keep"]
    _restore_effect_state(st, copy.deepcopy(keep["base"]))
    restored = st.slot_by_uid(player, slot_uid)
    if spec["discard_self"] and restored is not None:
        if spec["zone"] == "partner":
            from .effects.primitives import discard_partner
            discard_partner(game, batch, player, restored, number, number)
        else:
            _discard_slot(game, batch, player, restored, reason="cost")
    pay_mp(game, batch, opp, spec["redo_cost"], f"ability:{number}")
    game.emit(batch, "effect_redone", player=player, source=number, card=offer["negated"])
    _ask_keep_field_card(game, opp, keep["source"], keep["discarded"])


def _end_battle(game: Game, batch: list[dict]) -> None:
    """結束戰鬥的唯一入口(勝負後處理的佇列空了時由 _next_battle_step 呼叫)。
    遊戲已結束或戰鬥已不在時什麼都不做(不重複結束)。"""
    st = game.state
    b = st.battle
    if b is None or st.phase == GAME_OVER:
        return
    # 「このバトルの終了後」「このバトル後」的效果(S-068 / S-062):戰鬥結束時生效,攻擊被無效時不生效
    after = [sb for sb in st.standby if sb.kind == "after_battle"]
    st.standby = [sb for sb in st.standby if sb.kind != "after_battle"]
    if st.battle is not None and not st.battle.attack_negated:
        for sb in after:
            _apply_after_battle(game, batch, sb)
    b = st.battle
    for player, page, source in (b.data.get("discard_after_battle", []) if b is not None else []):
        # M-073「そのバトル後に、使った術カードを捨て札にする」(防禦被無效也棄;Ex-060 作用中不能棄掉其他頁)
        if page not in st.players[player].consumed_pages and book_page_reachable(game, player, page):
            discard_from_book(game, batch, player, page, source)
    if b is not None:   # 被對手的效果無效的攻擊 / 防禦(E-052;M-055 反面是自己的效果,不算)
        for side, user in (("attack", b.attacker), ("defense", 1 - b.attacker)):
            if getattr(b, f"{side}_negated") and b.data.get(f"{side}_negated_owner") == 1 - user:
                record_negated(game, user, b.data.get(f"{side}_usage"))
    st.modifiers = [m for m in st.modifiers if m.duration != DUR_BATTLE]
    st.standby = [s for s in st.standby if s.data.get("expires") != "battle"]   # 「このバトル中」的待命(P-006)
    st.battle = None
    game.emit(batch, "battle_ended")
    if st.phase == GAME_OVER:
        return
    st.action_player = st.turn_player
    st.consecutive_passes = 0


# ---------------------------------------------------------------- 傷害系統

def _apply_after_battle(game: Game, batch: list[dict], sb: Standby) -> None:
    from .effects.primitives import add_modifier, add_restriction
    st = game.state
    data = sb.data
    game.emit(batch, "standby_resolved", card=sb.source, kind=sb.kind)
    if data.get("action") == "restrict":
        add_restriction(game, batch, source=sb.source, owner=sb.owner, target_player=1 - sb.owner,
                        flag=data["flag"], duration=data["duration"])
    elif data.get("action") == "attr_power":
        # 「重複しない」:同屬性的加成已在生效時不再加
        if any(m.kind == "attr_power" and m.data.get("attr") == data["attr"] and m.active(st.turn_no)
               for m in st.modifiers):
            return
        add_modifier(game, batch, kind="attr_power", source=sb.source, owner=sb.owner,
                     duration=data["duration"], amount=data["amount"], data={"attr": data["attr"]})


def _eligible_protectors(game: Game, item: DamageItem, ctx: DamageContext | None = None) -> list[tuple[int, MamodoSlot]]:
    """可保護此項傷害的魔物 (持有者, 魔物)。魔書傷害:任何自己魔物;魔物傷害:其他魔物。
    對手攻擊造成的魔書傷害,另可用 P-027 選定的對手魔物保護。"""
    st = game.state
    player = item["player"]
    battle = st.battle
    # 「かばうことができない」:本場戰鬥不能保護(E-013 / S-035 類,魔書與魔物的傷害)、只能以選定魔物保護
    # (P-026 / E-043);以 P-027 指定的對手魔物保護也一樣。M-042 / E-031 的魔物照樣可保護;
    # M-051(reg.CANNOT_PROTECT)一律不能保護
    forbidden = battle is not None and player in battle.data.get("no_protect", ())
    only = [m.target_slot for m in _restrictions(game, player) if m.flag in (PROTECT_ONLY, ONLY_MAMODO)]
    banned = {m.target_slot for m in _restrictions(game, player) if m.flag == NO_PROTECT_SLOT}   # P-043

    def can_protect(s: MamodoSlot) -> bool:
        if s.top in reg.CANNOT_PROTECT or s.petrified:   # 石版状態の魔物で「かばう」ことはできません
            return False
        if _protect_anyway(game, player, s, item):
            return True
        return not forbidden and s.uid not in banned and all(s.uid == uid for uid in only)

    if item["kind"] == "book":
        out = [(player, s) for s in st.players[player].slots if can_protect(s)]
        if (ctx is not None and ctx.get("cause") == "battle_attack"
                and ctx.get("source_player") == 1 - player):
            for m in st.modifiers:
                if m.kind == "protect_with_opponent" and m.owner == player and m.active(st.turn_no):
                    s = st.slot_by_uid(1 - player, m.target_slot)
                    if s is not None and can_protect(s) and all(s is not t for _, t in out):
                        out.append((1 - player, s))
        return out
    return [(player, s) for s in st.players[player].slots if s.uid != item.get("slot_uid") and can_protect(s)]


def _forced_protector(game: Game, receiver: int, protectors: list[tuple[int, MamodoSlot]]):
    """Ex-047 指定、且能保護這份傷害的受方魔物:(modifier, 魔物);沒有時 None。"""
    st = game.state
    for m in st.modifiers:
        if m.kind == "forced_protector" and m.target_player == receiver and m.active(st.turn_no):
            slot = next((s for owner, s in protectors if owner == receiver and s.uid == m.target_slot), None)
            if slot is not None:
                return m, slot
    return None


def _damage_info(game: Game, item: DamageItem) -> dict:
    """保護決策的公開脈絡:目前這份傷害(對象、受傷害的玩家、傷害值、魔物是否已負傷、魔書是否會耗盡)。"""
    st = game.state
    player = item["player"]
    if item["kind"] == "book":
        lethal = st.players[player].pos + 2 * item["amount"] > BOOK_SIZE
        return {"kind": "book", "player": player, "amount": item["amount"], "slot": None,
                "injured": False, "lethal": lethal}
    slot = st.slot_by_uid(player, item.get("slot_uid"))
    return {"kind": "slot", "player": player, "amount": item.get("amount", 1), "slot": item.get("slot_uid"),
            "injured": bool(slot and slot.injured), "lethal": False}


PREVIEW_SEEDS = (1, 2)


def _mark_protect_outcomes(game: Game, receiver: int, options: list[dict]) -> None:
    """保護的後果預告:在副本上實際以各魔物保護,確定會離場的選項加 leaves / leave_reason
    (已負傷為 "injured",效果造成的為來源卡號)。以兩個固定種子各跑一次(不用實際的 RNG,
    否則等於偷看接下來擲硬幣的結果),結果不同即取決於亂數,不標示。選項只給決策者(快照)。"""
    if game.previewing:
        return
    for opt in options:
        if opt.get("value") is None:
            continue
        results = {_protect_outcome(game, receiver, opt["value"], seed) for seed in PREVIEW_SEEDS}
        if len(results) == 1 and (reason := results.pop()) is not None:
            opt["leaves"], opt["leave_reason"] = True, reason


def _protect_outcome(game: Game, receiver: int, uid: int, seed: int) -> str | None:
    """以 uid 的魔物保護後,它離場的原因;沒有離場(或無法判定)為 None。"""
    st = game.state
    copy_game = Game(state=copy.deepcopy(st), rng=random.Random(seed), db=game.db,
                     jammer=copy.deepcopy(game.jammer), jammer_coin=copy.deepcopy(game.jammer_coin),
                     previewing=True)
    batch: list[dict] = []   # 副本的 pending 就是這個保護決策(連同 ctx 一起複製)
    try:
        _handle_choose(copy_game, batch, {"value": uid})
    except IllegalCommand:
        return None
    except TriggerSuspended:   # 中途需要誘發效果的決策:停下之前已經離場就算數,之後的無法判定
        pass
    for ev in batch:
        if ev["type"] == "mamodo_discarded" and ev.get("slot") == uid:
            return ev.get("source") or ("injured" if ev.get("reason") == "damage" else ev.get("reason"))
    return None


def protect_mp_cost(game: Game, item: DamageItem, ctx: DamageContext) -> int:
    """保護這份傷害要付的 MP:這場戰鬥的攻擊傷害,受方被 S-172(ProtectionCostsMp)要求付 MP 才能保護。"""
    battle = game.state.battle
    cost = battle.data.get("protect_mp_cost") if battle is not None else None
    if not cost or ctx.get("cause") != "battle_attack" or cost["player"] != item["player"]:
        return 0
    return cost["amount"]


def protect_cost_for(game: Game, item: DamageItem, ctx: DamageContext, slot: MamodoSlot) -> int:
    """以 slot 保護這份傷害要付的 MP。S-172 是可付代價解除的「かばうことができない」限制:「かばうことができない」
    ときにも保護できる魔物(E-031 / M-042 / S-155)不必付(使用者 2026-11-22)。"""
    cost = protect_mp_cost(game, item, ctx)
    return 0 if cost and _protect_anyway(game, item["player"], slot, item) else cost


def _protect_choice(game: Game, batch: list[dict], item: DamageItem, ctx: DamageContext) -> bool:
    """有可保護的魔物時建立保護決策並回傳 True。保護要付 MP 而受方 MP 不足時不能保護(S-172)。"""
    protectors = _eligible_protectors(game, item, ctx)
    if not protectors or item.get("no_protect"):
        return False
    receiver = item["player"]
    mp = game.state.players[receiver].mp
    costs = {s.uid: protect_cost_for(game, item, ctx, s) for _, s in protectors}
    protectors = [(owner, s) for owner, s in protectors if costs[s.uid] <= mp]   # S-172:MP 不足時不能保護
    if not protectors:
        return False
    cost = min(costs[s.uid] for _, s in protectors)   # 每個保護者都要付時才標在這份傷害上;個別的標在選項
    forced = _forced_protector(game, receiver, protectors)
    if forced is not None:   # Ex-047:「可能な限り」以指定的魔物保護,不詢問
        m, slot = forced
        game.emit(batch, "protect_forced", player=receiver, slot=slot.uid, card=slot.top, source=m.source)
        game.state.pending = PendingChoice(kind="protect", player=receiver, source=ctx.get("source"),
                                           options=[slot_option(receiver, slot)], data={"ctx": ctx})
        _handle_choose(game, batch, {"value": slot.uid})   # 照一般的保護選擇處理,之後續行傷害
        return True
    game.state.pending = PendingChoice(
        kind="protect", player=receiver, source=ctx.get("source"),
        options=[{"value": None, "label": "no_protect"}]
        + [{**slot_option(owner, s), **({"mp_cost": costs[s.uid]} if costs[s.uid] else {})}
           for owner, s in protectors],
        data={"ctx": ctx}, info={"damage": {**_damage_info(game, item), **({"protect_mp_cost": cost} if cost else {})}})
    _mark_protect_outcomes(game, receiver, game.state.pending.options)
    game.emit(batch, "choice_required", kind="protect", player=receiver, item=dict(item))
    return True


def _start_damage(game: Game, batch: list[dict], items: list[DamageItem], ctx: DamageContext) -> None:
    """開始一次傷害流程。ctx 由呼叫端給 cause / source / source_player / amount(cause == "effect" 時可加
    after / tree_cont),各鍵的意義見 state.DamageContext。可能停下來等保護或受傷順序的決定,
    全部處理完由 _finish_damage 依 cause 接著處理(戰鬥中的傷害結束戰鬥,其他呼叫 after)。"""
    ctx.setdefault("dealt", False)
    ctx["items"] = items
    _process_damage(game, batch, ctx)


def _process_damage(game: Game, batch: list[dict], ctx: DamageContext) -> None:
    """逐項處理 ctx["items"]:需要受方決定(受傷順序、是否保護)時設 pending 後返回,選完由 _handle_choose
    取回同一個 ctx 再呼叫這裡繼續;全部處理完呼叫 _finish_damage。"""
    st = game.state
    while ctx["items"]:
        if st.phase == GAME_OVER:
            return
        # 目標魔物在處理前已消失(如被其他項目的保護頂替致入墓):此份傷害作廢,不詢問保護
        kept, stale = [], []
        for it in ctx["items"]:
            if it["kind"] == "slot" and st.slot_by_uid(it["player"], it["slot_uid"]) is None:
                stale.append(it)
            else:
                kept.append(it)
        if stale:
            ctx["items"] = kept
            for it in stale:
                game.emit(batch, "damage_prevented", player=it["player"],
                          slot=it["slot_uid"], reason="no_target")
            continue
        step = ctx["items"][0].get("step", 0)
        group = [it for it in ctx["items"] if it.get("step", 0) == step]
        if len(group) > 1:
            # 多項傷害:受方決定順序(第一彈僅保護鏈會出現,仍保留通用機制)。效果文指定先後的(S-168「この順で」)
            # 以 step 分段,只在同一段內決定順序;項目依 step 排列,同一段在最前面
            receiver = ctx["items"][0]["player"]
            st.pending = PendingChoice(
                kind="damage_order", player=receiver, source=ctx.get("source"),
                options=[_damage_order_option(i, it) for i, it in enumerate(group)],
                data={"ctx": ctx})
            game.emit(batch, "choice_required", kind="damage_order", player=receiver)
            return
        item = ctx["items"][0]
        if _protect_choice(game, batch, item, ctx):
            return
        ctx["items"].pop(0)
        _apply_damage_item(game, batch, item, ctx)
    _finish_damage(game, batch, ctx)


def _apply_damage_item(game: Game, batch: list[dict], item: DamageItem, ctx: DamageContext) -> None:
    st = game.state
    player = item["player"]
    full_immune = _full_immune(game, player)
    if full_immune:  # S-037/038/041:自己魔書與所有魔物不受傷害/負傷
        game.emit(batch, "damage_prevented", player=player,
                  slot=item.get("slot_uid"), reason="immune", source=full_immune)
        return
    named_immune = _named_immune(game, item)
    if named_immune:  # PR-009:自己的魔書與「ガッシュ・ベル」不受傷害
        game.emit(batch, "damage_prevented", player=player,
                  slot=item.get("slot_uid"), reason="immune", source=named_immune)
        return
    if item["kind"] == "book":
        ps = st.players[player]
        ps.pos += 2 * item["amount"]
        ps.book_damage_this_turn += item["amount"]        # Ex-076
        ctx["dealt"] = True
        _note_damage_dealt(game, ctx, player)
        game.emit(batch, "damage_dealt", target="book", player=player,
                  amount=item["amount"], pos=min(ps.pos, BOOK_SIZE + 2))
        if ps.book_exhausted():
            _game_over(game, batch, winner=1 - player, reason="book_out")
            return
        _thunder_book_flip(game, batch, player, ctx)
        return
    slot = st.slot_by_uid(player, item["slot_uid"])
    if slot is None:
        return
    # 查詢型免疫(M-031:不受合計魔力 6000 以下戰術卡的傷害與負傷)
    immunity = reg.DAMAGE_IMMUNITY.get(slot.top)
    if (immunity and immunity(game, player, slot, ctx)
            and not note_effect_blocked(game, batch, player, slot, slot.top, "damage")):
        game.emit(batch, "damage_prevented", player=player, slot=slot.uid, reason="immunity", source=slot.top)
        return
    # 待命:無效 1 次傷害(P-006)
    negates = _consume_standby(
        game, "negate_damage",
        lambda s: s.owner == player and s.data.get("slot_uid") == slot.uid)
    if negates:
        sb = negates[0]
        game.emit(batch, "damage_negated", player=player, slot=slot.uid, card=sb.source)
        resolver = reg.CHOICE_RESOLVERS.get(sb.data.get("after", ""))
        if resolver:
            resolver(game, batch, None, sb.data)
        return
    # 戰鬥中不受傷害(M-013/M-015)
    # S-121:依家族(target_slot 為 None、data["family"];期間中上場的也算)
    fam = family(game, slot)
    no_damage = next((m for m in st.modifiers if m.kind == "no_damage" and m.target_player == player
                      and m.active(st.turn_no) and (m.target_slot == slot.uid or (
                          m.target_slot is None and shares_name(m.data.get("mamodo"), fam)))), None)
    if no_damage:
        game.emit(batch, "damage_prevented", player=player, slot=slot.uid, source=no_damage.source)
        return
    ctx["dealt"] = True
    _note_damage_dealt(game, ctx, player)
    battle = st.battle
    # S-031 バオウ:因此戰術負傷的魔物直接入墓
    injure_to_discard = (battle is not None and battle.data.get("injure_to_discard")
                         and ctx.get("cause") in ("battle_attack",))
    if slot.injured or injure_to_discard:
        _discard_slot(game, batch, player, slot, reason="damage")
    else:
        slot.injured = True
        game.emit(batch, "mamodo_injured", player=player, slot=slot.uid, card=slot.top)


def _thunder_book_flip(game: Game, batch: list[dict], player: int, ctx: DamageContext) -> None:
    """PR-023 / PR-024「次に相手の魔本が『雷』属性の術のダメージを受けたとき、相手の魔本をさらに2枚めくる」:
    player 的魔書實際受到雷屬性戰術的傷害(不分使用者)時,擁有者為對手的待命各翻 2 張後失效。"""
    from .effects.primitives import turn_pages
    source = game.db.get(ctx.get("source") or "")
    if source is None or source.type != SPELL or source.attr_name != "雷":
        return
    st = game.state
    for sb in [s for s in st.standby if s.kind == "thunder_book_flip" and s.owner == 1 - player]:
        if game.state.phase == GAME_OVER or sb not in st.standby:
            return
        st.standby.remove(sb)
        game.emit(batch, "standby_resolved", card=sb.source, kind=sb.kind)
        turn_pages(game, batch, player, sb.data.get("leaves", 2), sb.source, by=sb.owner, standby=True)


def _note_damage_dealt(game: Game, ctx: DamageContext, receiver: int) -> None:
    """E-041「自分が相手か相手の魔物にダメージをあたえていれば」:傷害的來源玩家對對手(魔書或魔物,
    含保護者)實際造成傷害時記錄;被免疫或無效擋下的不會走到這裡。"""
    source = ctx.get("source_player")
    if source in (0, 1) and source != receiver:
        game.state.players[source].dealt_damage_this_turn = True


def _discard_slot(game: Game, batch: list[dict], player: int, slot: MamodoSlot, reason: str,
                  source: str | None = None, whole: bool = False) -> None:
    """魔物入墓。whole:整疊棄掉,不適用留下下層的規則(放出 W 魔物時棄掉的底,規則書第 36 頁「その魔物を捨て札にして」)。"""
    st = game.state
    ps = st.players[player]
    if slot not in ps.slots:
        return
    # 疊放頂層單獨入墓、下層保留(M-027 裝甲的規則;M-097 的常駐效果,被「使えない」擋下時整疊棄掉)
    if not whole and len(slot.stack) > 1 and (slot.top in reg.DETACH_KEEP_UNDER or (
            slot.top in reg.KEEP_UNDER_ON_DISCARD and not card_effect_blocked(game, player, slot, slot.top))):
        _detach_top(game, batch, player, slot, reason)
        return
    ps.slots.remove(slot)
    for number in reversed(slot.stack):
        to_discard(ps, number)
    for card in slot.partner_cards:
        discard_attached_partner(game, batch, player, slot, card, reason="attached")
    game.emit_together(
        batch,
        [("mamodo_discarded", {"player": player, "slot": slot.uid, "cards": list(slot.stack), "reason": reason,
                               **({"source": source} if source else {})})],
        lambda: _own_discard_effects(game, batch, player, slot, slot.stack, reg.ON_DISCARD))


def _own_discard_effects(game: Game, batch: list[dict], player: int, slot: MamodoSlot, cards: list[str],
                         *tables: dict[str, Callable]) -> list[Triggered]:
    """入墓的 cards 自己的「捨て札になったとき」效果(tables 依序為 ON_DISCARD 等),依「使えない」過濾;
    和場上誘發的效果一起排順序。"""
    return [Triggered(number, player, lambda b, fn=table[number]: fn(game, b, player, slot))
            for table in tables for number in cards
            if number in table and not note_effect_blocked(game, batch, player, slot, number, "discard")]


def _detach_top(game: Game, batch: list[dict], player: int, slot: MamodoSlot, reason: str) -> None:
    """只把疊放的最上層棄掉,下層以原狀態(搭檔、負傷)留在場上;發出分離事件供 M-028 觸發器使用。
    M-027 的任何離場、M-046 的 1 行動、M-047 的定時離場都走這裡。"""
    ps = game.state.players[player]
    top = slot.stack.pop()
    to_discard(ps, top)
    game.emit_together(
        batch,
        [("card_discarded", {"player": player, "card": top, "zone": "mamodo", "reason": reason, "slot": slot.uid}),
         ("stack_detached", {"player": player, "slot": slot.uid, "detached": top, "remaining": slot.top})],
        # M-097(KEEP_UNDER_ON_DISCARD):下層留下了,執行「そうしたなら」
        lambda: _own_discard_effects(game, batch, player, slot, [top], reg.ON_DISCARD, reg.KEEP_UNDER_ON_DISCARD))


def _finish_damage(game: Game, batch: list[dict], ctx: DamageContext) -> None:
    """一次傷害流程的全部項目處理完:戰鬥中的傷害(battle_*)交給 _finish_battle_damage;
    cause == "effect" 時呼叫 ctx["after"] 指定的回呼(reg.CHOICE_RESOLVERS),沒有指定就結束。"""
    st = game.state
    if st.phase == GAME_OVER:
        return
    if ctx.get("cause") in ("battle_attack", "battle_counter", "battle_effect"):   # battle_effect:戰鬥中的效果傷害(S-185 / S-191)
        _finish_battle_damage(game, batch, ctx)
        return
    resolver = reg.CHOICE_RESOLVERS.get(ctx.get("after", ""))
    if resolver:
        resolver(game, batch, None, ctx)


def _finish_battle_damage(game: Game, batch: list[dict], ctx: DamageContext) -> None:
    """戰鬥中的傷害處理完:battle_attack 時把攻擊專屬的效果(on_protected / on_damage / on_defense_damaged,
    依此順序)排到勝負後處理的佇列最前面;之後這一步完成(_battle_step_done)。"""
    battle = game.state.battle
    if battle is None or game.state.phase == GAME_OVER:
        return
    steps = []
    rider = reg.SPELL_RIDERS.get(ctx["source"]) if ctx.get("source") else None
    if ctx["cause"] == "battle_attack" and rider is not None:
        if ctx.get("protected") and rider.on_protected:
            steps.append({"step": "on_protected", "source": ctx["source"], "player": ctx["source_player"]})
        if ctx.get("dealt") and rider.on_damage:
            steps.append({"step": "on_damage", "source": ctx["source"], "player": ctx["source_player"]})
    if ctx["cause"] == "battle_attack" and ctx.get("dealt"):
        # 防禦方以帶 on_defense_damaged 的戰術防禦卻仍被造成傷害(S-056)
        if battle.defense_spell and not battle.defense_negated:
            d_rider = reg.SPELL_RIDERS.get(battle.defense_spell)
            if d_rider and d_rider.on_defense_damaged:
                steps.append({"step": "on_defense_damaged", "amount": ctx.get("amount", 0)})
    battle.data["steps"] = steps + (battle.data.get("steps") or [])
    _battle_step_done(game, batch)


# ---------------------------------------------------------------- 決策處理

def _guard_immune(game: Game, player: int, slot: MamodoSlot, ctx: DamageContext) -> str | None:
    """S-079:本場戰鬥中,player 以指定家族的魔物保護對手攻擊的傷害時,該魔物不受傷害;生效時回傳來源卡號。"""
    st = game.state
    if ctx.get("cause") != "battle_attack" or ctx.get("source_player") != 1 - player:
        return None
    fam = family(game, slot)
    return next((m.source for m in st.modifiers if m.kind == "guard_immune" and m.target_player == player
                 and m.active(st.turn_no) and shares_name(m.data.get("mamodo"), fam)), None)


def _maybe_discard_protector(game: Game, batch: list[dict], player: int,
                             slot: MamodoSlot, ctx: DamageContext, damaged: bool = True) -> None:
    """保護攻擊傷害的魔物入墓:P-012 雪莉「自分の『ブラゴ』によるダメージを『かばって』、ダメージを受けた魔物」
    (protect_discard,依家族,承受傷害後);PR-017「この魔物による攻撃のダメージを『かばった』魔物」
    (protect_discard_self,target_slot 為那隻魔物,沒有受到傷害也入墓;damaged=False 時只看這類)。
    反擊的傷害不是攻擊,不適用。"""
    st = game.state
    battle = st.battle
    if battle is None or ctx.get("cause") != "battle_attack":
        return
    atk_slot = st.slot_by_uid(battle.attacker, battle.attack_slot)
    atk_name = family(game, atk_slot) if atk_slot else None
    for m in st.modifiers:
        if m.owner != battle.attacker or not m.active(st.turn_no):
            continue
        if m.kind == "protect_discard_self":      # PR-017:這隻魔物(target_slot)的攻擊,受不受傷害都入墓
            hit = m.target_slot == battle.attack_slot
        elif m.kind == "protect_discard":         # P-012:依家族,承受傷害後
            hit = damaged and shares_name(m.data.get("mamodo"), atk_name)
        elif m.kind == "protect_discard_battle":  # S-218:這場戰鬥這張戰術的傷害,受不受傷害都入墓
            hit = ctx.get("source") == m.data.get("spell")
        else:
            continue
        if hit:
            if slot in st.players[player].slots:
                _discard_slot(game, batch, player, slot, reason="protect_discard", source=m.source)
            return


def _handle_choose(game: Game, batch: list[dict], command: dict) -> None:
    st = game.state
    pending = st.pending
    value = command.get("value")
    if pending.kind == "protect":
        ctx = pending.data["ctx"]
        item = ctx["items"][0]
        if value is None:
            st.pending = None
            ctx["items"].pop(0)
            item["no_protect"] = True
            _apply_damage_item(game, batch, item, ctx)
            _process_damage(game, batch, ctx)
            return
        owner = next((o["player"] for o in pending.options
                      if o.get("value") is not None and o["value"] == value), None)
        slot = st.slot_by_uid(owner, value) if owner is not None else None
        if slot is None or slot.uid == item.get("slot_uid"):
            raise IllegalCommand("choose.invalid", "無效的保護對象")
        st.pending = None
        ctx["items"].pop(0)
        cost = protect_cost_for(game, item, ctx, slot)
        if cost:   # S-172:保護的代價,不是效果讓 MP 減少(不受 P-021 影響、不計入 mp_reduced_by_opponent)
            pay_mp(game, batch, item["player"], cost, f"protect_cost:{ctx.get('source')}")
        # 保護的魔物(P-027 時為對手的魔物)承受傷害;player 為保護的魔物的持有者
        game.emit(batch, "protected", player=owner, slot=slot.uid, card=slot.top,
                  target=item["kind"], target_slot=item.get("slot_uid"),   # 原本的傷害對象(魔書或魔物)
                  target_player=item["player"])
        ctx["protected"] = True   # S-112「この術のダメージを『かばわれた』とき」
        guard = _guard_immune(game, owner, slot, ctx)
        if guard:     # S-079:以ウォンレイ保護對手攻擊的傷害時不受傷害
            game.emit(batch, "damage_prevented", player=owner, slot=slot.uid, reason="guard", source=guard)
            _maybe_discard_protector(game, batch, owner, slot, ctx, damaged=False)   # PR-017:「かばった」魔物
        else:
            _apply_damage_item(game, batch,
                               {"kind": "slot", "player": owner,
                                "slot_uid": slot.uid, "amount": 1}, ctx)
            _maybe_discard_protector(game, batch, owner, slot, ctx)
        _process_damage(game, batch, ctx)
        return
    if pending.kind == "damage_order":
        ctx = pending.data["ctx"]
        if (not isinstance(value, int) or not 0 <= value < len(ctx["items"])
                or ctx["items"][value].get("step", 0) != ctx["items"][0].get("step", 0)):
            raise IllegalCommand("choose.invalid", "無效的順序選擇")
        st.pending = None
        item = ctx["items"].pop(value)
        ctx["items"].insert(0, item)
        # 僅排序;實際套用回到傷害流程(單項時直接處理)
        first = ctx["items"][0]
        if _protect_choice(game, batch, first, ctx):
            return
        ctx["items"].pop(0)
        _apply_damage_item(game, batch, first, ctx)
        _process_damage(game, batch, ctx)
        return
    if pending.kind == "deploy_page":
        options = {o["page"] for o in pending.options}
        if value not in options:
            raise IllegalCommand("choose.invalid", "無效的頁面選擇")
        st.pending = None
        _deploy_mamodo_from_page(game, batch, pending.player, value)
        _continue_end_phase(game, batch, pending.data["stage"])
        return
    # 卡片效果的自訂決策:resolver 驗證失敗(拋出)時保留 pending,可重新選擇
    from .effects.tree import CHOICE_KEY, resume as resume_effect_tree
    if CHOICE_KEY in pending.data:  # 效果樹 Choose 建立的 pending(僅此標記才交給樹;擲幣確認仍走原 resolver)
        resume_effect_tree(game, batch, value, pending.data)
    else:
        resolver = reg.CHOICE_RESOLVERS.get(pending.kind)
        if resolver is None:
            raise IllegalCommand("choose.unknown", f"未知的決策類型 {pending.kind}")
        resolver(game, batch, value, pending.data)
    if st.pending is pending:
        st.pending = None
    _check_victory(game, batch)
    if (st.pending is None and st.battle is not None
            and "pending_flip" in st.battle.data):
        p = st.battle.data.pop("pending_flip")
        st.battle.data["effect_turn"] = 1 - p


# ---------------------------------------------------------------- 結束階段

def _end_phase(game: Game, batch: list[dict]) -> None:
    st = game.state
    st.phase = END
    game.emit(batch, "phase_changed", phase="end", turn=st.turn_no)
    _resolve_end_phase_effects(game, batch)


# ---------------------------------------------------------------- 結束階段的效果(規則頁「エンドフェイズ」1、効果の解決)
# 結束階段要解決的效果:M-047 的定時離場、E-038 的 MP 增加、E-041 的翻對手魔書、E-042 的棄魔物。
# 2 個以上時由回合玩家選擇下一個要解決的(「ターンプレイヤーが解決の順番を決めることができます」),
# 都解決後才進行魔物消失處理與強制翻頁。

def _end_phase_effects(game: Game) -> list:
    """本回合結束階段待解決的效果:[(種類, 來源卡, Modifier 或 Standby)],順序固定。"""
    st = game.state
    out = [("scheduled_detach", m.source, m) for m in st.modifiers
           if m.kind == "scheduled_detach" and m.data.get("turn") == st.turn_no]
    # 「このターンのエンドフェイズに」:本回合排定的(M-061 在對手的回合也能使用)
    out += [(sb.kind, sb.source, sb) for sb in st.standby
            if sb.kind in ("end_phase_mp", "end_phase_turn_opponent", "end_phase_discard",
                           "end_phase_discard_partners", "end_phase_tree")
            and sb.created_turn == st.turn_no]
    # 指定回合的結束階段待命(P-054「次の相手のターンのエンドフェイズに」):依 data["end_turn"],不看建立回合
    out += [(sb.kind, sb.source, sb) for sb in st.standby
            if sb.kind in ("end_phase_mj12_assault", "end_phase_present") and sb.data.get("end_turn") == st.turn_no]
    # PR-011:回合玩家場上的結束階段常駐效果,條件成立且本次結束階段尚未解決者;
    # Ex-082(END_PHASE_BOTH_TURNS)在對手回合的結束階段也列入(game-engine「非回合玩家場上的結束階段效果」)
    for player in (st.turn_player, 1 - st.turn_player):
        owner = st.players[player]
        for number, slot in _field_cards(game, player, reg.END_PHASE):
            if player != st.turn_player and number not in reg.END_PHASE_BOTH_TURNS:
                continue
            when = reg.END_PHASE_WHEN.get(number)
            if (f"end_phase:{number}:{slot.uid}:{st.turn_no}" not in owner.used_abilities
                    and (when is None or when.test(game, {"player": player}))):
                out.append(("end_phase_field", number, (player, slot)))
    ps = st.players[st.turn_player]
    # 石版魔物の回復(規則書第 31、33 頁):回合玩家場上有石版状態的魔物,本次結束階段尚未處理
    if any(s.petrified for s in ps.slots) and f"stone_recovery:{st.turn_no}" not in ps.used_abilities:
        out.append(("stone_recovery", None, None))
    return out


def _resolve_end_phase_effects(game: Game, batch: list[dict]) -> None:
    st = game.state
    while True:
        if st.phase == GAME_OVER:
            return
        effects = _end_phase_effects(game)
        if not effects:
            break
        if len(effects) == 1:
            if _resolve_end_phase_effect(game, batch, effects[0]) or st.pending is not None:
                return                          # 效果樹接手後續(M-092)/ 等玩家決定(石版魔物の回復)
            continue
        options = [{"value": i, "label": "end_phase_effect", "card": src, "kind": kind}
                   for i, (kind, src, _obj) in enumerate(effects)]
        st.pending = PendingChoice(kind="end_phase_order", player=st.turn_player, options=options)
        game.emit(batch, "choice_required", kind="end_phase_order", player=st.turn_player, options=options)
        return
    _continue_end_phase(game, batch, stage=0)


def _end_phase_order_resolver(game: Game, batch: list[dict], value, data) -> None:
    effects = _end_phase_effects(game)
    if not isinstance(value, int) or not 0 <= value < len(effects):
        raise IllegalCommand("choose.invalid", "須選擇要先解決的效果")
    game.state.pending = None
    if _resolve_end_phase_effect(game, batch, effects[value]) or game.state.pending is not None:
        return                                  # 效果樹接手後續(M-092)/ 等玩家決定(石版魔物の回復)
    _resolve_end_phase_effects(game, batch)


reg.CHOICE_RESOLVERS["end_phase_order"] = _end_phase_order_resolver


def _resolve_end_phase_effect(game: Game, batch: list[dict], effect) -> bool:
    """解決一個結束階段的效果。回傳 True 時後續由效果樹的 ContinueEndPhase 接手,呼叫端不再繼續。"""
    from .effects.primitives import turn_pages
    st = game.state
    kind, source, obj = effect
    if kind == "scheduled_detach":
        # M-047:只棄掉上層、留下下層;「捨て札にならない」的效果也不阻止。魔物已離場或上層已不是那張卡時不處理
        st.modifiers.remove(obj)
        slot = st.slot_by_uid(obj.target_player, obj.target_slot)
        if slot is not None and len(slot.stack) > 1 and slot.top == obj.source:
            _detach_top(game, batch, obj.target_player, slot, reason="scheduled")
        return
    if kind == "stone_recovery":
        _ask_stone_recovery(game, batch)
        return
    if kind == "end_phase_field":           # PR-011 / Ex-082:場上卡的結束階段效果(obj 為 (持有者, 魔物槽))
        player, slot = obj
        st.players[player].used_abilities.add(f"end_phase:{source}:{slot.uid}:{st.turn_no}")
        reg.END_PHASE[source](game, batch, player, slot)
        return
    st.standby.remove(obj)
    game.emit(batch, "standby_resolved", card=source, kind=kind)
    if kind == "end_phase_tree":            # M-092:效果樹(可建立決策),樹尾的 ContinueEndPhase 回到結束階段
        from .effects.tree import run_effect
        run_effect(game, batch, obj.data["effect_id"], {"player": obj.owner, "source": source})
        return True
    if kind == "end_phase_mp":              # E-038:結束階段 MP 增加(強制翻頁之前)
        amount = obj.data.get("amount", 0)
        if obj.data.get("half_battle_mp_lost"):   # Ex-101:這回合戰鬥階段減少的 MP 的一半
            amount = st.players[obj.owner].battle_phase_mp_lost.get(st.turn_no, 0) // 2
        gain_mp(game, batch, obj.owner, amount, source, by=obj.owner)
    elif kind == "end_phase_turn_opponent":   # E-041:效果的翻頁,不獲得 MP,翻完即敗
        turn_pages(game, batch, 1 - obj.owner, obj.data.get("leaves", 1), source, by=obj.owner, standby=True)
    elif kind == "end_phase_mj12_assault":    # P-054:自己場上 MJ12 達 count 張時翻對手魔書(效果的翻頁,不是傷害)
        mj12 = sum(1 for f in st.players[obj.owner].field_cards if game.db[f.card].type == MJ12)
        if mj12 >= obj.data.get("count", 12):
            turn_pages(game, batch, 1 - obj.owner, obj.data.get("leaves", 12), source, by=obj.owner, standby=True)
    elif kind == "end_phase_present":       # E-059:對手 MP 3 以上且能被減少時 -3 / 自己 +3,否則翻對手魔書
        from .effects.primitives import mp_guarded, reduce_opponent_mp
        take, opp = obj.data.get("take", 3), 1 - obj.owner
        if (st.players[opp].mp >= take and not mp_guarded(game, opp)
                and not effect_lock(game, obj.owner, "reduce_mp")):   # M-115:「MPがへらせないとき」
            actual = reduce_opponent_mp(game, batch, obj.owner, take, source)
            gain_mp(game, batch, obj.owner, actual, source, by=obj.owner)
        else:
            turn_pages(game, batch, opp, obj.data.get("leaves", 1), source, by=obj.owner, standby=True)
    elif kind == "end_phase_discard":       # E-042 / Ex-021:使用時選定的魔物(之後已離場的跳過)
        for player, uid in obj.data.get("slots", []):
            slot = st.slot_by_uid(player, uid)
            if slot is not None:   # P-048 在使用時判斷(Ex-021 / E-042 的使用條件),已排定的照常棄掉
                _discard_slot(game, batch, player, slot, reason="effect")
    elif kind == "end_phase_discard_partners":   # M-061:雙方全部搭檔;對手受 M-049 / M-066 保護的除外
        from .effects.primitives import discard_partner, partner_discard_guarded
        for player in (obj.owner, 1 - obj.owner):
            for slot in st.players[player].slots:
                for card in slot.partner_cards:
                    if not (player != obj.owner and partner_discard_guarded(game, player, slot, card)):
                        discard_partner(game, batch, player, slot, card, source)


# ---------------------------------------------------------------- 結束階段的石版魔物回復(game-engine「結束階段的石版魔物回復」)
# 規則書第 33 頁:自分のターンのエンドフェイズに、MPを2減らして石版状態の魔物1体を健康状態にもどせる(何体でも);
# 石版状態の魔物を何体でも捨て札にできる(場の魔物を0体にすることはできない)。卡片以外的規則,不受效果阻止;
# 只有捨棄受 P-048「捨て札にできない」限制(使用者 2026-11-29)。
STONE_RECOVERY_MP = 2
STONE_ACTIONS = ("recover", "discard", "keep")


def _ask_stone_recovery(game: Game, batch: list[dict]) -> None:
    st = game.state
    player = st.turn_player
    ps = st.players[player]
    ps.used_abilities.add(f"stone_recovery:{st.turn_no}")
    can_discard = len(ps.slots) >= 2 and not own_mamodo_discard_blocked(game, player)   # P-048
    options = [slot_option(player, s, can_recover=ps.mp >= STONE_RECOVERY_MP, can_discard=can_discard)
               for s in ps.slots if s.petrified]
    st.pending = PendingChoice(kind="stone_recovery", player=player, options=options,
                               info={"mp": ps.mp, "cost": STONE_RECOVERY_MP})
    game.emit(batch, "choice_required", kind="stone_recovery", player=player)


def _stone_recovery_resolver(game: Game, batch: list[dict], value, data) -> None:
    st = game.state
    player = st.turn_player
    ps = st.players[player]
    stones = {s.uid: s for s in ps.slots if s.petrified}
    if not isinstance(value, dict) or any(not str(k).isdigit() or int(k) not in stones or v not in STONE_ACTIONS
                                          for k, v in value.items()):
        raise IllegalCommand("choose.invalid", "須為每隻石版状態的魔物選擇回復、捨棄或不處理")
    plan = {int(k): v for k, v in value.items()}
    recover = [stones[u] for u, v in plan.items() if v == "recover"]
    discard = [stones[u] for u, v in plan.items() if v == "discard"]
    if len(recover) * STONE_RECOVERY_MP > ps.mp:
        raise IllegalCommand("choose.invalid", "MP 不足以回復這麼多魔物")
    if len(discard) >= len(ps.slots):
        raise IllegalCommand("choose.invalid", "不能讓自己場上的魔物變成 0 體")
    if discard and own_mamodo_discard_blocked(game, player):
        raise IllegalCommand("choose.invalid", "對手的效果使你不能棄掉自己場上的魔物")   # P-048
    st.pending = None
    from .effects.primitives import unpetrify_slot
    for slot in recover:
        pay_mp(game, batch, player, STONE_RECOVERY_MP, "stone_recovery")
        unpetrify_slot(game, batch, player, slot, "stone_recovery")
    for slot in discard:
        _discard_slot(game, batch, player, slot, reason="stone_recovery")
    _resolve_end_phase_effects(game, batch)


reg.CHOICE_RESOLVERS["stone_recovery"] = _stone_recovery_resolver


def end_flip_loses(game: Game, player: int) -> bool:
    """回合玩家 player 本回合結束時強制翻頁會落敗:已翻開最後一頁且沒有「本回合結束不翻魔書」的待命(M-030)。"""
    return end_flip_loses_after(game, player, 0)


def _skips_end_flip(sb: Standby, turn_player: int) -> bool:
    """這回合結束階段不翻頁的待命:M-030 只在自己的回合;M-077(this_turn)不論誰的回合(使用者決定)。"""
    return sb.kind == "skip_end_flip" and (sb.owner == turn_player or bool(sb.data.get("this_turn")))


def end_flip_loses_after(game: Game, player: int, flips: int) -> bool:
    """同 end_flip_loses,但以再翻 flips 張之後的位置判定(開始階段翻頁按鈕的落敗預告)。"""
    st = game.state
    return (st.phase != GAME_OVER and st.turn_player == player
            and st.players[player].pos + 2 * flips + 2 > BOOK_SIZE
            and not any(_skips_end_flip(s, player) for s in st.standby))


def start_flip_end_loses(game: Game, player: int) -> list[bool] | None:
    """開始階段的回合玩家:依翻頁張數(0 至可翻上限)翻了之後本回合結束是否會落敗;其他時候 None。"""
    st = game.state
    if st.phase != START or st.turn_player != player:
        return None
    max_flips = min(3, (BOOK_SIZE - st.players[player].pos) // 2)
    return [end_flip_loses_after(game, player, n) for n in range(max_flips + 1)]


def _continue_end_phase(game: Game, batch: list[dict], stage: int) -> None:
    """結束階段可能被魔物消失處理的選擇中斷,以 stage 續行(0=回合玩家, 1=非回合玩家, 2=收尾)。"""
    st = game.state
    order = [st.turn_player, 1 - st.turn_player]
    for i in range(stage, 2):
        player = order[i]
        if st.phase == GAME_OVER:
            return
        if not st.players[player].slots:
            if not _mamodo_gone_processing(game, batch, player, next_stage=i + 1):
                return  # 等待玩家選擇頁面,或已判負
    if st.phase == GAME_OVER:
        return
    # M-030 ヨポポ待命:本回合結束不翻魔書頁直接結束
    skip = _consume_standby(game, "skip_end_flip", lambda s: _skips_end_flip(s, st.turn_player))
    if skip:
        game.emit(batch, "standby_resolved", card=skip[0].source, kind="skip_end_flip")
    else:
        # 強制翻頁 +2 MP
        ps = st.players[st.turn_player]
        if ps.pos + 2 > BOOK_SIZE:   # 已翻開最後一頁、沒有下一張可翻:直接敗北,不翻頁、不加 MP
            _game_over(game, batch, winner=1 - st.turn_player, reason="book_out")
            return
        ps.pos += 2
        gained = _allowed_mp_gain(game, batch, st.turn_player, 2)   # P-044
        ps.mp += gained
        game.emit(batch, "pages_flipped", player=st.turn_player, count=1, pos=ps.pos, mp_gained=gained, forced=True)
    # S-090:「このターンが終わると捨て札になる」的搭檔(那時仍裝在那隻魔物上才棄掉)
    for m in [m for m in st.modifiers if m.kind == "discard_partner_at_turn_end"]:
        slot = st.slot_by_uid(m.target_player, m.target_slot)
        if slot is not None and slot.partner_of(m.data.get("card")):
            if partner_discard_blocked(game, m.target_player):   # M-107:回合結束時仍在「このターン中」
                game.emit(batch, "partner_discard_prevented", player=m.target_player, slot=slot.uid,
                          card=m.data["card"], source=m.source)
            else:
                discard_attached_partner(game, batch, m.target_player, slot, m.data["card"], reason="turn_end")
    # 時效到期與回合收尾
    st.modifiers = [m for m in st.modifiers if not _expires_now(m, st.turn_no)]
    st.standby = [s for s in st.standby
                  if not (s.data.get("expires", "turn") in ("turn", "next_battle")
                          and s.created_turn == st.turn_no)
                  and not (s.created_turn < st.turn_no and not s.data.get("own_start")
                           and not s.data.get("end_turn", 0) > st.turn_no
                           and s.data.get("expires") != "game")]   # M-067:到擁有者的開始階段;P-054:到指定回合
    for p in st.players:
        p.spell_page_uses.clear()
        p.used_abilities.clear()
        p.used_nonbattle_pages.clear()
        p.attacked_spell_pages.clear()
        p.events_used_this_turn = 0
        p.negated_this_turn.clear()
        p.dealt_damage_this_turn = False
        p.mp_reduced_by_opponent = 0
        p.attacks_this_turn = 0
        p.book_damage_this_turn = 0
        p.pages_turned_by_opponent = 0
        p.start_phase_mp_total = 0
        p.discarded_this_turn.clear()
        p.page_effect_used = False
        p.page_back_effect_used = False
        p.page_effect_limited = False
        p.page_back_effect_limited = False
    game.emit(batch, "turn_ended", turn=st.turn_no)
    st.turn_no += 1
    st.turn_player = 1 - st.turn_player
    st.phase = START
    st.action_player = None
    st.consecutive_passes = 0
    game.emit(batch, "turn_started", turn=st.turn_no, player=st.turn_player)


def _expires_now(m: Modifier, turn_no: int) -> bool:
    if m.duration == DUR_TURN:
        return True  # 每回合結束時,本回合時效到期(建立回合結束即移除)
    if m.duration == DUR_UNTIL_END_NEXT_TURN:
        return turn_no >= m.created_turn + 1
    if m.duration == DUR_NEXT_TURN:
        return turn_no >= m.created_turn + 1
    if m.duration == DUR_UNTIL_END_OWN_NEXT_TURN:
        return turn_no >= m.created_turn + 2
    return False


def _mamodo_gone_processing(game: Game, batch: list[dict], player: int, next_stage: int) -> bool:
    """ADV:結束階段場上無魔物 → 從魔書強制放出。回傳 True 表示已完成(未中斷)。"""
    st = game.state
    ps = st.players[player]
    while True:
        candidates = [p for p in ps.open_pages()
                      if game.db[ps.card_at(p)].type == MAMODO
                      and ps.card_at(p) not in reg.STACK_ON
                      and not deploy_requirement_unmet(game, player, ps.card_at(p))        # M-126
                      and not name_deploy_blocked(game, player, game.db[ps.card_at(p)])]   # Ex-053(使用者決定)
        if len(candidates) == 1:
            _deploy_mamodo_from_page(game, batch, player, candidates[0])
            return True
        if len(candidates) > 1:
            st.pending = PendingChoice(
                kind="deploy_page", player=player,
                options=[page_option(player, p, ps.card_at(p)) for p in candidates],
                data={"stage": next_stage})
            game.emit(batch, "choice_required", kind="deploy_page", player=player)
            return False
        # 翻頁尋找魔物(不獲得 MP)
        if ps.pos + 2 > BOOK_SIZE:
            _game_over(game, batch, winner=1 - player, reason="no_mamodo")
            return False
        ps.pos += 2
        game.emit(batch, "pages_flipped", player=player, count=1, pos=ps.pos, mp_gained=0, forced=True)


def _deploy_mamodo_from_page(game: Game, batch: list[dict], player: int, page: int) -> None:
    st = game.state
    ps = st.players[player]
    number = ps.card_at(page)
    slot = MamodoSlot(uid=st.next_uid(), stack=[number])
    place_slot(ps.slots, slot)
    ps.consumed_pages.add(page)
    game.emit(batch, "card_played", player=player, card=number, slot=slot.uid, zone="mamodo", forced=True)
    run_on_play(game, batch, player, slot, number)


# ---------------------------------------------------------------- 勝敗

def end_game(game: Game, winner: int, reason: str) -> list[dict]:
    """對局規則以外的結束(棄權 "forfeit"、對手沒有回應 "absent"):直接判 winner 獲勝,回傳事件。"""
    batch: list[dict] = []
    _game_over(game, batch, winner, reason)
    return batch


def _game_over(game: Game, batch: list[dict], winner: int, reason: str) -> None:
    st = game.state
    if st.phase == GAME_OVER:
        return
    st.phase = GAME_OVER
    st.winner = winner
    st.end_reason = reason
    st.pending = None
    st.battle = None
    st.battle_in = None
    game.emit(batch, "game_ended", winner=winner, reason=reason)


def _check_victory(game: Game, batch: list[dict]) -> None:
    for p in (0, 1):
        if game.state.players[p].book_exhausted():
            _game_over(game, batch, winner=1 - p, reason="book_out")
            return
