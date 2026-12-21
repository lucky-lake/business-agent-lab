"""에이전트가 사용자에게 하는 질문.

질문은 글로만 한다. 취향 노트의 특징과 대표 예에서 만들고, 그 취향의 이름은 질문에 넣지 않는다.
노트의 문장을 그대로 내보이지 않고, 그 문장 바로 아래에 적어 둔 묻는 말로 요소를 하나씩 묻는다.
음악도 곡이나 아티스트의 이름으로만 묻는다.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import config
from .vault import Taste

OPENING_ID = "opening"
OPENING_TEXT = (
    "요즘 좋아하거나 자꾸 찾게 되는 것을 떠오르는 대로 적어 주세요. "
    "음악, 영화, 사진, 디자인, 공간 무엇이든 좋습니다. 왜 끌리는지도 한 줄 적어 주세요."
)
# 답을 적는 칸에 흐리게 보여주는 짧은 안내. 같은 글이 이어서 나오지 않게 여러 개를 두고 돌려 쓴다. Jev에는 보내지 않는다
OPENING_HINTS = ("요즘 끌리시는 게 있으신가요?", "요즘 자꾸 찾게 되는 게 있으신가요?", "요즘 좋아하시는 게 있으신가요?")  # 첫 질문
ANSWER_HINTS = ("어떠신가요?", "끌리시나요?", "편하게 적어 주세요.")  # 그 뒤의 질문


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    taste: str | None  # 이 질문이 살피는 취향. 여는 질문은 None
    lines: tuple[str, ...] = ()  # 이 질문의 바탕이 된 노트 문장(특징, 대표 예). 여는 질문은 비어 있다


def opening() -> Question:
    """처음에 자유롭게 적게 하는 질문."""
    return Question(OPENING_ID, OPENING_TEXT, None)


def answer_hint(question: Question, count: int) -> str:
    """답을 적는 칸의 안내를 고른다. count가 하나 늘면 다음 글로 넘어간다."""
    hints = OPENING_HINTS if question.id == OPENING_ID else ANSWER_HINTS
    return hints[count % len(hints)]


def hides_name(taste: Taste, text: str) -> bool:
    """글에 그 취향의 이름(한국어, 영어)이 들어 있지 않은지 본다."""
    lowered = text.lower()
    names = [taste.name.lower(), taste.name_en.lower()]
    return not any(name and name in lowered for name in names)


def elements(taste: Taste) -> list[tuple[str, str]]:
    """이 취향을 살필 때 물을 수 있는 것: (묻는 말, 그 바탕이 된 노트 문장). 특징을 먼저, 대표 예를 다음에 둔다.

    묻는 말이 적히지 않은 문장은 묻지 않는다. 묻는 말에 이름이 드러나는 것도 뺀다.
    """
    found = [(taste.asks[line], line) for line in [*taste.features, *taste.examples] if line in taste.asks]
    return [(ask, line) for ask, line in found if hides_name(taste, ask)]


def probe(taste: Taste, index: int = 0) -> Question | None:
    """취향 하나를 살피는 index번째 질문. 질문마다 다른 요소를 PROBE_FEATURES개씩 묻는다.

    물을 요소가 남아 있지 않으면 만들지 않는다.
    """
    found = elements(taste)[index * config.PROBE_FEATURES : (index + 1) * config.PROBE_FEATURES]
    if not found:
        return None
    text = " ".join(ask for ask, _ in found)
    return Question(f"probe:{taste.name}:{index + 1}", text, taste.name, tuple(line for _, line in found))


def bank(tastes: list[Taste]) -> list[Question]:
    """에이전트가 고를 수 있는 질문 전체: 여는 질문 하나와 취향마다 PROBES_PER_TASTE개까지."""
    probes = [probe(taste, index) for taste in tastes for index in range(config.PROBES_PER_TASTE)]
    return [opening(), *[question for question in probes if question]]
