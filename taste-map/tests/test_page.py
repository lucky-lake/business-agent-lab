"""내 취향 페이지의 내용 시험(합격 기준 5). 취향, 출처, Jev의 답은 시험용으로 지어낸 것이다."""

from pathlib import Path

from tastemap import agent, config, jev, links, mapview, page, pictures, questions
from tastemap.vault import Taste

def asked(lines):
    """노트의 문장마다 그 아래에 적어 둔 묻는 말(시험용)."""
    return {line: f"{line}에 끌리나요?" for line in lines}


TASTES = [
    Taste(
        "가람",
        name_en="Garam",
        field="음악",
        summary="가람 설명",
        features=["빨강 빛의 첫 특징", "빨강 빛의 둘째 특징"],
        asks=asked(["빨강 빛의 첫 특징", "빨강 빛의 둘째 특징"]),
        roots=["가람의 뿌리 하나", "가람의 뿌리 둘"],
        examples=["첫째 예", "둘째 예", "셋째 예", "넷째 예"],
        neighbors=["나래", "다솜", "라온"],
        more=["더 볼 것"],
        sources=["kim-2020-test", "없는-출처"],
        cites={
            "빨강 빛의 첫 특징": [("lee-2021-test", "PDF 1, 9쪽"), ("없는-출처", "")],
            "가람의 뿌리 하나": [("kim-2020-test", "3쪽")],
        },
    ),
    Taste("나래", name_en="Narae", field="영화", summary="나래 설명", features=["파랑 빛의 특징"], asks={"파랑 빛의 특징": "파랑 빛의 특징에 끌리나요?"}),
    Taste("다솜", name_en="Dasom", field="음악", summary="다솜 설명", features=["노랑 빛의 특징"], asks={"노랑 빛의 특징": "노랑 빛의 특징에 끌리나요?"}),
    Taste("라온", name_en="Raon", field="사진", summary="라온 설명", features=["초록 빛의 특징"], asks={"초록 빛의 특징": "초록 빛의 특징에 끌리나요?"}),
]
SOURCE = """---
title: "Red Light: A Study"
authors: Kim, Test
year: 2020
url: https://example.org/red
---

## 이 자료가 말하는 것
"""


def mind(request):
    seen = {"가람": 0.95, "나래": 0.8, "다솜": 0.5, "라온": 0.9}
    return {"answers": {name: {"noul": seen[name]} for name in request["questions"]}}


def talk(confirm=True, reject=()):
    bot = agent.Agent(TASTES, jev.Jev(transport=mind))
    session = bot.start()
    bot.observe(session, questions.opening(), "빨강이 좋다")
    for name in reject:
        bot.judge(session, name, False)
    if confirm:
        bot.judge(session, "가람", True)
    return bot, session


def test_page_shows_name_roots_neighbors_and_sources(tmp_path):
    (tmp_path / "sources").mkdir()
    (tmp_path / "sources" / "kim-2020-test.md").write_text(SOURCE, encoding="utf-8")
    bot, session = talk()
    data = page.build(bot, session, tmp_path)
    assert data["unknown"] is False and data["questions"] == 1
    card = data["cards"][0]
    assert (card["name"], card["name_en"], card["field"], card["summary"]) == ("가람", "Garam", "음악", "가람 설명")
    assert card["roots"] == ["가람의 뿌리 하나", "가람의 뿌리 둘"]
    assert card["more"] == [{"text": "더 볼 것", "links": links.for_item(TASTES[0], "더 볼 것")}]
    assert [link["label"] for link in card["more"][0]["links"]] == ["구글", "유튜브"]
    assert card["links"] == links.for_taste(TASTES[0])
    assert [link["label"] for link in card["links"]] == ["유튜브", "구글", "인스타그램 #garam"]
    # 더 알아가기: 영상은 모든 분야에, 대표 예는 정해 둔 수만큼만, 최근 한 달 소식은 최근 한 달의 검색 결과로
    assert card["videos"] == links.videos(TASTES[0]) and [link["label"] for link in card["videos"]][:2] == ["유튜브", "설명 영상"]
    assert config.PAGE_EXAMPLES == 3
    assert card["examples"] == [{"text": item, "links": links.for_example(TASTES[0], item)} for item in ("첫째 예", "둘째 예", "셋째 예")]
    assert card["recent"] == links.recent(TASTES[0]) and [link["label"] for link in card["recent"]] == ["공연", "전시", "새 소식"]
    assert card["sources"] == [
        {"name": "kim-2020-test", "text": "Kim, Test (2020). Red Light: A Study", "url": "https://example.org/red"},
        {"name": "없는-출처", "text": "없는-출처", "url": ""},
    ]
    assert card["picture"] is None  # 사진 표에 없는 이름은 사진 없이 보여준다


