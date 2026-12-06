"""戰術卡(S-xxx)的效果登記。依卡號排序,排版規則見 `cards/__init__.py`。"""

from ...state import (
    DUR_TURN, DUR_UNTIL_END_NEXT_TURN, DUR_UNTIL_END_OWN_NEXT_TURN, NO_DEFENSE, NO_EFFECTS_AND_SPELLS,
    DUR_BATTLE, NO_ATTACK, NO_DISCARD_COST_EFFECTS, NO_EVENTS, NO_MAMODO_EFFECTS, NO_PARTNER_EFFECTS, NO_SPELLS,
)
from .. import registry as reg
from ..tree import (
    AnyAttack, ScheduleOnOpponentAttack, SlotsForDiscardPartner,
    AttackIsMamodoEffect, CounterDamageAttackingMamodo,
    PetrifyRememberedOpponentMamodo, DamageByAttackTotalTiers, NamedSpellsCostZeroThisTurn, NegateOpponentAttacksUpTo,
    Recall, ReduceOwnMp, ZeroOpponentAttrSpellPowerInBattle,
    GuardBookAndNamedMamodo, LockOpponentMamodoPerHeads, OpponentMamodoCount, OpponentUsedAttrLastTurn,
    RestrictOwnNamedSpells, ScheduleAnyPageUse, ScheduleAttackSpellBoost, opponent_has_mamodo,
    OwnBookSpellsNamed, ScheduleSpellPageBoost, UsesWhileOwnFieldHas,
    AddSpellPowerPerHeads, AddSpellSelfBonus, CounterBookDamage, EndBattleWithoutCounter, TurnPagesForward, AddAttackSelfBonus, AddDefenseSelfBonus, AddPowerToAllOpponentMamodo,
    AdjustDefenseDamage, All, Always, AttachPartnerFromDiscard, AnyOf, AttackBookDamage, BattleRemembered, Bound, CanStackFromBook, CanStackFromBookNamed, Choose,
    Coin, DamageBonusIfAttackTotalAtLeast, DamageOpponentBookOutsideBattle, DamageOpponentBookAndAllMamodo, DisableProtection,
    DiscardChosenPartner, DiscardFromOpponentBook, DiscardOwnMamodoByNumber, EffectOptions,
    FinishAttackWithoutDamage, GainMpPerDamage, GrantFullImmune, GrantGuardImmune, HasOptions,
    HeadsAtLeast, HealOwnFamily, HealSlot, IncreaseThisSpellDamage, InjureOpponentMamodoInstead,
    LockChosenOpponentMamodo, MakeAttackUndefendable, MakeNextAttackUndefendable,
    MarkInjuredMamodoDiscarded, NegateAttack, NextStartPhase, AttackNotNegated,
    OpponentMamodo, OpponentOpenPageCards, OpponentOpenPagesLackSpell, OpponentPartneredMamodo,
    OrSkip, OwnBookCopiesNamed, OwnBookCopiesOf, PlayablePartnerInDiscard, ScheduleNextBattleStandby, OwnFieldHas, OwnInjuredMamodo, PeekOpponentOpenPages,
    PlayMamodoFromBook, ReduceOpponentMp, Ref, RememberInBattle, RememberOpponentMamodo,
    RestrictBothPlayers, RestrictOpponent, RobnosTransformMode, ScheduleAfterBattleAttrPower,
    ScheduleAfterBattleRestriction, ScheduleInjureInsteadNextWin, ScheduleSpellReuse, Sequence,
    SideIs, StackFromBookOnto, Standby, TurnOwnPagesOncePerTurn, UsedSpellPagesThisTurn, When,
    opponent_has_mamodo, DiscardRememberedPartner, IncreaseThisSpellDamagePerHeads, OpponentDidNotDefend,
    OwnDiscardMamodoCards, RememberDeclaredTarget, AsOpponent, AttackAttrIs, AttackDamageIs,
    DiscardRememberedPartners, OpponentDiscardablePartnerCount, OwnUsedSpellNamedLastTurn, RememberPartnersPerHeads,
    RestrictInBattle, ReturnableOwnMamodo, ReturnSlotToBook, StealOpponentMp, UserPowerExceedsOpponentsBy,
    DeployableMamodoInOwnBook, DeployMamodoFromBook, FamilyNoDamage, FamilyUnselectable, GrantFamilyFighting,
    LockUserSlot, ScheduleSpellFromNextSpreads,
    AddToBattleList, DiscardPicksRemain, DiscardRememberedOpponentCards, GrantFamilyAttack, OpponentNonMamodoCards,
    PartnerCardsInOpponentDiscard, ProtectAnyway, ProtectionCostsMp, RepeatWhile, UnhandledOpponentMamodo,
    AwaitBookReviewEnd, DamageCounts, DiscardAllOpponentPartners, FixedUses, GainMp, OpponentBookCards,
    RevealOpponentBook, by_choice,
    AttackDamageAtLeast,
    DamageOwnBookWithThisSpell, DamageOwnSlotInBattle, DiscardPartnersOfRemembered, DiscardRememberedMamodoThenUser,
    OwnMamodo, ProtectorsDiscardedThisBattle, ScheduleThunderBookFlip,
)

# S-022 セウシル / S-024 マ・セシルド / S-028 伏せろ!:防禦獲勝時將攻擊無效 = 防方獲勝本就使攻方
# 效果不解決,不需註冊(純資料驅動)。純香草戰術卡(攻/防獲勝→魔書傷害)同樣不需註冊:
# S-001 等第一彈香草戰術,以及第二彈 S-029 S-044 S-047 S-049 S-050 S-051 S-052 S-053 S-054 S-055。
# 第三彈的香草戰術:S-059 S-065 S-071 S-080 S-085 S-091 S-096 S-099 S-102 S-105;S-063 為防禦獲勝時無效(資料驅動)。
# 第 3 賽季的香草戰術:S-107 Ex-013 Ex-017 Ex-020 Ex-038〜Ex-042;Ex-018 / Ex-019 為防禦獲勝時無效(資料驅動)。

reg.spell_rider("S-003", counter=True)

reg.spell_rider("S-004", on_damage=Coin(
    count=1, on=HeadsAtLeast(1),
    then=RestrictOpponent(flag=NO_SPELLS, duration=DUR_UNTIL_END_NEXT_TURN),
))

reg.spell_rider("S-007", on_damage=RestrictOpponent(flag=NO_PARTNER_EFFECTS, duration=DUR_UNTIL_END_NEXT_TURN))
reg.spell_rider("S-009", on_damage=RestrictOpponent(flag=NO_SPELLS, duration=DUR_UNTIL_END_NEXT_TURN))
reg.spell_rider("S-011", on_damage=RestrictOpponent(flag=NO_SPELLS, duration=DUR_UNTIL_END_NEXT_TURN))

reg.spell_rider("S-014", on_damage=Coin(
    count=1, on=HeadsAtLeast(1),
    then=RestrictOpponent(flag=NO_SPELLS, duration=DUR_UNTIL_END_NEXT_TURN),
))

reg.spell_rider("S-016", on_declare=When(
    SideIs("defense"),
    then=AddDefenseSelfBonus(amount=1000),
))

reg.spell_rider("S-017", on_declare=When(
    SideIs("attack"),
    then=AddAttackSelfBonus(amount=2000),
))

reg.spell_rider("S-019", on_win=MakeNextAttackUndefendable(), no_book_damage=True)
reg.spell_rider("S-020", on_win=ReduceOpponentMp(amount=3), no_book_damage=True)

