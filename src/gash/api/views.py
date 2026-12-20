"""視角化序列化:同一份引擎狀態,依觀看者(player0/player1/觀戰/全視角)產出不同視圖。

不變量:任何送出伺服器的狀態/事件都必須經過本模組過濾;
不存在「先送全量、由前端隱藏」的路徑。

viewer 取值:0 / 1 / "spectator" / "all"(本機模式全視角)。
"""

from __future__ import annotations

from ..engine.engine import (
    _field_cards, locked_effect_category,
    _spell_any_page_standby, _spell_usable_by, ability_block, attack_target_condition_ok, field_attack_block, field_attack_spec, attack_undefendable, effect_block_sources, end_flip_loses, start_flip_end_loses,
    display_attack, event_cost_breakdown,
    attack_used_this_turn, event_limit, exhausted_spell_pages, mamodo_attack_specs, mamodo_defense_spec, partner_targets, play_block,
    power_breakdown, restriction_live,
    reveals_open_pages,
    side_breakdown, spell_block, spell_cost, spell_power_preview, spell_cost_breakdown, uses_this_turn,
)
from ..engine.state import BOOK_SIZE, Game, slot_columns

# 帶 viewer 欄位、內容僅該玩家可見的事件型別
_VIEWER_SCOPED_EVENTS = {"book_revealed", "pages_peeked"}
# choice_required 對非決策者需裁剪的欄位
_CHOICE_PRIVATE_FIELDS = ("options", "item", "results")


def can_see_player(viewer, player: int) -> bool:
    return viewer == "all" or viewer == player


def _ability_view(number: str | None) -> dict | None:
    from ..engine.effects import registry as reg
    if number is None:
        return None
    spec = reg.ACTIVATED.get(number)
    if spec is None:
        return None
    return {"mode": spec.mode, "mp_cost": spec.mp_cost,
            "timing": spec.timing, "own_turn": spec.own_turn, "per_game": spec.per_game}


def _used(ps, key: str, number, per_game: bool = False):
    """效果的使用狀態(公開):"game" 一場限 1 次已用、"turn" 本回合已用、False 未用。"""
    if number is None:
        return False
    if per_game and number in ps.used_per_game:
        return "game"
    return "turn" if f"{key}:{number}" in ps.used_abilities else False


def _slot_view(game: Game, player: int, slot, viewer=None) -> dict:
    from ..engine.effects import registry as reg
    ps = game.state.players[player]
    top_spec = reg.ACTIVATED.get(slot.top)
    power, power_items = power_breakdown(game, player, slot)
    view = {
        "uid": slot.uid,
        "column": slot_columns(game.state.players[player].slots)[slot.uid],   # 場上欄位(公開)
        "stack": list(slot.stack),
        "top": slot.top,
        "injured": slot.injured,
        "petrified": slot.petrified,   # 石版状態(公開)
        # 裝上的搭檔,依裝上的順序(battle-api「魔物槽的搭檔清單」;M-131 可裝 2 張)
        "partners": [_partner_view(game, player, ps, slot, p, viewer) for p in slot.partners],
        "power": power,
        "power_breakdown": power_items,   # 逐項加總等於 power(公開)
        # 失效中的常駐效果:頂層與搭檔中被「使えない」擋下者與限制來源(限制是公開的)
        # 石版状態的魔物另有石版標示,不列(效果全部不能用)
        "blocked_effects": [] if slot.petrified else [
            {"card": n, "by": by} for n in (slot.top, *slot.partner_cards)
            if reg.has_passive(n) and (by := effect_block_sources(game, player, slot, n))],
        "ability": _ability_view(slot.top),
        # 魔物效果攻擊(M-027 / S-113 / 賦予的):每個效果一項,used 為不能用的原因(battle-api「魔物效果攻擊清單」)
        "mamodo_attacks": [{**_public_spec(spec), "used": _attack_used(game, player, ps, slot, spec)}
                           for spec in mamodo_attack_specs(game, player, slot)],
        "mamodo_defense": _public_spec(mamodo_defense_spec(game, player, slot)),  # 魔物效果防禦規格(M-039 / S-113)
        # 「1アクションを使って…捨て札にできる」:疊放的上層(M-046)/ 搭檔(P-020)
        "action_discard": len(slot.stack) > 1 and reg.ACTION_DISCARD.get(slot.top) == "top",
        # 效果已使用(每回合 1 次 / 一場限 1 次):前端據此停用按鈕
        "ability_used": _used(ps, "mamodo", slot.top, bool(top_spec and top_spec.per_game)),
        "mamodo_defense_used": _used(ps, "mamodo_defense", slot.top),
    }
    if can_see_player(viewer, player):   # 效果的使用可否(使用條件可能看非公開資訊,只給持有者)
        view["ability_block"] = ability_block(game, player, "mamodo", slot, slot.top)
    return view


