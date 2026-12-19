"""내 취향 페이지의 내용 시험(합격 기준 5). 취향, 출처, Jev의 답은 시험용으로 지어낸 것이다."""

from tastemap import agent, config, jev, links, mapview, page, questions
from tastemap.vault import Taste

TASTES = [
    Taste(
        "가람",
        name_en="Garam",
        field="음악",
        summary="가람 설명",
        features=["빨강 빛의 첫 특징", "빨강 빛의 둘째 특징"],
        roots=["가람의 뿌리 하나", "가람의 뿌리 둘"],
        examples=["첫째 예", "둘째 예", "셋째 예", "넷째 예"],
        neighbors=["나래", "다솜", "라온"],
        more=["더 볼 것"],
        sources=["kim-2020-test", "없는-출처"],
        cites={
            "가람 설명": [("kim-2020-test", "초록")],
            "빨강 빛의 첫 특징": [("lee-2021-test", "PDF 1, 9쪽"), ("없는-출처", "")],
            "가람의 뿌리 하나": [("kim-2020-test", "3쪽")],
        },
    ),
    Taste("나래", name_en="Narae", field="영화", summary="나래 설명", features=["파랑 빛의 특징"]),
    Taste("다솜", name_en="Dasom", field="음악", summary="다솜 설명", features=["노랑 빛의 특징"]),
    Taste("라온", name_en="Raon", field="사진", summary="라온 설명", features=["초록 빛의 특징"]),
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
    # 더 알아가기: 대표 예는 정해 둔 수만큼만, 요즘 소식은 최근 한 달의 검색 결과로
    assert config.PAGE_EXAMPLES == 3
    assert card["examples"] == [{"text": item, "links": links.for_example(TASTES[0], item)} for item in ("첫째 예", "둘째 예", "셋째 예")]
    assert card["recent"] == links.recent(TASTES[0]) and [link["label"] for link in card["recent"]] == ["공연", "전시", "새 소식"]
    assert card["sources"] == [
        {"name": "kim-2020-test", "text": "Kim, Test (2020). Red Light: A Study", "url": "https://example.org/red"},
        {"name": "없는-출처", "text": "없는-출처", "url": ""},
    ]


def test_page_lists_the_places_used_in_each_source(tmp_path):
    bot, session = talk()
    card = page.build(bot, session, tmp_path)["cards"][0]
    assert card["features"] == ["빨강 빛의 첫 특징", "빨강 빛의 둘째 특징"]
    # 출처마다 참고한 곳을 문장 순서대로 모은다. 위치가 적히지 않은 것은 뺀다
    assert card["places"] == {"kim-2020-test": ["초록", "3쪽"], "lee-2021-test": ["PDF 1, 9쪽"]}
    assert "초록" not in card["summary"] and all("쪽" not in line for line in card["roots"])  # 문장에는 넣지 않는다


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