# 「このバトルの『効果の使用』の最後に、相手の攻撃を無効にする」:擲幣於宣告時,無效於雙方 pass 之後
reg.spell_rider("S-021", on_declare=When(
    SideIs("defense"),
    then=Coin(
        count=2, on=HeadsAtLeast(1),
        then=RememberInBattle(key="defense_coin_heads"),
    ),
), on_effects_end=When(
    BattleRemembered(key="defense_coin_heads"),
    then=NegateAttack(),
))

reg.spell_rider("S-025", on_declare=When(
    SideIs("defense"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=RememberInBattle(key="defense_coin_heads"),
    ),
), on_effects_end=When(
    BattleRemembered(key="defense_coin_heads"),
    then=NegateAttack(),
))

reg.spell_nonbattle("S-026", effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=MakeNextAttackUndefendable(),
))

reg.spell_rider("S-027", on_declare=When(
    SideIs("defense"),
    then=Coin(
        count=2, on=HeadsAtLeast(1),
        then=RememberInBattle(key="defense_coin_heads"),
    ),
), on_effects_end=When(
    BattleRemembered(key="defense_coin_heads"),
    then=AdjustDefenseDamage(amount=-1),
))

reg.spell_rider("S-030", counter=True)

reg.spell_rider("S-031", on_declare=When(
    SideIs("attack"),
    then=MarkInjuredMamodoDiscarded(),
))

reg.spell_rider("S-032", damage_cap=3)
reg.spell_rider("S-033", on_damage=AddPowerToAllOpponentMamodo(amount=-2000, duration=DUR_UNTIL_END_NEXT_TURN))
reg.spell_rider("S-034", damage_cap=4)

reg.spell_rider("S-035", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=2, on=HeadsAtLeast(2),
        then=DisableProtection(),
    ),
))

reg.spell_rider("S-036", on_declare=When(
    SideIs("attack"),
    then=RememberOpponentMamodo(),
), on_win=DamageOpponentBookAndAllMamodo(), on_win_owns_damage=True)

reg.spell_rider("S-037", on_damage=Coin(
    count=1, on=HeadsAtLeast(1),
    then=GrantFullImmune(),
))

reg.spell_rider("S-038", on_damage=GrantFullImmune())

reg.spell_rider("S-039", on_damage=Choose(
    OpponentPartneredMamodo(discard=True), bind="choice", prompt="pick_opponent_partner",
    then=DiscardChosenPartner(),
))

reg.spell_rider("S-040", on_declare=Coin(
    count=3, on=Always(),
    then=AddSpellPowerPerHeads(per_head=2000),
))

reg.spell_nonbattle("S-041", effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=GrantFullImmune(),
))

reg.spell_rider("S-042", damage_bonus=DamageBonusIfAttackTotalAtLeast(threshold=8000, bonus=2))

# 至少一種模式可完整執行才能使用(選得到對象);分裂比照效果文由玩家選剛好 2 張
reg.spell_nonbattle("S-043", when=HasOptions(RobnosTransformMode()), effect=Choose(
    RobnosTransformMode(), bind="mode", prompt="pick_transform_mode",
    then=Sequence(steps=(
        When(
            Bound("mode", "fuse"),
            then=Sequence(steps=(
                DiscardOwnMamodoByNumber(number="M-024", count=2),
                Choose(
                    OwnBookCopiesOf("M-025"), bind="page", prompt="pick_mamodo_in_own_book",
                    then=PlayMamodoFromBook(),
                ),
            )),
        ),
        When(
            Bound("mode", "split"),
            then=Sequence(steps=(
                DiscardOwnMamodoByNumber(number="M-025", count=1),
                Choose(
                    OwnBookCopiesOf("M-024"), bind="page", prompt="pick_mamodo_in_own_book",
                    then=PlayMamodoFromBook(),
                ),
                Choose(   # 第二張只剩一張也由玩家選(實體操作:選一張放出、再選一張放出)
                    OwnBookCopiesOf("M-024"), bind="page", prompt="pick_mamodo_in_own_book", auto_single=False,
                    then=PlayMamodoFromBook(),
                ),
            )),
        ),
    )),
))

reg.spell_rider("S-045", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=2, on=HeadsAtLeast(2),
        then=MakeAttackUndefendable(),
    ),
))

reg.spell_rider("S-046", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=MakeAttackUndefendable(),
    ),
))

# 場上有 M-028 且魔書有 M-027 才能使用(選得到對象)
reg.spell_nonbattle("S-048", when=All(OwnFieldHas("M-028"), HasOptions(OwnBookCopiesOf("M-027"))),
                    effect=Choose(
    OwnBookCopiesOf("M-027"), bind="page", prompt="pick_mamodo_in_own_book",
    then=StackFromBookOnto(base="M-028"),
))

reg.spell_rider("S-056", on_defense_damaged=GainMpPerDamage(per_point=2))

reg.spell_nonbattle("S-057", effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=ScheduleInjureInsteadNextWin(),
))

reg.spell_rider("S-058", injure_instead=True)

# ---------------------------------------------------------------- 第三彈

reg.spell_rider("S-060", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=DisableProtection(),
    ),
))

reg.spell_rider("S-061", counter=True, counter_damage_from_attack=True)

# 「魔力勝負の勝敗にかかわらず、このバトル後」:宣告時排定,本場戰鬥結束時生效(攻擊被無效時不生效)
reg.spell_rider("S-062", on_declare=When(
    SideIs("attack"),
    then=ScheduleAfterBattleAttrPower(attr="氷", amount=2000, duration=DUR_UNTIL_END_OWN_NEXT_TURN),
))

reg.spell_rider("S-064", injure_instead=True)
reg.spell_rider("S-066", counter=True)
reg.spell_rider("S-067", extra_cost=(2, 6, 2000, 1))

# 擲幣於宣告時(規則「宣言時にコインを投げます」);正面時本場戰鬥結束後才開始禁戰術
reg.spell_rider("S-068", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=ScheduleAfterBattleRestriction(flag=NO_SPELLS, duration=DUR_TURN, restricts=("spells",)),
    ),
))

reg.spell_rider("S-069", on_declare=When(
    SideIs("attack"),
    then=Sequence(steps=(
        MakeAttackUndefendable(),
        Coin(
            count=1, on=HeadsAtLeast(1),
            then=RememberInBattle(key="coin_heads"),
        ),
    )),
    otherwise=Coin(
        count=1, on=HeadsAtLeast(1),
        then=RememberInBattle(key="defense_coin_heads"),
    ),
), on_win=When(
    BattleRemembered(key="coin_heads"),
    then=AttackBookDamage(),
    otherwise=FinishAttackWithoutDamage(),
), on_win_owns_damage=True, on_effects_end=When(
    BattleRemembered(key="defense_coin_heads"),
    then=NegateAttack(),
))

# 「次の効果の1つを使う」:攻擊宣告時由攻擊方選擇魔書傷害或對手魔物傷害(選魔物時一併選哪一隻;
# 對手沒有魔物時只有魔書);獲勝時依宣告時的選擇結算。選擇時已明確選了對象,S-057 不改變
reg.spell_rider("S-070", on_declare=Choose(
    EffectOptions((("book", "damage_book", None), ("mamodo", "damage_mamodo", OpponentMamodo()))),
    bind="mode", prompt="pick_effect",
    then=Sequence(steps=(
        RememberInBattle(key="effect_mode", ref=Ref("mode")),
        When(
            Bound("mode", "mamodo"),
            then=Choose(
                OpponentMamodo(), bind="slot", prompt="pick_opponent_mamodo",
                then=RememberInBattle(key="injure_target", ref=Ref("slot")),
            ),
        ),
    )),
), on_win=When(
    BattleRemembered(key="effect_mode", value="book"),
    then=AttackBookDamage(),
    otherwise=InjureOpponentMamodoInstead(),
), on_win_owns_damage=True, chooses_damage_target=True)

