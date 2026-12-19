"""같은 질문을 여러 번 물었을 때 Jev의 답이 같은지 보는 코드."""

from __future__ import annotations

import time
from typing import Callable

from . import jev


def spread(answers: list[jev.Answer]) -> float:
    """같은 질문의 답들에서, 같은 항목의 확률이 가장 크게 벌어진 폭."""
    gaps = []
    for item in answers[0].probabilities:
        values = [answer.probabilities[item] for answer in answers]
        gaps.append(max(values) - min(values))
    return max(gaps)


def run_check(
    state: dict,
    questions: dict[str, dict],
    repeats: int,
    limit: float,
    transport: jev.Transport | None = None,
    pause: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    """같은 요청을 repeats번 부르고, 질문마다 답이 얼마나 달랐는지 정리한다. 저장본은 쓰지 않는다."""
    request = jev.build_request(state, questions)
    runs = []
    for index in range(repeats):
        if index and pause:
            sleep(pause)
        response, seconds = jev.call(request, transport)
        runs.append(jev.to_result(request, response, seconds))

    rows = []
    for name, question in questions.items():
        answers = [run.answers[name] for run in runs]
        gap = spread(answers)
        rows.append(
            {
                "name": name,
                "type": question["type"],
                "values": [answer.value for answer in answers],
                "probabilities": [{str(k): v for k, v in answer.probabilities.items()} for answer in answers],
                "spread": round(gap, 6),
                "same": gap <= limit,
            }
        )
    costs = [run.cost for run in runs if run.cost is not None]
    return {
        "model": runs[0].model,
        "repeats": repeats,
        "limit": limit,
        "questions": rows,
        "seconds": [round(run.seconds, 3) for run in runs],
        "cost": sum(costs) if costs else None,
        "same": all(row["same"] for row in rows),
    }
