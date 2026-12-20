"""가상 사용자 시험. 네트워크를 쓰지 않는다. 취향과 Jev의 답은 시험용으로 지어낸 것이다."""

import random

from tastemap import agent, config, jev, questions, simulate
from tastemap.vault import Taste


TOKENS = {"가람": "빨강", "나래": "파랑", "다솜": "노랑", "라온": "초록", "마루": "보라", "바다": "하양"}


def taste(name, neighbors=()):
    token = TOKENS[name]
    features = [f"{token} 빛의 첫 특징", f"{token} 빛의 둘째 특징", f"{token} 빛의 셋째 특징"]
    return Taste(
        name,
        name_en=f"{name}-en",
        summary=f"{name} 설명",
        features=features,
        examples=[f"{token} 화가의 그림"],
        neighbors=list(neighbors),
        asks={line: f"{line}에 끌리나요?" for line in features[:2]},  # 셋째 특징에는 묻는 말을 적지 않았다
    )


TASTES = [taste("가람", ["나래"]), taste("나래", ["가람"]), taste("다솜"), taste("라온"), taste("마루"), taste("바다")]


def mind(request):
    """가짜 Jev. 답에 그 취향의 낱말이 들어 있거나 끌린다고 하면 높게, 끌리지 않는다고 하면 낮게 답한다."""
    state = request["state"]
    opening = state["question"] == questions.OPENING_TEXT
    probed = None if opening else next(iter(state["tastes"]))
    answers = {}
    for name in request["questions"]:
        if opening:
            p = 0.9 if TOKENS[name] in state["answer"] else 0.4
        elif name != probed:
            p = 0.5
        else:
            p = {simulate.YES: 0.95, simulate.LUKEWARM: 0.7, simulate.NO: 0.05}[state["answer"]]
        answers[name] = {"noul": p}
    return {"answers": answers}


def test_user_answers_from_the_note_without_the_name():
    by_example = simulate.User("가람", "대표 예", simulate.opening_text(TASTES[0], "대표 예"), True)
    assert by_example.opening == "요즘 이런 것을 자주 찾아요. 빨강 화가의 그림"
    assert simulate.opening_text(TASTES[0], "특징") == "이런 것이 좋아요. 빨강 빛의 셋째 특징"  # 에이전트가 묻지 않는 특징
    assert simulate.opening_text(TASTES[0], "모름") == simulate.VAGUE
    assert by_example.answer(questions.opening()) == by_example.opening
    assert by_example.answer(questions.probe(TASTES[0])) == simulate.YES
    assert by_example.answer(questions.probe(TASTES[2])) == simulate.NO
    unsure = simulate.User("가람", "모름", simulate.VAGUE, False)
    assert unsure.answer(questions.probe(TASTES[0])) == simulate.LUKEWARM


def test_make_users_is_repeatable_and_covers_every_taste():
    users = simulate.make_users(TASTES, 30, seed=7)
    assert users == simulate.make_users(TASTES, 30, seed=7)
    assert users != simulate.make_users(TASTES, 30, seed=8)
    assert [user.target for user in users[:6]] == [t.name for t in TASTES]
    assert {user.opening_kind for user in users} == set(simulate.OPENINGS)
    assert any(not user.firm for user in users) and any(user.firm for user in users)


def test_run_stops_when_the_target_is_found():
    bot = agent.Agent(TASTES, jev.Jev(transport=mind))
    user = simulate.User("다솜", "대표 예", simulate.opening_text(TASTES[2], "대표 예"), True)
    row, records = simulate.run(bot, user)
    assert row == {"found": True, "asked": 2, "questions": 2, "names": ["다솜"]}
    assert records[-1]["reason"] == "사용자가 '다솜'이 맞다고 답함."


def test_a_lukewarm_user_is_found_by_asking_the_name_with_low_confidence():
    bot = agent.Agent(TASTES, jev.Jev(transport=mind))
    row, records = simulate.run(bot, simulate.User("다솜", "모름", simulate.VAGUE, False))
    assert row["found"] is True and row["names"] == ["다솜"]
    assert any("확신이 낮다고" in record["reason"] for record in records)


def test_a_user_never_found_counts_as_the_maximum(monkeypatch):
    monkeypatch.setattr(config, "MAX_QUESTIONS", 4)
    never = jev.Jev(transport=lambda request: {"answers": {name: {"noul": 0.5} for name in request["questions"]}})
    row, _ = simulate.run(agent.Agent(TASTES, never), simulate.User("다솜", "모름", simulate.VAGUE, True))
    assert row["found"] is False and row["asked"] == 4 and row["questions"] == 4


def test_agent_needs_fewer_questions_than_random_asking():
    asker = jev.Jev(transport=mind)
    users = simulate.make_users(TASTES, 60, seed=1)
    result = simulate.compare(TASTES, asker, users, seed=1)
    summary = result["summary"]
    assert summary["users"] == 60 and len(result["rows"]) == 60 and len(result["sample_traces"]) == 3
    assert summary["agent_mean_questions"] < summary["random_mean_questions"]
    assert summary["agent_hit_rate"] >= 0.9 > 0  # 미지근하게 답하면서 여는 글도 없는 사용자는 못 찾을 수 있다
    assert summary["reduction"] > 0
    assert asker.calls < 60  # 같은 답은 한 번만 묻는다


def test_summary_applies_both_lines():
    good = [{"found": True, "questions": 2}] * 9 + [{"found": False, "questions": 12}]
    slow = [{"found": True, "questions": 6}] * 10
    summary = simulate.summarize(good, slow)
    assert summary["agent_mean_questions"] == 3.0 and summary["random_mean_questions"] == 6.0
    assert summary["reduction"] == 0.5 and summary["agent_hit_rate"] == 0.9 and summary["passed"] is True
    assert simulate.summarize(slow, slow)["passed"] is False
    missed = [{"found": False, "questions": 12}] * 5 + [{"found": True, "questions": 1}] * 5
    assert simulate.summarize(missed, [{"found": True, "questions": 12}] * 10)["passed"] is False
