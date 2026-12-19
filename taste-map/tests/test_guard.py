"""안전장치 시험. 네트워크를 쓰지 않는다."""

from tastemap import config, guard


def test_clean_answer_cuts_long_text_and_drops_control_characters():
    assert guard.clean_answer("  좋아요\n") == "좋아요"
    assert guard.clean_answer("가\x00나\x1b다\n라\t마") == "가나다\n라\t마"
    assert guard.clean_answer(" \x00\n ") == ""
    assert len(guard.clean_answer("가" * (config.MAX_ANSWER_CHARS + 300))) == config.MAX_ANSWER_CHARS


def test_budget_allows_up_to_the_limit_inside_the_window():
    now = [0.0]
    budget = guard.Budget(2, 60.0, clock=lambda: now[0])
    assert budget.allow() and budget.allow()
    assert not budget.allow()
    now[0] = 59.0
    assert not budget.allow()
    now[0] = 60.0  # 처음 두 번이 시간 밖으로 나감
    assert budget.allow() and budget.allow() and not budget.allow()


def test_refused_attempts_are_not_counted():
    now = [0.0]
    budget = guard.Budget(1, 10.0, clock=lambda: now[0])
    assert budget.allow()
    for _ in range(5):
        assert not budget.allow()
    now[0] = 10.0
    assert budget.allow()


def test_shared_budget_uses_the_configured_limit():
    assert guard.SHARED.limit == config.LIVE_CALLS_PER_HOUR and guard.SHARED.window == 3600.0


def test_brief_keeps_only_the_short_cause():
    assert guard.brief(Exception("요청이 실패했습니다 (HTTP 429): {\"error\": \"...\"}")) == "요청이 실패했습니다 (HTTP 429)"
    assert guard.brief(Exception("응답이 JSON이 아닙니다")) == "응답이 JSON이 아닙니다"
