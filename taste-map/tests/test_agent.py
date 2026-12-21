"""에이전트 시험. 네트워크를 쓰지 않는다. 취향과 Jev의 답은 시험용으로 지어낸 것이다."""

import random

import pytest

from tastemap import agent, config, jev, questions, trace
from tastemap.vault import Taste


def asked(lines):
    """노트의 문장마다 그 아래에 적어 둔 묻는 말(시험용)."""
    return {line: f"{line}에 끌리나요?" for line in lines}


def taste(name, neighbors=(), group=""):
    features = [f"{name[0]}의 첫 특징", f"{name[0]}의 둘째 특징", f"{name[0]}의 셋째 특징"]
    return Taste(
        name,
        name_en=f"{name}-en",
        field="음악",
        group=group,
        summary=f"{name} 설명",
        features=features,
        examples=[f"{name[0]} 작가의 작품"],
        neighbors=list(neighbors),
        asks=asked(features[:2]),  # 셋째 특징과 대표 예에는 묻는 말을 적지 않았다
    )


TASTES = [taste("가람", ["나래"]), taste("나래", ["가람"]), taste("다솜"), taste("라온")]


class Mind:
    """가짜 Jev. rule(글, 취향 이름)이 주는 값을 그 취향의 확률로 답한다."""

    def __init__(self, rule):
        self.rule, self.requests = rule, []

    def __call__(self, request):
        self.requests.append(request)
        return {"answers": {name: {"noul": self.rule(request["state"], name)} for name in request["questions"]}}


def make(rule, strategy=agent.AGENT, rng=None):
    mind = Mind(rule)
    return agent.Agent(TASTES, jev.Jev(transport=mind), strategy, rng), mind


def likes(target, p=0.9):
    """target 취향만 p로, 나머지는 0.5(알 수 없음)로 답하게 한다."""
    return lambda state, name: p if name == target else 0.5


def test_probe_question_hides_the_name_and_asks_one_written_line():
    question = questions.probe(TASTES[0])
    assert question.id == "probe:가람:1" and question.taste == "가람"
    assert question.text == "가의 첫 특징에 끌리나요?"  # 노트의 문장을 그대로 내보이지 않고, 적어 둔 묻는 말 하나만 묻는다
    second = questions.probe(TASTES[0], 1)
    assert second.id == "probe:가람:2" and second.text == "가의 둘째 특징에 끌리나요?"
    assert questions.probe(TASTES[0], 2) is None  # 묻는 말을 적지 않은 문장은 묻지 않는다
    named = Taste("펑크", name_en="Punk", features=["빠르다.", "시끄럽다."], asks={"빠르다.": "펑크처럼 빠른 것이 좋나요?", "시끄럽다.": "Punk rock이 좋나요?"})
    assert questions.probe(named) is None  # 묻는 말에 이름이 드러나면 묻지 않는다
    assert [q.id for q in questions.bank(TASTES)][:4] == ["opening", "probe:가람:1", "probe:가람:2", "probe:나래:1"]
    assert len(questions.bank(TASTES)) == 1 + 4 * 2


def test_a_question_keeps_the_note_lines_it_is_based_on():
    assert questions.opening().lines == ()
    assert questions.probe(TASTES[0]).lines == ("가의 첫 특징",)
    assert questions.probe(TASTES[0], 1).lines == ("가의 둘째 특징",)


def test_examples_are_asked_after_features_up_to_the_limit(monkeypatch):
    lines = ["첫 줄", "둘째 줄", "첫 예", "둘째 예"]
    full = Taste("마루", features=lines[:2], examples=lines[2:], asks=dict(zip(lines, ["하나?", "둘?", "셋?", "넷?"])))
    assert config.PROBE_FEATURES == 1 and config.PROBES_PER_TASTE == 3
    assert [question.text for question in questions.bank([full])[1:]] == ["하나?", "둘?", "셋?"]  # 취향 하나에 세 번까지
    assert questions.probe(full, 2).lines == ("첫 예",)  # 특징을 먼저, 대표 예를 다음에 묻는다
    monkeypatch.setattr(config, "PROBE_FEATURES", 2)  # 질문 하나에 요소 둘을 묻게 할 수도 있다
    assert questions.probe(full).text == "하나? 둘?" and questions.probe(full).lines == ("첫 줄", "둘째 줄")
    assert questions.probe(full, 1).text == "셋? 넷?" and questions.probe(full, 2) is None