# 「自分の『ダニー』を『健康状態』にする」:沒有負傷的ダニー也可使用(比照 E-040),只是沒有效果
reg.spell_nonbattle("S-072", effect=HealOwnFamily(family="ダニー"))
reg.spell_nonbattle("S-073", effect=RestrictOpponent(flag=NO_DEFENSE, duration=DUR_TURN))

# 待命至下回合開始階段、下回合中持續:使用時就選好對手的魔物(比照 E-001)
reg.spell_nonbattle("S-074", when=opponent_has_mamodo, effect=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=Standby(
        NextStartPhase(), expires="next_start", restricts=("spells", "mamodo_effects"),
        then=LockChosenOpponentMamodo(),
    ),
))

reg.spell_nonbattle("S-075",
                    effect=RestrictBothPlayers(flag=NO_EFFECTS_AND_SPELLS, duration=DUR_UNTIL_END_OWN_NEXT_TURN))

reg.spell_rider("S-076", on_declare=When(
    SideIs("attack"),
    then=MarkInjuredMamodoDiscarded(),
))

reg.spell_rider("S-077", on_declare=When(
    SideIs("attack"),
    then=MarkInjuredMamodoDiscarded(),
))

reg.spell_rider("S-078", on_damage=Sequence(steps=(
    PeekOpponentOpenPages(),
    When(
        HasOptions(OpponentOpenPageCards()),
        then=Choose(
            OpponentOpenPageCards(), bind="page", prompt="pick_opponent_book_card",
            then=DiscardFromOpponentBook(),
        ),
    ),
)))

reg.spell_rider("S-079", on_effects_end=GrantGuardImmune(mamodo="ウォンレイ"))

reg.spell_rider("S-081", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=DisableProtection(),
    ),
))

reg.spell_rider("S-082", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=IncreaseThisSpellDamage(amount=1),
    ),
))

reg.spell_rider("S-083", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=IncreaseThisSpellDamage(amount=2),
    ),
))

reg.spell_rider("S-084", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=MakeAttackUndefendable(),
    ),
))

# 「『ウマゴン(シュドルク形態)』1枚を選び」依卡名(M-046、Ex-077),由使用者選;
# 魔書中有可疊放到場上ウマゴン的才能使用(比照 S-048)
reg.spell_nonbattle("S-086", when=CanStackFromBookNamed("ウマゴン（シュドルク形態）"), effect=Choose(
    OwnBookCopiesNamed("ウマゴン（シュドルク形態）"), bind="page", prompt="pick_mamodo_in_own_book",
    then=StackFromBookOnto(),
))

reg.spell_rider("S-087", fixed_total={"attack": 8000, "defense": 11000})

# 擲出正面就生效,不詢問是否使用(比照 S-026,使用者確認);費用 0 在下一場戰鬥宣告戰術時自動套用
reg.spell_nonbattle("S-088", effect=Coin(
    count=2, on=HeadsAtLeast(2),
    then=ScheduleNextBattleStandby(kind="spell_base_cost_zero"),
))

# 擲出正面就生效(比照 S-026);對象在攻擊宣告時選,魔力勝負時取其當下的魔力
reg.spell_nonbattle("S-089", effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=ScheduleNextBattleStandby(kind="attack_power_from_mamodo"),
))

# 棄牌區有可放出的搭檔才能使用(選不到對象時不能使用);放出的搭檔回合結束時棄掉
reg.spell_nonbattle("S-090", when=HasOptions(PlayablePartnerInDiscard()), effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=Choose(
        PlayablePartnerInDiscard(), bind="choice", prompt="pick_partner_in_discard",
        # 可裝的魔物有多隻時由使用者選(比照 E-011,使用者 2026-11-28)
        then=Choose(
            SlotsForDiscardPartner(), bind="slot", prompt="pick_mamodo_for_partner",
            then=AttachPartnerFromDiscard(spec=PlayablePartnerInDiscard(), until_turn_end=True, slot=Ref("slot")),
        ),
    ),
))

reg.spell_rider("S-092", on_declare=When(
    SideIs("attack"),
    then=AddAttackSelfBonus(amount=2000),
))

reg.spell_nonbattle("S-093", effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=ReduceOpponentMp(amount=3),
))

reg.spell_nonbattle("S-094", effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=DamageOpponentBookOutsideBattle(),
))

# 宣告防禦時擲幣;正面時於「効果の使用」的最後(不論勝敗,防禦沒被無效)起本回合自己的キャンチョメ不受傷害
# (依家族,之後上場的キャンチョメ也算)
reg.spell_rider("S-095", on_declare=When(
    SideIs("defense"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=RememberInBattle(key="defense_coin_heads"),
    ),
), on_effects_end=When(
    BattleRemembered(key="defense_coin_heads"),
    then=FamilyNoDamage(family="キャンチョメ", duration=DUR_TURN),
))

reg.spell_rider("S-097", extra_cost=(2, 2, 4000, 0))

# 「片方または両方を、この順で」:依序詢問。有負傷魔物時先問是否回復,回復後再選要重用的戰術(可不使用);
# 不回復時直接選要重用的戰術(至少一個)。重用的對象在使用時選定(本回合已用過的戰術,S-098 自己除外)
reg.spell_nonbattle("S-098", when=AnyOf(HasOptions(OwnInjuredMamodo()), HasOptions(UsedSpellPagesThisTurn())),
                    effect=When(
    HasOptions(OwnInjuredMamodo()),
    then=When(
        HasOptions(UsedSpellPagesThisTurn()),
        then=Choose(
            OrSkip(EffectOptions((("heal", "heal_injured", OwnInjuredMamodo()),))),
            bind="first", prompt="pick_effect",
            then=When(
                Bound("first", "heal"),
                then=Sequence(steps=(
                    Choose(
                        OwnInjuredMamodo(), bind="slot", prompt="pick_own_injured_mamodo",
                        then=HealSlot(target=Ref("slot")),
                    ),
                    Choose(
                        OrSkip(UsedSpellPagesThisTurn()), bind="reuse_page", prompt="pick_used_spell",
                        then=When(
                            Bound("reuse_page", None),
                            otherwise=ScheduleSpellReuse(),
                        ),
                    ),
                )),
                otherwise=Choose(
                    UsedSpellPagesThisTurn(), bind="reuse_page", prompt="pick_used_spell",
                    then=ScheduleSpellReuse(),
                ),
            ),
        ),
        otherwise=Choose(
            OwnInjuredMamodo(), bind="slot", prompt="pick_own_injured_mamodo",
            then=HealSlot(target=Ref("slot")),
        ),
    ),
    otherwise=Choose(
        UsedSpellPagesThisTurn(), bind="reuse_page", prompt="pick_used_spell",
        then=ScheduleSpellReuse(),
    ),
))

reg.spell_rider("S-100", on_declare=When(
    SideIs("attack"),
    then=MakeAttackUndefendable(),
), damage_regardless=True)

reg.spell_rider("S-101", on_declare=When(
    SideIs("attack"),
    then=RememberOpponentMamodo(),
), on_win=DamageOpponentBookAndAllMamodo(), on_win_owns_damage=True)

reg.spell_rider("S-103", on_win=RestrictOpponent(flag="no_book_cards", duration=DUR_BATTLE))

# 「相手の魔本を見て」:攻擊成功時(造成傷害前)才檢視並判斷 +2(使用者確認;不在宣告時)
reg.spell_rider("S-104", on_win=Sequence(steps=(
    PeekOpponentOpenPages(),
    When(
        OpponentOpenPagesLackSpell(),
        then=IncreaseThisSpellDamage(amount=2),
    ),
)))

# 「そうしたなら」:攻擊在「効果の使用」中已被其他效果無效時,這張沒有使它無效,不翻魔書
reg.spell_rider("S-106", on_effects_end=When(
    AttackNotNegated(),
    then=Sequence(steps=(
        NegateAttack(),
        TurnOwnPagesOncePerTurn(leaves=1),
    )),
))

