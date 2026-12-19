"""화면 전환 시험(합격 기준 5). 화면을 실제로 돌리되 Jev와 취향은 시험용으로 바꿔 넣는다."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from tastemap import agent, config, guard, jev, questions, vault  # noqa: E402
from tastemap.vault import Taste  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TASTES = [
    Taste(
        "가람",
        name_en="Garam",
        field="음악",
        summary="가람 설명",
        features=["빨강 빛의 첫 특징", "빨강 빛의 둘째 특징"],
        roots=["가람의 뿌리"],
        neighbors=["나래"],
        more=["더 볼 것"],
        sources=["kim-2020-test"],
    ),
    Taste("나래", name_en="Narae", field="영화", summary="나래 설명", features=["파랑 빛의 특징"], neighbors=["가람"]),
    Taste("다솜", name_en="Dasom", field="사진", summary="다솜 설명", features=["노랑 빛의 특징"]),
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
    return "\n".join(item.value for kind in (app.caption, app.subheader, app.markdown, app.info) for item in kind)


def answer(app, text):
    app.text_area(key="answer_text").set_value(text)
    app.button[0].click()
    return app.run()


def test_screen_moves_from_explore_to_narrow_to_my_page(app):
    assert not app.exception
    assert f"**{agent.EXPLORE}**" in texts(app)
    assert questions.OPENING_TEXT in texts(app)

    answer(app, "빨강 빛이 도는 것이 좋다")
    assert not app.exception
    assert f"**{agent.NARROW}**" in texts(app)
    assert "빨강 빛의 첫 특징" in texts(app) and "가람" not in texts(app)

    answer(app, "많이 끌린다")
    assert "혹시 이 취향인가요?" in texts(app) and "## 가람 (Garam)" in texts(app)

    app.button(key="yes").click()
    app.run()
    shown = texts(app)
    assert f"**{agent.PAGE}**" in shown
    for expected in ("## 가람 (Garam)", "**뿌리**", "- 가람의 뿌리", "**이웃 취향**", "- 나래 (영화 · 다른 분야)", "**출처**", "- kim-2020-test", "**웹에서 찾아보기**", "인스타그램 #garam"):
        assert expected in shown
    assert "- 더 볼 것 · [구글](https://www.google.com/search?q=" in shown
    assert "이 앱이 확인한 내용이 아닙니다" in shown


def test_screen_says_unknown_when_nothing_crosses_the_line(app):
    for _ in range(10):
        if not app.text_area:
            break
        answer(app, "잘 모르겠다")
    shown = texts(app)
    assert f"**{agent.PAGE}**" in shown and "아직 모르겠습니다" in shown
    assert "## " not in shown


def test_no_goes_back_to_asking(app):
    answer(app, "빨강 빛이 도는 것이 좋다")
    answer(app, "많이 끌린다")
    app.button(key="no").click()
    app.run()
    assert "혹시 이 취향인가요?" not in texts(app)
    assert app.text_area and "가람" not in "\n".join(item.value for item in app.markdown[:1])


def test_empty_answer_is_not_sent(app):
    answer(app, "   ")
    assert [item.value for item in app.warning] == ["답을 적어 주세요."]
    assert f"**{agent.EXPLORE}**" in texts(app)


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
    assert not app.text_area and len(app.error) == 1 and "키가 없어" in app.error[0].value
