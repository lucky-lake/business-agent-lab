"""화면 전환 시험(합격 기준 5). 화면을 실제로 돌리되 Jev와 취향은 시험용으로 바꿔 넣는다.

질문과 답은 대화처럼 쌓이고, 끝나면 내 취향 페이지가 나온다.
"""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from tastemap import agent, config, guard, jev, mapview, pictures, questions, vault  # noqa: E402
from tastemap.vault import Taste  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TASTES = [
    Taste(
        "가람",
        name_en="Garam",
        field="음악",
        summary="가람 설명",
        features=["빨강 빛의 첫 특징", "빨강 빛의 둘째 특징"],
        asks={"빨강 빛의 첫 특징": "빨강 빛의 첫 특징에 끌리나요?"},  # 묻는 말은 첫 특징에만 적었다
        roots=["가람의 뿌리"],
        examples=["가람의 대표 예(1958~1965)"],
        neighbors=["나래"],
        more=["더 볼 것"],
        sources=["kim-2020-test"],
        cites={
            "가람의 뿌리": [("kim-2020-test", "8~9쪽")],
            "빨강 빛의 첫 특징": [("kim-2020-test", "초록"), ("lee-2021-test", "")],
            "빨강 빛의 둘째 특징": [("kim-2020-test", "6~7쪽")],
        },
    ),
    Taste("나래", name_en="Narae", field="영화", summary="나래 설명", features=["파랑 빛의 특징"], asks={"파랑 빛의 특징": "파랑 빛의 특징에 끌리나요?"}, neighbors=["가람"]),
    Taste("다솜", name_en="Dasom", field="사진", summary="다솜 설명", features=["노랑 빛의 특징"], asks={"노랑 빛의 특징": "노랑 빛의 특징에 끌리나요?"}),
]


SENT = []  # 가짜 Jev가 받은 요청


def fake_call(request, transport=None):
    """빨강이 든 답이면 가람을 높게 본다. 가람을 묻는 질문에 끌린다고 하면 가람과 이웃 나래를 높게 본다."""
    SENT.append(request)
    state = request["state"]
    opening = state["question"] == questions.OPENING_TEXT
    answers = {}
    for name in request["questions"]:
        if opening:
            p = 0.9 if name == "가람" and "빨강" in state["answer"] else 0.5
        else:
            p = {"가람": 0.95, "나래": 0.8}.get(name, 0.5) if "끌" in state["answer"] else 0.05
        answers[name] = {"noul": p}
    return {"answers": answers}, 0.0


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(vault, "read_tastes", lambda *args, **kwargs: TASTES)
    monkeypatch.setattr(jev, "call", fake_call)
    monkeypatch.setattr(jev, "read_key", lambda *args, **kwargs: "test")
    monkeypatch.setattr(guard, "SHARED", guard.Budget(1000, 3600.0))
    SENT.clear()
    return AppTest.from_file(APP, default_timeout=20).run()


def texts(app):
    kinds = (app.caption, app.subheader, app.markdown, app.info, app.text)
    return "\n".join(item.value for kind in kinds for item in kind)


def map_spec(app):
    """화면에 그린 결과 지도의 정의."""
    import json

    charts = app.get("vega_lite_chart")
    assert len(charts) == 1
    return json.loads(charts[0].proto.spec)


def said(app):
    """대화에 쌓인 말의 순서: 에이전트는 assistant, 사용자는 user."""
    return [item.name for item in app.chat_message]


def answer(app, text):
    app.chat_input(key="answer_text").set_value(text)
    return app.run()