def _partner_view(game: Game, player: int, ps, slot, pc, viewer=None) -> dict:
    """魔物槽上的一張搭檔:卡號、持有者(M-058 借來的為對手;None 為魔物槽的玩家)與效果資訊;使用可否只給持有者。"""
    from ..engine.effects import registry as reg
    spec = reg.ACTIVATED.get(pc.card)
    view = {
        "card": pc.card,
        "owner": pc.owner,
        "ability": _ability_view(pc.card),
        "action_discard": reg.ACTION_DISCARD.get(pc.card) == "partner",
        "ability_used": _used(ps, "partner", pc.card, bool(spec and spec.per_game)),
    }
    if can_see_player(viewer, player):
        view["ability_block"] = ability_block(game, player, "partner", slot, pc.card)
    return view


def _field_card_view(game: Game, player: int, fc, viewer=None) -> dict:
    """獨立卡區的卡(MJ12):公開卡號與效果的使用狀態;使用可否只給持有者(battle-api「獨立卡區快照」)。"""
    from ..engine.effects import registry as reg
    spec = reg.ACTIVATED.get(fc.card)
    ps = game.state.players[player]
    view = {"uid": fc.uid, "card": fc.card, "ability": _ability_view(fc.card),
            "ability_used": _used(ps, "field", fc.card, bool(spec and spec.per_game))}
    attack = field_attack_spec(game, player, fc)   # 場上卡的效果攻擊(MJ-007)
    if attack is not None:
        view["attack"] = {k: attack[k] for k in ("mp_cost", "power", "damage")}
    if can_see_player(viewer, player):
        view["ability_block"] = ability_block(game, player, "field", fc, fc.card)
        if attack is not None:
            view["attack_block"] = field_attack_block(game, player, fc)
    return view


def _borrowed_block(game: Game, p: int):
    """本回合借用且尚未使用的搭檔效果(E-010)目前不能使用的原因代碼;沒有借用時 None。"""
    st = game.state
    borrow = next((m for m in st.modifiers if m.kind == "borrow_partner" and m.owner == p
                   and m.active(st.turn_no) and not m.data.get("used")), None)
    return ability_block(game, p, "borrowed", None, borrow.data["card"]) if borrow else None


def _attack_used(game, player, ps, slot, spec):
    """這個魔物效果攻擊不能用的原因:本回合已用滿次數(M-068 每回合 2 次)時為 "turn"。"""
    from ..engine.engine import _ability_reuse_standby, book_damage_effects_blocked, mamodo_attack_condition_ok
    if spec and not mamodo_attack_condition_ok(game, player, slot, spec):
        return "condition"                                                  # Ex-052 / Ex-055
    if spec and book_damage_effects_blocked(game, player):
        return "book_damage_blocked"                                        # P-053
    if spec and uses_this_turn(ps, spec["key"]) >= spec["per_turn"] and _ability_reuse_standby(game, player, slot) is None:
        return "turn"
    return False


def _public_spec(spec):
    """快照用的魔物效果攻防規格:不送使用次數的內部鍵。"""
    return None if spec is None else {k: v for k, v in spec.items() if k not in ("key", "condition")}


