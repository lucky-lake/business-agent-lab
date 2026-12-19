"""Jev 답 저장 시험. 네트워크를 쓰지 않는다. 키와 응답은 시험용으로 지어낸 것이다."""

import json

import pytest

from tastemap import jev

STATE = {"user_text": "조용하고 느린 음악을 틀어 두고 일한다."}
QUESTIONS = {"fits": jev.noul("`user_text`를 쓴 사람은 배경처럼 흐르는 음악을 좋아한다.")}
RESPONSE = {
    "id": "gen-123",
    "model": "test/model",
    "answers": {"fits": {"type": "noul", "noul": 0.8}},
    "usage": {"cost": 0, "prompt_tokens": 40},
}
KEY = "sk-test-0000"


class Counter:
    """가짜 Jev. 부른 횟수를 센다."""

    def __init__(self, response=RESPONSE):
        self.response, self.count = response, 0

    def __call__(self, request):
        self.count += 1
        return self.response


def never(request):
    raise AssertionError("Jev를 부르면 안 되는 곳에서 불렀다")


def test_same_request_is_called_once():
    fake = Counter()
    asker = jev.Jev(transport=fake)
    first = asker.ask(STATE, QUESTIONS)
    second = asker.ask(STATE, QUESTIONS)
    assert fake.count == asker.calls == 1
    assert first.answers == second.answers
    assert second.seconds == 0


def test_different_text_question_or_model_is_a_different_request():
    base = jev.build_request(STATE, QUESTIONS)
    same = jev.build_request(dict(STATE), {"fits": dict(QUESTIONS["fits"])})
    assert jev.request_key(base) == jev.request_key(same)
    others = [
        jev.build_request({"user_text": "다른 글"}, QUESTIONS),
        jev.build_request(STATE, {"fits": jev.noul("다른 문장")}),
        jev.build_request(STATE, QUESTIONS, "other/model"),
    ]
    assert len({jev.request_key(r) for r in [base, *others]}) == 4


def test_live_mode_writes_no_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    jev.Jev(transport=Counter()).ask(STATE, QUESTIONS)
    assert list(tmp_path.iterdir()) == []
    with pytest.raises(ValueError):
        jev.Jev(jev.LIVE, tmp_path / "users.jsonl")


def test_record_mode_saves_and_the_next_run_does_not_call(tmp_path):
    path = tmp_path / "cache" / "map.jsonl"
    first = jev.Jev(jev.RECORD, path, transport=Counter())
    answer = first.ask(STATE, QUESTIONS)
    assert first.calls == 1
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["request"] == jev.build_request(STATE, QUESTIONS)
    assert entry["response"] == {"answers": RESPONSE["answers"], "model": "test/model", "usage": {"cost": 0}}

    again = jev.Jev(jev.RECORD, path, transport=never)
    assert again.ask(STATE, QUESTIONS).answers == answer.answers
    assert again.calls == 0
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1


def test_replay_mode_uses_only_saved_answers(tmp_path):
    path = tmp_path / "map.jsonl"
    jev.Jev(jev.RECORD, path, transport=Counter()).ask(STATE, QUESTIONS)
    replay = jev.Jev(jev.REPLAY, path, transport=never)
    assert replay.ask(STATE, QUESTIONS).answers["fits"].value == 0.8
    with pytest.raises(jev.JevError):
        replay.ask({"user_text": "저장본에 없는 글"}, QUESTIONS)
    assert replay.calls == 0
    with pytest.raises(ValueError):
        jev.Jev(jev.REPLAY)


def test_saved_file_has_no_key(tmp_path):
    class Http:
        def __call__(self, http, timeout):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return json.dumps(RESPONSE).encode()

    path = tmp_path / "map.jsonl"
    asker = jev.Jev(jev.RECORD, path, transport=lambda request: jev.post(request, KEY, opener=Http()))
    asker.ask(STATE, QUESTIONS)
    text = path.read_text(encoding="utf-8")
    assert KEY not in text and "Authorization" not in text


def test_unreadable_answer_is_not_saved(tmp_path):
    path = tmp_path / "map.jsonl"
    asker = jev.Jev(jev.RECORD, path, transport=Counter({"error": "rate limited"}))
    with pytest.raises(jev.JevError):
        asker.ask(STATE, QUESTIONS)
    assert not path.exists()


def test_broken_cache_line_is_an_error(tmp_path):
    path = tmp_path / "map.jsonl"
    path.write_text('{"key": "a", "response": {}}\n{잘린 줄\n', encoding="utf-8")
    with pytest.raises(jev.JevError):
        jev.Jev(jev.REPLAY, path)


def test_pause_comes_only_between_real_calls():
    naps = []
    asker = jev.Jev(transport=Counter(), pause=3.0, sleep=naps.append)
    asker.ask(STATE, QUESTIONS)
    asker.ask(STATE, QUESTIONS)  # 기억한 답이라 부르지 않는다
    assert naps == []
    asker.ask({"user_text": "다른 글"}, QUESTIONS)
    assert naps == [3.0]