def test_screen_moves_from_explore_to_narrow_to_my_page(app):
    assert not app.exception
    assert f"**{agent.EXPLORE}**" in texts(app)
    assert questions.OPENING_TEXT in texts(app)
    assert said(app) == ["assistant"]
    assert app.chat_input(key="answer_text").placeholder in questions.OPENING_HINTS

    answer(app, "빨강 빛이 도는 것이 좋다")
    assert not app.exception
    assert app.chat_input(key="answer_text").placeholder in questions.ANSWER_HINTS  # 답을 적는 칸의 안내가 바뀐다
    assert f"**{agent.NARROW}**" in texts(app)
    assert "빨강 빛의 첫 특징" in texts(app) and "가람" not in texts(app)

    answer(app, "많이 끌린다")
    assert "혹시 이 취향인가요?" in texts(app) and "**가람 (Garam)**" in texts(app)

    app.button(key="yes").click()
    app.run()
    assert "**가람**의 이웃 취향도 끌리는지 확인해 볼게요." in texts(app) and "파랑 빛의 특징" in texts(app)
    assert f"**{agent.NARROW}**" in texts(app)

    app.button(key="finish").click()  # 이웃을 더 확인하지 않고 결과를 본다
    app.run()
    shown = texts(app)
    assert f"**{agent.PAGE}**" in shown
    for expected in ("#### 뿌리", "- 가람의 뿌리", "#### 이웃 취향", "- 나래 (영화 · 다른 분야)", "- kim-2020-test", "#### 더 알아가기", "인스타그램 #garam"):
        assert expected in shown
    # 이름마다 탭 하나, 지도는 마지막 탭. 탭 안의 첫 제목은 그 이름이다
    assert [tab.label for tab in app.tabs] == ["가람", "취향지도"]
    assert [item.value for item in app.subheader] == ["가람 (Garam)", "지도로 보기"]
    # 이름을 어느 답에서 읽었는지: 그 답을 글자 그대로, 그 답을 받은 질문이 물은 특징과 함께 보여준다
    assert "**이 답에서 읽었습니다**" in shown and "이 답이 닿은 특징" in shown
    assert [item.value for item in app.text][0] == "많이 끌린다"
    # 더 알아가기 한 묶음: 영상, 대표적인 것, 찾아볼 말, 요즘 소식. 따로 떨어진 '더 찾아보려면'과 '웹에서 찾아보기'는 없다
    assert "- 영상으로 보기\n  - [유튜브](https://www.youtube.com/results?search_query=" in shown and "[설명 영상](" in shown
    assert "- 대표적인 것\n  - 가람의 대표 예(1958\\~1965) · [구글](https://www.google.com/search?q=" in shown
    assert "- 이런 말로 찾아보세요\n  - 더 볼 것 · [구글](https://www.google.com/search?q=" in shown
    assert "  - 가람 · [유튜브](https://www.youtube.com/results?search_query=" in shown
    assert "- 요즘 소식 (최근 한 달의 검색 결과)\n  - [공연](https://www.google.com/search?tbs=qdr:m&q=" in shown
    assert "**더 찾아보려면**" not in shown and "**웹에서 찾아보기**" not in shown
    # 결과 지도: 내 취향과 이웃에는 이름을 적고, 그 밖의 취향은 마우스를 올리면 나오는 설명에 담는다
    assert "지도로 보기" in shown and "지도에 있는 취향 3개와 그 연결입니다." in shown and "아래 '글로 보기'에서" in shown
    spec = map_spec(app)
    nodes = {node["name"]: node for node in spec["layer"][2]["data"]["values"]}
    assert (nodes["가람"]["kind"], nodes["나래"]["kind"], nodes["다솜"]["kind"]) == (mapview.MINE, mapview.NEAR, mapview.REST)
    assert [node["label"] for node in spec["layer"][6]["data"]["values"]] == ["가람", "나래"]
    assert [node["order"] for node in spec["layer"][4]["data"]["values"]] == ["1"]
    assert [point["name"] for point in spec["layer"][1]["data"]["values"]] == ["가람"]  # 살핀 순서. 답하지 않은 질문은 세지 않는다
    assert nodes["가람"]["order"] == "1" and nodes["나래"]["order"] == ""
    assert [item["field"] for item in spec["layer"][-1]["encoding"]["tooltip"]] == ["title", "field", "summary", "note"]
    # 점을 누르는 순간 그 점을 고르고, 고른 점에 테두리를 두른다. 이름이 적혀 있지 않던 취향은 이름을 적는다
    pick = spec["layer"][-1]["params"][0]
    assert pick["select"]["on"] == "pointerdown" and pick["select"]["fields"] == ["name"]
    assert [layer["encoding"]["opacity"]["condition"]["param"] for layer in spec["layer"][7:10]] == [pick["name"]] * 3
    assert [node["name"] for node in spec["layer"][9]["data"]["values"]] == ["다솜"]
    assert "- 다솜 (Dasom) · 사진 · 그 밖의 취향 · 따로 묻지 않음" in shown  # 지도를 글로도 볼 수 있다
    # 근거는 문장에 붙이지 않고, 접어 둔 '참고한 자료'에 출처와 참고한 곳만 보여준다
    assert "#### 특징" in shown and "- 빨강 빛의 첫 특징" in shown and "(kim-2020-test" not in shown
    assert "참고한 자료" in [item.label for item in app.expander]
    assert "참고한 곳: 초록 · 6\\~7쪽 · 8\\~9쪽" in shown  # 물결표는 취소선으로 읽히지 않게 막는다
    assert "이 앱이 확인한 내용이 아닙니다" in shown
    assert not app.chat_input  # 끝난 뒤에는 더 묻지 않는다


