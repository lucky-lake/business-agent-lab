"""내 취향 페이지의 결과 지도에 그릴 것을 만드는 코드. 화면(app.py)과 따로 두어 자동으로 시험한다.

지도의 취향 전부(점)와 연결(선) 위에, 맞다고 한 이름, 기준을 넘은 이웃, 에이전트가 취향을 살핀 순서를 표시한다.
점의 자리는 연결에서 계산한다. 이어진 취향은 가까이, 이어지지 않은 취향은 멀리 놓는다. 같은 지도면 늘 같은 자리가 나온다.
지도는 대화가 끝난 뒤에만 보여주므로 이름을 가리지 않는다.
"""

from __future__ import annotations

import math

from . import trace
from .agent import Agent, Session
from .vault import Taste

MINE, NEAR, ASKED, REST = "내 취향", "이웃 취향", "살펴본 취향", "그 밖의 취향"
KINDS = [MINE, NEAR, ASKED, REST]
# 자리를 정할 때 쓰는 힘의 세기. 실제 지도(15개)에서 점들이 겹치지 않고 이름을 적을 틈이 나는 값으로 골랐다.
PULL = 0.2  # 이어진 취향이 서로 당기는 세기. 크면 이어진 취향끼리 뭉쳐 이름이 겹친다
CENTER = 1.0  # 가운데로 당기는 세기. 작으면 따로 떨어진 무리가 가장자리로 밀려 가운데가 빈다


def pairs(tastes: dict[str, Taste]) -> list[tuple[str, str]]:
    """지도의 연결. 한 쌍은 한 번만 센다."""
    found: list[tuple[str, str]] = []
    for name, taste in tastes.items():
        for other in taste.neighbors:
            pair = tuple(sorted((name, other)))
            if other in tastes and other != name and pair not in found:
                found.append(pair)
    return found


def _fit(values: dict[str, float]) -> dict[str, float]:
    """값을 0과 1 사이로 맞춘다. 모두 같은 값이면 가운데에 둔다."""
    low, high = min(values.values()), max(values.values())
    if high - low < 1e-9:
        return {name: 0.5 for name in values}
    return {name: (value - low) / (high - low) for name, value in values.items()}


def layout(tastes: dict[str, Taste], rounds: int = 300) -> dict[str, tuple[float, float]]:
    """취향마다 지도 위의 자리(0~1)를 정한다.

    모든 취향은 서로 밀어내고, 이어진 취향은 서로 당긴다(Fruchterman–Reingold 방식).
    처음에는 감각 묶음 순서로 원 위에 놓고 시작한다. 무작위가 없어 결과가 늘 같다.
    """
    names = sorted(tastes, key=lambda name: (tastes[name].group, tastes[name].field, name))
    count = len(names)
    if count == 0:
        return {}
    if count == 1:
        return {names[0]: (0.5, 0.5)}
    spot = {
        name: [0.5 + 0.4 * math.cos(2 * math.pi * index / count), 0.5 + 0.4 * math.sin(2 * math.pi * index / count)]
        for index, name in enumerate(names)
    }
    linked = sorted(pairs(tastes))  # 노트가 적힌 순서와 관계없이 같은 자리가 나오게 한다
    gap = math.sqrt(1 / count)  # 취향 사이의 알맞은 거리
    for step in range(rounds):
        heat = 0.1 * (1 - step / rounds)  # 한 번에 움직이는 거리. 갈수록 줄여 자리를 굳힌다
        move = {name: [0.0, 0.0] for name in names}
        for index, a in enumerate(names):
            for b in names[index + 1 :]:
                dx, dy = spot[a][0] - spot[b][0], spot[a][1] - spot[b][1]
                far = max(math.hypot(dx, dy), 1e-6)
                push = gap * gap / far  # 가까울수록 세게 밀어낸다
                move[a][0] += dx / far * push
                move[a][1] += dy / far * push
                move[b][0] -= dx / far * push
                move[b][1] -= dy / far * push
        for a, b in linked:
            dx, dy = spot[a][0] - spot[b][0], spot[a][1] - spot[b][1]
            far = max(math.hypot(dx, dy), 1e-6)
            pull = PULL * far * far / gap  # 멀수록 세게 당긴다
            move[a][0] -= dx / far * pull
            move[a][1] -= dy / far * pull
            move[b][0] += dx / far * pull
            move[b][1] += dy / far * pull
        for name in names:
            # 가운데로 당겨, 따로 떨어진 무리가 멀리 달아나지 않게 한다
            move[name][0] += (0.5 - spot[name][0]) * CENTER
            move[name][1] += (0.5 - spot[name][1]) * CENTER
            size = max(math.hypot(*move[name]), 1e-6)
            spot[name][0] += move[name][0] / size * min(size, heat)
            spot[name][1] += move[name][1] / size * min(size, heat)
    xs = _fit({name: spot[name][0] for name in names})
    ys = _fit({name: spot[name][1] for name in names})
    return {name: (round(xs[name], 3), round(ys[name], 3)) for name in tastes}