reg.spell_rider("S-108", on_declare=Coin(
    count=1, on=HeadsAtLeast(1),
    then=AddSpellSelfBonus(amount=2000),
))

# S-109:「魔力勝負で勝ったとき、コインを投げて」→ 獲勝時才擲幣(不在宣告時)
reg.spell_rider("S-109", counter=True, on_counter=Coin(
    count=1, on=HeadsAtLeast(1),
    then=CounterBookDamage(),
    otherwise=EndBattleWithoutCounter(),
))

reg.spell_rider("S-110", on_damage=RestrictOpponent(flag=NO_SPELLS, duration=DUR_TURN))

reg.spell_rider("S-111", on_declare=Coin(
    count=1, on=HeadsAtLeast(1),
    then=DisableProtection(),
))

reg.spell_rider("S-112", on_protected=TurnPagesForward(leaves=1, target="opponent"))

# 第 4 賽季第 1 批(season4-spells-basic)。香草戰術:S-119 S-122 S-123 S-124 S-126 S-127 S-138 Ex-062 Ex-066
# Ex-067;S-114 為防禦獲勝時無效(資料驅動)。

# 「自分の『ガッシュ・ベル』は、以下の『魔物の効果』を持つ」:期間中上場的也算,多張不疊加(atwiki FAQ);
# 《格闘》費用 0、合計魔力 10000 攻擊(魔書傷害 1)或防禦,每回合 1 次
reg.spell_nonbattle("S-113", effect=GrantFamilyFighting(family="ガッシュ・ベル", power=10000, damage=1,
                                                         duration=DUR_UNTIL_END_OWN_NEXT_TURN))

# 「次の効果の両方を、この順で使う」:攻擊宣告時擲幣、正面時選對手 1 隻魔物;獲勝時先結算魔書傷害,再處理選定魔物的傷害
# (魔物傷害不以魔書受到傷害為條件;S-057 只改變魔書傷害)
reg.spell_rider("S-115", on_declare=Sequence(steps=(
    RememberInBattle(key="declared_targets", value=()),
    Coin(
        count=1, on=HeadsAtLeast(1),
        then=Choose(
            OpponentMamodo(), bind="slot", prompt="pick_opponent_mamodo",
            then=RememberDeclaredTarget(ref=Ref("slot")),
        ),
    ),
)), on_win=DamageOpponentBookAndAllMamodo(book_first=True), on_win_owns_damage=True)

reg.spell_rider("S-116", on_win=RestrictOpponent(flag=NO_EFFECTS_AND_SPELLS, duration=DUR_UNTIL_END_NEXT_TURN))

# 「このバトル中、相手はイベントカードを使えない」:宣告時起(攻防都適用),這張戰術被無效時解除
reg.spell_rider("S-117", on_declare=RestrictInBattle(flag=NO_EVENTS, who="opponent"))

# 「次の効果の1つを使う」:比照 S-070,攻擊宣告時選擇魔書傷害或棄掉對手 1 張搭檔(一併選擇);獲勝時依選擇結算
reg.spell_rider("S-118", on_declare=Choose(
    EffectOptions((("book", "damage_book", None),
                   ("partner", "discard_opponent_partner", OpponentPartneredMamodo(discard=True)))),
    bind="mode", prompt="pick_effect",
    then=Sequence(steps=(
        RememberInBattle(key="effect_mode", ref=Ref("mode")),
        When(
            Bound("mode", "partner"),
            then=Choose(
                OpponentPartneredMamodo(discard=True), bind="choice", prompt="pick_opponent_partner",
                then=RememberInBattle(key="partner_target", ref=Ref("choice")),
            ),
        ),
    )),
), on_win=When(
    BattleRemembered(key="effect_mode", value="book"),
    then=AttackBookDamage(),
    otherwise=Sequence(steps=(
        DiscardRememberedPartner(key="partner_target"),
        FinishAttackWithoutDamage(),
    )),
), on_win_owns_damage=True, chooses_damage_target=True)

reg.spell_rider("S-120", on_declare=When(
    SideIs("defense"),
    then=Coin(
        count=2, on=HeadsAtLeast(1),
        then=RememberInBattle(key="defense_coin_heads"),
    ),
), on_effects_end=When(
    BattleRemembered(key="defense_coin_heads"),
    then=NegateAttack(),
))

# 自分の「バランシャ」はダメージを受けず、相手は「カードを選ぶ」とき選ぶことができない(期間中上場的也算;
# 「すべてを選ぶ」也排除)
reg.spell_nonbattle("S-121", effect=Sequence(steps=(
    FamilyNoDamage(family="バランシャ", duration=DUR_UNTIL_END_NEXT_TURN),
    FamilyUnselectable(family="バランシャ", duration=DUR_UNTIL_END_NEXT_TURN),
)))

# 對手每張可棄的搭檔依場上順序各擲 1 次(結果不受順序影響,不讓玩家選順序,比照 Ex-044);獲勝時棄掉正面的
reg.spell_rider("S-125", on_declare=When(
    HasOptions(OpponentPartneredMamodo(discard=True)),
    then=Coin(
        count=OpponentDiscardablePartnerCount(), on=Always(),
        then=RememberPartnersPerHeads(),
    ),
), on_win=DiscardRememberedPartners(), no_book_damage=True)

# 魔力勝負に勝ったとき無効(資料驅動);勝敗にかかわらず「雷」属性の攻撃を無効
reg.spell_rider("S-128", on_effects_end=When(
    AttackAttrIs(attr="雷"),
    then=NegateAttack(),
))

reg.spell_rider("S-129", on_declare=When(
    OwnUsedSpellNamedLastTurn(name="アシルド"),
    then=Sequence(steps=(
        AddSpellSelfBonus(amount=4000),
        IncreaseThisSpellDamage(amount=2),
    )),
))

# 防禦時「魔力勝負の勝敗にかかわらず、相手の攻撃のダメージを2へらす」;攻擊時是一般的魔書傷害
reg.spell_rider("S-130", on_effects_end=AdjustDefenseDamage(amount=-2))

# 「このバトル中、自分も相手も、パートナーの効果やイベントの効果を使えない」:宣告時起,被無效時解除
reg.spell_rider("S-131", on_declare=Sequence(steps=(
    RestrictInBattle(flag=NO_PARTNER_EFFECTS, who="both"),
    RestrictInBattle(flag=NO_EVENTS, who="both"),
)))

reg.spell_rider("S-132", on_win=When(
    OpponentDidNotDefend(),
    then=IncreaseThisSpellDamage(amount=1),
))

reg.spell_rider("S-133", on_damage=StealOpponentMp(amount=3))

reg.spell_rider("S-134", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=IncreaseThisSpellDamage(amount=1),
    ),
), fixed_total={"attack": 7000, "defense": 7000})

# 比照 S-086:「自分の魔本の好きなページから」重疊在ウマゴン上(頂層是其他型態也可以)
reg.spell_nonbattle("S-135", when=CanStackFromBook("M-074"), effect=Choose(
    OwnBookCopiesOf("M-074"), bind="page", prompt="pick_mamodo_in_own_book",
    then=StackFromBookOnto(),
))

# ●選んだ相手の魔物の「魔物の効果」や術を使えない ●この術を使うのに使った「ニャルラト」も使えない;
# 選不到對手的魔物時不能使用(比照 S-074)
reg.spell_nonbattle("S-136", when=opponent_has_mamodo, effect=Sequence(steps=(
    Choose(
        OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
        then=LockChosenOpponentMamodo(duration=DUR_UNTIL_END_OWN_NEXT_TURN),
    ),
    LockUserSlot(duration=DUR_UNTIL_END_OWN_NEXT_TURN),
)))