def _in_use_pages(game: Game, p: int) -> set[int]:
    """玩家 p 已宣告攻防戰術的「使用中頁」:宣告即公開,對所有視角揭露。"""
    st = game.state
    pages: set[int] = set()
    if st.battle_in is not None and st.battle_in.get("attacker") == p:
        page = st.battle_in.get("page")
        if page is not None:  # 魔物效果攻擊(M-027)無頁
            pages.add(page)
    if st.battle is not None:
        b = st.battle
        if b.attacker == p and b.attack_page is not None:
            pages.add(b.attack_page)
        if b.defender == p and b.defense_page is not None:
            pages.add(b.defense_page)
    return pages


def _spell_users(game: Game, p: int, page: int, card) -> list[dict]:
    """可使用此戰術的自己場上魔物(持有者私有):依引擎的相容判定,附依該魔物計算的費用與是否被
    指定魔物的封鎖擋下(E-024 / S-074 / E-043);攻防戰術另附宣告時的預估合計魔力與明細。"""
    side = _preview_side(game, p, card)
    users = []
    for s in game.state.players[p].slots:
        if not (card.is_command_spell or _spell_usable_by(game, p, s, card)):
            continue
        user = {"slot_uid": s.uid, "cost": spell_cost(game, p, page, card, slot=s,
                                                           attack=display_attack(game, p, card)),
                "locked": spell_block(game, p, s, card=card) == "spell.mamodo_locked"}
        if side:
            user["power"], user["power_breakdown"] = spell_power_preview(game, p, s, card.number, side)
        users.append(user)
    return users


def _preview_side(game: Game, p: int, card) -> str | None:
    """預估合計魔力以哪一方計算:只有攻擊圖示為攻擊、只有防禦圖示為防禦,攻防兩用依是否回合玩家;非戰鬥戰術 None。"""
    if card.effect_icon == "nonbattle" or card.ad not in ("A", "D", "AD"):
        return None
    if card.ad == "AD":
        return "attack" if p == game.state.turn_player else "defense"
    return "attack" if card.ad == "A" else "defense"


def _condition_ok(game: Game, p: int, card) -> bool:
    """事件卡 / 非戰鬥戰術登記的使用條件(例如選得到對象)目前是否成立;與引擎檢查共用同一個函式。"""
    from ..engine.effects import registry as reg
    table = reg.EVENT_CONDITION if card.type == "event" else reg.SPELL_NONBATTLE_CONDITION
    condition = table.get(card.number)
    return bool(condition(game, p)) if condition else True


def _effect_lock(game: Game, p: int, card) -> dict:
    """事件卡 / 非戰鬥戰術含不能使用的效果類別(M-115 / M-116 / M-117)時附 effect_lock,供前端寫出原因。"""
    category = locked_effect_category(game, p, f"{card.number}:{'event' if card.type == 'event' else 'spell_nonbattle'}")
    return {"effect_lock": category} if category else {}


def _any_page_spells(game: Game, p: int) -> list[dict]:
    """待命允許從魔書翻開的頁以外使用的戰術與事件卡(P-015 / P-037 / Ex-037 / PR-006):翻開的頁與已離開魔書的頁除外。
    事件卡的費用含待命的增減(Ex-037 +1)。"""
    ps = game.state.players[p]
    out = []
    for page in range(1, BOOK_SIZE + 1):
        sb = None if page in ps.open_pages() else _spell_any_page_standby(game, p, page)
        if sb is None:
            continue
        card = game.db[ps.card_at(page)]
        entry = {"page": page, "card": card.number}
        if card.type == "event":
            cost, items = event_cost_breakdown(game, p, card, sb.data.get("cost_delta", 0), sb.source)
            entry.update(cost=cost, cost_breakdown=items, condition_ok=_condition_ok(game, p, card),
                         **_effect_lock(game, p, card))
        else:
            entry["cost"], entry["cost_breakdown"] = spell_cost_breakdown(
                game, p, page, card, attack=display_attack(game, p, card))
            entry["users"] = _spell_users(game, p, page, card)
            if card.effect_icon == "nonbattle":
                entry.update(condition_ok=_condition_ok(game, p, card), **_effect_lock(game, p, card))
            elif card.can_attack():
                entry["condition_ok"] = attack_target_condition_ok(game, p, card)
        out.append(entry)
    return out