def unanswered(bot: Agent, session: Session) -> str | None:
    """마지막으로 한 질문이 답을 받지 못했으면 그 질문이 묻던 취향. 없으면 None.

    사용자가 '지금 결과 보기'로 끝내면, 그때 화면에 떠 있던 질문은 대화(turns)에는 없고 결정 기록에만 남는다.
    결정 기록의 step은 그때까지 받은 답의 수다. 마지막 질문의 step이 지금 받은 답의 수와 같으면 답을 받지 못한 것이다.
    """
    asks = [record for record in session.records if record.action == trace.ASK]
    if not asks or asks[-1].step != len(session.turns):
        return None
    taste_of = {question.id: question.taste for question in bot.bank}
    return taste_of.get(asks[-1].target)


def build(bot: Agent, session: Session, cards: list[dict]) -> dict:
    """결과 지도에 그릴 점(취향), 선(연결), 길(에이전트가 살핀 순서)을 만든다.

    cards는 내 취향 페이지의 카드다. 카드에 나온 이웃만 지도에서도 이웃으로 표시한다.
    여는 질문은 취향 하나를 묻지 않으므로 길에 넣지 않는다.
    답을 받지 못한 마지막 질문도 길에 넣지 않는다. 그 취향에는 물었지만 답하기 전에 끝났다고만 적는다.
    """
    tastes = bot.tastes
    spot = layout(tastes)
    near = {item["name"] for card in cards for item in card["neighbors"]}
    steps: dict[str, list[int]] = {}
    path = []
    for turn in session.turns:
        name = turn.question.taste
        if name is None:
            continue
        step = len(path) + 1
        steps.setdefault(name, []).append(step)
        path.append({"step": step, "name": name, "x": spot[name][0], "y": spot[name][1]})

    left = unanswered(bot, session)
    nodes = []
    kinds = {}
    for name, taste in tastes.items():
        if name in session.confirmed:
            kind, said = MINE, "맞다고 한 이름"
        elif name in near:
            kind, said = NEAR, "가중치가 기준을 넘은 이웃"
        elif name in session.rejected:
            kind, said = ASKED, "아니라고 답한 이름"
        elif name in steps:
            kind, said = ASKED, "살펴봤지만 이름을 말하지 않음"
        elif name == left:
            kind, said = REST, "물었지만 답하기 전에 끝냄"
        else:
            kind, said = REST, "따로 묻지 않음"
        order = "·".join(str(step) for step in steps.get(name, []))
        kinds[name] = kind
        nodes.append(
            {
                "name": name,
                "title": f"{name} ({taste.name_en})" if taste.name_en else name,
                "field": taste.field,
                "summary": taste.lead,  # 말풍선은 좁아 설명의 첫 문장만 넣는다
                "kind": kind,
                "x": spot[name][0],
                "y": spot[name][1],
                "label": name if kind in (MINE, NEAR) else "",  # 그 밖의 이름은 마우스를 올려야 보인다
                "order": order,  # 살핀 순서. 두 번 살폈으면 "1·2"
                "note": f"{said} · {order}번째로 살핌" if order else said,
            }
        )
    edges = [
        {
            "a": a,
            "b": b,
            "x": spot[a][0],
            "y": spot[a][1],
            "x2": spot[b][0],
            "y2": spot[b][1],
            "mine": {kinds[a], kinds[b]} <= {MINE, NEAR} and MINE in (kinds[a], kinds[b]),  # 내 취향과 그 이웃을 잇는 선
        }
        for a, b in pairs(tastes)
    ]
    return {"nodes": nodes, "edges": edges, "path": path}
