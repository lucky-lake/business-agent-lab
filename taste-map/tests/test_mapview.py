"""결과 지도 시험. 취향과 대화는 시험용으로 지어낸 것이다. Jev는 부르지 않는다."""

import math

from tastemap import agent, jev, mapview, questions, trace
from tastemap.vault import Taste

TASTES = [
    Taste("가람", name_en="Garam", field="음악", group="하나", summary="가람 설명", features=["빨강 빛의 특징"], asks={"빨강 빛의 특징": "빨강 빛의 특징에 끌리나요?"}, neighbors=["나래", "없는 취향"]),
    Taste("나래", name_en="Narae", field="영화", group="하나", summary="나래 설명", features=["파랑 빛의 특징"], asks={"파랑 빛의 특징": "파랑 빛의 특징에 끌리나요?"}, neighbors=["가람", "다솜"]),
    Taste("다솜", field="사진", group="둘", summary="다솜 설명", features=["노랑 빛의 특징"], asks={"노랑 빛의 특징": "노랑 빛의 특징에 끌리나요?"}, neighbors=["나래"]),
    Taste("라온", name_en="Raon", field="사진", group="둘", summary="라온 설명", features=["초록 빛의 특징"], asks={"초록 빛의 특징": "초록 빛의 특징에 끌리나요?"}, neighbors=["마루"]),
    Taste("마루", name_en="Maru", field="미술", group="셋", summary="마루 설명", features=["보라 빛의 특징"], asks={"보라 빛의 특징": "보라 빛의 특징에 끌리나요?"}, neighbors=["라온"]),
]
BY_NAME = {taste.name: taste for taste in TASTES}


def far(spot, a, b):
    return math.dist(spot[a], spot[b])


def talk(asked, confirmed=(), rejected=()):
    """여는 질문 뒤에 asked의 취향을 차례로 살핀 대화를 만든다."""
    bot = agent.Agent(TASTES, jev.Jev(transport=lambda request: {}))
    session = bot.start()
    session.turns.append(agent.Turn(questions.opening(), "빨강이 좋다", {}))
    for name in asked:
        session.turns.append(agent.Turn(questions.Question(f"{name}-1", "질문", name), "답", {}))
    session.confirmed += confirmed
    session.rejected += rejected
    session.named += [*confirmed, *rejected]
    return bot, session


def test_each_link_is_counted_once_and_unknown_names_are_left_out():
    assert mapview.pairs(BY_NAME) == [("가람", "나래"), ("나래", "다솜"), ("라온", "마루")]


def test_places_are_the_same_every_time_and_stay_inside_the_map():
    spot = mapview.layout(BY_NAME)
    assert spot == mapview.layout(BY_NAME) == mapview.layout(dict(reversed(list(BY_NAME.items()))))  # 무작위도, 적힌 순서의 영향도 없다
    assert set(spot) == set(BY_NAME) and len(set(spot.values())) == len(TASTES)
    assert all(0 <= x <= 1 and 0 <= y <= 1 for x, y in spot.values())
    assert mapview.layout({}) == {} and mapview.layout({"가람": BY_NAME["가람"]}) == {"가람": (0.5, 0.5)}


def test_linked_tastes_sit_closer_than_unlinked_ones():
    spot = mapview.layout(BY_NAME)
    assert far(spot, "가람", "나래") < far(spot, "가람", "라온")
    assert far(spot, "나래", "다솜") < far(spot, "다솜", "마루")
    assert far(spot, "라온", "마루") < far(spot, "라온", "나래")


