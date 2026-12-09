"""취향지도(옵시디언 보관함)의 노트를 읽고 고치는 코드.

노트는 머리말(--- 사이의 `이름: 값` 줄)과 본문으로 되어 있다.
머리말은 양식에서 쓰는 단순한 형태만 읽는다: 한 줄에 값 하나, 또는 `- 항목` 목록.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent / "vault"

_KEY_LINE = re.compile(r"^([^\s:#-][^\s:]*):(?:[ \t]+(.*))?$")
_ITEM_LINE = re.compile(r"^[ \t]+-[ \t]+(.*)$")
_LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
_COMMENT = re.compile(r"%%.*?%%", re.S)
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
