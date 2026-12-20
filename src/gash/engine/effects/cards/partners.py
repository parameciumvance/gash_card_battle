"""搭檔卡(P-xxx)的效果登記。依卡號排序,排版規則見 `cards/__init__.py`。"""

from ...state import (
    DUR_NEXT_TURN, DUR_TURN, NO_ATTACK_SPELL, NO_DEFENSE_SPELL_SLOT, NO_EVENTS, NO_MAMODO_EFFECTS, NO_MP_GAIN,
    NO_PARTNER_EFFECTS,
    NO_PROTECT_SLOT, PROTECT_ONLY,
)
from .. import registry as reg
from ..tree import (
    EffectUsable,
    ScheduleMj12Assault, ScheduleOpponentSpellCostUp, OpponentBookDamageAllowed, TurnPagesForward,
    opponent_mp_not_reduced_by_self, turned_by_opponent_this_turn,
    AttachablePartnerPagesInOwnBook, AttachPartnerFromBookPage, SlotsForBookPartner,
    AttackByFamily, BoundOpponentSlotOnField, RestrictOpponentSlotThisBattle, ScheduleBattleLock, ScheduleOnAttack,
    All, AllowAttrSpellsThisTurn, Bound, EffectOptions, ReduceOpponentMp, TotalPowerWhenBattlingWith, AllowProtectWithOpponentMamodo, CanNegateOpponentSpell, Choose,
    DiscardChosenPartner, DiscardTopMamodoCard, DoubleAttackDamage, GainMp,
    GuardOwnMpThisTurn, HasOptions, IncreaseAttackDamage,
    LockChosenOpponentMamodo, MakeNextAttackUndefendable, NegateNextDamageThisBattle,
    NegateOpponentSpell, NoBattleDamageModifierFrom, OpponentMamodo, OpponentMamodoExcept,
    OpponentPartneredMamodo, OwnAttackBy, OwnPageTurnBackEffectAvailable,
    OwnPageTurnEffectAvailable, ProtectorsDiscardedThisTurn, ReduceOpponentMpByStartGain,
    ReduceOpponentMpPerPageTurnedBack, RemoveRestrictions, RestrictOpponent, ScheduleNextSpellBonus,
    ScheduleRedirectDamage, ScheduleSpellFromAnyPage, Sequence, SetPowerZeroThisTurn,
    SpellsCostZeroThisTurn, StealOpponentMp, TurnOpponentPagesPerMamodoCardDiscarded,
    TurnOwnPagesBackOncePerTurn, TurnOwnPagesOncePerTurn, When,
    DamageChosenOpponentMamodo, DamageOpponentBook, OpponentMamodoCardDiscarded, OpponentTurnedOwnBookBack, OpponentUsedEvent, OwnBookAtLastPage, OwnBookEvents,
    ScheduleAnyPageUse, ScheduleEventFromChosenPage, ScheduleReuseAbility,
    DiscardChosenFieldCard, FieldPassiveNonMamodoCards, Ref,
)

# 「このカードを捨て札にする→」為 mode="discard"(引擎把此卡棄掉作為費用;E-010 借用時不棄)。
# 「某魔物の術」:戰術屬於該魔物,或由該魔物使用(card-effects「『〇〇の術』的判定」);「某魔物による」以攻擊的魔物判定。

# 對手回合的「次のバトル」是對手攻擊,一定沒有效果:限自己的回合(P-007 攻防都有作用,不限制)
reg.activated("P-001", mode="discard", timing="nonbattle", own_turn=True,
              effect=MakeNextAttackUndefendable(mamodo="ガッシュ・ベル"))
reg.activated("P-002", mode="discard", timing="nonbattle", effect=StealOpponentMp(amount=3))
# 作用對象(自分の「ブラゴ」/「ゴフレ」による攻撃、重複しない)不是使用條件:不成立時能用但沒有效果
reg.activated("P-003", mode="discard", timing="battle", effect=When(
    All(OwnAttackBy("ブラゴ"), NoBattleDamageModifierFrom("P-003")),
    then=IncreaseAttackDamage(amount=2),
))
reg.activated("P-004", mode="discard", timing="battle", effect=When(
    All(OwnAttackBy("ゴフレ"), NoBattleDamageModifierFrom("P-004")),
    then=DoubleAttackDamage(),
))
reg.activated("P-005", mode="discard", timing="nonbattle", effect=SpellsCostZeroThisTurn(mamodo="スギナ"))

