"""魔物卡(M-xxx)的效果登記。依卡號排序,排版規則見 `cards/__init__.py`。"""

from ...state import (
    ATTACK_ONCE, NO_EVENTS,
    DUR_BATTLE, DUR_GAME, DUR_TURN, MAMODO_EFFECTS_LOCKED, NO_MAMODO_EFFECTS, NO_PARTNER_EFFECTS, NO_PROTECT_SLOT,
    NO_SPELLS, NO_STONE_TABLET_EFFECTS, PARTNER_NO_DISCARD,
)
from .. import registry as reg
from ..tree import (
    own_three_stone_tablets, DiscardPickedPartnersForMp, OwnFieldHasNames, OwnPartnersToDiscard, PartnerDiscardedThisTurn,
    PetrifyChosenOpponentMamodo, RememberPickedPartner, RepeatWhile,
    GrantStoneTabletsAttack,
    AdjustAttrSpellDamageThisBattle, ProtectorsOfSelfDiscardedThisTurn, ScheduleNoProtectOwnSpellNextBattle,
    SelfAttackedInPreviousOwnTurn, UsedNonCommandSpellThisTurn,
    SetBothMp, TurnPagesBack, ReplaceMpGainRecipient, OwnDiscardMamodoNamed, ScheduleEndPhaseTree,
    SlotsForDiscardPartner, PlayablePartnerInDiscard, AttachPartnerFromDiscard, DeployMamodoFromDiscard,
    OwnAttackOngoing, OwnBookDamageAtLeast, RefundAttackCost, own_mp_reduced_by_opponent, OpponentTurnedOwnBookBack,
    DamageOpponentBook, RestrictBothPlayers,
    AddPowerToOpponentSide, DamageOpponentMamodoWithPowerZero, OpponentDiscardableFieldCards,
    OpponentFieldCardsAtLeast, DiscardChosenFieldCard,
    DeployableAfterDiscard, DeployableMamodoInOwnBook, DiscardChosenMamodo, OpponentBookAtLastPage,
    OwnMamodoToDiscardKeepingField, PlayMamodoFromBook, can_discard_or_deploy,
    AdjustDefenseDamage, AttackWithOwnBookDamageSpell, EffectOptions, HealSlot, InjureChosenOpponentMamodo,
    MakeNextAttackUndefendable, OpponentHealthyMamodo, OpponentIsAttacking, OrSkip, OwnInjuredMamodo,
    RedirectAttackTo, ScheduleEndPhaseDiscardAllPartners, ScheduleOnAttack,
    AddOwnDamageBonus, AddPower, Coin, HeadsAtLeast, NamedMamodoPowerBonus, NamedSpellPowerBonus,
    NextStartPhase, Standby, StealOpponentMp, AddSelfPowerWhenAttacking, All, AlwaysImmune,
    OpponentMamodo, OpponentOpenPageCards, ScheduleDetachSelf, ScheduleUndefendableAtTotal,
    SetSelfPowerToChosenThisTurn,
    CanUseSpellCardNamed, CanUseSpellsOfMamodo, RestrictOpponent,
    AttachablePartnerPagesInOwnBook, LockChosenOpponentMamodo, SelfHasPartnerNamed, SlotsForBookPartner,
    LockOpponentFieldCards, ScheduleBattleLock,
    EndThisBattlePhase, ScheduleAnyPageUse, TurnOpponentPagesTurnedByOpponent, turned_by_opponent_this_turn,
    AttachOpponentPartnerToSelf, OpponentDiscardedPartner,
    AttachPartnerFromBookPage, AwaitBookReviewEnd, Bound, CanUseSpellNamed, CanUseSpellsWithAttr,
    Choose, DetachedFromSelf, DiscardChosenOpponentMamodo, DiscardChosenPartner,
    DiscardedCardsToReturn, DiscardFromOpponentBook, GainMp, HasOptions, ImmuneToAttackDamage,
    ImmuneToSpellDamageAtMost, IncreaseSelfDamage, NegateAttack, OpponentAttackDamageIs,
    OpponentBookCards, OpponentInjuredMamodo, OpponentMpAtLeast, OpponentOpenPagesLackDefenseSpell,
    OpponentPartneredMamodo, OwnBookAtLastPage, OwnBookPartnerNamed, OwnEarlierPages,
    OwnEmptyBookPages, OwnMamodo, OwnMamodoAtLeast, OwnMamodoPowerBonus, OwnMpAtMost, OwnOpenPages,
    OpponentJustGainedMp, GainMpAsOpponentJustGained, OwnOtherMamodo, OwnSideInBattle, PeekOpponentOpenPages, PreventDamageToSelf, ProtectAnyway,
    ReduceOpponentMp, Ref, RestrictOpponent, ScheduleFreeSpell, ReturnDiscardToBook, RevealOpponentBook, ScheduleNextSpellBonus,
    ScheduleSkipEndFlip, ScheduleSpellFromNextSpreads, SelfHasNoPartner, SelfHasPartner,
    IgnoreSpellBlock, SelfInjured, SelfPowerBonus, Sequence, SpellUsesPerTurnWhileCopies,
    SwapBookPages, TurnPagesForward, When,
)

# activated 的 mode / mp_cost / timing / own_turn / per_game / condition 由引擎檢查,effect 只描述效果本身。

reg.activated("M-001", mode="mp", mp_cost=1, timing="battle", condition=OwnSideInBattle("attack"),
              effect=AddPower(amount=1000, duration=DUR_BATTLE, target=Ref("self_slot")))

reg.start_phase("M-002", effect=When(
    OwnMpAtMost(2),
    then=GainMp(amount=1),
))

reg.static_power("M-003", value=SelfPowerBonus(amount=1000, when=SelfInjured()))
reg.static_power("M-004", value=SelfPowerBonus(amount=1000, when=SelfHasPartner()))

reg.activated("M-005", mode="mp", mp_cost=2, timing="battle",
              effect=IncreaseSelfDamage(amount=1, duration=DUR_BATTLE))

