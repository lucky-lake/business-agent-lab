"""취향지도(옵시디언 보관함)의 노트를 읽고 고치는 코드.

노트는 머리말(--- 사이의 `이름: 값` 줄)과 본문으로 되어 있다.
머리말은 양식에서 쓰는 단순한 형태만 읽는다: 한 줄에 값 하나, 또는 `- 항목` 목록.
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from dataclasses import field as _list_field
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent / "vault"
MAP_NAMES = Path(__file__).resolve().parent.parent / "data" / "map_names.csv"

_KEY_LINE = re.compile(r"^([^\s:#-][^\s:]*):(?:[ \t]+(.*))?$")
_ITEM_LINE = re.compile(r"^[ \t]+-[ \t]+(.*)$")
_LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
_COMMENT = re.compile(r"%%.*?%%", re.S)
_CITATION = re.compile(r"\s*\[\[.*$")  # 문장 끝의 출처 표기: [[출처 노트]] 쪽
_ASK = re.compile(r"^\s*-\s*묻는 말\s*:\s*(.*)$")  # 문장 바로 아래에 적는 줄: `    - 묻는 말: …`
_NEEDS_QUOTES = re.compile(r"""(: |\s#|^[\[\]{}#&*!|>'"%@`,\-?])""")


@dataclass
class Note:
    path: Path
    meta: dict
    body: str

    @property
    def name(self) -> str:
        return self.path.stem


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            return str(json.loads(value))
        except ValueError:
            return value[1:-1]
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    return value


def _quote(value: str) -> str:
    if value == "" or not _NEEDS_QUOTES.search(value):
        return value
    return json.dumps(value, ensure_ascii=False)


def split_note(text: str) -> tuple[list[str], str]:
    """노트 글을 머리말 줄들과 본문으로 나눈다. 머리말이 없으면 빈 목록을 준다."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return [], text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return lines[1:i], "\n".join(lines[i + 1 :])
    raise ValueError("머리말을 닫는 --- 줄이 없습니다")


def parse_meta(lines: list[str]) -> dict:
    meta: dict = {}
    key = None
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = _ITEM_LINE.match(line)
        if item and key is not None:
            if not isinstance(meta[key], list):
                meta[key] = []
            meta[key].append(_unquote(item.group(1)))
            continue
        found = _KEY_LINE.match(line)
        if not found:
            raise ValueError(f"읽을 수 없는 머리말 줄: {line!r}")
        key = found.group(1)
        meta[key] = _unquote(found.group(2) or "")
    return meta


def _read_text(path: Path) -> tuple[str, str]:
    raw = path.read_bytes().decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n"), newline


def read_note(path: Path) -> Note:
    text, _ = _read_text(Path(path))
    lines, body = split_note(text)
    return Note(Path(path), parse_meta(lines), body)


def list_notes(folder: Path) -> list[Note]:
    """폴더의 노트를 이름순으로 읽는다. 점이나 밑줄로 시작하는 파일은 건너뛴다."""
    paths = sorted(p for p in Path(folder).glob("*.md") if p.name[0] not in "._")
    return [read_note(p) for p in paths]


def update_meta(path: Path, updates: dict[str, str]) -> None:
    """머리말의 값만 바꾼다. 다른 줄과 본문, 줄바꿈 방식은 그대로 둔다."""
    path = Path(path)
    text, newline = _read_text(path)
    lines, body = split_note(text)
    if not lines and not text.startswith("---"):
        raise ValueError(f"머리말이 없는 노트입니다: {path.name}")
    left = dict(updates)
    for i, line in enumerate(lines):
        found = _KEY_LINE.match(line)
        if found and found.group(1) in left:
            value = left.pop(found.group(1))
            lines[i] = f"{found.group(1)}: {_quote(value)}".rstrip()
    lines += [f"{key}: {_quote(value)}".rstrip() for key, value in left.items()]
    out = "\n".join(["---", *lines, "---"]) + "\n" + body
    path.write_bytes(out.replace("\n", newline).encode("utf-8"))


def section(body: str, title: str) -> str:
    """본문에서 `## 제목` 아래의 글을 준다. 다음 `## ` 앞까지."""
    picked: list[str] = []
    inside = False
    for line in body.split("\n"):
        if line.startswith("## "):
            inside = line[3:].strip() == title
            continue
        if inside:
            picked.append(line)
    return "\n".join(picked).strip()


def links(text: str) -> list[str]:
    """글에 있는 [[링크]]의 노트 이름. 주석(%% %%) 안의 것은 빼고, 폴더와 확장자는 뗀다."""
    names = []
    for target in _LINK.findall(_COMMENT.sub("", text)):
        name = target.strip().replace("\\", "/").split("/")[-1]
        if name.endswith(".md"):
            name = name[:-3]
        if name and name not in names:
            names.append(name)
    return names


# --- 취향 노트


@dataclass
class Taste:
    """취향 노트 하나. 문장 끝의 출처 표기는 문장에서 떼어 cites에 따로 담는다.

    설명은 특징·뿌리·대표 예의 문장을 간추린 글이라 출처 표기를 달지 않는다.
    """

    name: str
    name_en: str = ""
    field: str = ""
    group: str = ""  # 이름을 고를 때 쓴 테마(data/map_names.csv의 group 칸)
    summary: str = ""  # 설명(두세 문장)
    features: list[str] = _list_field(default_factory=list)
    roots: list[str] = _list_field(default_factory=list)
    examples: list[str] = _list_field(default_factory=list)
    neighbors: list[str] = _list_field(default_factory=list)  # 이웃 취향의 이름
    more: list[str] = _list_field(default_factory=list)  # 더 찾아보려면
    sources: list[str] = _list_field(default_factory=list)  # 출처 노트 이름
    cites: dict[str, list[tuple[str, str]]] = _list_field(default_factory=dict)  # 문장 → [(출처 노트 이름, 그 안의 위치)]
    asks: dict[str, str] = _list_field(default_factory=dict)  # 특징·대표 예의 문장 → 그 문장을 바탕으로 적어 둔 묻는 말

    @property
    def description(self) -> str:
        """Jev에게 보여 줄 글: 설명과 특징."""
        return " ".join([self.summary, *self.features]).strip()

    @property
    def lead(self) -> str:
        """설명의 첫 문장. 지도의 말풍선처럼 자리가 좁은 곳에 쓴다."""
        found = re.match(r".*?다\.(?=\s|$)", self.summary)
        return found.group(0) if found else self.summary


def _sentences(text: str) -> list[str]:
    """칸의 글을 줄마다 나누고, 주석과 목록 표시와 문장 끝의 출처 표기를 뗀다. 묻는 말을 적은 줄은 문장이 아니다."""
    found = []
    for line in _COMMENT.sub("", text).split("\n"):
        if _ASK.match(line):
            continue
        line = _CITATION.sub("", line).strip()
        line = re.sub(r"^-\s*", "", line)
        if line:
            found.append(line)
    return found


def _cited(text: str) -> dict[str, list[tuple[str, str]]]:
    """칸의 글에서 문장마다 끝에 붙은 출처 표기를 읽는다: {문장: [(출처 노트 이름, 그 안의 위치)]}.

    `문장 [[출처 노트]] 3쪽, [[다른 출처]] 초록`처럼 여럿이면 순서대로 담는다.
    """
    found: dict[str, list[tuple[str, str]]] = {}
    for raw in _COMMENT.sub("", text).split("\n"):
        line = re.sub(r"^-\s*", "", _CITATION.sub("", raw).strip())
        marks = list(_LINK.finditer(raw))
        if not line or not marks or _ASK.match(raw):
            continue
        cites = []
        for index, mark in enumerate(marks):
            end = marks[index + 1].start() if index + 1 < len(marks) else len(raw)
            names = links(mark.group(0))
            if names:
                cites.append((names[0], raw[mark.end() : end].strip().strip(",;").strip()))
        found[line] = cites
    return found


def _asks(text: str) -> dict[str, str]:
    """칸의 글에서 문장 바로 아래에 적어 둔 묻는 말을 읽는다: {문장: 묻는 말}.

    에이전트는 노트의 문장을 그대로 내보이지 않고 이 말로 묻는다. 한 문장에 여럿이면 첫 줄만 쓴다.
    """
    found: dict[str, str] = {}
    above = ""
    for raw in _COMMENT.sub("", text).split("\n"):
        ask = _ASK.match(raw)
        if not ask:
            above = re.sub(r"^-\s*", "", _CITATION.sub("", raw).strip()) or above
        elif above and ask.group(1).strip():
            found.setdefault(above, ask.group(1).strip())
    return found


def read_taste(path: Path, group: str = "") -> Taste:
    note = read_note(path)
    part = lambda title: section(note.body, title)  # noqa: E731
    summary = " ".join(_sentences(part("설명")))
    cites = {line: found for title in ("특징", "뿌리", "대표 예") for line, found in _cited(part(title)).items()}
    return Taste(
        name=str(note.meta.get("name_ko") or note.name),
        name_en=str(note.meta.get("name_en", "")),
        field=str(note.meta.get("field", "")),
        group=group,
        summary=summary,
        features=_sentences(part("특징")),
        roots=_sentences(part("뿌리")),
        examples=_sentences(part("대표 예")),
        neighbors=links(part("이웃 취향")),
        more=_sentences(part("더 찾아보려면")),
        sources=links(part("출처")),
        cites=cites,
        asks={**_asks(part("특징")), **_asks(part("대표 예"))},
    )


def map_rows(path: Path = MAP_NAMES) -> list[dict]:
    """지도에 넣을 이름 목록. 줄마다 group, name_ko, name_en, field가 있다."""
    with open(path, encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def read_tastes(vault: Path = VAULT, names: Path = MAP_NAMES) -> list[Taste]:
    """지도에 넣을 이름 순서대로 취향 노트를 읽는다. 노트가 없는 이름은 건너뛴다."""
    tastes = []
    for row in map_rows(names):
        path = Path(vault) / "tastes" / f"{row['name_ko']}.md"
        if path.exists():
            tastes.append(read_taste(path, row.get("group", "")))
    return tastes


def write_section(path: Path, title: str, new_lines: list[str]) -> None:
    """`## 제목` 칸의 글을 바꾼다. 칸의 주석(%% %%)과 다른 칸, 줄바꿈 방식은 그대로 둔다."""
    path = Path(path)
    text, newline = _read_text(path)
    lines = text.split("\n")
    try:
        start = next(i for i, line in enumerate(lines) if line.startswith("## ") and line[3:].strip() == title)
    except StopIteration:
        raise ValueError(f"{path.name}: '{title}' 칸이 없습니다") from None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    comments = [line for line in lines[start + 1 : end] if line.strip().startswith("%%")]
    block = [""]
    for comment in comments:
        block += [comment, ""]
    if new_lines:
        block += [*new_lines, ""]
    lines[start + 1 : end] = block
    path.write_bytes("\n".join(lines).replace("\n", newline).encode("utf-8"))
