"""사용자를 만나는 에이전트.

사용자의 답을 Jev에 넘겨 취향마다 가까운 정도를 확률로 받고, 이를 쌓아 가중치로 쓴다.
가중치와 지도(노트의 이웃 취향)를 보고 세 가지를 스스로 정한다.

  다음 질문        가중치가 높은 취향을 확인할지, 아직 살피지 않은 먼 영역을 볼지,
                  맞다고 한 이름의 이웃을 확인할지
  이름을 말할 시점  기준값을 넘은 취향이 있으면 이름을 말하고, 없으면 계속 묻는다.
                  더 물을 수 없는 취향은 낮은 기준값을 넘으면 확신이 낮다고 밝히고 이름을 묻는다
  화면 단계        탐색 → 좁히기 → 내 취향 페이지

기준값은 config.py에만 있다. 결정할 때마다 이유를 trace에 남긴다.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from . import config, jev, questions, trace
from .josa import josa
from .questions import Question
from .vault import Taste

EXPLORE, NARROW, PAGE = "탐색", "좁히기", "내 취향 페이지"
ASK, NAME, FINISH = trace.ASK, trace.NAME, trace.FINISH
AGENT, RANDOM = "agent", "random"  # 질문을 고르는 방식. RANDOM은 비교용이다


def logit(p: float) -> float:
    return math.log(p / (1 - p))


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def shift(p: float, asked_directly: bool) -> float:
    """Jev가 준 확률 하나가 가중치(로그 오즈)를 움직이는 크기.

    질문이 바로 그 취향을 물었을 때만 내리고, 그렇지 않으면 올리기만 한다.
    """
    low, high = config.PROBABILITY_FLOOR, 1 - config.PROBABILITY_FLOOR
    change = logit(min(max(p, low), high))
    return change if asked_directly else max(change, 0.0)


# 한두 마디로 답했을 때 Jev에 묻는 문장 끝에 붙이는 읽는 법.
# Jev가 '그렇지'를 '그렇지 않다'의 앞부분으로 읽어 넣었다(2026-12-21에 앰비언트를 묻는 질문에서 0.06, 이 글을 붙이면 0.98)
SHORT_ANSWER_GUIDE = (
    "`answer`가 한두 마디이면 이렇게 읽는다. "
    "그렇다는 뜻: 그렇지, 그치, 응, 어, 네, 맞아, 그럼, ㅇㅇ('그렇지'는 '그렇지 않다'가 아니다). "
    "아니라는 뜻: 아니, 별로, 그닥, 전혀, ㄴㄴ. "
    "잘 모르겠다는 뜻: 글쎄, 딱히, 모르겠어, 음, 그런가."
)


def statement(name: str, question: Question, answer: str) -> str:
    """Jev에 참일 확률을 묻는 문장. 한 취향을 묻는 질문에 한두 마디로 답했으면 읽는 법을 붙인다.

    첫 질문의 답은 그렇다, 아니다로 읽는 글이 아니므로 붙이지 않는다. 긴 답에도 붙이지 않는다.
    """
    text = f"`question`에 `answer`라고 답한 사람은 `tastes`의 '{name}'에 끌린다."
    if question.taste is not None and len(answer.strip()) <= config.SHORT_ANSWER_CHARS:
        text += " " + SHORT_ANSWER_GUIDE
    return text


@dataclass(frozen=True)
class Action:
    kind: str  # ASK, NAME, FINISH
    reason: str
    question: Question | None = None
    name: str | None = None
    weak: bool = False  # 이름을 말하는 기준에는 못 미쳐, 확신이 낮다고 밝히고 묻는 이름
    follows: str | None = None  # 맞다고 한 이름의 이웃을 확인하는 질문이면, 그 이름


@dataclass
class Turn:
    question: Question
    answer: str
    seen: dict[str, float]  # Jev가 준 확률


@dataclass
class Session:
    """한 사람과의 대화 상태. 파일에 저장하지 않는다."""

    evidence: dict[str, float]  # 취향별로 쌓은 근거(로그 오즈)
    turns: list[Turn] = field(default_factory=list)
    named: list[str] = field(default_factory=list)  # 이름을 말한 취향
    confirmed: list[str] = field(default_factory=list)  # 그중 사용자가 맞다고 한 것
    rejected: list[str] = field(default_factory=list)  # 아니라고 한 것
    done: bool = False
    records: list[trace.Record] = field(default_factory=list)


class Agent:
    def __init__(self, tastes: list[Taste], asker: jev.Jev, strategy: str = AGENT, rng: random.Random | None = None):
        self.tastes = {taste.name: taste for taste in tastes}
        self.names = list(self.tastes)
        self.asker = asker
        self.strategy = strategy
        self.rng = rng or random.Random(0)
        self.bank = questions.bank(tastes)

    def start(self) -> Session:
        return Session({name: logit(config.PRIOR_WEIGHT) for name in self.names})

    def weights(self, session: Session) -> dict[str, float]:
        return {name: sigmoid(value) for name, value in session.evidence.items()}

    def neighbors(self, name: str) -> list[str]:
        """지도에서 이 취향과 이어진 취향."""
        return [other for other in self.tastes[name].neighbors if other in self.tastes]

    def stage(self, session: Session) -> str:
        if session.done:
            return PAGE
        weights = self.weights(session)
        open_names = [name for name in self.names if name not in session.named]
        if session.confirmed or any(weights[name] >= config.NARROW_WEIGHT for name in open_names):
            return NARROW
        return EXPLORE

    def _record(self, session: Session, action: str, target: str, reason: str) -> None:
        weights = self.weights(session)
        top = sorted(self.names, key=lambda name: -weights[name])[:3]
        session.records.append(
            trace.Record(
                step=len(session.turns),
                stage=self.stage(session),
                top=tuple((name, round(weights[name], 3)) for name in top),
                action=action,
                target=target,
                reason=reason,
            )
        )

    def next(self, session: Session) -> Action:
        """지금 할 일을 정한다: 질문하기, 이름 말하기, 끝내기."""
        weights = self.weights(session)
        ranked = sorted((name for name in self.names if name not in session.named), key=lambda name: -weights[name])
        asked = {turn.question.id for turn in session.turns}
        left = [question for question in self.bank if question.id not in asked and question.taste not in session.named]
        check = self._near_to_check(session, weights, left) if self.strategy == AGENT else None

        can_name = bool(ranked) and len(session.named) < config.MAX_NAMES
        if can_name and weights[ranked[0]] >= config.NAME_WEIGHT:
            name = ranked[0]
            weight, bar = f"{weights[name]:.2f}", str(config.NAME_WEIGHT)
            reason = f"'{name}'의 가중치가 {weight}{josa(weight, '로')} 기준 {bar}{josa(bar, '을')} 넘어 이름을 말한다."
            action = Action(NAME, reason, name=name)
        elif can_name and not session.confirmed and weights[ranked[0]] >= config.WEAK_NAME_WEIGHT and self._stuck(session, ranked[0], left):
            name = ranked[0]
            weight, low = f"{weights[name]:.2f}", str(config.WEAK_NAME_WEIGHT)
            reason = (
                f"'{name}'{josa(name, '은')} {self._stuck(session, name, left)} 더 물을 수 없다. "
                f"가중치 {weight}{josa(weight, '는')} 기준 {config.NAME_WEIGHT}에 못 미치지만 "
                f"낮은 기준 {low}{josa(low, '은')} 넘어, 확신이 낮다고 밝히고 이름을 묻는다."
            )
            action = Action(NAME, reason, name=name, weak=True)
        elif len(session.named) >= config.MAX_NAMES:
            action = Action(FINISH, f"이름을 {config.MAX_NAMES}개 말했으므로 끝낸다.")
        elif len(session.turns) >= config.MAX_QUESTIONS:
            action = Action(FINISH, f"질문 {config.MAX_QUESTIONS}개를 다 썼으므로 끝낸다.")
        elif not left:
            action = Action(FINISH, "남은 질문이 없어 끝낸다.")
        elif session.confirmed and (not ranked or weights[ranked[0]] < config.NARROW_WEIGHT) and not check:
            bar = str(config.NARROW_WEIGHT)
            action = Action(FINISH, f"맞다고 한 이름이 있고, 남은 취향 중 가중치가 {bar}{josa(bar, '을')} 넘는 것도 더 확인할 이웃도 없어 끝낸다.")
        else:
            choice = self._choose(session, weights, ranked, left, check)
            if choice is None:
                action = Action(FINISH, "맞다고 한 이름이 있고, 가중치가 높은 취향과 그 이웃은 더 물을 것이 없어 끝낸다.")
            else:
                question, reason, follows = choice
                action = Action(ASK, reason, question=question, follows=follows)

        if action.kind == FINISH:
            session.done = True
        self._record(session, action.kind, action.name or (action.question.id if action.question else ""), action.reason)
        return action

    def _stuck(self, session: Session, name: str, left: list[Question]) -> str:
        """이 취향을 더 물을 수 없는 까닭. 더 물을 수 있으면 빈 글을 준다."""
        if len(session.turns) >= config.MAX_QUESTIONS:
            return f"질문 {config.MAX_QUESTIONS}개를 다 써서"
        if all(question.taste != name for question in left):
            return "물을 질문을 다 해서"
        return ""

    def stop(self, session: Session) -> Action:
        """사용자가 더 묻지 말고 결과를 보여 달라고 할 때 끝낸다."""
        action = Action(FINISH, "사용자가 여기까지만 하고 결과를 보겠다고 해서 끝낸다.")
        session.done = True
        self._record(session, FINISH, "", action.reason)
        return action

    def _near_to_check(self, session: Session, weights: dict[str, float], left: list[Question]) -> tuple[str, str] | None:
        """맞다고 한 이름의 지도 이웃 가운데 아직 직접 묻지 않은 것. (이웃, 맞다고 한 이름)을 준다.

        가중치가 높은 것을 먼저, 같으면 분야가 다른 것을 먼저 고른다.
        """
        probed = {turn.question.taste for turn in session.turns}
        ready = {question.taste for question in left}
        found = [
            (near, name)
            for name in session.confirmed
            for near in self.neighbors(name)
            if near not in session.named and near not in probed and near in ready
        ]
        if not found:
            return None
        return max(found, key=lambda pair: (weights[pair[0]], self.tastes[pair[0]].field != self.tastes[pair[1]].field))

    def _choose(
        self, session: Session, weights: dict[str, float], ranked: list[str], left: list[Question], check: tuple[str, str] | None
    ) -> tuple[Question, str, str | None] | None:
        """다음 질문을 고른다. (질문, 이유, 이웃 확인이면 맞다고 한 이름)을 준다. 물을 것이 없으면 None."""
        if self.strategy == RANDOM:
            return self.rng.choice(left), "비교용: 남은 질문 중 하나를 무작위로 고른다.", None
        first = next((question for question in left if question.taste is None), None)
        if first and not session.turns:
            return first, "받은 답이 아직 없어 첫 질문을 한다.", None
        probes: dict[str, Question] = {}  # 취향마다 아직 하지 않은 첫 질문
        for question in left:
            if question.taste and question.taste not in probes:
                probes[question.taste] = question
        candidates = [name for name in ranked if name in probes]
        if not candidates:
            return first, "취향을 묻는 질문이 남지 않아 첫 질문을 한다.", None
        probed = [turn.question.taste for turn in session.turns if turn.question.taste]

        top = ranked[0]
        if weights[top] >= config.NARROW_WEIGHT:
            if top in probes:
                how = "다른 특징으로 한 번 더 확인한다." if top in probed else "직접 확인한다."
                return probes[top], f"가중치가 가장 높은 '{top}'({weights[top]:.2f}){josa(top, '을')} {how}", None
            near = [name for name in self.neighbors(top) if name in probes and name not in session.named]
            if near:
                name = max(near, key=lambda item: weights[item])
                return probes[name], f"'{top}'{josa(top, '은')} 이미 물었으므로, 지도에서 이웃인 '{name}'{josa(name, '을')} 확인한다.", None

        if check:
            name, of = check
            other = " 분야가 다른" if self.tastes[name].field != self.tastes[of].field else ""
            return probes[name], f"'{of}'{josa(of, '이')} 맞다고 했으므로, 지도에서 이웃인{other} '{name}'도 끌리는지 확인한다.", of
        if session.confirmed:
            return None  # 맞다고 한 이름이 있으면 먼 영역은 더 살피지 않는다

        covered = set(probed) | {other for name in probed for other in self.neighbors(name)}
        far = [name for name in candidates if name not in covered]
        if far:
            name = far[0]
            return probes[name], f"기준을 넘는 취향이 없어, 물은 취향과 그 이웃이 아닌 것 중 가중치가 가장 높은 '{name}'({weights[name]:.2f}){josa(name, '을')} 묻는다.", None
        name = candidates[0]
        return probes[name], f"물은 취향과 그 이웃만 남아, 그중 가중치가 가장 높은 '{name}'({weights[name]:.2f}){josa(name, '을')} 묻는다.", None

    def observe(self, session: Session, question: Question, answer: str) -> dict[str, float]:
        """사용자의 답을 Jev에 넘기고, 받은 확률을 가중치에 쌓는다.

        여는 질문의 답은 가중치를 올리기만 한다. 자유롭게 적은 글에 어떤 취향이 나오지 않았다고 해서
        그 취향이 아니라고 볼 수는 없기 때문이다. 한 취향을 묻는 질문에서 그 이웃에 대한 답도 같은 까닭으로 올리기만 한다.
        """
        if question.taste is None:
            targets = self.names
        else:
            targets = [question.taste, *self.neighbors(question.taste)]
        state = {
            "question": question.text,
            "answer": answer,
            "tastes": {name: self.tastes[name].description for name in targets},
        }
        asks = {name: jev.noul(statement(name, question, answer)) for name in targets}
        result = self.asker.ask(state, asks)
        seen = {}
        for name in targets:
            p = float(result.answers[name].value)
            seen[name] = p
            session.evidence[name] += shift(p, name == question.taste)  # 이 질문이 바로 이 취향을 물었는지에 따라 다르게 쌓는다
        session.turns.append(Turn(question, answer, seen))
        best = max(seen, key=seen.get)
        self._record(session, trace.ANSWER, question.id, f"Jev가 취향 {len(seen)}개의 확률을 줌. 가장 높은 것은 '{best}'({seen[best]:.2f}).")
        return seen

    def judge(self, session: Session, name: str, yes: bool) -> None:
        """말한 이름에 대한 사용자의 답("맞다", "아니다")을 반영한다. "아니다"도 관찰로 삼는다."""
        session.named.append(name)
        if yes:
            session.confirmed.append(name)
            self._record(session, trace.ANSWER, name, f"사용자가 '{name}'{josa(name, '이')} 맞다고 답함.")
        else:
            session.rejected.append(name)
            session.evidence[name] += logit(config.PROBABILITY_FLOOR)
            self._record(session, trace.ANSWER, name, f"사용자가 '{name}'{josa(name, '은')} 아니라고 답함. 가중치를 낮추고 다시 좁힌다.")
