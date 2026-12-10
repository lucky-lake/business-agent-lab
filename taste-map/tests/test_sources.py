"""출처 확인 시험. 서지 정보는 시험용으로 지어낸 것이고 실제 자료가 아니다."""

from pathlib import Path

from tastemap import config, sources, vault

META = {
    "title": "Quiet Rooms: A Study of Background Music",
    "authors": "Fernández, Ana",
    "year": "2020",
    "doi": "https://doi.org/10.1000/example",
    "url": "",
}
RECORD = {
    "title": "Quiet Rooms",
    "subtitle": ["A Study of Background Music"],
    "author": [{"family": "Fernandez", "given": "Ana"}],
    "issued": {"date-parts": [[2020, 6]]},
}


def fake_fetch(record=None, page=None, error=None):
    def fetch(kind, target):
        if error:
            raise OSError(error)
        return record if kind == "doi" else page

    return fetch


def source_text(auto_check="통과", read_date="2026-12-10", academic="true", **meta) -> str:
    fields = {**META, "academic": academic, "auto_check": auto_check, "read_date": read_date, **meta}
    lines = [f'{key}: "{value}"' if ": " in str(value) else f"{key}: {value}" for key, value in fields.items()]
    return "---\n" + "\n".join(lines) + "\n---\n\n## 이 자료가 말하는 것\n\n- \n"


def make_vault(tmp_path: Path, tastes: dict[str, list[str]], source_notes: dict[str, str]) -> Path:
    (tmp_path / "tastes").mkdir()
    (tmp_path / "sources").mkdir()
    for name, linked in tastes.items():
        body = "---\nname_ko: " + name + "\n---\n\n## 출처\n\n" + "".join(f"- [[sources/{s}]]\n" for s in linked)
        (tmp_path / "tastes" / f"{name}.md").write_bytes(body.encode("utf-8"))
    for name, text in source_notes.items():
        (tmp_path / "sources" / f"{name}.md").write_bytes(text.encode("utf-8"))
    return tmp_path


def test_norm_keeps_korean_and_drops_accents():
    assert sources.norm("Fernández, Ana") == "fernandez ana"
    assert sources.norm("모노노아와레 (物の哀れ)") == "모노노아와레"


def test_same_title_allows_missing_subtitle_but_not_other_titles():
    assert sources.same_title("Subculture", "Subculture: The Meaning of Style")
    assert sources.same_title("Grunge: Music and Memory", "Grunge — music and memory")
    assert not sources.same_title("Street Art", "Street Photography")
    assert not sources.same_title("Pop", "Pop Art")  # 앞 낱말만 같은 다른 제목은 낱말 단위로 가른다


def test_verify_passes_when_record_matches():
    result, why = sources.verify(META, fake_fetch(record=RECORD))
    assert result == sources.PASS, why


def test_verify_ignores_tags_in_the_registered_title():
    record = {**RECORD, "title": "Quiet <i>Rooms</i>"}
    assert sources.verify(META, fake_fetch(record=record))[0] == sources.PASS


def test_verify_accepts_title_whose_tag_swallowed_a_space():
    # 등록 정보에는 "Park's<i>Quiet Rooms</i>"처럼 태그 앞의 띄어쓰기가 빠진 제목이 있다
    meta = {**META, "title": "Reading Park's Quiet Rooms"}
    record = {**RECORD, "title": "Reading Park's<i>Quiet Rooms</i>", "subtitle": []}
    assert sources.verify(meta, fake_fetch(record=record))[0] == sources.PASS


def test_verify_fails_on_wrong_title_year_or_author():
    assert sources.verify(META, fake_fetch(record={**RECORD, "title": "Something Else", "subtitle": []}))[0] == sources.FAIL
    assert sources.verify(META, fake_fetch(record={**RECORD, "issued": {"date-parts": [[2009]]}}))[0] == sources.FAIL
    assert sources.verify(META, fake_fetch(record={**RECORD, "author": [{"family": "Kim"}]}))[0] == sources.FAIL


def test_verify_allows_one_year_difference_between_online_and_print():
    assert sources.verify(META, fake_fetch(record={**RECORD, "issued": {"date-parts": [[2021]]}}))[0] == sources.PASS


def test_verify_uses_page_when_there_is_no_doi():
    meta = {**META, "doi": "", "url": "https://example.org/entry"}
    page = "<html><title>Quiet Rooms: A Study of Background Music</title></html>"
    assert sources.verify(meta, fake_fetch(page=page))[0] == sources.PASS
    assert sources.verify(meta, fake_fetch(page="<html>다른 글</html>"))[0] == sources.FAIL


def test_verify_without_doi_and_url_fails_and_network_error_stays_unchecked():
    assert sources.verify({**META, "doi": ""}, fake_fetch(record=RECORD))[0] == sources.FAIL
    assert sources.verify(META, fake_fetch(error="timed out"))[0] == sources.UNCHECKED


def test_verify_notes_writes_result_and_skips_passed_notes(tmp_path):
    root = make_vault(tmp_path, {}, {"new": source_text(auto_check="미확인"), "old": source_text(auto_check="통과")})
    done = sources.verify_notes(root / "sources", fake_fetch(record=RECORD), today="2026-12-10")
    assert [item["source"] for item in done] == ["new"]
    meta = vault.read_note(root / "sources" / "new.md").meta
    assert (meta["auto_check"], meta["auto_check_date"]) == ("통과", "2026-12-10")


def test_verify_notes_leaves_note_unchanged_on_network_error(tmp_path):
    root = make_vault(tmp_path, {}, {"new": source_text(auto_check="미확인")})
    before = (root / "sources" / "new.md").read_bytes()
    done = sources.verify_notes(root / "sources", fake_fetch(error="timed out"))
    assert done[0]["result"] == sources.UNCHECKED
    assert (root / "sources" / "new.md").read_bytes() == before


def test_count_needs_auto_check_and_reading_and_one_academic(tmp_path):
    root = make_vault(
        tmp_path,
        {
            "앰비언트": ["a", "b"],
            "시티팝": ["a", "unread"],
            "그런지": ["web1", "web2"],
            "펑크": ["a", "gone"],
        },
        {
            "a": source_text(),
            "b": source_text(academic="false"),
            "unread": source_text(read_date=""),
            "web1": source_text(academic="false"),
            "web2": source_text(academic="false"),
        },
    )
    rows, passed = sources.criterion1(root, ["앰비언트", "시티팝", "그런지", "펑크", "캠프"])
    by_name = {row["name"]: row for row in rows}
    assert by_name["앰비언트"]["ok"] and by_name["앰비언트"]["usable"] == 2
    assert not by_name["시티팝"]["ok"] and by_name["시티팝"]["usable"] == 1  # 읽지 않은 출처는 세지 않는다
    assert not by_name["그런지"]["ok"] and by_name["그런지"]["academic"] == 0  # 학술 자료가 없다
    assert by_name["펑크"]["missing"] == ["gone"]
    assert not by_name["캠프"]["note"]
    assert not passed


def test_criterion_passes_only_with_enough_notes(tmp_path, monkeypatch):
    root = make_vault(tmp_path, {"앰비언트": ["a", "b"], "시티팝": ["a", "b"]}, {"a": source_text(), "b": source_text()})
    monkeypatch.setattr(config, "MIN_NOTES", 2)
    assert sources.criterion1(root, ["앰비언트", "시티팝"])[1]
    monkeypatch.setattr(config, "MIN_NOTES", 3)
    assert not sources.criterion1(root, ["앰비언트", "시티팝"])[1]