def test_shift_lowers_only_the_taste_asked_directly():
    high = 1 - config.PROBABILITY_FLOOR
    assert agent.shift(0.99, True) == agent.shift(0.99, False) == agent.logit(high)  # 확률은 정해 둔 폭 안으로 자른다
    assert agent.shift(0.2, True) == agent.logit(0.2) < 0
    assert agent.shift(0.2, False) == 0.0  # 바로 묻지 않은 취향은 내리지 않는다


def test_starts_in_explore_with_the_opening_question():
    bot, _ = make(likes("가람"))
    session = bot.start()
    assert bot.stage(session) == agent.EXPLORE
    assert bot.weights(session)["가람"] == pytest.approx(config.PRIOR_WEIGHT)
    action = bot.next(session)
    assert action.kind == agent.ASK and action.question.id == "opening"
    assert session.records[-1].reason == action.reason


def test_opening_asks_about_every_taste_and_a_probe_about_the_taste_and_its_neighbors():
    bot, mind = make(likes("가람"))
    session = bot.start()
    bot.observe(session, questions.opening(), "가람 같은 것이 좋다")
    bot.observe(session, questions.probe(TASTES[0]), "끌린다")
    assert list(mind.requests[0]["questions"]) == ["가람", "나래", "다솜", "라온"]
    assert list(mind.requests[1]["questions"]) == ["가람", "나래"]
    assert mind.requests[1]["state"]["tastes"] == {"가람": TASTES[0].description, "나래": TASTES[1].description}
    assert mind.requests[1]["state"]["answer"] == "끌린다"


def test_weights_cross_the_lines_and_the_stage_follows():
    bot, _ = make(likes("가람"))
    session = bot.start()
    first = bot.next(session)
    bot.observe(session, first.question, "가람 같은 것이 좋다")
    weights = bot.weights(session)
    assert config.NARROW_WEIGHT <= weights["가람"] < config.NAME_WEIGHT
    assert weights["다솜"] == pytest.approx(config.PRIOR_WEIGHT)
    assert bot.stage(session) == agent.NARROW

    second = bot.next(session)
    assert second.kind == agent.ASK and second.question.taste == "가람" and "직접 확인" in second.reason
    bot.observe(session, second.question, "많이 끌린다")
    assert bot.weights(session)["가람"] >= config.NAME_WEIGHT

    third = bot.next(session)
    assert third.kind == agent.NAME and third.name == "가람"
    bot.judge(session, "가람", True)
    near = bot.next(session)  # 맞다고 한 이름의 이웃을 확인한다
    assert near.kind == agent.ASK and near.question.taste == "나래" and near.follows == "가람"
    assert "맞다고 했으므로" in near.reason and bot.stage(session) == agent.NARROW
    bot.observe(session, near.question, "별로")
    last = bot.next(session)
    assert last.kind == agent.FINISH
    assert bot.stage(session) == agent.PAGE
    assert session.confirmed == ["가람"] and len(session.turns) == 3


def test_one_answer_is_not_enough_to_say_a_name():
    bot, _ = make(lambda state, name: 0.999 if name == "가람" else 0.5)
    session = bot.start()
    bot.observe(session, bot.next(session).question, "가람 그 자체가 좋다")
    assert config.NARROW_WEIGHT <= bot.weights(session)["가람"] < config.NAME_WEIGHT
    action = bot.next(session)
    assert action.kind == agent.ASK and action.question.taste == "가람"  # 이름을 말하기 전에 한 번 확인한다
    bot.observe(session, action.question, "많이 끌린다")
    assert bot.next(session).kind == agent.NAME


