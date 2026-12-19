"""내 취향 페이지의 내용 시험(합격 기준 5). 취향, 출처, Jev의 답은 시험용으로 지어낸 것이다."""

from tastemap import agent, config, jev, links, page, questions
from tastemap.vault import Taste

TASTES = [
    Taste(
        "가람",
        name_en="Garam",
        field="음악",
        summary="가람 설명",
        features=["빨강 빛의 첫 특징", "빨강 빛의 둘째 특징"],
        roots=["가람의 뿌리 하나", "가람의 뿌리 둘"],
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


SOURCE_BY_MANY = """---
title: "붉은 빛 연구"
authors: 이하나 (Hana Lee); 박둘 (Dul Park)
year: 2021
url: https://example.org/lee
---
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
    assert card["sources"] == [
        {"name": "kim-2020-test", "text": "Kim, Test (2020). Red Light: A Study", "url": "https://example.org/red"},
        {"name": "없는-출처", "text": "없는-출처", "url": ""},
    ]


def test_page_keeps_the_source_and_place_of_each_sentence(tmp_path):
    (tmp_path / "sources").mkdir()
    (tmp_path / "sources" / "kim-2020-test.md").write_text(SOURCE, encoding="utf-8")
    (tmp_path / "sources" / "lee-2021-test.md").write_text(SOURCE_BY_MANY, encoding="utf-8")
    bot, session = talk()
    card = page.build(bot, session, tmp_path)["cards"][0]
    assert card["features"] == ["빨강 빛의 첫 특징", "빨강 빛의 둘째 특징"]
    assert card["cites"] == {
        "가람 설명": [{"label": "Kim, Test 2020", "url": "https://example.org/red", "where": "초록"}],
        "빨강 빛의 첫 특징": [
            {"label": "이하나 외 2021", "url": "https://example.org/lee", "where": "PDF 1, 9쪽"},  # 로마자 표기는 떼고, 여럿이면 '외'
            {"label": "없는-출처", "url": "", "where": ""},  # 출처 노트가 없으면 이름만
        ],
        "가람의 뿌리 하나": [{"label": "Kim, Test 2020", "url": "https://example.org/red", "where": "3쪽"}],
    }
    assert "가람의 뿌리 둘" not in card["cites"]  # 근거가 적히지 않은 문장에는 붙이지 않는다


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
    assert page.build(bot, session, tmp_path) == {"unknown": True, "questions": 1, "cards": []}