# 沒有 M-010 時能用但沒有效果(NegateNextDamageThisBattle 找不到對象就不排程)
reg.activated("P-006", mode="discard", timing="battle", effect=NegateNextDamageThisBattle(
    number="M-010",
    then=DiscardTopMamodoCard(number="M-010"),
))

reg.activated("P-007", mode="discard", timing="nonbattle",
              effect=ScheduleNextSpellBonus(mamodo="フェイン", power_delta=4000))

reg.activated("P-008", mode="discard", timing="nonbattle",
              condition=HasOptions(OpponentPartneredMamodo(discard=True)), effect=Choose(
    OpponentPartneredMamodo(discard=True), bind="choice", prompt="pick_opponent_partner",
    then=DiscardChosenPartner(),
))

reg.activated("P-009", mode="discard", timing="battle", condition=CanNegateOpponentSpell("any"),
              effect=NegateOpponentSpell("any"))
reg.activated("P-010", mode="discard", timing="nonbattle", condition=OwnPageTurnEffectAvailable(),
              effect=TurnOwnPagesOncePerTurn(leaves=1))

reg.activated("P-011", mode="discard", timing="nonbattle",
              condition=HasOptions(OpponentMamodo()), effect=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=SetPowerZeroThisTurn(),
))

reg.activated("P-012", mode="discard", timing="nonbattle", effect=ProtectorsDiscardedThisTurn(mamodo="ブラゴ"))
reg.trigger("P-013", "mamodo_discarded", when=OpponentMamodoCardDiscarded(),
            effect=TurnOpponentPagesPerMamodoCardDiscarded())
reg.trigger("P-013", "card_discarded", when=OpponentMamodoCardDiscarded(),
            effect=TurnOpponentPagesPerMamodoCardDiscarded())
reg.activated("P-014", mode="discard", timing="nonbattle",
              effect=RestrictOpponent(flag=NO_ATTACK_SPELL, duration=DUR_TURN))
reg.activated("P-015", mode="discard", timing="nonbattle", effect=ScheduleSpellFromAnyPage(spell="ビライツ"))
reg.activated("P-016", mode="discard", timing="battle", condition=CanNegateOpponentSpell("attack"),
              effect=NegateOpponentSpell("attack"))
reg.activated("P-017", mode="discard", timing="battle", condition=CanNegateOpponentSpell("defense"),
              effect=NegateOpponentSpell("defense"))
reg.activated("P-018", mode="discard", timing="nonbattle", condition=OwnPageTurnBackEffectAvailable(),
              effect=TurnOwnPagesBackOncePerTurn(leaves=1))
reg.trigger("P-019", "pages_turned", when=OpponentTurnedOwnBookBack(),
            effect=ReduceOpponentMpPerPageTurnedBack(per_page=2))

# ---------------------------------------------------------------- 第三彈

reg.battle_phase_mp_lock("P-020")
reg.action_discard("P-020", "partner")
reg.activated("P-021", mode="discard", timing="nonbattle", effect=GuardOwnMpThisTurn())
reg.activated("P-022", mode="discard", timing="nonbattle", condition=HasOptions(OpponentMamodo()), effect=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=ScheduleRedirectDamage(mamodo="フリガロ"),
))

# 「このターン中のバトルで」(沒有「次の」):本回合任一場戰鬥中第一張エシュロス戰術
reg.activated("P-023", mode="discard", timing="nonbattle", effect=Sequence(steps=(
    GainMp(amount=2),
    ScheduleNextSpellBonus(mamodo="エシュロス", power_delta=2000, expires="turn"),
)))

reg.reveal_opponent_pages("P-024")
reg.activated("P-025", mode="discard", timing="nonbattle", effect=ScheduleSpellFromAnyPage(spell="ジオルク"))
reg.activated("P-026", mode="discard", timing="nonbattle", condition=HasOptions(OpponentMamodo()), effect=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=LockChosenOpponentMamodo(flag=PROTECT_ONLY),
))