def _player_view(game: Game, p: int, viewer) -> dict:
    from ..engine.effects import registry as reg
    ps = game.state.players[p]
    in_use = _in_use_pages(game, p)
    open_pages = []
    revealed = reveals_open_pages(game, viewer, p)   # P-024:對手看得到翻開的頁
    for page in ps.open_pages():
        if can_see_player(viewer, p) or page in in_use or revealed:
            number = ps.card_at(page)
            card = game.db[number]
            entry = {"page": page, "card": number}
            if card.number in reg.SPELL_DUAL_MODE:
                entry["dual_mode"] = True   # 兩用戰術(battle-api「兩用戰術的翻開頁」)
            if card.type == "spell":
                entry["cost"], entry["cost_breakdown"] = spell_cost_breakdown(
                game, p, page, card, attack=display_attack(game, p, card))
                if can_see_player(viewer, p):
                    entry["users"] = _spell_users(game, p, page, card)
            elif card.type == "event":
                entry["cost"], entry["cost_breakdown"] = event_cost_breakdown(game, p, card)   # 含對手 M-040 的加成
            elif can_see_player(viewer, p):   # 魔物 / 搭檔:放出可否(與 play_card 同一判斷)
                entry["play_block"] = play_block(game, p, number)
                if card.type == "partner":
                    entry["targets"] = [s.uid for s in partner_targets(game, p, card)]
            if can_see_player(viewer, p) and (card.type == "event" or card.effect_icon == "nonbattle"):
                entry.update(condition_ok=_condition_ok(game, p, card), **_effect_lock(game, p, card))
            elif can_see_player(viewer, p) and card.type == "spell" and card.can_attack():
                entry["condition_ok"] = attack_target_condition_ok(game, p, card)   # 攻擊時選得到對手魔物
            if page in in_use:
                entry["in_use"] = True  # 持有者視角亦附標,供前端高亮
        else:
            entry = {"page": page}  # 翻開頁內容對非持有者保密(頁碼公開)
        open_pages.append(entry)
    view = {
        "mp": ps.mp,
        "pos": min(ps.pos, BOOK_SIZE + 2),
        "book_size": BOOK_SIZE,
        "open_pages": open_pages,
        "consumed_pages": sorted(ps.consumed_pages),
        "slots": [_slot_view(game, p, s, viewer) for s in ps.slots],
        "field_cards": [_field_card_view(game, p, f, viewer) for f in ps.field_cards],
        "discard": list(ps.discard),
        "used_spell_pages": sorted(exhausted_spell_pages(game, p)),   # 本回合不能再用的戰術卡頁
        "used_attack_pages": sorted(pg for pg in ps.attacked_spell_pages   # 攻擊每回合 1 次已用掉的頁(PR-026)
                                    if attack_used_this_turn(game, p, pg, game.db[ps.card_at(pg)])),
        "events_exhausted": ps.events_used_this_turn >= event_limit(game, p),   # 本回合事件卡已達上限(E-029 可提高)
        "end_flip_loses": end_flip_loses(game, p),   # 本回合結束時強制翻頁會落敗(公開)
        # 開始階段的回合玩家:依翻頁張數(0…上限)翻了之後本回合結束是否落敗(公開);其他時候 None
        "flip_end_loses": start_flip_end_loses(game, p),
    }
    # 己方完整魔書只對持有者本人揭露(規則上本就已知);對手與觀戰者不含
    if can_see_player(viewer, p):
        view["book"] = list(ps.book)
        view["any_page_spells"] = _any_page_spells(game, p)
        view["used_nonbattle_pages"] = sorted(ps.used_nonbattle_pages)
        view["borrowed_block"] = _borrowed_block(game, p)
    return view


