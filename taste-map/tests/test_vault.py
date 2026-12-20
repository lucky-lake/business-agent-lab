"""노트 읽기 시험. 노트 속 서지 정보는 시험용으로 지어낸 것이다."""

from pathlib import Path

import pytest

from tastemap import vault

NOTE = """---
title: "Quiet Rooms: A Study of Background Music"
authors: Fernández, Ana
year: 2020
doi:
auto_check: 미확인
tags:
  - 음악
  - 인터넷
---

## 이 자료가 말하는 것

- 본문 [[다른 노트]]

## 출처

%% 설명 속 링크 [[주석 안]] 은 세지 않는다 %%

- [[sources/fernandez-2020-quiet-rooms|Fernández 2020]]
- [[kim-2019-slow-songs#초록]]
- [[sources/fernandez-2020-quiet-rooms]]
"""


def write(tmp_path: Path, text: str, name: str = "note.md") -> Path:
    path = tmp_path / name
    path.write_bytes(text.encode("utf-8"))
    return path


def test_read_note_parses_front_matter(tmp_path):
    note = vault.read_note(write(tmp_path, NOTE))
    assert note.meta["title"] == "Quiet Rooms: A Study of Background Music"
    assert note.meta["year"] == "2020"
    assert note.meta["doi"] == ""
    assert note.meta["auto_check"] == "미확인"
    assert note.meta["tags"] == ["음악", "인터넷"]
    assert note.body.lstrip().startswith("## 이 자료가 말하는 것")


def test_note_without_front_matter_has_empty_meta(tmp_path):
    note = vault.read_note(write(tmp_path, "## 제목\n\n글\n"))
    assert note.meta == {}
    assert note.body == "## 제목\n\n글\n"


def test_unreadable_front_matter_line_is_an_error(tmp_path):
    with pytest.raises(ValueError):
        vault.read_note(write(tmp_path, "---\n이건 값이 아님\n---\n"))


def test_section_and_links_skip_comments_and_duplicates(tmp_path):
    note = vault.read_note(write(tmp_path, NOTE))
    section = vault.section(note.body, "출처")
    assert vault.links(section) == ["fernandez-2020-quiet-rooms", "kim-2019-slow-songs"]
    assert vault.section(note.body, "없는 제목") == ""


def test_update_meta_changes_only_the_given_values(tmp_path):
    path = write(tmp_path, NOTE)
    vault.update_meta(path, {"auto_check": "통과", "auto_check_note": "제목: 맞음"})
    note = vault.read_note(path)
    assert note.meta["auto_check"] == "통과"
    assert note.meta["auto_check_note"] == "제목: 맞음"
    assert note.meta["title"] == "Quiet Rooms: A Study of Background Music"
    assert note.meta["tags"] == ["음악", "인터넷"]
    text = path.read_bytes().decode("utf-8")
    assert text.split("---\n", 2)[2] == NOTE.split("---\n", 2)[2]
    assert 'title: "Quiet Rooms: A Study of Background Music"' in text


def test_update_meta_keeps_windows_line_endings(tmp_path):
    path = write(tmp_path, NOTE.replace("\n", "\r\n"))
    vault.update_meta(path, {"auto_check": "실패"})
    raw = path.read_bytes().decode("utf-8")
    assert "\r\n" in raw and "\n" not in raw.replace("\r\n", "")
    assert vault.read_note(path).meta["auto_check"] == "실패"


def test_list_notes_skips_templates_and_hidden_files(tmp_path):
    write(tmp_path, NOTE, "b.md")
    write(tmp_path, NOTE, "a.md")
    write(tmp_path, NOTE, "_draft.md")
    write(tmp_path, NOTE, ".hidden.md")
    assert [n.name for n in vault.list_notes(tmp_path)] == ["a", "b"]


# --- 취향 노트. 내용은 시험용으로 지어낸 것이다.

TASTE = """---
name_ko: 조용한 방
name_en: Quiet Room
field: 음악
status: 초안
---

%%
양식 설명 [[주석 안의 링크]]
%%

## 설명

%% 출처는 달지 않는다. %%

배경처럼 흐르는 느린 음악이다. 아나 페르난데스의 『방』이 대표적인 예다.

## 특징

- 소리가 작고 변화가 느리다. [[fernandez-2020-quiet-rooms]] 5쪽, [[kim-2019-slow-songs]] 초록
- 가사가 거의 없다. [[kim-2019-slow-songs]] 12쪽

## 뿌리

1970년대 실험 음악에서 나왔다. [[fernandez-2020-quiet-rooms]] 7쪽

뒤에 전자음악과 섞였다. [[kim-2019-slow-songs]] 2쪽

## 대표 예

%% 확인한 출처에 나오는 것만 적는다. %%

- 아나 페르난데스, 『방』(1978) [[fernandez-2020-quiet-rooms]] 9쪽

## 이웃 취향

%% Jev 유사도로 채운다. 손으로 고치지 않는다. %%

## 더 찾아보려면

- 테이프 루프 [[fernandez-2020-quiet-rooms]] 8쪽

## 쓸 수 있는 출처

- [[lee-2021-unused]] (논문)

## 출처

- [[fernandez-2020-quiet-rooms]]
- [[kim-2019-slow-songs]]
"""