reg.activated("P-027", mode="discard", timing="battle",
              condition=HasOptions(OpponentMamodoExcept("ゾボロン")), effect=Choose(
    OpponentMamodoExcept("ゾボロン"), bind="slot", prompt="pick_opponent_mamodo",
    then=AllowProtectWithOpponentMamodo(),
))

reg.activated("P-028", mode="discard", timing="battle", effect=NegateNextDamageThisBattle(number="M-042"))
reg.activated("P-029", mode="discard", timing="nonbattle",
              effect=AllowAttrSpellsThisTurn(mamodo="ザバス", attr="風"))
reg.trigger("P-030", "book_card_used", when=OpponentUsedEvent(), effect=GainMp(amount=2))
reg.block_opponent_family("P-031", family="ウマゴン", event_name="ウマゴン")
# 「次のターンのスタートフェイズまでスタンバイし、次のターン中ステイ」:下一回合中生效的限制
reg.activated("P-032", mode="discard", timing="nonbattle",
              effect=RestrictOpponent(flag=NO_PARTNER_EFFECTS, duration=DUR_NEXT_TURN))
reg.activated("P-033", mode="discard", timing="nonbattle", condition=HasOptions(OpponentMamodo()), effect=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=LockChosenOpponentMamodo(flag=NO_ATTACK_SPELL),
))

reg.activated("P-034", mode="discard", timing="nonbattle", effect=RemoveRestrictions(categories=("spells",)))
reg.activated("P-035", mode="discard", timing="nonbattle", effect=ReduceOpponentMpByStartGain(multiplier=2))

# P-036:使用條件以這張搭檔棄掉後的場面判斷(可再放出另一張「高嶺清麿」)
reg.activated("P-036", mode="discard", timing="nonbattle",
              condition=HasOptions(AttachablePartnerPagesInOwnBook(excluding_self="P-036")), effect=Choose(
    AttachablePartnerPagesInOwnBook(), bind="page", prompt="pick_partner_in_own_book",
    then=Choose(
        SlotsForBookPartner(), bind="slot", prompt="pick_mamodo_for_partner",
        then=AttachPartnerFromBookPage(),
    ),
))

# P-037「『ブラゴ』の術」依「〇〇の術」的判定(名稱);戰術與事件卡合計 1 次,最後一頁除外
reg.activated("P-037", mode="discard", timing="nonbattle", condition=OwnBookAtLastPage(),
              effect=ScheduleAnyPageUse(mamodo="ブラゴ", by_name=True, exclude_last=True, events=True))

reg.opponent_event_lock("P-038")
reg.action_discard("P-038", "partner")
# P-039 的「改成正面」在擲硬幣子階段中詢問(「パートナーの効果」),不由玩家主動宣告
reg.coin_set_heads("P-039")
reg.activated("P-040", mode="discard", timing="battle", condition=CanNegateOpponentSpell("any"),
              effect=NegateOpponentSpell("any"))

# P-041:對手實際回翻時當下由持有者選擇(對手的效果在它解決後才繼續);兩者都是傷害,可以保護。
# 對手的 P-053 在場時「魔書 1 傷害」不能選
reg.trigger("P-041", "pages_turned", when=OpponentTurnedOwnBookBack(), effect=Choose(
    EffectOptions((("book", "damage_book", OpponentBookDamageAllowed()), ("mamodo", "damage_mamodo", OpponentMamodo()))),
    bind="mode", prompt="pick_effect",
    then=When(
        Bound("mode", "book"),
        then=DamageOpponentBook(amount=1),
        otherwise=Choose(
            OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
            then=DamageChosenOpponentMamodo(),
        ),
    ),
))
reg.action_discard("P-041", "partner")

# P-042 / P-043「『ダニー』の術や『魔物の効果』で攻撃」:「ダニー」の術(同 P-001)或 ダニー 的魔物效果攻擊;
# 對手回合的下一場戰鬥是對手攻擊,限自己的回合
reg.activated("P-042", mode="discard", timing="nonbattle", own_turn=True,
              effect=ScheduleBattleLock(mamodo="ダニー", flags=(NO_PARTNER_EFFECTS, NO_EVENTS)))