reg.on_play("M-006", effect=RestrictOpponent(flag=NO_SPELLS, duration=DUR_TURN))
reg.on_play("M-007", effect=TurnPagesForward(leaves=1, target="opponent"))
reg.stack_on("M-007", family="ゴフレ")   # 「自分の『ゴフレ』に重ねる」:依名稱

reg.activated("M-008", mode="declare", timing="nonbattle",
              effect=ScheduleNextSpellBonus(mamodo="スギナ", power_delta=-1000, cost_delta=-1, optional=True))

reg.on_discard("M-009", effect=GainMp(amount=4))

reg.stack_on("M-010", family="コルル")   # 「自分の『コルル』に重ねる」:依名稱(M-064、M-096 也可以)
reg.activated("M-010", mode="mp", mp_cost=1, timing="battle", condition=OwnSideInBattle("defense"),
              effect=AddPower(amount=1000, duration=DUR_BATTLE, target=Ref("self_slot")))

# 對手魔書有沒有魔物是檢視後才知道的資訊,不當使用條件;沒有時檢視後不棄
reg.activated("M-011", mode="declare", timing="nonbattle", per_game=True, effect=Sequence(steps=(
    RevealOpponentBook(),
    When(
        HasOptions(OpponentBookCards("mamodo")),
        then=Choose(
            OpponentBookCards("mamodo"), bind="page", prompt="pick_opponent_book_card", auto_single=False,
            then=DiscardFromOpponentBook(),
        ),
        otherwise=AwaitBookReviewEnd(),
    ),
)))

# M-012 的「重擲自己擲的硬幣」在擲硬幣子階段中詢問,不由玩家主動宣告
reg.coin_reflip("M-012", coins="self")

reg.activated("M-013", mode="mp", mp_cost=2, timing="battle", condition=SelfInjured(),
              effect=PreventDamageToSelf(duration=DUR_BATTLE))

reg.static_power("M-014", value=OwnMamodoPowerBonus(amount=1000, when=OwnMamodoAtLeast(2)))

reg.activated("M-015", mode="mp", mp_cost=5, timing="battle",
              effect=PreventDamageToSelf(duration=DUR_BATTLE))

reg.activated("M-016", mode="declare", timing="nonbattle", per_game=True,
              condition=All(HasOptions(OwnOpenPages()), HasOptions(OwnEarlierPages())), effect=Choose(
    OwnOpenPages(), bind="open", prompt="pick_own_open_page",
    then=Choose(
        OwnEarlierPages(), bind="earlier", prompt="pick_own_earlier_page",
        then=SwapBookPages(),
    ),
))

reg.activated("M-017", mode="mp", mp_cost=2, timing="battle", condition=OwnSideInBattle("attack"),
              effect=AddPower(amount=2000, duration=DUR_BATTLE, target=Ref("self_slot")))

reg.activated("M-018", mode="mp", mp_cost=1, timing="nonbattle", own_turn=True, effect=Sequence(steps=(
    PeekOpponentOpenPages(),
    When(OpponentOpenPagesLackDefenseSpell(), then=GainMp(amount=2)),
)))

# M-019 的「令對手重擲」在擲硬幣子階段中詢問,不由玩家主動宣告
reg.coin_reflip("M-019", coins="opponent")

reg.activated("M-020", mode="mp", mp_cost=1, timing="nonbattle",
              condition=All(SelfHasNoPartner(), HasOptions(OwnBookPartnerNamed("大海恵"))), effect=Choose(
    OwnBookPartnerNamed("大海恵"), bind="page", prompt="pick_partner_in_own_book",
    then=AttachPartnerFromBookPage(slot=Ref("self_slot")),
))

reg.activated("M-021", mode="mp", mp_cost=1, timing="nonbattle",
              condition=All(SelfHasNoPartner(), HasOptions(OwnBookPartnerNamed("窪塚泳太"))), effect=Choose(
    OwnBookPartnerNamed("窪塚泳太"), bind="page", prompt="pick_partner_in_own_book",
    then=AttachPartnerFromBookPage(slot=Ref("self_slot")),
))

reg.activated("M-022", mode="mp", mp_cost=5, timing="nonbattle",
              condition=HasOptions(OpponentPartneredMamodo(discard=True)), effect=Choose(
    OpponentPartneredMamodo(discard=True), bind="choice", prompt="pick_opponent_partner",
    then=DiscardChosenPartner(),
))

reg.spell_compat("M-023", check=CanUseSpellsWithAttr("木"))
reg.max_copies("M-024", 2)
reg.spell_use_limit("M-024",
                    value=SpellUsesPerTurnWhileCopies(spell="ビライツ", uses=2, number="M-024", copies=2))

reg.on_play("M-025", effect=Sequence(steps=(
    Choose(
        DiscardedCardsToReturn(numbers=("M-024", "M-025")), bind="card", prompt="pick_card_in_own_discard",
        then=When(
            Bound("card", None),
            otherwise=Choose(
                OwnEmptyBookPages(), bind="page", prompt="pick_own_empty_page",
                then=ReturnDiscardToBook(),
            ),
        ),
    ),
    GainMp(amount=2),
)))

# M-026 為ジャマー:不能主動宣告,對手用完魔物的啟動效果後由引擎詢問是否支付 2MP 使其無效
reg.jammer("M-026", mp_cost=2)

reg.stack_on("M-027", base=("M-028",), spell_only=True, detach_keep_under=True)
reg.mamodo_attack("M-027", mp_cost=1, power=5000, damage=2)

reg.trigger("M-028", "stack_detached", when=DetachedFromSelf("M-027"),
            effect=TurnPagesForward(leaves=2, target="opponent"))

reg.rule_spell_compat("M-029", check=CanUseSpellNamed(mamodo="ガッシュ・ベル", name="ザケル"))
reg.activated("M-029", mode="mp", mp_cost=7, timing="nonbattle",
              condition=HasOptions(OpponentInjuredMamodo()), effect=Choose(
    OpponentInjuredMamodo(), bind="choice", prompt="pick_opponent_injured_mamodo",
    then=DiscardChosenOpponentMamodo(),
))

