"""실제 사용자 화면의 안전장치. 화면(app.py)과 따로 두어 자동으로 시험한다.

- 답의 길이를 자른다. 긴 글을 붙여 넣어 Jev 사용량을 늘리지 못하게 한다.
- 앱 전체가 정해진 시간 안에 Jev를 부르는 횟수에 상한을 둔다. 새로 고침을 되풀이해도 상한은 그대로다.
- 오류에서 화면 밖(터미널)에 적을 짧은 원인만 고른다. Jev가 돌려준 본문은 넣지 않는다.
"""

from __future__ import annotations

import threading
import time
import unicodedata
from collections import deque
from typing import Callable

from . import config


def clean_answer(text: str) -> str:
    """사용자가 적은 글을 Jev에 넘기기 전에 다듬는다: 제어 문자를 빼고, 앞뒤 공백을 떼고, 길이를 자른다."""
    kept = "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch) != "Cc")
    return kept.strip()[: config.MAX_ANSWER_CHARS]


class Budget:
    """정해진 시간(window초) 안에 limit번까지만 허락한다. 여러 사용자가 함께 쓴다."""

    def __init__(self, limit: int, window: float, clock: Callable[[], float] = time.monotonic):
        self.limit, self.window, self._clock = limit, window, clock
        self._times: deque[float] = deque()
        self._lock = threading.Lock()

    def allow(self) -> bool:
        """한 번 써도 되는지 답하고, 된다면 쓴 것으로 센다."""
        now = self._clock()
        with self._lock:
            while self._times and now - self._times[0] >= self.window:
                self._times.popleft()
            if len(self._times) >= self.limit:
                return False
            self._times.append(now)
            return True


SHARED = Budget(config.LIVE_CALLS_PER_HOUR, 3600.0)  # 앱 전체가 함께 쓰는 한 시간 상한


def brief(error: Exception) -> str:
    """오류에서 첫 쌍점 앞의 짧은 원인만 준다. 예: '요청이 실패했습니다 (HTTP 429)'."""
    return str(error).split(":")[0]
