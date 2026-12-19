"""Jev 반복 확인 시험. 네트워크를 쓰지 않는다. 응답은 시험용으로 지어낸 것이다."""

import importlib.util
from pathlib import Path

import pytest

from tastemap import consistency, jev

TOOL = Path(__file__).resolve().parent.parent / "tools" / "check_jev_consistency.py"
STATE = {"user_text": "느린 영화를 끝까지 본다."}
QUESTIONS = {
    "fits": jev.noul("`user_text`를 쓴 사람은 느린 영화를 좋아한다."),
    "which": jev.choice("`user_text`에 가까운 것은?", {"a": "느림", "b": "빠름"}),
}


def response(fits, a, cost=0.001):
    return {
        "model": "test/model",
        "answers": {
            "fits": {"noul": fits},
            "which": {"choice": "a" if a >= 0.5 else "b", "probabilities": {"a": a, "b": round(1 - a, 6)}},
        },
        "usage": {"cost": cost},
    }


class Series:
    """부를 때마다 다음 응답을 주는 가짜 Jev."""

    def __init__(self, *responses):
        self.responses, self.count = list(responses), 0

    def __call__(self, request):
        self.count += 1
        return self.responses[self.count - 1]


def test_spread_is_the_widest_gap_of_one_item():
    same = [jev.Answer("noul", 0.8, {"true": 0.8, "false": 0.2})] * 3
    assert consistency.spread(same) == 0
    moved = [
        jev.Answer("choice", "a", {"a": 0.6, "b": 0.4}),
        jev.Answer("choice", "a", {"a": 0.7, "b": 0.3}),
        jev.Answer("choice", "b", {"a": 0.4, "b": 0.6}),
    ]
    assert consistency.spread(moved) == pytest.approx(0.3)


def test_run_check_calls_the_same_request_each_time_and_sums_up():
    fake = Series(response(0.80, 0.9), response(0.82, 0.9), response(0.81, 0.6))
    naps = []
    result = consistency.run_check(STATE, QUESTIONS, 3, 0.05, transport=fake, pause=2.0, sleep=naps.append)
    assert fake.count == 3
    assert naps == [2.0, 2.0]
    assert result["model"] == "test/model"
    fits, which = result["questions"]
    assert fits["values"] == [0.80, 0.82, 0.81]
    assert fits["spread"] == pytest.approx(0.02) and fits["same"] is True
    assert which["spread"] == pytest.approx(0.3) and which["same"] is False
    assert which["probabilities"][2] == {"a": 0.6, "b": 0.4}
    assert result["same"] is False
    assert result["cost"] == pytest.approx(0.003)
    assert len(result["seconds"]) == 3


def test_run_check_passes_when_every_answer_stays_within_the_limit():
    fake = Series(response(0.8, 0.9, None), response(0.8, 0.9, None))
    result = consistency.run_check(STATE, QUESTIONS, 2, 0.05, transport=fake)
    assert result["same"] is True
    assert result["cost"] is None


def test_run_check_stops_at_an_unreadable_answer():
    with pytest.raises(jev.JevError):
        consistency.run_check(STATE, QUESTIONS, 3, 0.05, transport=Series(response(0.8, 0.9), {"error": "rate limited"}))


def test_tool_sample_holds_one_question_of_each_kind():
    spec = importlib.util.spec_from_file_location("check_jev_consistency", TOOL)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    request = jev.build_request(tool.STATE, tool.sample_questions())
    assert sorted(q["type"] for q in request["questions"].values()) == ["choice", "noul", "score"]