reg.activated("M-030", mode="declare", timing="nonbattle", per_game=True, condition=OwnBookAtLastPage(),
              effect=ScheduleSkipEndFlip())

reg.damage_immunity("M-031", check=ImmuneToSpellDamageAtMost(total=6000))

# ---------------------------------------------------------------- 第三彈

# M-032 為ジャマー:對手用完事件卡後由引擎詢問是否棄掉自己使其無效
reg.jammer("M-032", discard_self=True, on="event")
reg.activated("M-033", mode="discard", timing="nonbattle", effect=AddOwnDamageBonus(amount=1))
# M-034 的「改成正面」在擲硬幣子階段中詢問,不由玩家主動宣告
reg.coin_set_heads("M-034")
reg.activated("M-035", mode="mp", mp_cost=1, timing="nonbattle", condition=HasOptions(OpponentMamodo()),
              effect=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=SetSelfPowerToChosenThisTurn(),
))

reg.spell_compat("M-036", check=CanUseSpellsWithAttr("氷"))
reg.activated("M-037", mode="mp", mp_cost=2, timing="nonbattle",
              effect=ScheduleSpellFromNextSpreads(mamodo="エシュロス", spreads=2))
reg.ignore_spell_block("M-038")
reg.mamodo_attack("M-039", mp_cost=1, power=6500, damage=1)
reg.mamodo_defense("M-039", mp_cost=1, power=6500)
reg.opponent_event_cost("M-040", 1)
reg.activated("M-041", mode="mp", mp_cost=2, timing="nonbattle",
              condition=All(SelfHasNoPartner(), HasOptions(OwnBookPartnerNamed("ヒゲ"))), effect=Choose(
    OwnBookPartnerNamed("ヒゲ"), bind="page", prompt="pick_partner_in_own_book",
    then=AttachPartnerFromBookPage(slot=Ref("self_slot")),
))

reg.activated("M-042", mode="mp", mp_cost=1, timing="nonbattle", effect=ProtectAnyway(target=Ref("self_slot")))
reg.activated("M-043", mode="mp", mp_cost=1, timing="battle", condition=OpponentAttackDamageIs(1),
              effect=NegateAttack())
reg.activated("M-044", mode="declare", timing="nonbattle", condition=OpponentMpAtLeast(8),
              effect=Sequence(steps=(ReduceOpponentMp(amount=3), GainMp(amount=3))))
# 對手翻開頁沒有搭檔卡時只檢視
reg.activated("M-045", mode="mp", mp_cost=1, timing="nonbattle", own_turn=True, effect=Sequence(steps=(
    PeekOpponentOpenPages(),
    Choose(
        OpponentOpenPageCards(card_type="partner"), bind="page", prompt="pick_opponent_book_card",
        then=DiscardFromOpponentBook(),
    ),
)))

reg.stack_on("M-046", family="ウマゴン", spell_only=True)
reg.action_discard("M-046", "top")
reg.mamodo_attack("M-046", mp_cost=1, power=7000, damage=2)
reg.stack_on("M-047", family="ガッシュ・ベル")
reg.treated_as("M-047", "ガッシュ・ベル")
reg.rule_on_play("M-047", effect=ScheduleDetachSelf())
reg.schedules_own_discard("M-047")
reg.damage_immunity("M-047", check=AlwaysImmune())
reg.activated("M-048", mode="declare", timing="nonbattle", effect=ScheduleUndefendableAtTotal(min_total=10000))
reg.partner_discard_guard("M-049")
reg.activated("M-050", mode="declare", timing="nonbattle", condition=HasOptions(OwnOtherMamodo()), effect=Choose(
    OwnOtherMamodo(), bind="slot", prompt="pick_own_mamodo",
    then=AddPower(amount=2000, duration=DUR_TURN),
))

reg.damage_immunity("M-051", check=AlwaysImmune())
reg.cannot_protect("M-051")
reg.activated("M-052", mode="mp", mp_cost=1, timing="nonbattle", effect=Sequence(steps=(
    AddSelfPowerWhenAttacking(amount=1000, duration=DUR_TURN),
    IncreaseSelfDamage(amount=1, duration=DUR_TURN),
)))
reg.damage_immunity("M-053", check=ImmuneToAttackDamage(1))

# 「このターン中の次のバトルで、自分がこの魔物の術で攻撃」:對手回合的下一場戰鬥是對手攻擊,限自己的回合(同 P-001)
reg.activated("M-054", mode="mp", mp_cost=1, timing="nonbattle", own_turn=True, effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=MakeNextAttackUndefendable(own_slot=True),
))

# M-055:攻擊時(防禦宣告前)詢問是否使用;對手沒有魔物時不詢問。正面改傷害攻擊方選的魔物,反面戰術無效
reg.activated("M-055", mode="mp", mp_cost=1, timing="nonbattle", own_turn=True, effect=ScheduleOnAttack())
reg.on_attack("M-055", when=AttackWithOwnBookDamageSpell(), effect=Choose(
    OrSkip(EffectOptions((("use", "coin_redirect_damage", None),))), bind="use", prompt="pick_effect",
    then=When(
        Bound("use", "use"),
        then=Coin(
            count=1, on=HeadsAtLeast(1),
            then=Choose(OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo", then=RedirectAttackTo()),
            otherwise=NegateAttack(),
        ),
    ),
))

reg.activated("M-056", mode="mp", mp_cost=1, timing="nonbattle", own_turn=True, effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=GainMp(amount=3),
))

# M-057:在對手攻擊的戰鬥中使用,不要求這隻魔物在戰鬥中(同 M-043)
reg.activated("M-057", mode="mp", mp_cost=2, timing="battle", condition=OpponentIsAttacking(), effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=NegateAttack(),
))