def test_page_shows_the_picture_with_its_credit(tmp_path):
    bot, session = talk()
    first = pictures.Picture("가람", Path("garam.jpg"), "가람의 사진", "Kim", "CC0", "", "https://example.org/garam")
    second = pictures.Picture("가람", Path("garam-2.jpg"), "가람의 대표 예", "Lee", "CC BY 4.0", "", "https://example.org/garam-2")
    card = page.build(bot, session, tmp_path, {"가람": [first, second]})["cards"][0]
    assert card["picture"] == {"path": "garam.jpg", "credit": first.credit, "more": links.more_pictures(TASTES[0])}
    assert card["picture"]["more"]["label"] == "다른 사진 보기"  # 사진 한 장으로 모자랄 때 더 찾아볼 수 있게 한다
    assert "사진·그림: Kim · CC0 · [출처](https://example.org/garam)" in card["picture"]["credit"]
    # 대표 사진 말고 표에 더 적힌 사진은 따로 담는다. 한 장뿐이면 비어 있다
    assert card["pictures"] == [{"path": "garam-2.jpg", "credit": second.credit}]
    assert page.build(bot, session, tmp_path, {"가람": [first]})["cards"][0]["pictures"] == []


def test_page_lists_the_places_used_in_each_source(tmp_path):
    bot, session = talk()
    card = page.build(bot, session, tmp_path)["cards"][0]
    assert card["features"] == ["빨강 빛의 첫 특징", "빨강 빛의 둘째 특징"]
    # 출처마다 참고한 곳을 문장 순서대로 모은다. 위치가 적히지 않은 것은 뺀다
    assert card["places"] == {"kim-2020-test": ["3쪽"], "lee-2021-test": ["PDF 1, 9쪽"]}
    assert all("쪽" not in line for line in card["roots"])  # 문장에는 넣지 않는다


def test_page_tells_which_answer_the_name_was_read_from(tmp_path):
    bot, session = talk()  # 여는 질문의 답만 있다
    read = page.build(bot, session, tmp_path)["cards"][0]["read"]
    assert read == {"answer": "빨강이 좋다", "asked": None, "features": [], "less": []}

    # 올린 크기가 같으면 이 취향을 바로 물은 질문의 답을 고르고, 그 질문이 물은 특징을 함께 준다
    bot.observe(session, questions.probe(TASTES[0]), "이런 빨강에 끌린다")
    read = page.build(bot, session, tmp_path)["cards"][0]["read"]
    assert read == {"answer": "이런 빨강에 끌린다", "asked": "가람", "features": ["빨강 빛의 첫 특징"], "less": []}  # 질문은 요소 하나를 물었다


def test_read_from_a_neighbor_question_or_from_no_answer(tmp_path):
    bot = agent.Agent(TASTES, jev.Jev(transport=mind))
    session = bot.start()
    bot.observe(session, questions.probe(TASTES[0]), "끌린다")  # 가람을 묻는 질문. 이웃 나래의 가중치도 오른다
    bot.judge(session, "나래", True)
    bot.judge(session, "다솜", True)
    cards = {card["name"]: card for card in page.build(bot, session, tmp_path)["cards"]}
    assert cards["나래"]["read"] == {"answer": "끌린다", "asked": "가람", "features": [], "less": []}
    assert cards["다솜"]["read"] is None  # 확률 0.5는 가중치를 올리지 않으므로, 읽은 답이 없다


