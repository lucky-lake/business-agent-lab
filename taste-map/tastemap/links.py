"""내 취향 페이지에 붙이는 검색 링크를 만드는 코드.

링크는 구글, 유튜브, 인스타그램의 검색 결과로 가는 주소일 뿐이다. 이 앱은 그 결과를 가져오지 않는다.
검색어는 취향 노트에 적힌 이름과 "더 찾아보려면" 항목으로만 만든다. 사용자가 적은 글은 넣지 않는다.
어떤 링크를 붙일지는 취향의 분야로 정한다: 보는 분야는 이미지와 전시, 듣고 보는 분야는 유튜브.
"""

from __future__ import annotations

import re
from urllib.parse import quote_plus

from .vault import Taste

VISUAL = ("건축·공간", "디자인", "사진", "미술", "패션·하위문화")  # 이미지와 전시로 찾는 분야
WATCH = ("음악", "영화")  # 유튜브로 찾는 분야
_OPEN, _CLOSE = "(『「“", ")』」”"


def google(query: str) -> str:
    return f"https://www.google.com/search?q={quote_plus(query)}"


def images(query: str) -> str:
    return f"https://www.google.com/search?tbm=isch&q={quote_plus(query)}"


def youtube(query: str) -> str:
    return f"https://www.youtube.com/results?search_query={quote_plus(query)}"


def tag(taste: Taste) -> str:
    """인스타그램 해시태그로 쓸 글자. 영어 이름에서 영문자와 숫자만 남긴다."""
    return re.sub(r"[^0-9a-z]", "", taste.name_en.lower())


def head(item: str) -> str:
    """"더 찾아보려면" 항목에서 설명(쌍점 뒤)을 뗀 앞부분. 괄호나 따옴표 안의 쌍점은 건너뛴다."""
    depth, quoted = 0, False
    for index, ch in enumerate(item):
        if ch == '"':
            quoted = not quoted
        elif ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            depth = max(depth - 1, 0)
        elif ch == ":" and not quoted and depth == 0 and item[index + 1 : index + 2] in ("", " "):
            return item[:index].strip()
    return item.strip()


def _link(label: str, url: str) -> dict:
    return {"label": label, "url": url}


def for_item(taste: Taste, item: str) -> list[dict]:
    """"더 찾아보려면" 항목 하나에 붙이는 링크. 검색어는 항목의 앞부분과 취향 이름이다."""
    query = f"{head(item)} {taste.name}"
    found = [_link("구글", google(query))]
    if taste.field in VISUAL:
        found.append(_link("이미지", images(query)))
    elif taste.field in WATCH:
        found.append(_link("유튜브", youtube(query)))
    return found


def for_taste(taste: Taste) -> list[dict]:
    """취향 이름으로 찾는 링크. 분야에 따라 전시, 이미지, 유튜브, 인스타그램을 고른다."""
    hashtag = tag(taste)
    instagram = [_link(f"인스타그램 #{hashtag}", f"https://www.instagram.com/explore/tags/{hashtag}/")] if hashtag else []
    if taste.field in VISUAL:
        return [_link("전시 찾기", google(f"{taste.name} 전시")), _link("이미지", images(taste.name)), *instagram]
    if taste.field in WATCH:
        return [_link("유튜브", youtube(taste.name)), _link("구글", google(taste.name)), *instagram]
    return [_link("구글", google(taste.name))]
