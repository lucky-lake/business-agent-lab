"""Jev에게 묻고 답을 읽는 코드.

Jev는 글을 쓰지 않는다. 주어진 글(state)에 대한 질문에 확률로 답한다. 질문은 세 종류다.

  noul    문장이 참일 확률
  choice  보기 중 하나와 보기별 확률
  score   순서가 있는 단계 중 어디인지와 단계별 확률

요청과 응답의 모양은 수업 스타터(decision-model-starter/decide.py)와 같다.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import config

NOUL, CHOICE, SCORE = "noul", "choice", "score"
KINDS = (NOUL, CHOICE, SCORE)

KEY_NAME = "OPENROUTER_API_KEY"
ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"  # 저장소 루트의 .env
CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "jev_cache"  # Jev 답 저장본을 두는 곳

# 답을 다루는 방식
LIVE = "live"  # 실제 사용자. 답을 이 실행 안에서만 기억하고 파일에는 적지 않는다
RECORD = "record"  # 지도 만들기와 가상 사용자 테스트 준비. 저장본에 없으면 부르고 저장한다
REPLAY = "replay"  # 테스트. 저장본만 쓴다. 저장본에 없으면 부르지 않고 실패한다

# 요청(dict)을 받아 응답(dict)을 주는 함수. 시험에서는 가짜를 넣는다.
Transport = Callable[[dict], dict]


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


@dataclass(frozen=True)
class Result:
    """요청 하나의 결과.

    answers  질문 이름별 답
    model    응답에 적힌 모델 이름
    cost     응답에 적힌 비용(USD). 적혀 있지 않으면 None
    seconds  걸린 시간. 부르지 않고 저장된 답을 썼으면 0
    """

    answers: dict[str, Answer]
    model: str
    cost: float | None
    seconds: float


def read_key(environ: dict | None = None, env_file: Path | None = None) -> str:
    """OpenRouter 키를 환경 변수, 저장소 루트의 .env 순서로 찾는다.

    키는 요청의 머리말에만 쓴다. 화면, 저장 파일, 오류 글에는 적지 않는다.
    """
    environ = os.environ if environ is None else environ
    key = str(environ.get(KEY_NAME, "")).strip()
    env_file = ROOT_ENV if env_file is None else Path(env_file)
    if not key and env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            if line.strip().startswith(KEY_NAME + "="):
                key = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not key or key.startswith("paste"):
        raise JevError(f"OpenRouter 키가 없습니다. 저장소 루트의 .env에 {KEY_NAME}=... 줄을 적으세요.")
    return key


def post(request: dict, key: str, opener: Callable = urllib.request.urlopen) -> dict:
    """요청 하나를 OpenRouter에 보내고 응답을 받는다."""
    http = urllib.request.Request(
        config.JEV_URL,
        data=json.dumps(request).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with opener(http, timeout=config.JEV_TIMEOUT) as response:
            text = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:300].replace(key, "***")
        raise JevError(f"요청이 실패했습니다 (HTTP {error.code}): {detail}") from None
    except OSError as error:  # 접속 실패, 시간 초과
        reason = str(getattr(error, "reason", error)).replace(key, "***")
        raise JevError(f"OpenRouter에 닿지 못했습니다: {reason}") from None
    try:
        data = json.loads(text)
    except ValueError:
        raise JevError("응답이 JSON이 아닙니다") from None
    if not isinstance(data, dict):
        raise JevError("응답을 읽을 수 없습니다")
    return data


def call(request: dict, transport: Transport | None = None) -> tuple[dict, float]:
    """Jev를 한 번 부른다. (응답, 걸린 시간)을 준다."""
    if transport is None:
        key = read_key()

        def transport(body: dict) -> dict:
            return post(body, key)

    start = time.perf_counter()
    response = transport(request)
    return response, time.perf_counter() - start


def to_result(request: dict, response: dict, seconds: float) -> Result:
    answers = read_answers(request["questions"], response)
    usage = response.get("usage")
    cost = usage.get("cost") if isinstance(usage, dict) else None
    if isinstance(cost, bool) or not isinstance(cost, (int, float)):
        cost = None
    return Result(answers, str(response.get("model") or request["model"]), cost, seconds)


def ask(state: dict, questions: dict[str, dict], *, model: str | None = None, transport: Transport | None = None) -> Result:
    """글(state)에 대한 질문들을 Jev에게 한 번 묻는다."""
    request = build_request(state, questions, model)
    response, seconds = call(request, transport)
    return to_result(request, response, seconds)


def request_key(request: dict) -> str:
    """모델, 글, 질문이 같은 요청이면 같은 값이 나오는 이름."""
    text = json.dumps(request, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _kept(response: dict) -> dict:
    """응답에서 저장할 것만 고른다: 답, 모델 이름, 비용."""
    kept = {"answers": response["answers"]}
    if response.get("model"):
        kept["model"] = response["model"]
    usage = response.get("usage")
    if isinstance(usage, dict) and "cost" in usage:
        kept["usage"] = {"cost": usage["cost"]}
    return kept


def load_cache(path: Path) -> dict[str, dict]:
    """저장본 파일(한 줄에 요청 하나)을 읽어 요청 이름별 응답을 준다. 파일이 없으면 비어 있다."""
    path = Path(path)
    known: dict[str, dict] = {}
    if not path.exists():
        return known
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
            known[entry["key"]] = entry["response"]
        except (ValueError, KeyError, TypeError):
            raise JevError(f"저장본을 읽을 수 없습니다: {path.name} {number}번째 줄") from None
    return known


def append_cache(path: Path, key: str, request: dict, response: dict) -> None:
    """저장본 파일 끝에 요청과 응답을 한 줄로 적는다. 키(OpenRouter)는 요청에 들어 있지 않다."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"key": key, "request": request, "response": response}
    with open(path, "a", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


class Jev:
    """Jev에게 묻는 창구. 같은 요청은 한 번만 부른다.

    mode는 LIVE, RECORD, REPLAY 중 하나다(위의 설명 참고).
    LIVE에서는 저장본 파일을 쓰지 않는다. 실제 사용자가 적은 글을 남기지 않기 위해서다.
    calls는 이 객체가 Jev를 실제로 부른 횟수다.
    """

    def __init__(
        self,
        mode: str = LIVE,
        cache_file: Path | None = None,
        transport: Transport | None = None,
        model: str | None = None,
        pause: float = 0.0,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if mode not in (LIVE, RECORD, REPLAY):
            raise ValueError(f"알 수 없는 방식입니다: {mode}")
        if mode == LIVE and cache_file is not None:
            raise ValueError("LIVE에서는 저장본 파일을 쓰지 않습니다")
        if mode != LIVE and cache_file is None:
            raise ValueError("저장본 파일이 필요합니다")
        self.mode = mode
        self.model = model or config.JEV_MODEL
        self.transport = transport
        self.cache_file = None if cache_file is None else Path(cache_file)
        self.pause, self._sleep = pause, sleep  # 실제로 이어서 부를 때 사이에 쉬는 시간(초)
        self.calls = 0
        self._known = {} if self.cache_file is None else load_cache(self.cache_file)

    def ask(self, state: dict, questions: dict[str, dict]) -> Result:
        request = build_request(state, questions, self.model)
        key = request_key(request)
        if key in self._known:
            return to_result(request, self._known[key], 0.0)
        if self.mode == REPLAY:
            raise JevError(f"저장본에 없는 질문입니다 ({self.cache_file.name}): {', '.join(questions)}")
        if self.calls and self.pause:
            self._sleep(self.pause)
        response, seconds = call(request, self.transport)
        self.calls += 1
        result = to_result(request, response, seconds)  # 읽을 수 없는 답은 여기서 오류가 나고 저장되지 않는다
        kept = _kept(response)
        self._known[key] = kept
        if self.mode == RECORD:
            append_cache(self.cache_file, key, request, kept)
        return result