# 「この術のダメージは、コインを2回投げて、オモテの数×1になる」:傷害只在攻擊時有用,攻擊宣告時擲
reg.spell_rider("S-137", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=2, on=Always(),
        then=IncreaseThisSpellDamagePerHeads(per_head=1),
    ),
))

reg.spell_rider("S-139", on_effects_end=AdjustDefenseDamage(amount=-2))

# 「この術は、自分の場に『ノリトー・ハッサミー』がいなくても使える」;沒有可放出的時不能使用(比照 E-012)
reg.spell_no_user("S-140")
reg.spell_nonbattle("S-140", when=HasOptions(DeployableMamodoInOwnBook(name="ノリトー・ハッサミー")), effect=Choose(
    DeployableMamodoInOwnBook(name="ノリトー・ハッサミー"), bind="page", prompt="pick_mamodo_in_own_book",
    then=DeployMamodoFromBook(),
))

reg.spell_rider("S-141", on_damage=RestrictOpponent(flag=NO_SPELLS, duration=DUR_UNTIL_END_NEXT_TURN))

reg.spell_rider("S-142", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=IncreaseThisSpellDamage(amount=1),
    ),
))

# 「この術の魔力は、自分の捨て札の魔物カードの数×2000になる」:魔力勝負時依當下張數計算
reg.spell_rider("S-143", power_per_count=(OwnDiscardMamodoCards(), 2000))

reg.spell_nonbattle("S-144", effect=RestrictOpponent(flag=NO_DISCARD_COST_EFFECTS, duration=DUR_UNTIL_END_NEXT_TURN))

# 擲出正面就生效,不詢問是否使用(比照 S-026,使用者確認);「4枚後ろ」比照 M-037:翻開頁之後 4 個對頁
reg.spell_nonbattle("S-145", effect=Coin(
    count=1, on=HeadsAtLeast(1),
    then=ScheduleSpellFromNextSpreads(any_spell=True, spreads=4),
))

# 「この術を使う魔物の魔力が、相手のどの魔物の魔力より5000以上、上回っているとき使える」(對手沒有魔物時不能)、
# 「1ターンに1回だけ」;獲勝時對手選自己 1 隻魔物整疊放回魔書的空頁(對手選頁),搭檔進棄牌區,不造成傷害
reg.spell_rider("S-146", declare_condition=UserPowerExceedsOpponentsBy(gap=5000), once_per_turn=True, on_win=Sequence(steps=(
    AsOpponent(then=Choose(
        ReturnableOwnMamodo(), bind="slot", prompt="pick_own_mamodo",
        then=ReturnSlotToBook(),
    )),
    FinishAttackWithoutDamage(),
)), on_win_owns_damage=True)

# 相手の魔物1体を選び、「石版状態」にする:任何魔物;宣告時選對象,攻擊獲勝時生效(戰鬥戰術的預設),沒有魔書傷害
# ---------------------------------------------------------------- 第 5 賽季(第 1 批,season5-spells-basic)
# 香草戰術:S-151 S-156 S-161 S-178 Ex-087〜Ex-091;S-147 為防禦獲勝時無效(資料驅動)。

reg.spell_rider("S-148", on_damage=RestrictOpponent(flag=NO_SPELLS, duration=DUR_UNTIL_END_NEXT_TURN))

# 【カウンター】魔力勝負で勝ったとき、相手のMPを2へらす:取代反擊傷害
reg.spell_rider("S-149", counter=True, on_counter=Sequence(steps=(
    ReduceOpponentMp(amount=2),
    EndBattleWithoutCounter(),
)))

# 正面 1 次:魔力 +2000;正面 2 次:魔力 +2000、傷害 +1(不累加)
reg.spell_rider("S-150", on_declare=Coin(
    count=2, on=HeadsAtLeast(1),
    then=Sequence(steps=(
        AddSpellSelfBonus(amount=2000),
        When(
            HeadsAtLeast(2),
            then=IncreaseThisSpellDamage(amount=1),
        ),
    )),
))

reg.spell_rider("S-152", extra_cost=(1, 3, 2000, 0))

# 攻擊成功時(同 S-019)排定:次のターン中に、相手が攻撃するとき、相手はコインを投げる(擲幣者是對手);
# ウラなら、相手の攻撃は無効になり(費用不退)、相手の魔本を2枚めくる。每次攻擊都擲(使用者 2026-11-28)
reg.spell_rider("S-153", on_win=ScheduleOnOpponentAttack(), no_book_damage=True)
reg.on_attack("S-153", when=AnyAttack(), effect=Coin(
    count=1, flipper="opponent",
    otherwise=Sequence(steps=(NegateAttack(), TurnPagesForward(leaves=2, target="opponent"))),
))

# AD:魔力在防禦也有意義,攻防都擲
reg.spell_rider("S-154", on_declare=Coin(
    count=2, on=HeadsAtLeast(2),
    then=Sequence(steps=(
        AddSpellSelfBonus(amount=2000),
        IncreaseThisSpellDamage(amount=2),
    )),
))

# 「『かばうことができない』ときにも、自分の魔本や自分の『コルル』へのダメージを、自分の場の他の魔物で『かばう』」:
# 這場戰鬥中、「効果の使用」的最後起(勝敗にかかわらず);保護者限コルル以外的自己魔物
reg.spell_rider("S-155", on_effects_end=ProtectAnyway(duration=DUR_BATTLE, family="コルル"))

# 【カウンター】「相手が『魔物の効果』で攻撃していれば、相手が攻撃で使った魔物にダメージ」:取代魔書的反擊傷害;
# 戰術或場上卡(MJ-007)的攻擊時沒有反擊傷害。傷害照一般流程,可以被保護
reg.spell_rider("S-157", counter=True, on_counter=When(
    AttackIsMamodoEffect(),
    then=CounterDamageAttackingMamodo(),
    otherwise=EndBattleWithoutCounter(),
))

reg.spell_rider("S-158", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=MakeAttackUndefendable(),
    ),
))

reg.spell_rider("S-159", on_damage=NamedSpellsCostZeroThisTurn(names=("ゴウ・レドルク", "ガル・レドルク")))

reg.spell_rider("S-160", on_declare=Coin(
    count=3, on=Always(),
    then=Sequence(steps=(
        AddSpellPowerPerHeads(per_head=3000),
        IncreaseThisSpellDamagePerHeads(per_head=1),
    )),
))

reg.spell_rider("S-162", on_win=Sequence(steps=(
    PeekOpponentOpenPages(),
    When(
        OpponentOpenPagesLackSpell(),
        then=IncreaseThisSpellDamage(amount=2),
    ),
)))

reg.spell_rider("S-163", on_declare=When(
    SideIs("defense"),
    then=AddDefenseSelfBonus(amount=2000),
))

# 宣告防禦時擲 2 次;於「効果の使用」的最後:至少 1 次正面使攻擊無效,2 次反面自己 MP -1(防禦被無效時都不生效)
reg.spell_rider("S-164", on_declare=When(
    SideIs("defense"),
    then=Coin(
        count=2, on=HeadsAtLeast(1),
        then=RememberInBattle(key="defense_coin_heads"),
        otherwise=RememberInBattle(key="defense_two_tails"),
    ),
), on_effects_end=Sequence(steps=(
    When(
        BattleRemembered(key="defense_coin_heads"),
        then=NegateAttack(),
    ),
    When(
        BattleRemembered(key="defense_two_tails"),
        then=ReduceOwnMp(amount=1),
    ),
)))