def test_picture_is_shown_with_its_credit_when_naming_and_on_the_page(monkeypatch, app):
    """사진이 있는 취향은 이름을 말할 때와 내 취향 페이지에서 사진과 출처 표기를 함께 보여준다."""
    file = next(pictures.FOLDER.glob("*.png"))  # 저장소에 있는 사진 파일 하나를 빌려 쓴다
    first = pictures.Picture("가람", file, "가람의 사진", "Kim", "CC0", "", "https://example.org/garam")
    second = pictures.Picture("가람", file, "가람의 대표 예", "Lee", "CC0", "", "https://example.org/garam-2")
    monkeypatch.setattr(pictures, "read_pictures", lambda *args, **kwargs: {"가람": [first, second]})
    answer(app, "빨강 빛이 도는 것이 좋다")
    assert not app.get("image") and "사진·그림" not in texts(app)  # 이름을 말하기 전에는 사진이 없다
    answer(app, "많이 끌린다")
    assert not app.exception
    assert len(app.get("image")) == 1 and first.credit in texts(app)  # 이름을 말할 때는 대표 사진 한 장만
    assert second.credit not in texts(app)
    assert "[다른 사진 보기](https://www.google.com/search?tbm=isch&q=" in texts(app)  # 이름을 말할 때도 다른 사진을 찾아볼 수 있다
    app.button(key="yes").click()
    app.run()
    app.button(key="finish").click()
    app.run()
    assert not app.exception
    # 페이지의 이름 카드에는 대표 사진과, 설명 아래에 표에 더 적힌 사진이 출처 표기와 함께 한 번씩 나온다
    assert len(app.get("image")) == 2
    assert texts(app).count(first.credit) == 1 and texts(app).count(second.credit) == 1
    assert texts(app).count("[다른 사진 보기](") == 1


def test_questions_and_answers_pile_up_as_a_conversation(app):
    answer(app, "빨강 빛이 도는 것이 좋다")
    answer(app, "많이 끌린다")
    assert said(app) == ["assistant", "user", "assistant", "user", "assistant"]
    assert [item.value for item in app.text] == ["빨강 빛이 도는 것이 좋다", "많이 끌린다"]
    assert questions.OPENING_TEXT in texts(app)  # 앞의 질문이 사라지지 않는다
    # 첫 질문에는 고른 이유를 붙이지 않는다. 둘째 질문과 이름에만 있다
    assert [item.label for item in app.expander] == ["고른 이유", "고른 이유"]
    assert "받은 답이 아직 없어" not in texts(app) and "- 이름 말하기: " in texts(app)

    app.button(key="yes").click()
    app.run()
    assert said(app) == ["assistant", "user", "assistant", "user", "assistant", "user", "assistant"]
    assert [item.value for item in app.text][-1] == "맞다"
    assert [item.label for item in app.expander] == ["고른 이유"] * 3
    # 이웃의 이름은 아직 말하지 않았으므로 이유에서 가린다
    assert "'가람'이 맞다고 했으므로, 지도에서 이웃인 분야가 다른 어떤 취향도 끌리는지 확인한다." in texts(app)

    app.button(key="finish").click()
    app.run()
    assert said(app)[-2:] == ["assistant", "user"] and [item.value for item in app.text][-1] == "지금 결과 보기"
    assert [item.label for item in app.expander] == ["참고한 자료", "글로 보기", "나눈 대화", "에이전트의 결정 기록"]
    assert "사용자가 여기까지만 하고 결과를 보겠다고 해서 끝낸다." in texts(app)


def test_reasons_hide_names_not_said_yet(app):
    answer(app, "빨강 빛이 도는 것이 좋다")
    shown = texts(app)
    assert "답 반영: Jev가 취향 3개의 확률을 줌. 가장 높은 것은 어떤 취향(0.90)." in shown
    assert "질문: 가중치가 가장 높은 어떤 취향" in shown and "가람" not in shown

    answer(app, "많이 끌린다")
    assert "이름 말하기: " in texts(app) and "'가람'" in texts(app)  # 이름을 말한 뒤에는 가리지 않는다


def test_user_text_is_shown_as_plain_text(app):
    answer(app, "빨강 **굵게** [링크](http://example.org)")
    assert [item.value for item in app.text] == ["빨강 **굵게** [링크](http://example.org)"]
    assert all("example.org" not in item.value for item in app.markdown)


