"""에이전트의 결정 기록. 결정할 때마다 무엇을 보고 왜 그렇게 골랐는지 남긴다.

실제 사용자의 기록은 화면에만 보여주고 저장하지 않는다. 가상 사용자의 기록만 data/results에 남긴다.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .josa import josa

ASK, NAME, FINISH, ANSWER = "질문", "이름 말하기", "끝내기", "답 반영"
HIDDEN = "어떤 취향"  # 아직 말하지 않은 이름 대신 보여주는 말


@dataclass(frozen=True)
class Record:
    step: int  # 지금까지 한 질문 수
    stage: str  # 화면 단계
    top: tuple  # 그때 가중치가 높았던 취향 (이름, 가중치) 3개
    action: str  # ASK, NAME, FINISH, ANSWER 중 하나
    target: str  # 질문의 id나 취향 이름
    reason: str  # 왜 그렇게 골랐는지

    def as_dict(self) -> dict:
        return asdict(self)


def masked(record: Record, names: list[str], shown: list[str]) -> str:
    """아직 말하지 않은 취향의 이름을 가린 이유 글. 질문하는 동안 화면에 보여줄 때 쓴다.

    이름 뒤(가중치를 적은 괄호가 있으면 그 뒤)에 붙은 조사는 가린 말의 받침에 맞게 바꾼다.
    """
    text = record.reason
    for name in sorted(names, key=len, reverse=True):
        if name not in shown:
            text = re.sub(rf"'{re.escape(name)}'(\(\d+\.\d+\))?(?:([은는이가을를])(?= ))?", _hide, text)
    return text


def _hide(found: re.Match) -> str:
    number, particle = found.group(1) or "", found.group(2)
    return HIDDEN + number + (josa(HIDDEN, particle) if particle else "")