# P-043:使用時選對手魔物;攻擊時(防禦宣告前)由使用者選其中一個效果,選定的魔物已離場時不詢問
reg.activated("P-043", mode="declare", timing="nonbattle", own_turn=True, condition=HasOptions(OpponentMamodo()),
              effect=Choose(
    OpponentMamodo(), bind="target", prompt="pick_opponent_mamodo",
    then=ScheduleOnAttack(target="target"),
))
# 「選んだ魔物の防御の術」依選定時的名稱判定(選定的魔物離場仍有效);「かばう」的限制要那一隻在場
reg.on_attack("P-043", when=AttackByFamily(mamodo="ウォンレイ"), effect=Choose(
    EffectOptions((("no_defense_spell", "opponent_no_defense_spell", None),
                   ("no_protect", "opponent_no_protect", BoundOpponentSlotOnField()))),
    bind="mode", prompt="pick_effect",
    then=When(
        Bound("mode", "no_defense_spell"),
        then=RestrictOpponentSlotThisBattle(flag=NO_DEFENSE_SPELL_SLOT, by_name=True),
        otherwise=RestrictOpponentSlotThisBattle(flag=NO_PROTECT_SLOT),
    ),
))

# 比照 P-032:「次のターン中」(FAQ:含開始與結束階段)對手不能增加 MP
reg.activated("P-044", mode="discard", timing="nonbattle", effect=RestrictOpponent(flag=NO_MP_GAIN, duration=DUR_NEXT_TURN))
# 效果文「ドンボッチョ」依 FAQ 當作ドンポッチョ:ドンポッチョ使用的戰術(含指令戰術)擲的硬幣
reg.coin_set_heads("P-045", spell_user="ドンポッチョ")
reg.jammer("P-046", discard_self=True, on="event")
# 「自分か相手の場の『このカードが場にある→』の効果を持つ、魔物以外のカード」;受 M-049 類保護的對手搭檔除外
reg.activated("P-047", mode="discard", timing="nonbattle", condition=HasOptions(FieldPassiveNonMamodoCards()),
              effect=Choose(
    FieldPassiveNonMamodoCards(), bind="choice", prompt="pick_field_card",
    then=DiscardChosenFieldCard(target=Ref("choice")),
))
# 「相手は、相手自身の場の魔物を捨て札にできない(ダメージで捨て札になるのはよい)」
reg.block_own_mamodo_discard("P-048")
# 「相手は、バトルフェイズ中、相手自身の魔本をもどすことができない」;1 個行動棄掉
reg.block_turn_back("P-049")
reg.action_discard("P-049", "partner")
reg.activated("P-050", mode="discard", timing="nonbattle", effect=StealOpponentMp(amount=2))
# 「すでに、自分の効果で相手のＭＰをへらしている」:實際減少過才算(E-018「へらす効果を使っている」是用過就算)
reg.activated("P-051", mode="discard", timing="nonbattle", condition=opponent_mp_not_reduced_by_self,
              effect=ReduceOpponentMp(amount=4))
# 「本来より1低いコストで使うことができる」:一律減費,不詢問(使用者確認);同 M-008 本来為 0 時沒有作用
reg.family_attr_spells("P-052", mamodo="スギナ", attr="木", cost_delta=-1)
# 魔物效果攻擊(含賦予的)、場上卡攻擊、含傷害對手魔書的啟動效果;魔物效果防禦與只傷害魔物的效果不擋
reg.block_opponent_book_damage("P-053")

# 【スタンバイ】次の相手のターンのエンドフェイズに、自分の場にＭＪ12カードが12枚あれば、相手の魔本を12枚めくる
reg.activated("P-054", mode="discard", timing="nonbattle", effect=ScheduleMj12Assault(count=12, leaves=12))
reg.activated("P-055", mode="discard", timing="nonbattle",
              effect=RestrictOpponent(flag=NO_MAMODO_EFFECTS, duration=DUR_TURN))