def test_screen_says_unknown_when_nothing_crosses_the_line(app):
    for _ in range(10):
        if not app.chat_input:
            break
        answer(app, "잘 모르겠다")
    shown = texts(app)
    assert f"**{agent.PAGE}**" in shown and "아직 모르겠습니다" in shown
    # 이름을 찾지 못해도, 에이전트가 어디를 살폈는지는 지도에 나온다
    spec = map_spec(app)
    assert mapview.MINE not in {node["kind"] for node in spec["layer"][2]["data"]["values"]}
    assert spec["layer"][1]["data"]["values"]
    assert not app.tabs and [item.value for item in app.subheader] == ["지도로 보기"]  # 이름 카드도 탭도 없다


def test_screen_says_so_when_it_asks_a_name_with_low_confidence(app):
    answer(app, "잘 모르겠다")
    answer(app, "조금 끌린다")  # 가람을 살피는 질문은 하나뿐이라, 이 답으로는 이름을 말하는 기준에 닿지 못한다
    shown = texts(app)
    assert "확신은 낮지만, 혹시 이 취향인가요?" in shown and "**가람 (Garam)**" in shown
    assert "확신이 낮다고 밝히고 이름을 묻는다" in shown
    app.button(key="no").click()
    app.run()
    assert app.chat_input and not app.button  # 아니라고 하면 다시 묻는다


def test_a_neighbor_asked_and_refused_is_not_on_the_page(app):
    answer(app, "빨강 빛이 도는 것이 좋다")
    answer(app, "많이 끌린다")
    app.button(key="yes").click()
    app.run()
    answer(app, "이건 별로다")  # 이웃 나래를 직접 묻는 질문에 아니라고 답한다
    shown = texts(app)
    assert f"**{agent.PAGE}**" in shown and [tab.label for tab in app.tabs] == ["가람", "취향지도"]
    assert "- 기준을 넘는 이웃이 없습니다." in shown and "- 나래 (영화" not in shown
    assert not app.chat_input


def test_no_goes_back_to_asking(app):
    answer(app, "빨강 빛이 도는 것이 좋다")
    answer(app, "많이 끌린다")
    app.button(key="no").click()
    app.run()
    assert said(app)[-2:] == ["user", "assistant"] and [item.value for item in app.text][-1] == "아니다"
    assert app.chat_input and not app.button  # 다시 묻는다
    assert "가람" not in app.chat_message[-1].markdown[0].value
    assert f"**{agent.EXPLORE}**" in texts(app)


def test_empty_answer_is_not_sent(app):
    answer(app, "   ")
    assert [item.value for item in app.warning] == ["답을 적어 주세요."]
    assert f"**{agent.EXPLORE}**" in texts(app) and said(app) == ["assistant"]


def test_tells_the_user_where_the_text_goes(app):
    assert "이 앱은 저장하지 않습니다" in texts(app) and "개인정보는 적지 마세요" in texts(app)


def test_long_answer_is_cut_before_it_goes_to_jev(app):
    answer(app, "빨강 " + "가" * 5000)
    assert len(SENT) == 1 and len(SENT[0]["state"]["answer"]) == config.MAX_ANSWER_CHARS


def test_stops_calling_jev_when_the_hourly_limit_is_used_up(app, monkeypatch):
    monkeypatch.setattr(guard, "SHARED", guard.Budget(0, 3600.0))
    answer(app, "빨강 빛이 도는 것이 좋다")
    assert SENT == []
    assert [item.value for item in app.warning] == ["지금은 요청이 많아 잠시 쉬고 있습니다. 조금 뒤에 다시 답해 주세요."]
    assert f"**{agent.EXPLORE}**" in texts(app)


def test_jev_error_is_shown_without_details(app, monkeypatch, capsys):
    def broken(request, transport=None):
        raise jev.JevError("요청이 실패했습니다 (HTTP 429): provider-detail-here")

    monkeypatch.setattr(jev, "call", broken)
    answer(app, "빨강 빛이 도는 것이 좋다")
    assert [item.value for item in app.error] == ["Jev에게 묻지 못했습니다. 잠시 뒤에 다시 답해 주세요."]
    assert "provider-detail-here" not in capsys.readouterr().err


def test_missing_key_stops_before_any_question(app, monkeypatch):
    def no_key(*args, **kwargs):
        raise jev.JevError("OpenRouter 키가 없습니다.")

    monkeypatch.setattr(jev, "read_key", no_key)
    app.run()
    assert not app.chat_input and len(app.error) == 1 and "키가 없어" in app.error[0].value