def snapshot(game: Game, viewer) -> dict:
    st = game.state
    view: dict = {
        "phase": st.phase,
        "turn_no": st.turn_no,
        "turn_player": st.turn_player,
        "action_player": st.action_player,
        "consecutive_passes": st.consecutive_passes,   # 非戰鬥中雙方連續 pass 的次數(公開)
        "players": [_player_view(game, 0, viewer), _player_view(game, 1, viewer)],
        "winner": st.winner,
        "end_reason": st.end_reason,
        "event_count": len(game.events),
        "effects": _effects_view(game),
    }
    if st.battle_in is not None:
        view["battle_in"] = dict(st.battle_in)  # 已宣告的攻擊為公開資訊
    if st.battle is not None:
        b = st.battle
        att_total, att_items = side_breakdown(game, b, "attack")
        def_total, def_items = side_breakdown(game, b, "defense")
        view["battle"] = {
            "attacker": b.attacker,
            "step": b.step,
            "attack_spell": b.attack_spell,
            "attack_slot": b.attack_slot,
            "attack_card": b.data.get("attack_field_card"),   # 場上卡的攻擊(MJ-007):沒有攻擊的魔物
            "attack_granted_by": b.data.get("attack_granted_by"),   # 效果賦予的魔物效果攻擊的來源卡(S-207 等)
            "attack_negated": b.attack_negated,
            "attack_undefendable": attack_undefendable(game, b),
            "defense_spell": b.defense_spell,
            "defense_slot": b.defense_slot,
            "defense_negated": b.defense_negated,
            "effect_turn": b.data.get("effect_turn"),
            "attacker_total": att_total,
            "defender_total": def_total,
            "attacker_breakdown": att_items,     # 合計魔力的逐項明細(公開)
            "defender_breakdown": def_items,
        }
    if st.pending is not None:
        pending: dict = {
            "kind": st.pending.kind,
            "player": st.pending.player,
            "source": st.pending.source,
            "info": st.pending.info,             # 公開的決策脈絡(如目前擲幣結果)
        }
        if can_see_player(viewer, st.pending.player):
            pending["options"] = st.pending.options  # 選項細節只給決策者
        view["pending"] = pending
    idle = _idle_view(game, viewer)
    if idle is not None:
        view["idle"] = idle
    return view


def _idle_view(game: Game, viewer) -> dict | None:
    """等待非回合玩家輸入(戰鬥階段、沒有決策)時,只給該玩家:除了預設回應之外有沒有其他可用行動,
    沒有時附上預設回應(前端的自動 pass)。翻開的頁對對手隱藏,所以是私有資訊。"""
    from ..engine.awaiting import awaited_player, default_command
    from ..engine.state import BATTLE
    from ..npc.candidates import other_actions_available
    st = game.state
    if st.phase != BATTLE or st.pending is not None:
        return None
    player = awaited_player(game)
    if player is None or player == st.turn_player or not can_see_player(viewer, player):
        return None
    has = other_actions_available(game, player)
    return {"has_actions": has, "auto": None if has else default_command(game)}