def test_read_from_also_tells_the_side_the_user_was_less_drawn_to(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROBE_FEATURES", 2)  # 질문 하나에 요소 둘을 물은 경우
    lines = ["첫 줄", "둘째 줄", "셋째 줄", "넷째 줄"]
    wide = Taste("마루", name_en="Maru", field="음악", summary="마루 설명", features=lines, asks=asked(lines))

    def drawn(request):
        p = 0.9 if "끌린다" in request["state"]["answer"] else 0.2
        return {"answers": {name: {"noul": p} for name in request["questions"]}}

    bot = agent.Agent([wide], jev.Jev(transport=drawn))
    session = bot.start()
    bot.observe(session, questions.probe(wide, 0), "끌린다")
    bot.observe(session, questions.probe(wide, 1), "이건 별로다")
    bot.judge(session, "마루", True)
    read = page.build(bot, session, tmp_path)["cards"][0]["read"]
    assert (read["answer"], read["features"]) == ("끌린다", ["첫 줄", "둘째 줄"])
    assert read["less"] == ["셋째 줄", "넷째 줄"]  # 가중치를 내린 답을 받은 질문이 물은 특징


def test_neighbors_appear_only_above_the_line(tmp_path):
    bot, session = talk()
    weights = bot.weights(session)
    assert weights["나래"] >= config.NEIGHBOR_WEIGHT > weights["다솜"]
    near = page.build(bot, session, tmp_path)["cards"][0]["neighbors"]
    assert [item["name"] for item in near] == ["나래", "라온"]
    assert near[0] == {"name": "나래", "field": "영화", "other_field": True, "weight": round(weights["나래"], 3)}

    bot, session = talk(reject=["라온"])
    near = page.build(bot, session, tmp_path)["cards"][0]["neighbors"]
    assert [item["name"] for item in near] == ["나래"]


def test_a_lukewarm_neighbor_passes_the_neighbor_line(tmp_path):
    # 확률 0.7인 이웃은 가중치가 0.37쯤이다. 이름을 말하는 기준에는 못 미치지만 이웃을 보여주는 기준은 넘는다
    seen = {"가람": 0.95, "나래": 0.7, "다솜": 0.5, "라온": 0.6}
    bot = agent.Agent(TASTES, jev.Jev(transport=lambda request: {"answers": {name: {"noul": seen[name]} for name in request["questions"]}}))
    session = bot.start()
    bot.observe(session, questions.opening(), "빨강이 좋다")
    bot.judge(session, "가람", True)
    weights = bot.weights(session)
    assert weights["라온"] < config.NEIGHBOR_WEIGHT <= weights["나래"] < config.NARROW_WEIGHT
    near = page.build(bot, session, tmp_path)["cards"][0]["neighbors"]
    assert [item["name"] for item in near] == ["나래"]


def test_page_says_unknown_instead_of_forcing_a_name(tmp_path):
    bot, session = talk(confirm=False, reject=["가람"])
    data = page.build(bot, session, tmp_path)
    assert (data["unknown"], data["questions"], data["cards"]) == (True, 1, [])


def test_page_carries_the_map_of_this_talk(tmp_path):
    bot, session = talk()
    data = page.build(bot, session, tmp_path)
    assert data["map"] == mapview.build(bot, session, data["cards"])
    kinds = {node["name"]: node["kind"] for node in data["map"]["nodes"]}
    shown = {near["name"] for near in data["cards"][0]["neighbors"]}
    assert kinds["가람"] == mapview.MINE and {name for name, kind in kinds.items() if kind == mapview.NEAR} == shown

    bot, session = talk(confirm=False)  # 맞다고 한 이름이 없어도 지도는 나온다
    data = page.build(bot, session, tmp_path)
    assert data["unknown"] and len(data["map"]["nodes"]) == len(TASTES)
    assert mapview.MINE not in {node["kind"] for node in data["map"]["nodes"]}