def test_no_is_an_observation_and_the_agent_narrows_again():
    bot, _ = make(lambda state, name: 0.95 if name == "가람" else 0.5)
    session = bot.start()
    bot.observe(session, bot.next(session).question, "글")
    bot.observe(session, bot.next(session).question, "끌린다")
    assert bot.next(session).name == "가람"
    before = bot.weights(session)["가람"]
    bot.judge(session, "가람", False)
    assert bot.weights(session)["가람"] < before
    assert session.rejected == ["가람"]
    action = bot.next(session)
    assert action.kind == agent.ASK and action.question.taste != "가람"
    assert bot.stage(session) == agent.EXPLORE
    assert "아니라고" in session.records[-2].reason


def test_asks_the_name_with_low_confidence_when_the_taste_has_no_question_left():
    bot, _ = make(lambda state, name: 0.9 if name == "가람" and state["question"] == questions.OPENING_TEXT else 0.5)
    session = bot.start()
    bot.observe(session, bot.next(session).question, "글")
    bot.observe(session, bot.next(session).question, "글쎄요")
    again = bot.next(session)
    assert again.question.id == "probe:가람:2" and "한 번 더" in again.reason
    bot.observe(session, again.question, "글쎄요")
    assert config.WEAK_NAME_WEIGHT <= bot.weights(session)["가람"] < config.NAME_WEIGHT
    action = bot.next(session)
    assert action.kind == agent.NAME and action.name == "가람" and action.weak
    assert "물을 질문을 다 해서" in action.reason and "확신이 낮다고" in action.reason
    bot.judge(session, "가람", False)
    after = bot.next(session)
    assert after.kind == agent.ASK and after.question.taste != "가람"  # 아니라고 하면 다시 묻는다


def test_asks_the_name_with_low_confidence_when_the_questions_run_out(monkeypatch):
    monkeypatch.setattr(config, "MAX_QUESTIONS", 1)
    bot, _ = make(likes("가람"))
    session = bot.start()
    bot.observe(session, bot.next(session).question, "가람 같은 것이 좋다")
    action = bot.next(session)
    assert action.kind == agent.NAME and action.name == "가람" and action.weak
    assert "질문 1개를 다 써서" in action.reason
    bot.judge(session, "가람", True)
    assert bot.next(session).kind == agent.FINISH and session.confirmed == ["가람"]


def test_a_sure_name_is_not_marked_as_low_confidence():
    bot, _ = make(likes("가람"))
    session = bot.start()
    bot.observe(session, bot.next(session).question, "가람 같은 것이 좋다")
    bot.observe(session, bot.next(session).question, "많이 끌린다")
    action = bot.next(session)
    assert action.kind == agent.NAME and not action.weak


def test_checks_a_neighbor_on_the_map_when_the_top_taste_was_already_asked():
    """맞다고 한 이름이 있으면 낮은 확신으로 묻지 않고, 가중치가 높은 취향의 이웃을 확인한다."""

    def rule(state, name):
        if state["question"] == questions.OPENING_TEXT:
            return {"다솜": 0.9, "가람": 0.88}.get(name, 0.5)
        return 0.9 if name == "다솜" else 0.5

    bot, _ = make(rule)
    session = bot.start()
    bot.observe(session, bot.next(session).question, "글")
    bot.observe(session, bot.next(session).question, "많이 끌린다")
    assert bot.next(session).name == "다솜"
    bot.judge(session, "다솜", True)
    bot.observe(session, bot.next(session).question, "글쎄요")
    again = bot.next(session)
    assert again.question.id == "probe:가람:2" and "한 번 더" in again.reason
    bot.observe(session, again.question, "글쎄요")
    assert config.NARROW_WEIGHT <= bot.weights(session)["가람"] < config.NAME_WEIGHT
    action = bot.next(session)
    assert action.kind == agent.ASK and action.question.taste == "나래" and "이웃" in action.reason


def test_an_answer_about_one_taste_does_not_lower_its_neighbors():
    """가람을 묻는 질문의 답으로는 이웃 나래를 깎지 않는다. 나래를 직접 물은 답은 깎는다."""
    bot, _ = make(lambda state, name: 0.9 if name == "가람" else 0.05)
    session = bot.start()
    seen = bot.observe(session, questions.probe(TASTES[0]), "많이 끌린다")
    assert seen["나래"] == 0.05 and bot.weights(session)["나래"] == pytest.approx(config.PRIOR_WEIGHT)
    assert bot.weights(session)["가람"] > config.PRIOR_WEIGHT
    bot.observe(session, questions.probe(TASTES[1]), "끌리지 않는다")
    assert bot.weights(session)["나래"] < config.PRIOR_WEIGHT