# 「次の自分のターンのエンドフェイズまで、自分の『キッド』は、以下の『魔物の効果』を持つ」:攻擊專用,比照 S-113
reg.spell_nonbattle("S-165", effect=GrantFamilyAttack(family="キッド", power=6000, damage=2,
                                                      duration=DUR_UNTIL_END_OWN_NEXT_TURN))

# 「相手の魔物1体を選ぶ。コインを投げてオモテなら、その魔物にダメージ。これを相手の魔物すべてについておこなう」:
# 攻擊宣告時由攻擊方逐隻選、各擲 1 次;選不到對手魔物時不能宣告
reg.spell_rider("S-166", on_declare=Sequence(steps=(
    RememberInBattle(key="declared_targets", value=()),
    RepeatWhile(
        cond=HasOptions(UnhandledOpponentMamodo()),
        body=Choose(
            UnhandledOpponentMamodo(), bind="slot", prompt="pick_opponent_mamodo",
            then=Sequence(steps=(
                AddToBattleList(key="handled_targets"),
                Coin(
                    count=1, on=HeadsAtLeast(1),
                    then=AddToBattleList(key="declared_targets"),
                ),
            )),
        ),
    ),
)), on_win=DamageOpponentBookAndAllMamodo(), on_win_owns_damage=True, targets_opponent_mamodo=True)

# 「コインを3回投げる。オモテの数×1枚まで、相手の魔物以外のカードを選び、捨て札にする」:擲幣後才選(卡頁),可少選
reg.spell_rider("S-167", on_declare=Coin(
    count=3, on=Always(),
    then=RepeatWhile(
        cond=DiscardPicksRemain(),
        body=Choose(
            OrSkip(OpponentNonMamodoCards()), bind="pick", prompt="pick_opponent_non_mamodo_card",
            then=AddToBattleList(key="discard_targets", ref=Ref("pick")),
        ),
    ),
), on_win=DiscardRememberedOpponentCards(), no_book_damage=True)

# 「次の効果の両方を、この順で使う。●相手の魔本にダメージ。●(S-166 と同じ)」:宣告時逐隻擲幣,
# 獲勝時先結算魔書傷害,再結算魔物傷害
reg.spell_rider("S-168", on_declare=Sequence(steps=(
    RememberInBattle(key="declared_targets", value=()),
    RepeatWhile(
        cond=HasOptions(UnhandledOpponentMamodo()),
        body=Choose(
            UnhandledOpponentMamodo(), bind="slot", prompt="pick_opponent_mamodo",
            then=Sequence(steps=(
                AddToBattleList(key="handled_targets"),
                Coin(
                    count=1, on=HeadsAtLeast(1),
                    then=AddToBattleList(key="declared_targets"),
                ),
            )),
        ),
    ),
)), on_win=DamageOpponentBookAndAllMamodo(book_first=True), on_win_owns_damage=True)

reg.spell_rider("S-169", on_declare=ZeroOpponentAttrSpellPowerInBattle(attr="雷"))

reg.spell_rider("S-170", on_declare=Sequence(steps=(
    RestrictInBattle(flag=NO_PARTNER_EFFECTS, who="opponent"),
    RestrictInBattle(flag=NO_EVENTS, who="opponent"),
)))

reg.spell_nonbattle("S-171", effect=GrantFamilyAttack(family="パティ", power=6000, damage=1,
                                                      duration=DUR_UNTIL_END_OWN_NEXT_TURN))

# 「相手は、相手自身のMPを3へらさなければ、このダメージを『かばう』ことができない」:可付代價解除的「かばうことができない」
# 限制(比照 S-035 於攻擊宣告時設定);MP 3 是代價,不是效果讓 MP 減少
reg.spell_rider("S-172", on_declare=When(
    SideIs("attack"),
    then=ProtectionCostsMp(amount=3),
))

# 「この術のダメージは、相手の捨て札のパートナーカードの数×1になる」
reg.spell_rider("S-173", damage_bonus=PartnerCardsInOpponentDiscard())

reg.spell_rider("S-174", damage_bonus=DamageByAttackTotalTiers(tiers=((6000, 2), (8000, 3), (10000, 4))))

# 比照 S-086:「自分の魔本の好きなページから」重疊在自己的グリサ上
reg.spell_nonbattle("S-175", when=CanStackFromBook("M-102"), effect=Choose(
    OwnBookCopiesOf("M-102"), bind="page", prompt="pick_mamodo_in_own_book",
    then=StackFromBookOnto(),
))

reg.spell_rider("S-176", on_declare=When(
    SideIs("attack"),
    then=ScheduleAfterBattleAttrPower(attr="火", amount=2000, duration=DUR_UNTIL_END_OWN_NEXT_TURN),
))

# 宣告時選對手 1 隻魔物(選不到時不能宣告),獲勝時到下一回合結束鎖住它的魔物效果與戰術
reg.spell_rider("S-177", on_declare=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=RememberInBattle(key="lock_target", ref=Ref("choice")),
), on_win=Recall(
    key="lock_target", bind="choice",
    then=LockChosenOpponentMamodo(duration=DUR_UNTIL_END_NEXT_TURN),
), targets_opponent_mamodo=True)

reg.spell_rider("S-179", on_declare=Choose(
    OpponentMamodo(), bind="choice", prompt="pick_opponent_mamodo",
    then=RememberInBattle(key="stone_target", ref=Ref("choice")),
), on_win=Sequence(steps=(
    PetrifyRememberedOpponentMamodo(key="stone_target"),
    FinishAttackWithoutDamage(),
)), on_win_owns_damage=True, targets_opponent_mamodo=True)

# ---------------------------------------------------------------- 第 6 賽季第 1 批(season6-spells-basic)
# 香草戰術:S-192 S-193 S-200 S-209 S-215;S-182 / S-186 為防禦獲勝時無效(資料驅動)。

# 【カウンター】魔力勝負で勝ったとき、相手のMPを3へらす:取代反擊傷害(同 S-149)
reg.spell_rider("S-180", counter=True, on_counter=Sequence(steps=(
    ReduceOpponentMp(amount=3),
    EndBattleWithoutCounter(),
)))

# 「魔力勝負の勝敗にかかわらず、相手の2ダメージ以上の攻撃を無効にする。【カウンター】そうしたなら、相手が攻撃に使った
# 魔物にダメージ」:「効果の使用」的最後依當下傷害(含加成)判斷並無效;對攻擊魔物的傷害是【カウンター】的反擊傷害
# (與 S-157 / S-219 相同,可保護)。【カウンター】是本專案補上的(實卡沒有),見 card-effects design
reg.spell_rider("S-181", counter=True, on_effects_end=When(
    AttackNotNegated(),
    then=When(
        AttackDamageAtLeast(amount=2),
        then=Sequence(steps=(
            NegateAttack(),
            RememberInBattle(key="damage_attacker"),
        )),
    ),
), on_counter=When(
    BattleRemembered(key="damage_attacker"),
    then=CounterDamageAttackingMamodo(),
    otherwise=EndBattleWithoutCounter(),
))

# 「追加で1ふやすごとに、この術のダメージを+1」(最多 2);非反擊的防禦不詢問(只加傷害)
reg.spell_rider("S-183", extra_cost=(1, 2, 0, 1))

reg.spell_rider("S-184", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=DisableProtection(),
    ),
))

# 「魔力勝負に負けたとき、自分の『フェイン』にダメージ」:照名字判定(不一定是使用者),多隻時自己選;
# 與【カウンター】同時發生時由回合玩家選順序;沒有フェイン時由引擎接著處理(game-engine「攻擊失敗時的效果」)
reg.spell_rider("S-185", on_lose=When(
    HasOptions(OwnMamodo(named="フェイン")),
    then=Choose(
        OwnMamodo(named="フェイン"), bind="slot", prompt="pick_own_mamodo",
        then=DamageOwnSlotInBattle(),
    ),
))

