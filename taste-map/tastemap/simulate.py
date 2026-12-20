"""가상 사용자로 에이전트를 시험하는 코드(합격 기준 3).

가상 사용자는 정답 취향이 하나 정해져 있다. 여는 질문에는 그 취향의 노트에 있는 대표 예나 특징으로 답하거나
"잘 모르겠다"고 답하고, 취향을 살피는 질문에는 자기 취향이면 끌린다고, 아니면 끌리지 않는다고 답한다.
에이전트가 이름을 말하면 정답일 때만 맞다고 한다. 답은 정해 둔 글이라 같은 답은 Jev를 한 번만 부른다.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from . import agent as agent_module
from . import config, questions
from .vault import Taste

YES = "네, 많이 끌려요. 제가 좋아하는 것과 딱 맞아요."
LUKEWARM = "조금 끌리긴 해요. 싫지는 않은데 확신은 없어요."
NO = "아니요, 저는 별로 끌리지 않아요."
VAGUE = "딱히 떠오르는 게 없어요. 잘 모르겠어요."
OPENINGS = ("대표 예", "특징", "모름")


@dataclass(frozen=True)
class User:
    target: str  # 정답 취향
    opening_kind: str  # 여는 질문에 무엇으로 답하는지: OPENINGS 중 하나
    opening: str  # 여는 질문에 적는 글
    firm: bool  # 자기 취향을 물으면 분명하게 끌린다고 답하는지

    def answer(self, question: questions.Question) -> str:
        if question.taste is None:
            return self.opening
        if question.taste != self.target:
            return NO
        return YES if self.firm else LUKEWARM


def opening_text(taste: Taste, kind: str) -> str:
    """가상 사용자가 여는 질문에 적는 글. 취향의 이름은 넣지 않는다."""
    if kind == "대표 예":
        example = next((item for item in taste.examples if questions.hides_name(taste, item)), None)
        if example:
            return f"요즘 이런 것을 자주 찾아요. {example}"
    if kind in ("대표 예", "특징"):
        hidden = [line for line in taste.features if questions.hides_name(taste, line)]
        unused = [line for line in hidden if line not in taste.asks] or hidden[-1:]  # 에이전트가 묻지 않는 특징을 먼저 쓴다
        if unused:
            return f"이런 것이 좋아요. {unused[0]}"
    return VAGUE


def make_users(tastes: list[Taste], count: int, seed: int) -> list[User]:
    """가상 사용자를 만든다. 정답 취향은 돌아가며 고르고, 답하는 방식은 seed로 뽑는다."""
    rng = random.Random(seed)
    users = []
    for index in range(count):
        taste = tastes[index % len(tastes)]
        kind = rng.choice(OPENINGS)
        users.append(User(taste.name, kind, opening_text(taste, kind), rng.random() >= config.SIM_LUKEWARM))
    return users


def run(bot: agent_module.Agent, user: User) -> tuple[dict, list]:
    """가상 사용자 한 명과 끝까지 대화한다. 정답을 찾으면 멈춘다. (결과, 결정 기록)을 준다."""
    session = bot.start()
    while True:
        action = bot.next(session)
        if action.kind == agent_module.FINISH:
            break
        if action.kind == agent_module.ASK:
            bot.observe(session, action.question, user.answer(action.question))
            continue
        right = action.name == user.target
        bot.judge(session, action.name, right)
        if right:
            break
    found = user.target in session.confirmed
    row = {
        "found": found,
        "asked": len(session.turns),
        # 찾지 못하면 질문을 상한까지 쓴 것으로 센다
        "questions": len(session.turns) if found else config.MAX_QUESTIONS,
        "names": list(session.named),
    }
    return row, [record.as_dict() for record in session.records]


def summarize(agent_rows: list[dict], random_rows: list[dict]) -> dict:
    """에이전트와 무작위 질문의 평균 질문 수, 정답을 찾은 비율을 비교한다."""

    def mean(rows: list[dict]) -> float:
        return sum(row["questions"] for row in rows) / len(rows)

    def hit(rows: list[dict]) -> float:
        return sum(row["found"] for row in rows) / len(rows)

    agent_mean, random_mean = mean(agent_rows), mean(random_rows)
    reduction = 1 - agent_mean / random_mean if random_mean else 0.0
    return {
        "users": len(agent_rows),
        "agent_mean_questions": round(agent_mean, 3),
        "random_mean_questions": round(random_mean, 3),
        "reduction": round(reduction, 4),
        "agent_hit_rate": round(hit(agent_rows), 4),
        "random_hit_rate": round(hit(random_rows), 4),
        "needed_reduction": config.SIM_REDUCTION,
        "needed_hit_rate": config.SIM_HIT_RATE,
        "passed": reduction >= config.SIM_REDUCTION and hit(agent_rows) >= config.SIM_HIT_RATE,
    }


def compare(tastes: list[Taste], asker, users: list[User], seed: int, progress=None) -> dict:
    """같은 가상 사용자들에게 에이전트와 무작위 질문을 모두 돌린다."""
    smart = agent_module.Agent(tastes, asker)
    rows, traces = [], []
    for index, user in enumerate(users):
        blind = agent_module.Agent(tastes, asker, agent_module.RANDOM, random.Random(seed * 100003 + index))
        agent_row, records = run(smart, user)
        random_row, _ = run(blind, user)
        rows.append({"target": user.target, "opening": user.opening_kind, "firm": user.firm, "agent": agent_row, "random": random_row})
        if index < 3:
            traces.append({"target": user.target, "opening": user.opening_kind, "records": records})
        if progress:
            progress(index + 1, len(users))
    summary = summarize([row["agent"] for row in rows], [row["random"] for row in rows])
    return {"summary": summary, "rows": rows, "sample_traces": traces}