# M-058:「自分は、この魔物の術を使えない」是卡片規則;借來的搭檔離場時回到對手的捨て札(engine.discard_attached_partner)
reg.no_own_spells("M-058")
reg.activated("M-058", mode="mp", mp_cost=3, timing="nonbattle",
              condition=All(SelfHasNoPartner(), HasOptions(OpponentDiscardedPartner())), effect=Choose(
    OpponentDiscardedPartner(), bind="choice", prompt="pick_partner_in_discard",
    then=AttachOpponentPartnerToSelf(),
))

# M-059:負傷不是傷害(不能保護、不看不受傷害)
reg.activated("M-059", mode="discard", timing="nonbattle", condition=HasOptions(OpponentHealthyMamodo()),
              effect=Choose(
    OpponentHealthyMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=InjureChosenOpponentMamodo(),
))

reg.activated("M-060", mode="discard", timing="nonbattle", own_turn=True,
              effect=TurnPagesForward(leaves=1, target="opponent"))

# M-061:「このターンのエンドフェイズに」;對手受 M-049 / M-066 保護的搭檔不棄(自己的照棄)
reg.activated("M-061", mode="discard", timing="nonbattle", effect=ScheduleEndPhaseDiscardAllPartners())

# M-062「片方または両方を、この順で」:先選是否棄掉、再選是否放出,至少用一個;
# atwiki 卡頁 FAQ:棄掉後場上滿 3 隻不能放出,解決後場上必須有魔物(棄掉唯一的魔物後必須放出)
reg.activated("M-062", mode="mp", mp_cost=2, timing="nonbattle", own_turn=True, condition=can_discard_or_deploy,
              effect=Sequence(steps=(
    Choose(
        OwnMamodoToDiscardKeepingField(), bind="discard", prompt="pick_own_mamodo",
        then=When(
            Bound("discard", None),
            otherwise=DiscardChosenMamodo(target=Ref("discard")),
        ),
    ),
    Choose(
        DeployableAfterDiscard(), bind="page", prompt="pick_mamodo_in_own_book",
        then=When(
            Bound("page", None),
            otherwise=PlayMamodoFromBook(),
        ),
    ),
)))

# M-063:沒有寫「自分のターン」,不限回合
reg.activated("M-063", mode="declare", timing="nonbattle", condition=OpponentBookAtLastPage(),
              effect=TurnPagesForward(leaves=1, target="opponent"))

# M-064:棄掉自己為費用後選自己的魔物;「このゲーム中」= 該魔物離場前一直有效
reg.activated("M-064", mode="discard", timing="nonbattle", per_game=True, condition=HasOptions(OwnOtherMamodo()),
              effect=Choose(
    OwnMamodo(), bind="slot", prompt="pick_own_mamodo",
    then=AddPower(amount=2000, duration=DUR_GAME, target=Ref("slot")),
))

# M-065:ジャマー;對手的行動使自己的 MP 實際減少時詢問,擲硬幣正面才無效;每個這樣的行動 1 次,每回合不限次數
reg.jammer("M-065", on="mp_reduced", per_turn=None, coin=True)
reg.partner_discard_guard("M-066")

reg.activated("M-067", mode="discard", timing="nonbattle", effect=Standby(
    NextStartPhase(own=True), expires="own_start",
    then=GainMp(amount=4),
))

reg.mamodo_attack("M-068", mp_cost=1, power=6000, damage=1, per_turn=2)
reg.mamodo_attack("M-069", mp_cost=2, power=6000, damage=2)

# 比照 P-042:下一場以ガッシュ・ベル的戰術或魔物效果攻擊的戰鬥中,對手不能用魔物效果與搭檔效果
reg.activated("M-070", mode="declare", timing="nonbattle", own_turn=True,
              effect=ScheduleBattleLock(mamodo="ガッシュ・ベル", flags=(NO_MAMODO_EFFECTS, NO_PARTNER_EFFECTS)))
# 「自分がこの魔物で攻撃したバトルの魔力勝負で負けたとき」:防禦方較大或相同、攻擊被無效(規則頁「魔力勝負」)
reg.attack_lost_mp("M-071", 3)
# 「自分がコイン1個を投げるごとに」:重擲也算,改成正面不算;對手替我擲的不算
reg.coin_thrown_mp("M-072", 1)
# 「最後のページ以外の『ティオ』の術」:「X の術」依名稱判定;翻開頁照一般規則,從其他頁使用時才消耗、戰後棄掉(使用者決定)
reg.activated("M-073", mode="declare", timing="nonbattle", effect=ScheduleAnyPageUse(
    mamodo="ティオ", by_name=True, exclude_last=True, defense_only=True, discard_after_battle=True))
