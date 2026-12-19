"""Jev에게 묻고 답을 읽는 코드.

Jev는 글을 쓰지 않는다. 주어진 글(state)에 대한 질문에 확률로 답한다. 질문은 세 종류다.

  noul    문장이 참일 확률
  choice  보기 중 하나와 보기별 확률
  score   순서가 있는 단계 중 어디인지와 단계별 확률

요청과 응답의 모양은 수업 스타터(decision-model-starter/decide.py)와 같다.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import config

NOUL, CHOICE, SCORE = "noul", "choice", "score"
KINDS = (NOUL, CHOICE, SCORE)


class JevError(Exception):
    """Jev를 부르지 못했거나 답을 읽지 못했을 때."""


@dataclass(frozen=True)
class Answer:
    """질문 하나의 답.

    kind           질문 종류
    value          noul은 참일 확률, choice는 고른 보기, score는 단계 위치(0이 첫 단계)
    probabilities  noul은 {"true", "false"}, choice는 보기별, score는 단계 번호별 확률
    """

    kind: str
    value: float | str
    probabilities: dict


def noul(instructions: str) -> dict:
    """문장이 참일 확률을 묻는 질문."""
    return {"type": NOUL, "instructions": instructions}


def choice(instructions: str, criteria: dict[str, str]) -> dict:
    """보기 중 하나를 고르게 하는 질문. criteria는 보기 이름과 그 보기를 고르는 기준이다."""
    if len(criteria) < 2:
        raise ValueError("보기는 2개 이상이어야 합니다")
    return {"type": CHOICE, "instructions": instructions, "criteria": dict(criteria)}


def score(instructions: str, levels: list[str]) -> dict:
    """순서가 있는 단계 중 어디인지 묻는 질문. levels는 낮은 단계부터 적는다."""
    if len(levels) < 2:
        raise ValueError("단계는 2개 이상이어야 합니다")
    return {"type": SCORE, "instructions": instructions, "criteria": list(levels)}


def build_request(state: dict, questions: dict[str, dict], model: str | None = None) -> dict:
    """Jev에 보낼 요청을 만든다. state는 Jev가 읽을 글, questions는 이름을 붙인 질문들이다."""
    if not questions:
        raise ValueError("질문이 없습니다")
    for name, question in questions.items():
        if question.get("type") not in KINDS:
            raise ValueError(f"{name}: 알 수 없는 질문 종류입니다")
    return {"model": model or config.JEV_MODEL, "state": state, "questions": questions}


def _probability(name: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        raise JevError(f"{name}: 확률이 아닌 값이 왔습니다 ({value!r})")
    return float(value)


def _read_answer(name: str, question: dict, answer: object) -> Answer:
    kind = question["type"]
    if not isinstance(answer, dict):
        raise JevError(f"{name}: 답을 읽을 수 없습니다")
    if answer.get("type", kind) != kind:
        raise JevError(f"{name}: {kind} 질문에 {answer.get('type')} 답이 왔습니다")
    if kind == NOUL:
        p = _probability(name, answer.get("noul"))
        return Answer(NOUL, p, {"true": p, "false": 1 - p})

    given = answer.get("probabilities")
    if not isinstance(given, dict) or not given:
        raise JevError(f"{name}: 답에 확률이 없습니다")
    if kind == CHOICE:
        options = list(question["criteria"])
        picked = answer.get("choice")
        if picked not in options or any(key not in options for key in given):
            raise JevError(f"{name}: 보기에 없는 답이 왔습니다")
        return Answer(CHOICE, picked, {o: _probability(name, given.get(o, 0.0)) for o in options})

    count = len(question["criteria"])
    try:
        levels = {int(key): _probability(name, value) for key, value in given.items()}
    except (TypeError, ValueError):
        raise JevError(f"{name}: 단계 번호를 읽을 수 없습니다") from None
    position = answer.get("score")
    if isinstance(position, bool) or not isinstance(position, (int, float)):
        raise JevError(f"{name}: 단계 위치가 없습니다")
    if any(not 0 <= level < count for level in levels) or not 0 <= position <= count - 1:
        raise JevError(f"{name}: 없는 단계가 왔습니다")
    return Answer(SCORE, float(position), {level: levels.get(level, 0.0) for level in range(count)})


def read_answers(questions: dict[str, dict], response: object) -> dict[str, Answer]:
    """응답에서 질문마다의 답을 꺼낸다. 읽을 수 없으면 JevError를 낸다."""
    answers = response.get("answers") if isinstance(response, dict) else None
    if not isinstance(answers, dict):
        raise JevError("응답에 답(answers)이 없습니다")
    read = {}
    for name, question in questions.items():
        if name not in answers:
            raise JevError(f"{name}: 답이 없습니다")
        read[name] = _read_answer(name, question, answers[name])
    return read