# 攻擊宣告時擲幣、反面時選對手 1 隻魔物(沒有魔物時沒有傷害);兩種情況都不能保護
reg.spell_rider("S-187", on_declare=When(
    SideIs("attack"),
    then=Sequence(steps=(
        DisableProtection(),
        RememberInBattle(key="declared_targets", value=()),
        Coin(
            count=1, on=HeadsAtLeast(1),
            otherwise=Sequence(steps=(
                RememberInBattle(key="coin_tails"),
                When(
                    HasOptions(OpponentMamodo()),
                    then=Choose(
                        OpponentMamodo(), bind="slot", prompt="pick_opponent_mamodo",
                        then=RememberDeclaredTarget(ref=Ref("slot")),
                    ),
                ),
            )),
        ),
    )),
), on_win=When(
    BattleRemembered(key="coin_tails"),
    then=DamageOpponentBookAndAllMamodo(book=False),
    otherwise=AttackBookDamage(),
), on_win_owns_damage=True)

# 「相手の魔物1体を選ぶ。相手の魔本と、選んだ魔物にダメージ」:攻擊宣告時一定要選(選不到不能用來攻擊)
reg.spell_rider("S-188", on_declare=When(
    SideIs("attack"),
    then=Sequence(steps=(
        RememberInBattle(key="declared_targets", value=()),
        Choose(
            OpponentMamodo(), bind="slot", prompt="pick_opponent_mamodo",
            then=RememberDeclaredTarget(ref=Ref("slot")),
        ),
    )),
), on_win=DamageOpponentBookAndAllMamodo(), on_win_owns_damage=True, targets_opponent_mamodo=True)

# 攻防都在宣告時選對手 1 隻魔物(選不到時不能宣告);獲勝時棄掉,實際棄掉了且使用的魔物是キッド時再棄掉它
S189_DISCARD = DiscardRememberedMamodoThenUser(key="discard_target", named="キッド")
reg.spell_rider("S-189", on_declare=Choose(
    OpponentMamodo(), bind="slot", prompt="pick_opponent_mamodo",
    then=RememberInBattle(key="discard_target", ref=Ref("slot")),
), on_win=Sequence(steps=(
    S189_DISCARD,
    FinishAttackWithoutDamage(),
)), on_counter=Sequence(steps=(
    S189_DISCARD,
    EndBattleWithoutCounter(),
)), counter=True, on_win_owns_damage=True, targets_opponent_mamodo=True,
    declare_condition=AnyOf(SideIs("attack"), HasOptions(OpponentMamodo())))

# 「コインを2回投げ、オモテの数×1、この術のダメージはふえる」:印刷傷害 1 加正面數
reg.spell_rider("S-190", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=2, on=Always(),
        then=IncreaseThisSpellDamagePerHeads(per_head=1),
    ),
))

# 攻擊宣告時擲 3 次;正面 1 次以上對相手魔書、0 次時對自己的魔書造成這張戰術的傷害(可保護,不算攻擊的傷害)
reg.spell_rider("S-191", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=3, on=HeadsAtLeast(1),
        then=RememberInBattle(key="coin_heads"),
    ),
), on_win=When(
    BattleRemembered(key="coin_heads"),
    then=AttackBookDamage(),
    otherwise=DamageOwnBookWithThisSpell(),
), on_win_owns_damage=True)

reg.spell_rider("S-194", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=IncreaseThisSpellDamage(amount=1),
    ),
))

# 次の相手のスタートフェイズまで【スタンバイ】し、そのターン中【ステイ】(比照 S-074)
reg.spell_rider("S-195", on_damage=Standby(
    NextStartPhase(), expires="next_start", restricts=("mamodo_effects",),
    then=RestrictOpponent(flag=NO_MAMODO_EFFECTS, duration=DUR_TURN),
))

reg.spell_rider("S-196", on_declare=Coin(
    count=1, on=HeadsAtLeast(1),
    then=AddSpellSelfBonus(amount=2000),
))

# 防禦:不論勝敗,魔力勝負時對手攻擊的合計魔力 7500 以下就無效(只限這場戰鬥);攻擊為一般的魔書傷害
reg.spell_rider("S-197", on_effects_end=NegateOpponentAttacksUpTo(threshold=7500, duration=DUR_BATTLE))

# 攻擊宣告時選對手 1 隻魔物並擲幣;正面傷害那隻魔物,反面棄掉它身上全部的搭檔(M-049 的留下)
reg.spell_rider("S-198", on_declare=When(
    SideIs("attack"),
    then=Sequence(steps=(
        RememberInBattle(key="declared_targets", value=()),
        Choose(
            OpponentMamodo(), bind="slot", prompt="pick_opponent_mamodo",
            then=RememberDeclaredTarget(ref=Ref("slot")),
        ),
        Coin(
            count=1, on=HeadsAtLeast(1),
            then=RememberInBattle(key="coin_heads"),
        ),
    )),
), on_win=When(
    BattleRemembered(key="coin_heads"),
    then=DamageOpponentBookAndAllMamodo(book=False),
    otherwise=Sequence(steps=(
        DiscardPartnersOfRemembered(),
        FinishAttackWithoutDamage(),
    )),
), on_win_owns_damage=True, targets_opponent_mamodo=True)

# 「相手のパートナーすべてを選び、捨て札にする」:全部,不讓玩家挑
reg.spell_rider("S-199", on_damage=DiscardAllOpponentPartners())

reg.spell_rider("S-201", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=MakeAttackUndefendable(),
    ),
))

reg.spell_rider("S-202", on_damage=RestrictOpponent(flag=NO_PARTNER_EFFECTS, duration=DUR_UNTIL_END_NEXT_TURN))

# 「この術のダメージは、コインを3回投げて、オモテの数×2になる」(同 S-137)
reg.spell_rider("S-203", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=3, on=Always(),
        then=IncreaseThisSpellDamagePerHeads(per_head=2),
    ),
))

# 「次の効果の1つを使う」:攻防都擲(魔力在防禦有意義);正面時由使用者選,不能略過;
# 非反擊的防禦不列出傷害 +1,只剩魔力 +2000 時自動使用
reg.spell_rider("S-204", on_declare=Coin(
    count=1, on=HeadsAtLeast(1),
    then=Choose(
        EffectOptions((("power", "power_plus_2000", None), ("damage", "damage_plus_one", DamageCounts()))),
        bind="boost", prompt="pick_effect",
        then=by_choice("boost", (
            ("power", AddSpellSelfBonus(amount=2000)),
            ("damage", IncreaseThisSpellDamage(amount=1)),
        )),
    ),
))

reg.spell_rider("S-205", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=DisableProtection(),
    ),
))

# 「相手の魔本を見て、好きなページからイベントカード1枚を選び、捨て札にする」(比照 E-017,不付費);
# 沒有事件卡時只檢視
reg.spell_rider("S-206", on_damage=Sequence(steps=(
    RevealOpponentBook(),
    When(
        HasOptions(OpponentBookCards("event")),
        then=Choose(
            OpponentBookCards("event"), bind="page", prompt="pick_opponent_book_card", auto_single=False,
            then=DiscardFromOpponentBook(),
        ),
        otherwise=AwaitBookReviewEnd(),
    ),
)))

# 比照 S-165;S-207 與 S-208 是不同的「魔物の効果」,同時作用時各自可用(atwiki 卡頁)
reg.spell_nonbattle("S-207", effect=GrantFamilyAttack(family="ガンツ", power=6000, damage=2,
                                                      duration=DUR_UNTIL_END_OWN_NEXT_TURN))
reg.spell_nonbattle("S-208", effect=GrantFamilyAttack(family="ガンツ", power=6000, damage=3,
                                                      duration=DUR_UNTIL_END_OWN_NEXT_TURN))