# 「ゴウ・シュドルク」を使わないと場に出せない(比照 M-046);《超回避》比照 M-049
reg.stack_on("M-074", family="ウマゴン", spell_only=True)
reg.action_discard("M-074", "top")
reg.partner_discard_guard("M-074")
# 「自分も相手は…その魔物を選ぶことができない」(卡頁解說:誤植,讀作「自分も相手も…この魔物を」);
# 自己用它的戰術後,下一回合它的魔物效果(含不能被選)不作用
reg.unselectable("M-075")
reg.lock_after_own_spell("M-075")
# 「相手が、相手のスタートフェイズに『ふやせるMPの数』は2まで」:翻頁與開始階段的效果合計
reg.start_phase_mp_cap("M-076", 2)
# 《命乞い》:干擾的詢問結束後結束這個戰鬥階段;「このターンのエンドフェイズ」不論誰的回合(使用者決定)
reg.activated("M-077", mode="declare", timing="nonbattle", per_game=True, effect=EndThisBattlePhase())
reg.partner_discard_guard("M-078")
# 「相手は、自分の魔本を見なければ使えない效果を使えない」:效果文含「相手の魔本(の今のページ)を見」的整張卡(使用者決定)
reg.book_hidden("M-079")
# 《乱入》:ジャマー,只在對手的戰鬥階段(干擾戰鬥中不能用);《バトル乱入》:戰鬥圖示,兩個效果分開計次
reg.jammer("M-080", discard_self=True, on="event", opponent_turn=True)
reg.activated("M-080", mode="discard", timing="battle", condition=OpponentIsAttacking(), effect=NegateAttack())
# 「ゾフィス」としてあつかう;《悪しき力》綁在選定的魔物(FAQ A1:同卡號的新魔物不受影響),只封「魔物の効果」
reg.treated_as("M-081", "ゾフィス")
reg.activated("M-081", mode="declare", timing="nonbattle", per_game=True, condition=HasOptions(OpponentMamodo()),
              effect=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=LockChosenOpponentMamodo(flag=MAMODO_EFFECTS_LOCKED, duration=DUR_GAME),
))
reg.activated("M-082", mode="mp", mp_cost=2, timing="nonbattle", condition=HasOptions(OpponentMamodo()), effect=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=LockChosenOpponentMamodo(flag=NO_PROTECT_SLOT),
))
# 「自分の魔本の好きなページから」:含未翻開的頁(比照 E-051 選頁、選裝備的魔物)
reg.stack_on("M-083", family="ニャルラト")
reg.activated("M-083", mode="mp", mp_cost=1, timing="nonbattle",
              condition=HasOptions(AttachablePartnerPagesInOwnBook(name="詞音")), effect=Choose(
    AttachablePartnerPagesInOwnBook(name="詞音"), bind="page", prompt="pick_partner_in_own_book",
    then=Choose(
        SlotsForBookPartner(page=Ref("page")), bind="slot", prompt="pick_mamodo_for_partner",
        then=AttachPartnerFromBookPage(page=Ref("page"), slot=Ref("slot")),
    ),
))
# 《怨怒霊!》:這回合被對手傷害以外的效果實際翻過的張數(game-engine「被對手的效果翻頁的紀錄」)
reg.activated("M-084", mode="declare", timing="nonbattle", condition=turned_by_opponent_this_turn,
              effect=TurnOpponentPagesTurnedByOpponent())

# 「相手は、捨て札のカードを、場や魔本にもどすことができない」:不論是誰的棄牌區(game-engine「不能放回棄牌區的卡」)
reg.block_discard_return("M-085")

# M-086「魔本をもどす効果を使えない」:整個效果不能使用(與 P-049「もどすことができない」不同),E-005 也算;雙方
reg.block_turn_back_effects("M-086")

# M-087「相手の場のカード」:疊放的魔物整疊算 1 張(使用者 2026-11-29)、搭檔與 MJ12 各 1 張、石版状態的魔物不數(搭檔照數);
# 選魔物時整疊連同搭檔棄掉,石版状態的魔物本身不能選(日本玩家回覆 + 使用者,2026-11-24)
reg.activated("M-087", mode="mp", mp_cost=2, timing="nonbattle", condition=OpponentFieldCardsAtLeast(6),
              effect=Choose(OpponentDiscardableFieldCards(), bind="choice", prompt="pick_field_card",
                            then=DiscardChosenFieldCard()))

# 「直前の自分のターンに、自分がこの魔物で攻撃をしていれば」:這隻(槽)開始過攻擊的戰鬥,戰術與魔物效果攻擊都算;
# 「防御で使うこの魔物の術」依名稱(同 PR-001),不限費用;「できる」→ 宣告防禦戰術時詢問
reg.activated("M-088", mode="declare", timing="nonbattle", condition=SelfAttackedInPreviousOwnTurn(),
              effect=ScheduleFreeSpell(max_cost=None, side="defense"))

# バトルフェイズ中、相手のMPがふえるとき:持有者擲硬幣,正面時改成持有者增加(替代先於 P-044 / M-102 等限制;
# 替代後算持有者自己的效果,P-020 會擋;對手的 M-089 再判斷,可來回替代)
reg.mp_gain_replacement("M-089", effect=Coin(count=1, then=ReplaceMpGainRecipient()))

# M-090:「ゾフィス」としてあつかう;ジャマー,擲幣正面才無效
reg.treated_as("M-090", "ゾフィス")
reg.jammer("M-090", mp_cost=2, on="event", coin=True)

# 「この魔物の術」照名稱判定(使用者確認):ゼオン的ザケル不算;防禦方的保護在那場戰鬥中禁止(同 S-060)
reg.rule_spell_compat("M-091", check=CanUseSpellNamed(mamodo="ゼオン", name="ザケル"))
reg.activated("M-091", mode="mp", mp_cost=2, timing="nonbattle", effect=ScheduleNoProtectOwnSpellNextBattle())

# このカードが捨て札になったとき(疊在下層時也算;受「使えない」時不排定)→ 本回合結束階段:
# 捨て札の「キャンチョメ」1枚まで(可選自己)放出後,「パルコ・フォルゴレ」1枚まで裝上(只列有可裝對象的;多隻時由持有者選)
FOLGORE = "パルコ・フォルゴレ"
reg.on_discard("M-092", effect=ScheduleEndPhaseTree())
reg.end_phase_tree("M-092", effect=Sequence(steps=(
    Choose(OrSkip(OwnDiscardMamodoNamed(name="キャンチョメ")), bind="card", prompt="pick_card_in_own_discard",
           then=When(Bound("card", None), otherwise=DeployMamodoFromDiscard())),
    Choose(OrSkip(PlayablePartnerInDiscard(name=FOLGORE)), bind="choice", prompt="pick_partner_in_discard",
           then=When(Bound("choice", None), otherwise=Choose(
               SlotsForDiscardPartner(), bind="slot", prompt="pick_mamodo_for_partner",
               then=AttachPartnerFromDiscard(spec=PlayablePartnerInDiscard(name=FOLGORE), slot=Ref("slot")),
           ))),
)))

# M-093:以實際開始的戰鬥計次,使用前已攻擊的也算;「攻撃」不是 E-045 的三種限制
reg.activated("M-093", mode="mp", mp_cost=1, timing="nonbattle",
              effect=RestrictOpponent(flag=ATTACK_ONCE, duration=DUR_TURN))
