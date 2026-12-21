"""답을 적는 칸의 안내 글."""

from tastemap import questions


def test_answer_hint_changes_with_each_question():
    first = questions.opening()
    later = questions.Question("probe:가람:1", "빨강 빛이 도는 것을 좋아하나요?", "가람")
    # 첫 질문과 그 뒤의 질문은 서로 다른 묶음에서 고른다
    assert all(questions.answer_hint(first, count) in questions.OPENING_HINTS for count in range(6))
    assert all(questions.answer_hint(later, count) in questions.ANSWER_HINTS for count in range(6))
    # 이어지는 질문에 같은 글이 나오지 않고, 묶음의 글을 모두 쓴다
    shown = [questions.answer_hint(later, count) for count in range(len(questions.ANSWER_HINTS) + 1)]
    assert all(a != b for a, b in zip(shown, shown[1:]))
    assert set(shown) == set(questions.ANSWER_HINTS)
    assert {questions.answer_hint(first, count) for count in range(3)} == set(questions.OPENING_HINTS)
    # 안내는 짧게 둔다
    assert all(len(hint) <= 20 for hint in [*questions.OPENING_HINTS, *questions.ANSWER_HINTS])