def test_read_taste_strips_citations_and_comments(tmp_path):
    taste = vault.read_taste(write(tmp_path, TASTE, "조용한 방.md"), group="고요")
    assert (taste.name, taste.name_en, taste.field, taste.group) == ("조용한 방", "Quiet Room", "음악", "고요")
    assert taste.summary == "배경처럼 흐르는 느린 음악이다. 아나 페르난데스의 『방』이 대표적인 예다."
    assert taste.lead == "배경처럼 흐르는 느린 음악이다."  # 좁은 자리에는 첫 문장만 쓴다
    assert taste.features == ["소리가 작고 변화가 느리다.", "가사가 거의 없다."]
    assert taste.roots == ["1970년대 실험 음악에서 나왔다.", "뒤에 전자음악과 섞였다."]
    assert taste.examples == ["아나 페르난데스, 『방』(1978)"]
    assert taste.more == ["테이프 루프"]
    assert taste.neighbors == []
    assert taste.sources == ["fernandez-2020-quiet-rooms", "kim-2019-slow-songs"]
    assert taste.description == "배경처럼 흐르는 느린 음악이다. 아나 페르난데스의 『방』이 대표적인 예다. 소리가 작고 변화가 느리다. 가사가 거의 없다."


def test_read_taste_keeps_where_each_sentence_comes_from(tmp_path):
    taste = vault.read_taste(write(tmp_path, TASTE, "조용한 방.md"))
    assert taste.summary not in taste.cites  # 설명에는 출처를 달지 않는다
    assert taste.cites["소리가 작고 변화가 느리다."] == [("fernandez-2020-quiet-rooms", "5쪽"), ("kim-2019-slow-songs", "초록")]
    assert taste.cites["뒤에 전자음악과 섞였다."] == [("kim-2019-slow-songs", "2쪽")]
    assert taste.cites["아나 페르난데스, 『방』(1978)"] == [("fernandez-2020-quiet-rooms", "9쪽")]
    assert "양식 설명" not in "".join(taste.cites)  # 주석 안의 링크는 근거로 읽지 않는다


def test_read_taste_reads_the_question_written_under_a_sentence(tmp_path):
    assert vault.read_taste(write(tmp_path, TASTE, "조용한 방.md")).asks == {}
    feature = "- 가사가 거의 없다. [[kim-2019-slow-songs]] 12쪽"
    example = "- 아나 페르난데스, 『방』(1978) [[fernandez-2020-quiet-rooms]] 9쪽"
    text = TASTE.replace(feature, feature + "\n    - 묻는 말: 가사 없는 곡을 즐겨 듣나요?\n    - 묻는 말: 둘째 줄은 쓰지 않는다")
    text = text.replace(example, example + "\n\t- 묻는 말: 아나 페르난데스의 『방』 같은 음반을 찾아 듣나요?")
    taste = vault.read_taste(write(tmp_path, text, "조용한 방.md"))
    assert taste.asks == {
        "가사가 거의 없다.": "가사 없는 곡을 즐겨 듣나요?",
        "아나 페르난데스, 『방』(1978)": "아나 페르난데스의 『방』 같은 음반을 찾아 듣나요?",
    }
    # 묻는 말은 노트의 문장이 아니다. 특징, 대표 예, Jev에 보여 주는 글, 근거에 섞이지 않는다
    assert taste.features == ["소리가 작고 변화가 느리다.", "가사가 거의 없다."]
    assert taste.examples == ["아나 페르난데스, 『방』(1978)"]
    assert "묻는 말" not in taste.description and not any("묻는 말" in line for line in taste.cites)


def test_a_place_with_a_comma_stays_whole(tmp_path):
    text = TASTE.replace("[[fernandez-2020-quiet-rooms]] 7쪽", "[[fernandez-2020-quiet-rooms]] PDF 1, 9쪽")
    taste = vault.read_taste(write(tmp_path, text, "조용한 방.md"))
    assert taste.cites["1970년대 실험 음악에서 나왔다."] == [("fernandez-2020-quiet-rooms", "PDF 1, 9쪽")]


def test_read_tastes_follows_the_map_order_and_skips_missing_notes(tmp_path):
    (tmp_path / "tastes").mkdir()
    write(tmp_path / "tastes", TASTE, "조용한 방.md")
    write(tmp_path / "tastes", TASTE.replace("조용한 방", "시끄러운 방"), "시끄러운 방.md")
    names = tmp_path / "map_names.csv"
    names.write_text("group,name_ko,name_en,field\n소란,시끄러운 방,Loud Room,음악\n없음,없는 노트,None,음악\n고요,조용한 방,Quiet Room,음악\n", encoding="utf-8")
    tastes = vault.read_tastes(tmp_path, names)
    assert [(t.name, t.group) for t in tastes] == [("시끄러운 방", "소란"), ("조용한 방", "고요")]


def test_write_section_replaces_only_that_section(tmp_path):
    path = write(tmp_path, TASTE.replace("\n", "\r\n"), "조용한 방.md")
    vault.write_section(path, "이웃 취향", ["- [[느린 영화]] (영화)", "- [[빈 방]] (건축·공간)"])
    raw = path.read_bytes().decode("utf-8")
    assert "\r\n" in raw and "\n" not in raw.replace("\r\n", "")
    taste = vault.read_taste(path)
    assert taste.neighbors == ["느린 영화", "빈 방"]
    assert "%% Jev 유사도로 채운다. 손으로 고치지 않는다. %%" in raw
    assert taste.features == ["소리가 작고 변화가 느리다.", "가사가 거의 없다."]
    assert taste.sources == ["fernandez-2020-quiet-rooms", "kim-2019-slow-songs"]

    vault.write_section(path, "이웃 취향", ["- [[빈 방]] (건축·공간)"])
    assert vault.read_taste(path).neighbors == ["빈 방"]
    with pytest.raises(ValueError):
        vault.write_section(path, "없는 칸", [])