# 自己的效果使對手 MP 從 1 以上變 0(E-004 的歸 0、MJ-006 的鏡像減少也算)
reg.mp_zero_bonus("M-094", 2)
# 「次の効果の1つを使う」→ 再選「1ふやすか1へらす」;所選一方本場戰鬥的木屬性戰術(攻擊或反擊的傷害),不低於 0
reg.activated("M-095", mode="mp", mp_cost=1, timing="battle", effect=Choose(
    EffectOptions((("own", "wood_damage_own", None), ("opponent", "wood_damage_opponent", None))),
    bind="side", prompt="pick_effect",
    then=Choose(
        EffectOptions((("up", "damage_plus_one", None), ("down", "damage_minus_one", None))),
        bind="delta", prompt="pick_effect",
        then=AdjustAttrSpellDamageThisBattle(attr="木"),
    ),
))
# 「攻撃のコストとしてへらしていた自分のMPはもどってくる」:退費(同 E-052),含追加費用
reg.activated("M-096", mode="mp", mp_cost=1, timing="battle", condition=OwnAttackOngoing(),
              effect=Sequence(steps=(NegateAttack(), RefundAttackCost())))
reg.stack_on("M-097", family="コルル")
# 被棄掉時只棄這張、留下下層コルル(狀態與搭檔不變),再回翻自己魔書 1 張;回翻被擋時コルル照樣留下
reg.keep_under_on_discard("M-097", effect=TurnPagesBack(leaves=1))

reg.opponent_free_event_cost("M-098", 2)
# 「相手が相手の魔本をもどしたとき」:對手實際回翻對手自己的魔書時當下擲幣(同 P-041)
reg.trigger("M-099", "pages_turned", when=OpponentTurnedOwnBookBack(),
            effect=Coin(count=1, then=TurnPagesForward(leaves=3, target="opponent")))
# 同 P-051:要實際減少過;擲幣正面後才選對手魔物
reg.activated("M-100", mode="declare", timing="nonbattle", condition=own_mp_reduced_by_opponent, effect=Coin(
    count=1,
    then=Choose(OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo", then=DiscardChosenOpponentMamodo()),
))
# 「自分のMPが0のとき」:費用 1 以下(含其他調整後)的事件卡費用 0;MP 0 本來就付不起,不提供「不用」
reg.free_events_at_zero_mp("M-101", 1)

reg.stack_on("M-102", family="グリサ", spell_only=True)
# 雙方 MP 6 以上降為 5(對手的部分算「MPをへらす」,比照 Ex-048);在場時雙方 MP 不會因增加或退費超過 5,
# 已超過 5 時維持原值
reg.on_play("M-102", effect=SetBothMp(value=5, lower_only=True))
reg.mp_cap("M-102", 5)
M104_PARTNERS = ("高嶺清麿", "カフカ・サンビーム")
# M-103:W 魔物(ガッシュ・ベル＆キャンチョメ)。擲硬幣子階段中重擲自己或對手擲的 1 枚(M-012 + M-019),
# 兩種用法合計每回合 1 次;重擲對手的硬幣也算對手擲的(比照 M-019,使用者 2026-11-28)
reg.coin_reflip("M-103", coins="either")
# M-104:W 魔物(ガッシュ・ベル＆ウマゴン)。對手的「高嶺清麿」「カフカ・サンビーム」(名稱完全相符)由持有者選;
# M-049 保護的不是對象(比照 M-022);也是「ウマゴン」,受對手的 P-031 擋
reg.activated("M-104", mode="declare", timing="nonbattle",
              condition=HasOptions(OpponentPartneredMamodo(discard=True, names=M104_PARTNERS)), effect=Choose(
    OpponentPartneredMamodo(discard=True, names=M104_PARTNERS), bind="choice", prompt="pick_opponent_partner",
    then=DiscardChosenPartner(),
))
# M-105:W 魔物(ガッシュ・ベル＆ウォンレイ)。【ステイ】同 M-042 的保護與 M-038 範圍的戰術(兩個名稱)
reg.activated("M-105", mode="mp", mp_cost=1, timing="nonbattle", effect=Sequence(steps=(
    ProtectAnyway(target=Ref("self_slot")),
    IgnoreSpellBlock(target=Ref("self_slot")),
)))
# 「自分のバトルフェイズに」:自己的回合、不在戰鬥中;魔書在最後一頁;傷害可保護,受 P-053 擋
reg.activated("M-106", mode="mp", mp_cost=1, timing="nonbattle", own_turn=True, condition=OwnBookAtLastPage(),
              effect=DamageOpponentBook(amount=5))
# 雙方場上的搭檔不會被棄掉、雙方不能棄掉搭檔(含以棄掉搭檔為代價的效果);魔物入墓時搭檔照樣一起棄
reg.activated("M-107", mode="mp", mp_cost=1, timing="nonbattle",
              effect=RestrictBothPlayers(flag=PARTNER_NO_DISCARD, duration=DUR_TURN))

# M-110:以實際使用的費用判斷(增減後為 0 才不能用,官方 FAQ);帶干擾圖示的事件卡也算(使用者 2026-12-20)
reg.block_free_events("M-110")
reg.opponent_event_cost("M-111", 2, own_battle_phase=True)
# 使用時就選好魔物,下一回合「このカードが場にある→」也不能用(比照 S-074)
reg.activated("M-112", mode="mp", mp_cost=1, timing="nonbattle", condition=HasOptions(OpponentMamodo()),
              effect=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=Standby(
        NextStartPhase(), expires="next_start", restricts=("mamodo_effects",),
        then=LockChosenOpponentMamodo(flag=MAMODO_EFFECTS_LOCKED),
    ),
))
# 同 E-022,只限「ナゾナゾ博士」(名稱完全相符);沒有可放出的時不能使用
M113_PARTNER = PartnerDiscardedThisTurn(name="ナゾナゾ博士")
reg.activated("M-113", mode="mp", mp_cost=1, timing="nonbattle", condition=HasOptions(M113_PARTNER), effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=Choose(
        M113_PARTNER, bind="choice", prompt="pick_partner_in_discard",
        then=Choose(
            SlotsForDiscardPartner(), bind="slot", prompt="pick_mamodo_for_partner",
            then=AttachPartnerFromDiscard(spec=M113_PARTNER, slot=Ref("slot")),
        ),
    ),
))

