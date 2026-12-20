"""받침에 맞는 조사를 고르는지 확인한다."""

import pytest

from tastemap.josa import josa


@pytest.mark.parametrize(
    "word, particle, expected",
    [
        ("펑크", "이", "가"),
        ("펑크", "을", "를"),
        ("펑크", "은", "는"),
        ("시티팝", "가", "이"),
        ("시티팝", "를", "을"),
        ("국제주의 양식", "는", "은"),
        ("캠프", "으로", "로"),
        ("시티팝", "로", "으로"),
        ("스위스 스타일", "으로", "로"),  # 받침 ㄹ 뒤에서는 "로"
    ],
)
def test_josa_follows_the_final_consonant(word, particle, expected):
    assert josa(word, particle) == expected


@pytest.mark.parametrize(
    "number, particle, expected",
    [
        ("0.95", "로", "로"),  # 오
        ("0.83", "로", "으로"),  # 삼
        ("0.81", "로", "로"),  # 일
        ("0.8", "을", "을"),  # 팔
        ("0.45", "은", "는"),  # 오
        ("0.3", "는", "은"),  # 삼
        ("0.80", "를", "을"),  # 영
    ],
)
def test_josa_reads_a_number_by_its_last_digit(number, particle, expected):
    assert josa(number, particle) == expected


def test_josa_treats_other_endings_as_open():
    assert josa("Punk", "을") == "를" and josa("", "이") == "가"
