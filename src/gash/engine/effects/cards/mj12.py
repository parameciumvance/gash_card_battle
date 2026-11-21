"""MJ12 卡(MJ-xxx)的效果登記:獨立卡區的卡(game-engine「獨立卡區與 MJ12」)。依卡號排序,排版規則見 `cards/__init__.py`。

MJ12 的效果都沒有戰鬥圖示:非戰鬥中、不限自己的回合(雙方的戰鬥階段)。
「このカードを捨て札にする→」為 mode="discard"(引擎先把此卡從獨立卡區棄掉);效果不是魔物 / 搭檔的效果。
"""

from .. import registry as reg
from ..tree import (
    AttrSpellPowerBonus, BeginFieldAttack, Coin, DeployMj12FromBook, DiscardAllMj12, FieldAttackFailed, HeadsAtLeast,
    Mj12PagesInOwnBook,
    AttachPartnerFromBookPage, BoundPageIsPartner, Choose, DamageOpponentBook, DeployMamodoFromBook, HasOptions,
    MamodoOrPartnerPagesInOwnBook, PeekOpponentOpenPages, SidePowerThisTurn, SlotsForBookPartner, When,
)

# 「この効果は1ターンに1回しか使えない」:每個效果本來就每回合 1 次;以卡號記錄,同回合再放出另一張也不能再用
reg.activated("MJ-001", mode="discard", timing="nonbattle", effect=DamageOpponentBook(amount=1))
reg.activated("MJ-002", mode="discard", timing="nonbattle", effect=SidePowerThisTurn(side="defense", amount=4000))
reg.activated("MJ-003", mode="discard", timing="nonbattle",
              condition=HasOptions(MamodoOrPartnerPagesInOwnBook()), effect=Choose(
    MamodoOrPartnerPagesInOwnBook(), bind="page", prompt="pick_card_in_own_book",
    then=When(
        BoundPageIsPartner(),
        then=Choose(
            SlotsForBookPartner(), bind="slot", prompt="pick_mamodo_for_partner",
            then=AttachPartnerFromBookPage(),
        ),
        otherwise=DeployMamodoFromBook(),
    ),
))
reg.activated("MJ-004", mode="mp", mp_cost=1, timing="nonbattle", effect=PeekOpponentOpenPages())
reg.activated("MJ-005", mode="discard", timing="nonbattle", effect=SidePowerThisTurn(side="attack", amount=2000))
# 「このカードが場にある→」強制效果;掛在「被對手的效果減少 MP」(primitives.mp_counter_after_reduction)
reg.mp_counter("MJ-006")

# 「バトル攻撃」圖示依自家規則補上(card-data「自家規則的卡片資料覆寫」):比照魔物效果攻擊,
# 戰鬥開始(宣告時點)付 MP 1 並擲幣,正面才以合計魔力 6000 攻擊(game-engine「場上卡的效果攻擊」)
reg.field_attack("MJ-007", mp_cost=1, power=6000, damage=1, declare=Coin(
    count=1, on=HeadsAtLeast(1),
    then=BeginFieldAttack(),
    otherwise=FieldAttackFailed(),
))

reg.static_spell_power("MJ-008", value=AttrSpellPowerBonus(attr="火", amount=2000))

reg.activated("MJ-009", mode="discard", timing="nonbattle", effect=DiscardAllMj12())

reg.static_spell_power("MJ-010", value=AttrSpellPowerBonus(attr="氷", amount=2000))

reg.static_spell_power("MJ-011", value=AttrSpellPowerBonus(attr="土", amount=2000))

# 使用條件依棄掉這張之後的場面(可以再放出另一張 MJ-012)
reg.activated("MJ-012", mode="discard", timing="nonbattle", condition=HasOptions(Mj12PagesInOwnBook(discarded="MJ-012")),
              effect=Choose(
    Mj12PagesInOwnBook(discarded="MJ-012"), bind="page", prompt="pick_card_in_own_book",
    then=DeployMj12FromBook(),
))