# 「自分の石版魔物すべてを選ぶ。このターン中、その魔物は…を持つ」:之後放出的也有、沒有使用條件(比照 Ex-069);
# パティ本身不是石版魔物(FAQ Q1);兩次使用不疊加(Q2);與魔物本身的《格闘》是不同效果(Q3)
reg.activated("M-114", mode="declare", timing="nonbattle",
              effect=GrantStoneTabletsAttack(power=6000, damage=2, mp_cost=1, duration=DUR_TURN))

# M-115〜M-117、M-119、M-120:「自分の場の魔物が石版魔物3体のとき使える」(同 Ex-095,石版状態的不算)
for _number in ("M-115", "M-116", "M-117", "M-119", "M-120"):
    reg.in_play_when(_number, own_three_stone_tablets)
# 「〇〇効果を使えない」:含該類內容的效果整個不能使用,攻防戰術只有該部分不發生(使用者 2026-12-20)
reg.effect_lock("M-115", "reduce_mp")
reg.effect_lock("M-116", "turn_book")
reg.effect_lock("M-117", "turn_back")
# M-118「好きなだけ選び、捨て札にする」:逐張選完才一起棄掉,可以一張都不選;MP 依實際棄掉的張數
reg.activated("M-118", mode="declare", timing="nonbattle", condition=HasOptions(OwnPartnersToDiscard()),
              effect=Sequence(steps=(
    RepeatWhile(cond=HasOptions(OwnPartnersToDiscard()), body=Choose(
        OwnPartnersToDiscard(), bind="partner", prompt="pick_partners_to_discard", auto_single=False,
        then=RememberPickedPartner(),
    )),
    DiscardPickedPartnersForMp(per=3),
)))
reg.protect_anyway("M-119")
reg.block_deploy_from_book("M-120")
reg.activated("M-122", mode="discard", timing="nonbattle", own_turn=True, condition=HasOptions(OpponentMamodo()),
              effect=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo", then=PetrifyChosenOpponentMamodo(),
))
# M-126:「自分の魔物2体がいるとき場に出せる」是規則文字,以效果放出時也適用;石版状態的不算
reg.play_requires_mamodo("M-126", 2)
reg.mamodo_attack("M-126", mp_cost=1, power=7000, damage=2)
reg.mamodo_defense("M-126", mp_cost=1, power=7000)
# 「キャンチョメ＆ティオ」一隻就符合(官方 FAQ)
reg.start_phase("M-127", effect=When(OwnFieldHasNames(("キャンチョメ", "ティオ")), then=GainMp(amount=2)))
reg.activated("M-130", mode="mp", mp_cost=5, timing="nonbattle", own_turn=True,
              effect=TurnPagesForward(leaves=1, target="opponent"))

# W魔物(放出規則見 engine);「2枚までパートナーカードをつけられる」是規則文字;
# 《スター&アイドル》同 M-049,保護這隻魔物的全部搭檔(card-effects「指魔物身上搭檔的效果文」)
reg.max_partners("M-131", 2)
reg.partner_discard_guard("M-131")

reg.activated("Ex-002", mode="mp", mp_cost=2, timing="nonbattle", condition=HasOptions(OpponentMamodo()),
              effect=Choose(
    OpponentMamodo(), bind="slot", prompt="pick_opponent_mamodo",
    then=AddPower(amount=-2000, duration=DUR_TURN, target=Ref("slot"), side="opponent"),
))

# Ex-003:沒有寫「自分のターン」,不限回合;最後一頁除外,沒有可棄的卡時只檢視
reg.activated("Ex-003", mode="declare", timing="nonbattle", per_game=True, effect=Sequence(steps=(
    PeekOpponentOpenPages(),
    Choose(
        OpponentOpenPageCards(), bind="page", prompt="pick_opponent_book_card",
        then=DiscardFromOpponentBook(),
    ),
)))

# Ex-025「直後に使う」:對手的上一個行動以效果增加了 MP,且之後沒有其他行動
reg.activated("Ex-025", mode="declare", timing="any", condition=OpponentJustGainedMp(),
              effect=GainMpAsOpponentJustGained())

# Ex-026 的重擲在擲硬幣子階段中詢問,每次付 MP 1、每回合 2 次
reg.coin_reflip("Ex-026", coins="self", mp_cost=1, per_turn=2)

# Ex-027「そうしたなら」:實際減少的量才增加(對手 MP 0 或被 P-021 擋下時不增加)
reg.activated("Ex-027", mode="declare", timing="nonbattle", own_turn=True, effect=StealOpponentMp(amount=1))

# Ex-031:在對手以戰術攻擊的戰鬥中使用;魔物效果攻擊不適用
reg.activated("Ex-031", mode="mp", mp_cost=1, timing="battle", condition=OpponentIsAttacking(spell_only=True),
              effect=AdjustDefenseDamage(amount=-1))

# Ex-032:裝在這隻キッド(同 M-020 / M-021 / M-041)
reg.activated("Ex-032", mode="mp", mp_cost=2, timing="nonbattle",
              condition=All(SelfHasNoPartner(), HasOptions(OwnBookPartnerNamed("ナゾナゾ博士"))), effect=Choose(
    OwnBookPartnerNamed("ナゾナゾ博士"), bind="page", prompt="pick_partner_in_own_book",
    then=AttachPartnerFromBookPage(slot=Ref("self_slot")),
))

# 石版魔物の「魔物の効果」:依當下的最上層判斷,之後放出的也算;「このカードが場にある→」也擋
reg.activated("Ex-049", mode="mp", mp_cost=1, timing="nonbattle",
              effect=RestrictOpponent(flag=NO_STONE_TABLET_EFFECTS, duration=DUR_TURN))