def test_map_marks_my_taste_its_neighbor_and_the_order_of_asking():
    bot, session = talk(["가람", "가람", "나래", "라온"], confirmed=["가람"])
    data = mapview.build(bot, session, [{"neighbors": [{"name": "나래"}]}])
    nodes = {node["name"]: node for node in data["nodes"]}
    assert [nodes[name]["kind"] for name in ("가람", "나래", "다솜", "라온", "마루")] == [
        mapview.MINE,
        mapview.NEAR,
        mapview.REST,
        mapview.ASKED,
        mapview.REST,
    ]
    # 내 취향과 이웃만 이름을 적는다. 그 밖의 취향은 마우스를 올리면 나오는 설명에만 이름이 있다
    assert [nodes[name]["label"] for name in ("가람", "나래", "다솜", "라온", "마루")] == ["가람", "나래", "", "", ""]
    assert nodes["다솜"]["title"] == "다솜" and nodes["라온"]["title"] == "라온 (Raon)"
    assert (nodes["라온"]["field"], nodes["라온"]["summary"]) == ("사진", "라온 설명")
    # 살핀 순서: 여는 질문은 세지 않고, 두 번 살핀 취향에는 번호 둘을 적는다
    assert [(point["step"], point["name"]) for point in data["path"]] == [(1, "가람"), (2, "가람"), (3, "나래"), (4, "라온")]
    assert [nodes[name]["order"] for name in ("가람", "나래", "다솜", "라온")] == ["1·2", "3", "", "4"]
    assert nodes["가람"]["note"] == "맞다고 한 이름 · 1·2번째로 살핌"
    assert nodes["나래"]["note"] == "가중치가 기준을 넘은 이웃 · 3번째로 살핌"
    assert nodes["라온"]["note"] == "살펴봤지만 이름을 말하지 않음 · 4번째로 살핌"
    assert nodes["마루"]["note"] == "따로 묻지 않음"
    spot = mapview.layout(BY_NAME)
    assert all((point["x"], point["y"]) == spot[point["name"]] for point in data["path"])
    assert all((node["x"], node["y"]) == spot[node["name"]] for node in data["nodes"])


def test_map_draws_every_link_and_marks_the_ones_to_my_neighbors():
    bot, session = talk(["가람"], confirmed=["가람"])
    data = mapview.build(bot, session, [{"neighbors": [{"name": "나래"}]}])
    spot = mapview.layout(BY_NAME)
    assert [(edge["a"], edge["b"], edge["mine"]) for edge in data["edges"]] == [
        ("가람", "나래", True),
        ("나래", "다솜", False),
        ("라온", "마루", False),
    ]
    first = data["edges"][0]
    assert (first["x"], first["y"], first["x2"], first["y2"]) == (*spot["가람"], *spot["나래"])


def test_map_without_a_name_still_shows_where_the_agent_looked():
    bot, session = talk(["라온", "마루"], rejected=["라온"])
    data = mapview.build(bot, session, [])
    nodes = {node["name"]: node for node in data["nodes"]}
    assert {node["kind"] for node in data["nodes"]} == {mapview.ASKED, mapview.REST}
    assert nodes["라온"]["note"] == "아니라고 답한 이름 · 1번째로 살핌" and nodes["라온"]["label"] == ""
    assert [point["name"] for point in data["path"]] == ["라온", "마루"]
    assert not any(edge["mine"] for edge in data["edges"])


def test_a_question_left_unanswered_is_not_called_unasked():
    # 여는 질문에만 답한 뒤, 에이전트가 고른 다음 질문에 답하지 않고 결과를 본다
    bot, session = talk([])
    action = bot.next(session)
    assert action.kind == agent.ASK and action.question.taste
    name = action.question.taste
    bot.stop(session)
    data = mapview.build(bot, session, [])
    nodes = {node["name"]: node for node in data["nodes"]}
    assert mapview.unanswered(bot, session) == name
    assert nodes[name]["note"] == "물었지만 답하기 전에 끝냄"
    # 살핀 순서에는 답을 받은 질문만 센다. 점의 종류도 그대로다
    assert (nodes[name]["kind"], nodes[name]["order"], data["path"]) == (mapview.REST, "", [])
    assert all(node["note"] == "따로 묻지 않음" for node in data["nodes"] if node["name"] != name)
    # 그 질문에 답했으면 여느 살펴본 취향과 같다
    session.turns.append(agent.Turn(action.question, "답", {}))
    assert mapview.unanswered(bot, session) is None
    again = {node["name"]: node for node in mapview.build(bot, session, [])["nodes"]}
    assert again[name]["note"] == "살펴봤지만 이름을 말하지 않음 · 1번째로 살핌"


def test_an_unanswered_second_question_keeps_what_the_first_answer_showed():
    # 같은 취향을 한 번 답하고, 한 번 더 묻는 질문에는 답하지 않고 끝낸 경우
    bot, session = talk(["라온"])
    more = next(question for question in bot.bank if question.taste == "라온")
    session.records.append(trace.Record(len(session.turns), "", (), trace.ASK, more.id, ""))
    assert mapview.unanswered(bot, session) == "라온"
    data = mapview.build(bot, session, [])
    nodes = {node["name"]: node for node in data["nodes"]}
    assert nodes["라온"]["note"] == "살펴봤지만 이름을 말하지 않음 · 1번째로 살핌"
    assert [point["name"] for point in data["path"]] == ["라온"]
