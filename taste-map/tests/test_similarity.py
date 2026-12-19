"""유사도 비교와 노트 연결 시험. 네트워크를 쓰지 않는다. 취향과 응답은 시험용으로 지어낸 것이다."""

import pytest

from tastemap import jev, similarity
from tastemap.vault import Taste

TASTES = [
    Taste("가", group="하나", summary="가 설명"),
    Taste("나", group="하나", summary="나 설명"),
    Taste("다", group="둘", summary="다 설명"),
    Taste("라", group="둘", summary="라 설명"),
    Taste("마", group="셋", summary="마 설명"),
]
NAMES = [taste.name for taste in TASTES]


class Scorer:
    """가짜 Jev. 질문 이름별로 정해 둔 단계 확률을 준다. 정해 두지 않은 쌍은 '비슷하지 않다'로 답한다."""

    def __init__(self, table=None):
        self.table, self.requests = table or {}, []

    def __call__(self, request):
        self.requests.append(request)
        answers = {}
        for name in request["questions"]:
            p = self.table.get(name, [1.0, 0.0, 0.0])
            answers[name] = {
                "score": p[1] + 2 * p[2],
                "probabilities": {str(i): value for i, value in enumerate(p)},
            }
        return {"model": "test/model", "answers": answers}


def test_pick_pairs_takes_every_pair_inside_a_group_first():
    pairs = similarity.pick_pairs(TASTES, 6)
    assert pairs[:2] == [("가", "나"), ("다", "라")]
    assert len(pairs) == len(set(pairs)) == 6
    assert pairs == similarity.pick_pairs(TASTES, 6)
    assert similarity.pick_pairs(TASTES, 1) == [("가", "나")]
    assert len(similarity.pick_pairs(TASTES, 99)) == 10


def test_rest_pairs_leaves_out_rated_pairs_in_either_order():
    rest = similarity.rest_pairs(["가", "나", "다"], [("나", "가")])

    assert rest == [("가", "다"), ("나", "다")]


def test_pairs_file_round_trip_and_bad_value(tmp_path):
    path = tmp_path / "pairs.csv"
    similarity.write_pairs(path, [("가", "나"), ("가", "다")])
    assert similarity.read_pairs(path) == [{"a": "가", "b": "나", "mine": None}, {"a": "가", "b": "다", "mine": None}]
    path.write_text("a,b,mine\n가,나,2\n가,다, 0 \n", encoding="utf-8")
    assert [row["mine"] for row in similarity.read_pairs(path)] == [2, 0]
    path.write_text("a,b,mine\n가,나,3\n", encoding="utf-8")
    with pytest.raises(ValueError):
        similarity.read_pairs(path)


def test_ask_sends_batches_with_only_the_needed_descriptions():
    fake = Scorer({"가 | 나": [0.1, 0.2, 0.7]})
    pairs = [("가", "나"), ("가", "다"), ("라", "마")]
    answers = similarity.ask(jev.Jev(transport=fake), TASTES, pairs, batch=2)
    assert len(fake.requests) == 2
    assert fake.requests[0]["state"] == {"tastes": {"가": "가 설명", "나": "나 설명", "다": "다 설명"}}
    assert list(fake.requests[1]["questions"]) == ["라 | 마"]
    assert fake.requests[0]["questions"]["가 | 나"]["criteria"] == similarity.LEVELS
    assert similarity.level(answers[("가", "나")]) == 2
    assert similarity.level(answers[("라", "마")]) == 0


def test_level_takes_the_lower_step_on_a_tie():
    assert similarity.level(jev.Answer("score", 1.0, {0: 0.2, 1: 0.4, 2: 0.4})) == 1


def test_compare_counts_pairs_with_the_same_level():
    rows = [
        {"a": "가", "b": "나", "mine": 2},
        {"a": "가", "b": "다", "mine": 0},
        {"a": "다", "b": "라", "mine": 1},
        {"a": "라", "b": "마", "mine": None},
    ]
    fake = Scorer({"가 | 나": [0.0, 0.1, 0.9], "다 | 라": [0.0, 0.2, 0.8]})
    answers = similarity.ask(jev.Jev(transport=fake), TASTES, [(r["a"], r["b"]) for r in rows], batch=10)
    result = similarity.compare(rows, answers, needed=0.7)
    assert (result["rated"], result["agree"], result["passed"]) == (3, 2, False)
    assert result["ratio"] == pytest.approx(0.6667, abs=1e-4)
    assert result["pairs"][2] == {"a": "다", "b": "라", "mine": 1, "jev": 2, "jev_score": 1.8, "same": False}
    assert similarity.compare(rows[:2], answers, needed=0.7)["passed"] is True
    assert similarity.compare([], answers, needed=0.7)["passed"] is False


def test_neighbors_keeps_the_closest_ones_above_the_line():
    scores = {("가", "나"): 1.9, ("가", "다"): 1.6, ("가", "라"): 1.7, ("가", "마"): 1.4, ("다", "라"): 0.2}
    found = similarity.neighbors(NAMES, scores, min_score=1.5, limit=2)
    assert found["가"] == [("나", 1.9), ("라", 1.7)]
    assert found["다"] == [("가", 1.6)]
    assert found["마"] == []
