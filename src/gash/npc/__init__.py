"""NPC 對手的決策。

`decide` 回傳排序好的候選指令(已帶 player);`submit_ranked` 依序送出,全部被拒時再送安全預設。
NPC 只透過 `determinize` 取得盤面副本,因此決策只取決於 NPC 看得到的資訊與 NPC 自己的隨機來源。
"""

from __future__ import annotations

import copy
import random

from ..engine.awaiting import default_command
from ..engine.engine import IllegalCommand, submit
from ..engine.state import Game
from .candidates import candidates
from .determinize import Determinizer
from .evaluate import evaluate
from .settle import try_submit, turn_end_value

LEVELS = ("dummy", "normal")
SAMPLES = 16      # 每個決策點的抽樣次數(所有候選共用同一組抽樣)


def decision_snapshot(game: Game) -> Game:
    """NPC 思考用的局面複本(online-room「NPC 座位的驅動」):思考在別的執行緒進行時,玩家的指令會改動原局面,
    所以在房間的鎖內複製一份。decide 會讀到的都要複製:state、jammer、jammer_coin、suspended(深層複製)、
    引擎 rng 的狀態(模擬以它建立副本)、events(推測對手魔書;事件發出後不再修改,只複製清單)。db 唯讀,共用。
    _trigger_depth、replay_answers、mp_gain_replaced_by 只在 submit 執行期間使用,此時為初始值。"""
    rng = random.Random()
    rng.setstate(game.rng.getstate())
    return Game(state=copy.deepcopy(game.state), rng=rng, db=game.db, events=list(game.events),
                jammer=copy.deepcopy(game.jammer), jammer_coin=copy.deepcopy(game.jammer_coin),
                suspended=copy.deepcopy(game.suspended), previewing=game.previewing)


def decide(game: Game, player: int, level: str, rng: random.Random) -> list[dict]:
    """player 目前的候選指令,依偏好排序(最後一個為安全預設);對局已結束時為空。"""
    default = default_command(game)
    if default is None:
        return []
    fallback = {**default, "player": player}
    if level == "dummy":
        return [fallback]
    cands = candidates(game, player)
    if len(cands) <= 1:
        return [{**c, "player": player} for c in cands] + [fallback]
    det = Determinizer(game, player)
    samples = [det.sample(rng) for _ in range(SAMPLES)]
    scored = []
    for index, cmd in enumerate(cands):
        total, legal = 0.0, 0
        for sample in samples:
            sim = det.build(sample)
            start_turn = sim.state.turn_no
            if not try_submit(sim, player, cmd):
                continue
            total += turn_end_value(sim, player, start_turn)
            legal += 1
        if legal:
            # 評分相同時先宣告攻擊(例如兩條路都致勝:直接攻擊不給對手多一次反應),其餘依候選順序
            scored.append((-total / legal, 0 if cmd["type"] == "declare_attack" else 1, index, cmd))
    scored.sort(key=lambda t: t[:3])
    ranked = [{**cmd, "player": player} for *_, cmd in scored]
    if fallback not in ranked:
        ranked.append(fallback)
    return ranked


def submit_ranked(game: Game, player: int, ranked: list[dict]) -> tuple[dict, list[dict]] | None:
    """依序送出候選,回傳第一個被引擎接受的指令與其事件;連安全預設都被拒時回傳 None。"""
    fallback = default_command(game)
    tried = ranked + ([{**fallback, "player": player}] if fallback is not None else [])
    for cmd in tried:
        try:
            return cmd, submit(game, cmd)
        except IllegalCommand:
            continue
    return None
