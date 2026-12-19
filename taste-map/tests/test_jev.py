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


# --- 부르기. 키와 응답은 시험용으로 지어낸 것이다.

KEY = "sk-test-0000"


class FakeHttp:
    """urlopen 대신 넣는다. 받은 요청을 기억하고 정해 둔 글을 돌려준다."""

    def __init__(self, text="", error=None):
        self.text, self.error, self.seen = text, error, None

    def __call__(self, http, timeout):
        self.seen = http
        if self.error:
            raise self.error
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.text.encode("utf-8")


def test_read_key_looks_at_environment_then_env_file(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text('OTHER=1\nOPENROUTER_API_KEY="from-file"\n', encoding="utf-8")
    assert jev.read_key({"OPENROUTER_API_KEY": " from-env "}, env_file) == "from-env"
    assert jev.read_key({}, env_file) == "from-file"


@pytest.mark.parametrize("text", [None, "", "OPENROUTER_API_KEY=\n", "OPENROUTER_API_KEY=paste-your-key-here\n"])
def test_missing_key_is_an_error(tmp_path, text):
    env_file = tmp_path / ".env"
    if text is not None:
        env_file.write_text(text, encoding="utf-8")
    with pytest.raises(jev.JevError):
        jev.read_key({}, env_file)


def test_post_sends_the_request_with_the_key_in_the_header():
    import json

    http = FakeHttp(json.dumps(RESPONSE))
    request = jev.build_request(STATE, QUESTIONS)
    assert jev.post(request, KEY, opener=http) == RESPONSE
    assert http.seen.full_url == config.JEV_URL
    assert http.seen.get_header("Authorization") == f"Bearer {KEY}"
    assert json.loads(http.seen.data) == request
    assert KEY not in http.seen.data.decode()


def test_failed_requests_are_errors_without_the_key():
    import io
    import urllib.error

    request = jev.build_request(STATE, QUESTIONS)
    refused = urllib.error.HTTPError(config.JEV_URL, 402, "Payment Required", {}, io.BytesIO(f"no credit for {KEY}".encode()))
    with pytest.raises(jev.JevError) as caught:
        jev.post(request, KEY, opener=FakeHttp(error=refused))
    assert "402" in str(caught.value) and KEY not in str(caught.value)
    with pytest.raises(jev.JevError):
        jev.post(request, KEY, opener=FakeHttp(error=urllib.error.URLError("no route")))
    with pytest.raises(jev.JevError):
        jev.post(request, KEY, opener=FakeHttp(error=TimeoutError()))
    with pytest.raises(jev.JevError):
        jev.post(request, KEY, opener=FakeHttp("<html>not json</html>"))
    with pytest.raises(jev.JevError):
        jev.post(request, KEY, opener=FakeHttp("[1, 2]"))


def test_ask_returns_answers_model_cost_and_time():
    seen = []

    def transport(request):
        seen.append(request)
        return RESPONSE

    result = jev.ask(STATE, QUESTIONS, transport=transport)
    assert seen == [jev.build_request(STATE, QUESTIONS)]
    assert result.answers["fits"].value == 0.9
    assert result.model == "test/model"
    assert result.cost == 0
    assert result.seconds >= 0


def test_ask_fails_when_the_response_has_no_answers():
    with pytest.raises(jev.JevError):
        jev.ask(STATE, QUESTIONS, transport=lambda request: {"error": {"message": "rate limited"}})


def test_result_without_model_or_cost_falls_back():
    result = jev.ask(STATE, QUESTIONS, model="asked/model", transport=lambda request: {"answers": RESPONSE["answers"]})
    assert result.model == "asked/model"
    assert result.cost is None