# 「自分の魔本が最後のページのとき」:事件卡與搭檔效果(含「このカードが場にある→」),雙方的回合
reg.last_page_lock("Ex-051")
# 「この魔物に『リィエン』/『ゴルドー』がついていれば使える」
reg.mamodo_attack("Ex-052", mp_cost=1, power=7000, damage=1, condition=SelfHasPartnerNamed("リィエン"))
# 「このターン中に捨て札にしたカード」:對手本回合進棄牌區的卡,不分原因(使用者決定)
reg.block_discarded_names("Ex-053")
# 放出時選對手場上可被選擇的卡;只鎖當時的那些卡(之後疊上的新頂層卡不算,同 E-056),只在這回合的戰鬥階段
reg.on_play("Ex-054", effect=LockOpponentFieldCards(bind_top=True))
reg.mamodo_attack("Ex-055", mp_cost=1, power=6500, damage=2, condition=SelfHasPartnerNamed("ゴルドー"))

# 石版魔物:「このカードが場にある→」戰術相容(被「魔物の効果を使えない」擋下時不能使用)
reg.spell_compat("Ex-056", check=CanUseSpellsOfMamodo("マルス"))
reg.spell_compat("Ex-057", check=CanUseSpellsOfMamodo("エシュロス"))
reg.spell_compat("Ex-058", check=CanUseSpellCardNamed("ビライツ"))

# Ex-075「術以外による攻撃」:魔物效果攻擊(含賦予的)與場上卡的攻擊
reg.activated("Ex-075", mode="mp", mp_cost=1, timing="battle", condition=OpponentIsAttacking(non_spell=True),
              effect=NegateAttack())
# 「自分が合計3以上のダメージを受けて」:只算自己魔書實際受到的傷害
reg.activated("Ex-076", mode="declare", timing="nonbattle", condition=OwnBookDamageAtLeast(3),
              effect=DamageOpponentBook(amount=2))
# Ex-077:疊放與 1 個行動同 M-046;《金色のたてがみ》ジャマー,對手的行動使自己的 MP 實際減少後詢問,
# 支付 MP 1 使那個行動無效(判定範圍同 M-065;MP 以減少後判斷,atwiki 卡頁)
reg.stack_on("Ex-077", family="ウマゴン", spell_only=True)
reg.action_discard("Ex-077", "top")
reg.jammer("Ex-077", mp_cost=1, on="mp_reduced")
# 《見はり》「次の効果の両方を、この順で」:-1000 不指定特定魔物(之後放出的也算);傷害在使用時就解決(日本玩家回覆)
WATCH = Sequence(steps=(AddPowerToOpponentSide(amount=-1000), DamageOpponentMamodoWithPowerZero()))
reg.activated("Ex-078", mode="mp", mp_cost=1, timing="nonbattle", effect=WATCH)
reg.activated("Ex-079", mode="mp", mp_cost=1, timing="nonbattle", effect=WATCH)
reg.activated("Ex-080", mode="mp", mp_cost=1, timing="nonbattle", effect=WATCH)

reg.activated("Ex-081", mode="mp", mp_cost=3, timing="nonbattle",
              effect=RestrictBothPlayers(flag=NO_EVENTS, duration=DUR_TURN))

# 「このターンのエンドフェイズに」:雙方的回合都適用;宣告過指令以外的戰術(之後被無效也算)
reg.end_phase("Ex-082", when=UsedNonCommandSpellThisTurn(), effect=GainMp(amount=2), both_turns=True)

# 「この効果は、自分の場にこの魔物以外の魔物がいないとき使える」:雙方都不能選(含「すべてを選ぶ」,FAQ A1 / A2)
reg.unselectable("Ex-099", alone=True)

# PR-001「この魔物の術」依名稱(離場後換另一隻ガッシュ・ベル也適用);「コスト3まで」為實際費用,追加費用照付
reg.activated("PR-001", mode="declare", timing="nonbattle", per_game=True, effect=ScheduleFreeSpell(max_cost=3))
reg.activated("PR-002", mode="mp", mp_cost=3, timing="nonbattle",
              effect=AddPower(amount=2000, duration=DUR_TURN, target=Ref("self_slot")))

reg.static_power("PR-003", value=NamedMamodoPowerBonus(name="ガッシュ・ベル", amount=2000))

reg.static_spell_power("PR-004", value=NamedSpellPowerBonus(mamodo="ガッシュ・ベル", name="ザケル", amount=1000))

# PR-008:沒有負傷魔物時不能使用;正面時選 1 隻回復
reg.activated("PR-008", mode="mp", mp_cost=1, timing="nonbattle", condition=HasOptions(OwnInjuredMamodo()),
              effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=Choose(OwnInjuredMamodo(), bind="slot", prompt="pick_own_injured_mamodo", then=HealSlot(target=Ref("slot"))),
))

reg.end_phase("PR-011", when=OwnMpAtMost(1), effect=GainMp(amount=2))
# 「バトルフェイズに、ダメージ以外の効果で、魔本をめくることはできない」(FAQ:舊「メインフェイズ」讀作バトルフェイズ)
reg.block_effect_page_turn("PR-012")

# 期間沒寫,依卡頁解說為這回合(Inferred);保護的魔物沒有受到傷害(S-079)也入墓
reg.activated("PR-017", mode="mp", mp_cost=2, timing="nonbattle", condition=SelfHasPartnerNamed("シェリー"),
              effect=ProtectorsOfSelfDiscardedThisTurn())

# PR-015:W 魔物(ガッシュ・ベル＆ブラゴ)。攻擊時使用的這兩個名稱的戰術 −1,其他增減(含 P-056)算完後
# 不低於 2(「1以下にはならない」,atwiki 卡頁;使用者 2026-11-28)
reg.attack_spell_cost_down("PR-015", names=("ガッシュ・ベル", "ブラゴ"), amount=1, floor=2)

# PR-018:ジャマー;不付費,擲幣正面才無效;「このカードが場にある→」不是對象(同 M-026)
reg.jammer("PR-018", on="mamodo_effect", coin=True)