# 【スタンバイ】次に相手が使う術カード1枚(攻擊、防禦、非戰鬥)費用 +3;付不起時不能使用
reg.activated("P-056", mode="discard", timing="nonbattle", effect=ScheduleOpponentSpellCostUp(amount=3))

# Ex-007 / 010 / 011 / 012:下一場戰鬥中「該魔物の術」1 張「本来のコスト」為 0(追加費用照付,Ex-011 舊規則 FAQ);
# 攻防都有作用,不限自己的回合(同 P-007)
reg.activated("Ex-007", mode="discard", timing="nonbattle",
              effect=ScheduleNextSpellBonus(mamodo="ガッシュ・ベル", base_zero=True))
reg.activated("Ex-008", mode="discard", timing="nonbattle", effect=GainMp(amount=4))
reg.activated("Ex-009", mode="discard", timing="nonbattle", effect=ReduceOpponentMp(amount=4))
reg.activated("Ex-010", mode="discard", timing="nonbattle",
              effect=ScheduleNextSpellBonus(mamodo="ハイド", base_zero=True))
reg.activated("Ex-011", mode="discard", timing="nonbattle",
              effect=ScheduleNextSpellBonus(mamodo="ティオ", base_zero=True))
reg.activated("Ex-012", mode="discard", timing="nonbattle",
              effect=ScheduleNextSpellBonus(mamodo="フェイン", base_zero=True))

reg.activated("Ex-033", mode="discard", timing="nonbattle", effect=Choose(
    EffectOptions((("gain", "gain_mp_3", None), ("reduce", "reduce_opponent_mp_3", EffectUsable("reduce_mp")))),
    bind="mode", prompt="pick_effect",
    then=When(
        Bound("mode", "gain"),
        then=GainMp(amount=3),
        otherwise=ReduceOpponentMp(amount=3),
    ),
))

# Ex-034:ジャマー;對手使用事件卡後,還原並令對手追加 3 重新解決(付不起時無效、MP 變 0)
reg.jammer("Ex-034", on="event", discard_self=True, redo_cost=3)

reg.activated("Ex-035", mode="discard", timing="nonbattle",
              effect=ScheduleNextSpellBonus(mamodo="ブラゴ", base_delta=-5))

reg.static_total_power("Ex-036", value=TotalPowerWhenBattlingWith(name="ウォンレイ", amount=2000))
reg.action_discard("Ex-036", "partner")

# Ex-037:選定的事件卡在翻開的頁上時照原本的費用使用;魔書中沒有事件卡時沒有效果
reg.activated("Ex-037", mode="discard", timing="nonbattle", effect=When(
    HasOptions(OwnBookEvents()),
    then=Choose(
        OwnBookEvents(), bind="page", prompt="pick_event_in_own_book",
        then=ScheduleEventFromChosenPage(cost_delta=1),
    ),
))

# 比照 P-042:下一場以ガッシュ・ベル的戰術或魔物效果攻擊的戰鬥中,對手不能用搭檔效果與事件卡
reg.activated("Ex-059", mode="discard", timing="nonbattle", own_turn=True,
              effect=ScheduleBattleLock(mamodo="ガッシュ・ベル", flags=(NO_PARTNER_EFFECTS, NO_EVENTS)))
reg.outside_page_lock("Ex-060")
# 「このターン中に１回、自分がこのターン中すでに使った『ダニー』の『魔物の効果』1つを、コスト0で」:用過的效果再用 1 次
reg.activated("Ex-061", mode="discard", timing="nonbattle", effect=ScheduleReuseAbility(family="ダニー"))

# 「好きなページ」含最後一頁;卡名完全相符
reg.activated("Ex-083", mode="discard", timing="nonbattle",
              effect=ScheduleSpellFromAnyPage(spells=("シュドルク", "ゴウ・シュドルク")))
# 擲硬幣子階段中不提供對手的重擲(含 M-019)與改成正面;E-011「投げなおす」不擋
reg.block_opponent_coin_change("Ex-084")
reg.activated("Ex-085", mode="discard", timing="nonbattle", condition=turned_by_opponent_this_turn,
              effect=TurnPagesForward(leaves=2, target="opponent"))
