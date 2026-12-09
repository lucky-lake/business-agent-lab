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