def test_a_liked_neighbor_is_named_too_and_the_chain_stops_at_the_limits():
    """맞다고 한 이름의 이웃도 끌린다고 하면 한 번 더 확인한 뒤 그 이름도 말한다."""
    # 가람은 늘 높게, 나래는 나래를 직접 묻는 질문에서만 높게 답한다
    bot, _ = make(lambda state, name: 0.9 if name == "가람" or (name == "나래" and "나의" in state["question"]) else 0.5)
    session = bot.start()
    bot.observe(session, bot.next(session).question, "가람 같은 것이 좋다")
    bot.observe(session, bot.next(session).question, "많이 끌린다")
    assert bot.next(session).name == "가람"
    bot.judge(session, "가람", True)
    near = bot.next(session)
    assert near.question.taste == "나래" and near.follows == "가람"
    bot.observe(session, near.question, "이것도 끌린다")
    assert bot.weights(session)["나래"] >= config.NEIGHBOR_WEIGHT  # 한 번 끌린다고 하면 내 취향 페이지의 이웃으로 나온다
    again = bot.next(session)
    assert again.kind == agent.ASK and again.question.taste == "나래" and "한 번 더" in again.reason
    bot.observe(session, again.question, "많이 끌린다")
    assert bot.next(session).name == "나래"
    bot.judge(session, "나래", True)
    assert bot.next(session).kind == agent.FINISH
    assert session.confirmed == ["가람", "나래"] and len(session.turns) <= config.MAX_QUESTIONS


def test_the_user_can_stop_and_see_the_result():
    bot, _ = make(likes("가람"))
    session = bot.start()
    bot.observe(session, bot.next(session).question, "가람 같은 것이 좋다")
    bot.observe(session, bot.next(session).question, "많이 끌린다")
    bot.judge(session, bot.next(session).name, True)
    action = bot.stop(session)
    assert action.kind == agent.FINISH and bot.stage(session) == agent.PAGE
    assert "결과를 보겠다고" in session.records[-1].reason


def test_random_asking_does_not_check_neighbors():
    bot, _ = make(likes("가람", 0.95), agent.RANDOM, random.Random(3))
    session = bot.start()
    session.evidence["가람"] = agent.logit(0.9)
    assert bot.next(session).name == "가람"
    bot.judge(session, "가람", True)
    assert bot.next(session).kind == agent.FINISH


def test_explores_an_area_not_covered_yet_when_nothing_stands_out():
    bot, _ = make(lambda state, name: 0.5)
    session = bot.start()
    bot.observe(session, bot.next(session).question, "잘 모르겠다")
    first = bot.next(session)
    assert first.question.taste == "가람" and "그 이웃이 아닌 것 중" in first.reason
    bot.observe(session, first.question, "별로")
    second = bot.next(session)
    assert second.question.taste == "다솜"  # 가람의 이웃인 나래는 건너뛴다


def test_opening_answer_only_raises_weights():
    bot, _ = make(lambda state, name: 0.9 if name == "가람" else 0.1)
    session = bot.start()
    bot.observe(session, questions.opening(), "가람 같은 것만 좋다")
    weights = bot.weights(session)
    assert weights["가람"] > config.PRIOR_WEIGHT
    assert weights["다솜"] == pytest.approx(config.PRIOR_WEIGHT)
    bot.observe(session, questions.probe(TASTES[2]), "끌리지 않는다")
    assert bot.weights(session)["다솜"] < config.PRIOR_WEIGHT


def test_stops_without_a_name_when_the_questions_run_out(monkeypatch):
    monkeypatch.setattr(config, "MAX_QUESTIONS", 3)
    bot, _ = make(lambda state, name: 0.5)
    session = bot.start()
    for _ in range(10):
        action = bot.next(session)
        if action.kind == agent.FINISH:
            break
        bot.observe(session, action.question, "잘 모르겠다")
    assert action.kind == agent.FINISH and len(session.turns) == 3
    assert max(bot.weights(session).values()) < config.WEAK_NAME_WEIGHT  # 낮은 기준에도 못 미치면 이름을 묻지 않는다
    assert session.named == [] and bot.stage(session) == agent.PAGE


