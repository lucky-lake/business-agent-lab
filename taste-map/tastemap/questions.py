"""에이전트가 사용자에게 하는 질문.

질문은 글로만 한다. 취향 노트의 특징과 대표 예에서 만들고, 그 취향의 이름은 질문에 넣지 않는다.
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
PROBE_LEAD = "아래와 같은 것에 끌리나요? 끌리는 정도와 이유를 편하게 적어 주세요."


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    taste: str | None  # 이 질문이 살피는 취향. 여는 질문은 None
    lines: tuple[str, ...] = ()  # 이 질문이 물은 특징 문장. 여는 질문은 비어 있다


def opening() -> Question:
    """처음에 자유롭게 적게 하는 질문."""
    return Question(OPENING_ID, OPENING_TEXT, None)


def hides_name(taste: Taste, text: str) -> bool:
    """글에 그 취향의 이름(한국어, 영어)이 들어 있지 않은지 본다."""
    lowered = text.lower()
    names = [taste.name.lower(), taste.name_en.lower()]
    return not any(name and name in lowered for name in names)


def probe(taste: Taste, index: int = 0) -> Question | None:
    """취향 하나를 살피는 index번째 질문. 질문마다 다른 특징 문장을 쓴다.

    이름이 드러나지 않는 특징 문장이 남아 있지 않으면 만들지 않는다.
    """
    hidden = [line for line in taste.features if hides_name(taste, line)]
    lines = hidden[index * config.PROBE_FEATURES : (index + 1) * config.PROBE_FEATURES]
    if not lines:
        return None
    text = PROBE_LEAD + "\n" + "\n".join(f"· {line}" for line in lines)
    examples = [item for item in taste.examples if hides_name(taste, item)]
    if index < len(examples):
        text += f"\n예: {examples[index]}"
    return Question(f"probe:{taste.name}:{index + 1}", text, taste.name, tuple(lines))


def bank(tastes: list[Taste]) -> list[Question]:
    """에이전트가 고를 수 있는 질문 전체: 여는 질문 하나와 취향마다 PROBES_PER_TASTE개까지."""
    probes = [probe(taste, index) for taste in tastes for index in range(config.PROBES_PER_TASTE)]
    return [opening(), *[question for question in probes if question]]