def _effects_view(game: Game) -> list[dict]:
    """作用中的待命與持續效果:只送整理過的公開欄位(建立時已發公開事件),不送 data 內部資料。
    待命在前、持續效果在後,各自依建立順序;戰鬥開始時被消耗的待命已不在 state.standby。"""
    st = game.state
    out = []
    for sb in st.standby:
        out.append({"type": "standby", "kind": sb.kind, "source": sb.source, "owner": sb.owner,
                    "expires": sb.data.get("expires", "turn"), "created_turn": sb.created_turn,
                    "target_slot": sb.data.get("slot_uid"), **_public_data(sb.data)})
    for m in st.modifiers:
        if m.kind == "restriction" and not restriction_live(game, m):   # S-117 / S-131:來源戰術被無效後解除
            continue
        entry = {"type": "modifier", "kind": m.kind, "source": m.source, "owner": m.owner,
                 "duration": m.duration, "created_turn": m.created_turn,
                 "target_player": m.target_player, "target_slot": m.target_slot,
                 "amount": m.amount, "flag": m.flag, **_public_data(m.data)}
        if m.kind == "borrow_partner":   # E-010:借到的效果規格(時機等),前端據此判斷可否使用
            entry["ability"] = _ability_view(m.data.get("card"))
        out.append(entry)
    # 場上的常駐禁止(P-031):不是持續效果,但影響對手可用的行動,一併列出
    from ..engine.effects import registry as reg
    for p, ps in enumerate(st.players):
        for card in (c for s in ps.slots for c in s.partner_cards):
            spec = reg.BLOCK_OPPONENT_FAMILY.get(card)
            if spec is None:
                continue
            event = next((n for n, c in game.db.items() if c.type == "event" and c.name_ja == spec[1]), None)
            out.append({"type": "static", "kind": "block_family", "source": card, "owner": p,
                        "target_player": 1 - p, "target_slot": None, "mamodo": spec[0], "card": event})
    for p, ps in enumerate(st.players):   # P-038:持有者的戰鬥階段中對手不能使用事件卡
        for card in (c for s in ps.slots for c in s.partner_cards):
            if card in reg.OPPONENT_EVENT_LOCK:
                out.append({"type": "static", "kind": "event_lock", "source": card, "owner": p,
                            "target_player": 1 - p, "target_slot": None})
    for p in range(len(st.players)):      # 生效中的常駐限制:(登記表, 種類, 作用的玩家)
        for table, kind, target in ((reg.BLOCK_FREE_EVENTS, "free_event_lock", 1 - p),            # M-110
                                    (reg.EFFECT_LOCK, None, 1 - p),                               # M-115〜M-117
                                    (reg.BLOCK_DEPLOY_FROM_BOOK, "deploy_from_book_lock", 1 - p),  # M-120
                                    (reg.PROTECT_ANYWAY, "protect_anyway", p)):                   # M-119
            for card, _slot in _field_cards(game, p, table):
                out.append({"type": "static", "kind": kind or f"{reg.EFFECT_LOCK[card]}_lock", "source": card,
                            "owner": p, "target_player": target, "target_slot": None})
    return out


# 效果 data 中可公開、供顯示的欄位(白名單;其餘如續體一律不送)
_PUBLIC_EFFECT_DATA = {"mamodo": str, "card": str, "power_delta": int, "cost_delta": int, "optional": bool,
                       "used": bool,   # used:E-010 借用的效果本回合是否已使用
                       "side": str,    # side:MJ-002 / MJ-005 加成的是攻擊或防禦
                       "phase": str,   # phase:Ex-054 的封鎖只在戰鬥階段("battle");E-056 沒有
                       "opponent_attack": bool,   # opponent_attack:S-153 在持有者的對手的回合、對手每次攻擊時解決
                       "attr": str,    # attr:P-029 可使用的戰術屬性(日文元素名)
                       "amount": int,  # amount:E-038 待命的 MP 增加量(持續效果另有同名欄位)
                       "page": int,    # page:S-098 選定要重用的戰術頁(本回合已使用、已公開)
                       "value": int,   # value:P-011「魔力を 0 にする」的值
                       "copy_card": str,   # copy_card:M-035 魔力等於的對手魔物(使用時的卡)
                       "turn": int,    # turn:M-047 離場的回合
                       "min_total": int,   # min_total:M-048 不能防禦的合計魔力門檻
                       "count": int,   # count:E-042 結束階段要棄掉的魔物數
                       "base_zero": bool, "base_delta": int,   # Ex-007 類 / Ex-035:下一場戰鬥的本來費用調整
                       "name": str, "cost": int, "power": int}   # PR-010:戰術名稱、本來費用與魔力的增減


def _public_data(data: dict) -> dict:
    return {k: data[k] for k, t in _PUBLIC_EFFECT_DATA.items() if isinstance(data.get(k), t)}


def filter_event(ev: dict, viewer) -> dict | None:
    """回傳該視角可見的事件(可能為裁剪副本);完全公開的事件原樣回傳。"""
    if viewer == "all":
        return ev
    if ev["type"] in _VIEWER_SCOPED_EVENTS:
        if viewer == ev.get("viewer"):
            return ev
        return {k: v for k, v in ev.items() if k != "cards"}
    if ev["type"] == "choice_required":
        if viewer == ev.get("player"):
            return ev
        return {k: v for k, v in ev.items() if k not in _CHOICE_PRIVATE_FIELDS}
    return ev


def filter_events(events: list[dict], viewer) -> list[dict]:
    out = []
    for ev in events:
        f = filter_event(ev, viewer)
        if f is not None:
            out.append(f)
    return out
