"""Jev 요청 만들기와 응답 읽기 시험. 네트워크를 쓰지 않는다. 응답은 시험용으로 지어낸 것이다."""

import pytest

from tastemap import config, jev

STATE = {"user_text": "글자는 한 가지만 쓰고 여백이 넓은 포스터가 좋다."}
QUESTIONS = {
    "fits": jev.noul("`user_text`를 쓴 사람은 절제된 디자인을 좋아한다."),
    "which": jev.choice("`user_text`에 가장 가까운 것은?", {"a": "절제", "b": "과장", "c": "둘 다 아님"}),
    "how": jev.score("`user_text`는 얼마나 분명한가?", ["흐릿하다", "보통이다", "분명하다"]),
}
RESPONSE = {
    "model": "test/model",
    "answers": {
        "fits": {"type": "noul", "noul": 0.9},
        "which": {"type": "choice", "choice": "a", "confidence": 0.7, "probabilities": {"a": 0.7, "b": 0.1, "c": 0.2}},
        "how": {"type": "score", "score": 1.6, "probabilities": {"0": 0.1, "1": 0.2, "2": 0.7}},
    },
    "usage": {"cost": 0},
}


def test_question_builders_make_the_three_kinds():
    assert QUESTIONS["fits"] == {"type": "noul", "instructions": "`user_text`를 쓴 사람은 절제된 디자인을 좋아한다."}
    assert QUESTIONS["which"]["type"] == "choice"
    assert list(QUESTIONS["which"]["criteria"]) == ["a", "b", "c"]
    assert QUESTIONS["how"]["criteria"] == ["흐릿하다", "보통이다", "분명하다"]


def test_choice_and_score_need_two_or_more_items():
    with pytest.raises(ValueError):
        jev.choice("하나뿐", {"a": "보기"})
    with pytest.raises(ValueError):
        jev.score("하나뿐", ["단계"])


def test_build_request_takes_the_model_from_config():
    request = jev.build_request(STATE, QUESTIONS)
    assert request == {"model": config.JEV_MODEL, "state": STATE, "questions": QUESTIONS}
    assert jev.build_request(STATE, QUESTIONS, "other/model")["model"] == "other/model"


def test_build_request_rejects_no_question_and_unknown_kind():
    with pytest.raises(ValueError):
        jev.build_request(STATE, {})
    with pytest.raises(ValueError):
        jev.build_request(STATE, {"q": {"type": "essay", "instructions": "길게 써라"}})


def test_read_answers_gives_probabilities_for_each_kind():
    answers = jev.read_answers(QUESTIONS, RESPONSE)
    assert answers["fits"].value == 0.9
    assert answers["fits"].probabilities == {"true": 0.9, "false": pytest.approx(0.1)}
    assert answers["which"].value == "a"
    assert answers["which"].probabilities == {"a": 0.7, "b": 0.1, "c": 0.2}
    assert answers["how"].value == 1.6
    assert answers["how"].probabilities == {0: 0.1, 1: 0.2, 2: 0.7}


def test_missing_options_and_levels_count_as_zero():
    response = {
        "answers": {
            "fits": {"noul": 1},
            "which": {"choice": "b", "probabilities": {"b": 1.0}},
            "how": {"score": 0, "probabilities": {"0": 1.0}},
        }
    }
    answers = jev.read_answers(QUESTIONS, response)
    assert answers["which"].probabilities == {"a": 0.0, "b": 1.0, "c": 0.0}
    assert answers["how"].probabilities == {0: 1.0, 1: 0.0, 2: 0.0}


@pytest.mark.parametrize(
    "response",
    [
        {"error": "no credit"},
        {"answers": {"fits": {"noul": 0.9}}},
        {"answers": {**RESPONSE["answers"], "fits": {"noul": 1.4}}},
        {"answers": {**RESPONSE["answers"], "fits": {"type": "choice", "choice": "a"}}},
        {"answers": {**RESPONSE["answers"], "which": {"choice": "z", "probabilities": {"a": 1.0}}}},
        {"answers": {**RESPONSE["answers"], "which": {"choice": "a"}}},
        {"answers": {**RESPONSE["answers"], "how": {"score": 5, "probabilities": {"0": 1.0}}}},
        {"answers": {**RESPONSE["answers"], "how": {"score": 1, "probabilities": {"7": 1.0}}}},
        "글자만 온 응답",
    ],
)
def test_unreadable_responses_are_errors(response):
    with pytest.raises(jev.JevError):
        jev.read_answers(QUESTIONS, response)