# 「この術は1ターンに2回まで使える。2回目に使うとき、この術のコストは0になる」:以頁計,第 2 次最終費用為 0
reg.spell_self_use_limit("S-210", value=FixedUses(uses=2))
reg.second_use_free("S-210")

# 「この術は1ターンに2回まで使える」:攻擊與防禦都算(以頁計)
reg.spell_self_use_limit("S-216", value=FixedUses(uses=2))

reg.spell_rider("S-217", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=DisableProtection(),
    ),
))

# 攻擊宣告時擲幣;正面時這場戰鬥保護這張戰術傷害的魔物入墓(健康的也一樣)
reg.spell_rider("S-218", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=ProtectorsDiscardedThisBattle(),
    ),
))

# 【カウンター】對攻擊用的魔物造成傷害:傷害欄為空也造成(魔物受到傷害與傷害量無關)
reg.spell_rider("S-219", counter=True, on_counter=CounterDamageAttackingMamodo())

# 【カウンター】魔力勝負で勝ったとき、このターン中、相手は攻撃できない(【ステイ】):戰術與魔物效果的攻擊都不能
reg.spell_rider("S-220", counter=True, on_counter=Sequence(steps=(
    RestrictOpponent(flag=NO_ATTACK, duration=DUR_TURN),
    EndBattleWithoutCounter(),
)))

# 「次の効果の両方を、好きな順で使う」:先選先用哪個效果(沒有「不使用」);沒有負傷魔物時只有 MP +3
S221_HEAL = Choose(OwnInjuredMamodo(), bind="slot", prompt="pick_own_injured_mamodo",
                   then=HealSlot(target=Ref("slot")))
reg.spell_nonbattle("S-221", effect=Choose(
    EffectOptions((("heal", "heal_injured", OwnInjuredMamodo()), ("mp", "gain_mp_3", None))),
    bind="first", prompt="pick_effect",
    then=by_choice("first", (
        ("heal", Sequence(steps=(S221_HEAL, GainMp(amount=3)))),
        ("mp", Sequence(steps=(GainMp(amount=3), When(HasOptions(OwnInjuredMamodo()), then=S221_HEAL)))),
    )),
))

reg.spell_rider("Ex-014", counter=True)
# Ex-015:攻擊獲勝時(防方獲勝時攻方的效果不解決)
reg.spell_rider("Ex-015", on_win=RestrictOpponent(flag=NO_EFFECTS_AND_SPELLS, duration=DUR_UNTIL_END_NEXT_TURN))
reg.spell_rider("Ex-016", counter=True)

# Ex-043:對手上一個回合宣告過「雷」屬性的戰術(被無效也算)時,宣告時確定加成
reg.spell_rider("Ex-043", on_declare=When(
    OpponentUsedAttrLastTurn("雷"),
    then=Sequence(steps=(AddSpellSelfBonus(amount=4000), IncreaseThisSpellDamage(amount=2))),
))

# Ex-044:對手的每隻魔物依場上順序各擲 1 枚(結果不受順序影響,不讓玩家選順序)
reg.spell_nonbattle("Ex-044", when=opponent_has_mamodo, effect=Coin(
    count=OpponentMamodoCount(), on=Always(),
    then=LockOpponentMamodoPerHeads(duration=DUR_UNTIL_END_NEXT_TURN),
))

reg.spell_rider("Ex-050", on_declare=Coin(
    count=5, on=Always(),
    then=Sequence(steps=(
        AddSpellPowerPerHeads(per_head=1000),
        IncreaseThisSpellDamagePerHeads(per_head=1),
    )),
))

# 「相手の1ダメージの攻撃を無効」「コストを2ふやすことで、相手の2ダメージの攻撃も無効」:宣告時選追加,
# 「効果の使用」的最後依攻擊的當下傷害判斷
reg.spell_rider("Ex-063", extra_cost=(2, 2, 0, 0), extra_cost_effect="negate_2_damage", on_effects_end=When(
    AttackDamageIs(values=(1,), with_extra=(1, 2)),
    then=NegateAttack(),
))

reg.spell_rider("Ex-064", on_effects_end=AdjustDefenseDamage(amount=-1))

reg.spell_rider("Ex-065", on_declare=When(
    SideIs("defense"),
    then=Coin(
        count=2, on=HeadsAtLeast(1),
        then=RememberInBattle(key="defense_coin_heads"),
    ),
), on_effects_end=When(
    BattleRemembered(key="defense_coin_heads"),
    then=NegateAttack(),
))

reg.spell_rider("Ex-068", on_declare=When(
    SideIs("defense"),
    then=AddDefenseSelfBonus(amount=2000),
))

# 「魔力勝負の勝敗にかかわらず」:於「効果の使用」的最後(防禦沒被無效)起,本回合對手合計魔力 8000 以下的攻擊無效
reg.spell_rider("Ex-086", on_effects_end=NegateOpponentAttacksUpTo(threshold=8000, duration=DUR_TURN))

# 攻擊時宣告時擲幣,獲勝且正面才造成傷害(比照 S-069 的攻擊);防禦時不擲(擲幣只影響傷害)
reg.spell_rider("Ex-092", on_declare=When(
    SideIs("attack"),
    then=Coin(
        count=1, on=HeadsAtLeast(1),
        then=RememberInBattle(key="coin_heads"),
    ),
), on_win=When(
    BattleRemembered(key="coin_heads"),
    then=AttackBookDamage(),
    otherwise=FinishAttackWithoutDamage(),
), on_win_owns_damage=True)

# PR-006:下一場戰鬥的攻擊戰術可從任意頁使用;加成不論來自哪一頁,魔物效果攻擊沒有加成
reg.spell_nonbattle("PR-006", effect=Sequence(steps=(
    ScheduleAnyPageUse(any_spell=True, attack_only=True, next_battle=True),
    ScheduleAttackSpellBoost(power=3000, damage=1),
)))

# PR-026 / PR-027 多魔物戰術(card-effects「バルドフォルス」;使用者確認 2026-12-06):兩隻都在時每頁每回合 2 次
# (兩種用法合計);非戰鬥使用為強化(魔書任一頁的「バルドフォルス」,下一場以那一頁攻擊時 +3000 / +2,可疊加);
# 攻擊每頁每回合 1 次
BALDFORCE_BOOST = Choose(OwnBookSpellsNamed("バルドフォルス"), bind="page", prompt="pick_card_in_own_book",
                         then=ScheduleSpellPageBoost(power=3000, damage=2))
for _number, _names in (("PR-026", ("ガッシュ・ベル", "ティオ")), ("PR-027", ("キャンチョメ", "ウマゴン"))):
    reg.spell_self_use_limit(_number, value=UsesWhileOwnFieldHas(names=_names))
    reg.spell_dual_mode(_number, effect=BALDFORCE_BOOST)
    reg.attack_once_per_turn(_number)

# PR-009:限制與不受傷害分開管理(P-034 / E-036 只移除「術を使えない」)
reg.spell_nonbattle("PR-009", effect=Sequence(steps=(
    RestrictOwnNamedSpells(mamodo="ガッシュ・ベル", duration=DUR_UNTIL_END_OWN_NEXT_TURN),
    GuardBookAndNamedMamodo(mamodo="ガッシュ・ベル", duration=DUR_UNTIL_END_OWN_NEXT_TURN),
)))

# PR-023 / PR-024 ザグルゼム:攻擊獲勝時排定整場遊戲有效的待命;對手魔書下一次實際受到「雷」屬性戰術的傷害
# (不分使用者,反擊也算)時再翻 2 張,兩張各觸發一次
for _number in ("PR-023", "PR-024"):
    reg.spell_rider(_number, on_win=ScheduleThunderBookFlip(leaves=2), no_book_damage=True)