def test_short_answers_to_a_taste_question_carry_a_reading_guide_for_jev():
    # Jev는 '그렇지' 한마디를 '그렇지 않다'의 앞부분으로 읽는다. 한두 마디 답에는 읽는 법을 함께 보내고, 답은 적은 그대로 보낸다
    bot, mind = make(likes("가람"))
    session = bot.start()
    question = questions.probe(TASTES[0])
    edge = "가" * config.SHORT_ANSWER_CHARS
    long_answer = "네, 많이 끌려요. 제가 좋아하는 것과 딱 맞아요."
    for text in ("그렇지", "그렇지 ㅋㅋ", edge, edge + "가", long_answer):
        bot.observe(session, question, text)
    bot.observe(session, questions.opening(), "음악")  # 첫 질문의 답은 짧아도 붙이지 않는다
    sent = [(r["state"]["answer"], agent.SHORT_ANSWER_GUIDE in r["questions"]["가람"]["instructions"]) for r in mind.requests]
    assert sent == [("그렇지", True), ("그렇지 ㅋㅋ", True), (edge, True), (edge + "가", False), (long_answer, False), ("음악", False)]
    assert [turn.answer for turn in session.turns][:2] == ["그렇지", "그렇지 ㅋㅋ"]


def test_says_at_most_three_names():
    bot, _ = make(lambda state, name: 0.95)
    session = bot.start()
    for _ in range(30):
        action = bot.next(session)
        if action.kind == agent.FINISH:
            break
        if action.kind == agent.ASK:
            bot.observe(session, action.question, "다 좋다")
        else:
            bot.judge(session, action.name, False)
    assert action.kind == agent.FINISH and len(session.named) == config.MAX_NAMES
    assert len(session.turns) <= config.MAX_QUESTIONS


def test_random_strategy_picks_any_question_left():
    bot, _ = make(lambda state, name: 0.5, agent.RANDOM, random.Random(3))
    session = bot.start()
    seen = []
    for _ in range(len(bot.bank)):
        action = bot.next(session)
        seen.append(action.question.id)
        bot.observe(session, action.question, "글")
    assert sorted(seen) == sorted(q.id for q in bot.bank)
    assert seen != [q.id for q in bot.bank]
    assert "무작위" in session.records[0].reason


def test_trace_keeps_what_was_seen_and_can_hide_names():
    bot, _ = make(likes("가람"))
    session = bot.start()
    bot.observe(session, bot.next(session).question, "글")
    bot.next(session)
    record = session.records[-1]
    assert record.action == trace.ASK and record.step == 1 and record.stage == agent.NARROW
    assert record.top[0][0] == "가람"
    assert "'가람'" in record.reason
    hidden = trace.masked(record, bot.names, shown=[])
    assert "가람" not in hidden and "어떤 취향" in hidden
    assert trace.masked(record, bot.names, shown=["가람"]) == record.reason


def test_reasons_pick_the_particle_that_fits_the_name():
    """받침이 없는 이름에는 '를', '가'를 쓰고, 이름을 가리면 가린 말에 맞춰 바꾼다."""
    bot, _ = make(likes("나래"))
    session = bot.start()
    bot.observe(session, bot.next(session).question, "글")
    bot.next(session)
    asked = session.records[-1]
    weight = f"{bot.weights(session)['나래']:.2f}"
    assert f"'나래'({weight})를 직접 확인한다." in asked.reason
    assert f"어떤 취향({weight})을 직접 확인한다." in trace.masked(asked, bot.names, shown=[])
    bot.judge(session, "나래", True)
    assert session.records[-1].reason == "사용자가 '나래'가 맞다고 답함."
    bot.judge(session, "가람", False)
    assert session.records[-1].reason.startswith("사용자가 '가람'은 아니라고 답함.")
    assert trace.masked(session.records[-1], bot.names, shown=[]).startswith("사용자가 어떤 취향은 아니라고 답함.")
