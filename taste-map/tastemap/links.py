"""내 취향 페이지에 붙이는 검색 링크를 만드는 코드.

링크는 구글, 유튜브, 인스타그램의 검색 결과로 가는 주소일 뿐이다. 이 앱은 그 결과를 가져오지 않는다.
검색어는 취향 노트에 적힌 이름, 대표 예, "더 찾아보려면" 항목으로만 만든다. 사용자가 적은 글은 넣지 않는다.
어떤 링크를 붙일지는 취향의 분야로 정한다: 보는 분야에는 이미지를 더한다. 유튜브는 모든 분야에 붙인다.
전시나 공연처럼 요즘 열리는 것은 최근 한 달의 검색 결과로 가는 링크로 따로 준다.
사진 아래의 "다른 사진 보기"와 더 알아가기의 "영상"의 검색어에는 분야를 나타내는 말을 덧붙인다.
"""

from __future__ import annotations

import re
from urllib.parse import quote_plus

from .vault import Taste

VISUAL = ("건축·공간", "디자인", "사진", "미술", "패션·하위문화")  # 이미지와 전시로 찾는 분야
WATCH = ("음악", "영화")  # 이름으로 찾을 때 유튜브를 먼저 두는 분야
# 분야마다 검색어에 덧붙이는 말(한국어, 영어). 이름만 넣으면 다른 뜻이 먼저 나오는 것을 줄인다(캠프, 펑크)
HINTS = {
    "건축·공간": ("건축", "architecture"),
    "디자인": ("디자인", "design"),
    "사진": ("사진", "photography"),
    "미술": ("미술", "art"),
    "패션·하위문화": ("패션", "fashion"),
    "음악": ("음악", "music"),
    "영화": ("영화", "film"),
    "미학 개념": ("미학", "aesthetics"),
}
EVENTS = {"음악": ("공연", "전시"), "영화": ("상영", "영화제")}  # 분야마다 요즘 열리는 것으로 찾을 말
OTHER_EVENTS = ("전시", "행사")  # 그 밖의 분야
RECENT = "tbs=qdr:m"  # 구글 검색 결과를 최근 한 달로 거르는 값
_OPEN, _CLOSE = "(『「“", ")』」”"


def google(query: str) -> str:
    return f"https://www.google.com/search?q={quote_plus(query)}"


def images(query: str) -> str:
    return f"https://www.google.com/search?tbm=isch&q={quote_plus(query)}"


def youtube(query: str) -> str:
    return f"https://www.youtube.com/results?search_query={quote_plus(query)}"


def google_recent(query: str) -> str:
    """최근 한 달의 구글 검색 결과."""
    return f"https://www.google.com/search?{RECENT}&q={quote_plus(query)}"


def news_recent(query: str) -> str:
    """최근 한 달의 구글 뉴스 검색 결과."""
    return f"https://www.google.com/search?tbm=nws&{RECENT}&q={quote_plus(query)}"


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
    return _by_field(taste, f"{head(item)} {taste.name}")


def _by_field(taste: Taste, query: str) -> list[dict]:
    """검색어 하나에 붙이는 링크. 구글과 유튜브는 늘 붙이고, 보는 분야에는 이미지를 더한다."""
    found = [_link("구글", google(query))]
    if taste.field in VISUAL:
        found.append(_link("이미지", images(query)))
    found.append(_link("유튜브", youtube(query)))
    return found


def for_example(taste: Taste, item: str) -> list[dict]:
    """대표 예 하나에 붙이는 링크. 대표 예에는 작가와 작품 이름이 들어 있어 취향 이름을 덧붙이지 않는다."""
    return _by_field(taste, head(item))


def recent(taste: Taste) -> list[dict]:
    """요즘 열리는 것을 찾는 링크. 검색어는 취향 이름과 분야에 맞는 말(전시, 공연 등)이고, 결과는 최근 한 달로 거른다."""
    kinds = EVENTS.get(taste.field, OTHER_EVENTS)
    return [*(_link(kind, google_recent(f"{taste.name} {kind}")) for kind in kinds), _link("새 소식", news_recent(taste.name))]


def for_taste(taste: Taste) -> list[dict]:
    """취향 이름으로 찾는 링크. 분야에 따라 이미지, 유튜브, 인스타그램을 고른다."""
    hashtag = tag(taste)
    instagram = [_link(f"인스타그램 #{hashtag}", f"https://www.instagram.com/explore/tags/{hashtag}/")] if hashtag else []
    if taste.field in VISUAL:
        return [_link("이미지", images(taste.name)), _link("구글", google(taste.name)), *instagram]
    if taste.field in WATCH:
        return [_link("유튜브", youtube(taste.name)), _link("구글", google(taste.name)), *instagram]
    return [_link("구글", google(taste.name))]


def _hinted(name: str, hint: str) -> str:
    """이름에 분야를 나타내는 말을 덧붙인다. 이름에 이미 들어 있으면 덧붙이지 않는다(스트리트 사진)."""
    return name if not hint or hint.lower() in name.lower() else f"{name} {hint}"


def more_pictures(taste: Taste) -> dict:
    """사진 아래에 붙이는 링크. 이름과 분야로 찾은 이미지 검색 결과로 간다."""
    korean, _ = HINTS.get(taste.field, ("", ""))
    return _link("다른 사진 보기", images(_hinted(taste.name, korean)))


def videos(taste: Taste) -> list[dict]:
    """더 알아가기의 영상: 모든 분야에 붙이는 유튜브 검색 링크. 이름으로 찾은 영상, 설명 영상, 영어 설명 영상 순서다."""
    korean, english = HINTS.get(taste.field, ("", ""))
    name = _hinted(taste.name, korean)
    found = [_link("유튜브", youtube(name)), _link("설명 영상", youtube(f"{name} 설명"))]
    if taste.name_en:
        found.append(_link("영어 설명 영상", youtube(f"what is {_hinted(taste.name_en, english)}")))
    return found
