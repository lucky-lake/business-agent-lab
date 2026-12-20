"""취향 이름에 곁들일 사진을 읽는 코드.

사진은 자유 라이선스 자료만 쓴다. 표(data/taste_images.csv)에 취향 이름, 파일, 무엇의 사진인지, 만든 사람, 라이선스, 자료가 있는 주소를 적고,
화면에는 사진마다 이 내용을 함께 보여준다. 만든 사람, 라이선스, 주소는 위키미디어 공용의 등록 정보에서 옮겨 적은 값이다.
표에 없는 취향은 사진 없이 보여준다. 파일은 모두 원본의 크기를 줄인 것이다.
한 취향에 줄이 여럿이면 첫 줄이 대표 사진이고, 나머지는 설명과 대표 예에 나오는 것의 사진이다.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

TABLE = Path(__file__).resolve().parent.parent / "data" / "taste_images.csv"
FOLDER = Path(__file__).resolve().parent.parent / "assets" / "tastes"
FREE = ("Public domain", "CC0", "CC BY ", "CC BY-SA ")  # 쓸 수 있는 라이선스 이름의 앞머리
CHANGED = "크기를 줄임"  # 원본에서 바꾼 것


def is_free(license_name: str) -> bool:
    """자유 라이선스인지. 비영리 전용(NC)이나 변경 금지(ND)가 붙은 것은 쓰지 않는다."""
    return (license_name + " ").startswith(FREE)


@dataclass(frozen=True)
class Picture:
    name: str  # 취향 이름
    path: Path
    shows: str  # 무엇의 사진인지
    author: str
    license: str
    license_url: str
    source: str  # 자료가 있는 주소

    @property
    def credit(self) -> str:
        """사진 아래에 적을 출처 표기(마크다운)."""
        terms = f"[{self.license}]({self.license_url})" if self.license_url else self.license
        return f"{self.shows} · 사진·그림: {self.author} · {terms} · [출처]({self.source}) · {CHANGED}"


def read_pictures(table: Path = TABLE, folder: Path = FOLDER) -> dict[str, list[Picture]]:
    """취향 이름 → 사진들(표에 적힌 순서, 첫 장이 대표 사진). 자유 라이선스가 아니거나 파일이 없는 줄은 뺀다."""
    if not Path(table).exists():
        return {}
    with open(table, encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    found: dict[str, list[Picture]] = {}
    for row in rows:
        path = Path(folder) / row["file"]
        if not is_free(row["license"]) or not path.is_file():
            continue
        found.setdefault(row["name_ko"], []).append(
            Picture(row["name_ko"], path, row["shows"], row["author"], row["license"], row["license_url"], row["source"])
        )
    return found
