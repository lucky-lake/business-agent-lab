"""출처 노트를 자동으로 확인하고, 합격 기준 1(취향지도)을 세는 코드.

자동 확인은 "이 서지 정보의 자료가 실제로 있는가"만 본다.
자료가 그 취향을 정말 다루는지는 내가 읽고 확인한다(출처 노트의 read_date).
"""

from __future__ import annotations

import html
import re
import unicodedata
from datetime import date
from pathlib import Path
from typing import Callable

from . import config, vault

PASS, FAIL, UNCHECKED = "통과", "실패", "미확인"
TITLE_OVERLAP = 0.8  # 제목 낱말이 이만큼 겹치면 같은 제목으로 본다

# fetch(kind, target)는 kind가 "doi"이면 서지 정보(dict)를, "url"이면 페이지 글(str)을 준다.
# 접속하지 못하면 OSError를 낸다.
Fetch = Callable[[str, str], object]


def norm(text: object) -> str:
    """견주기 쉽게 소문자로 바꾸고, 악센트와 문장부호를 뗀다."""
    text = unicodedata.normalize("NFKD", str(text or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = unicodedata.normalize("NFC", text).lower()  # 풀린 한글을 다시 합친다
    return re.sub(r"[^0-9a-z가-힣]+", " ", text).strip()


def clean_doi(doi: str) -> str:
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi.strip(), flags=re.I)


def _main_title(title: str) -> str:
    """쌍점이나 줄표 앞의 본제목."""
    return re.split(r":|\s[-–—]\s", str(title), maxsplit=1)[0]


def same_title(mine: str, theirs: str) -> bool:
    """같은 제목인지 본다. 부제가 한쪽에만 적힌 경우도 같은 제목으로 본다."""
    a, b = norm(mine), norm(theirs)
    if not a or not b:
        return False
    if a == b or norm(_main_title(mine)) == b or a == norm(_main_title(theirs)):
        return True
    if a.replace(" ", "") == b.replace(" ", ""):  # 등록된 제목에서 태그 앞의 띄어쓰기가 빠진 경우
        return True
    wa, wb = set(a.split()), set(b.split())
    return len(wa & wb) / len(wa | wb) >= TITLE_OVERLAP


def _first(value: object) -> str:
    """등록 정보의 값(글 또는 목록의 첫 항목)을 태그 없는 글로 준다. 예: <i>제목</i> → 제목"""
    if isinstance(value, list):
        value = value[0] if value else ""
    text = re.sub(r"<[^>]+>", "", html.unescape(str(value or "")))
    return re.sub(r"\s+", " ", text).strip()


def _record_years(record: dict) -> set[int]:
    years = set()
    for key in ("issued", "published", "published-print", "published-online"):
        parts = (record.get(key) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            years.add(int(parts[0][0]))
    return years


def _record_names(record: dict) -> list[str]:
    people = (record.get("author") or []) + (record.get("editor") or [])
    return [norm(p.get("family") or p.get("literal") or p.get("name")) for p in people]


def compare_record(meta: dict, record: dict) -> tuple[str, str]:
    """출처 노트의 서지 정보를 DOI 등록 정보와 견준다. (판정, 설명)을 준다."""
    problems = []
    title = _first(record.get("title"))
    full = (title + " " + _first(record.get("subtitle"))).strip()
    if not (same_title(meta.get("title", ""), title) or same_title(meta.get("title", ""), full)):
        problems.append(f"제목이 다름(등록된 제목: {title[:80]})")
    years = _record_years(record)
    mine = re.search(r"\d{4}", str(meta.get("year", "")))
    if years and not (mine and any(abs(int(mine.group()) - y) <= 1 for y in years)):
        problems.append(f"연도가 다름(등록된 연도: {', '.join(map(str, sorted(years)))})")
    names = [n for n in _record_names(record) if n]
    authors = f" {norm(meta.get('authors', ''))} "
    if names and not any(f" {n} " in authors for n in names):
        problems.append(f"저자가 다름(등록된 첫 저자: {names[0]})")
    if problems:
        return FAIL, "; ".join(problems)
    return PASS, "DOI 등록 정보와 제목·연도·저자가 맞음"


def compare_page(meta: dict, page: str) -> tuple[str, str]:
    """DOI가 없는 출처는 주소의 페이지에 제목이 적혀 있는지만 본다."""
    title = norm(meta.get("title", ""))
    text = norm(re.sub(r"<[^>]+>", " ", page))
    if not title:
        return FAIL, "출처 노트에 제목이 없음"
    words, seen = title.split(), set(text.split())
    if f" {title} " in f" {text} " or sum(w in seen for w in words) / len(words) >= 0.9:
        return PASS, "주소의 페이지에 제목이 있음(DOI 없음)"
    return FAIL, "주소의 페이지에서 제목을 찾지 못함"


def verify(meta: dict, fetch: Fetch) -> tuple[str, str]:
    """출처 하나를 확인한다. 접속하지 못하면 판정을 바꾸지 않도록 '미확인'을 준다."""
    doi, url = clean_doi(str(meta.get("doi", ""))), str(meta.get("url", "")).strip()
    if not doi and not url:
        return FAIL, "doi와 url이 모두 없음"
    try:
        if doi:
            return compare_record(meta, fetch("doi", doi))
        return compare_page(meta, fetch("url", url))
    except OSError as error:
        return UNCHECKED, f"접속하지 못함: {error}"


def verify_notes(sources_dir: Path, fetch: Fetch, recheck: bool = False, today: str | None = None) -> list[dict]:
    """출처 노트를 확인하고 결과를 노트 머리말에 적는다. 이미 통과한 노트는 recheck일 때만 다시 본다."""
    today = today or date.today().isoformat()
    done = []
    for note in vault.list_notes(sources_dir):
        if note.meta.get("auto_check") == PASS and not recheck:
            continue
        result, why = verify(note.meta, fetch)
        if result != UNCHECKED:
            vault.update_meta(note.path, {"auto_check": result, "auto_check_date": today, "auto_check_note": why})
        done.append({"source": note.name, "result": result, "note": why})
    return done


def is_true(value: object) -> bool:
    return str(value).strip().lower() in ("true", "yes", "예", "참")


def usable(meta: dict) -> bool:
    """자동 확인을 통과했고 내가 읽은 출처만 취향 노트에서 쓸 수 있다."""
    return meta.get("auto_check") == PASS and bool(str(meta.get("read_date", "")).strip())


def count_taste(name: str, tastes: dict[str, vault.Note], sources: dict[str, vault.Note]) -> dict:
    row = {"name": name, "note": name in tastes, "linked": 0, "missing": [], "usable": 0, "academic": 0, "ok": False}
    if not row["note"]:
        return row
    linked = vault.links(vault.section(tastes[name].body, "출처"))
    row["linked"] = len(linked)
    for source in linked:
        if source not in sources:
            row["missing"].append(source)
        elif usable(sources[source].meta):
            row["usable"] += 1
            row["academic"] += is_true(sources[source].meta.get("academic"))
    row["ok"] = row["usable"] >= config.MIN_SOURCES and row["academic"] >= config.MIN_ACADEMIC
    return row


def criterion1(vault_dir: Path, names: list[str]) -> tuple[list[dict], bool]:
    """지도에 넣을 이름마다 확인된 출처를 센다. (이름별 결과, 기준 통과 여부)를 준다."""
    tastes = {n.name: n for n in vault.list_notes(Path(vault_dir) / "tastes")}
    sources = {n.name: n for n in vault.list_notes(Path(vault_dir) / "sources")}
    rows = [count_taste(name, tastes, sources) for name in names]
    passed = sum(row["ok"] for row in rows) >= config.MIN_NOTES
    return rows, passed
