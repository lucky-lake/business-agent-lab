"""내 취향 페이지에 보여줄 내용을 만드는 코드. 화면(app.py)과 따로 두어 자동으로 시험한다.

사용자가 맞다고 한 이름마다 이름, 설명, 특징, 뿌리, 이웃 취향, 더 알아가기(영상, 대표 예, 검색어, 최근 한 달 소식), 출처를 담는다.
출처마다, 특징·뿌리의 문장이 그 자료의 어디를 참고했는지(노트에 적힌 위치)를 함께 담는다.
이름마다, 사용자의 답 가운데 어느 답에서 그 이름을 읽었는지도 담는다. 답은 화면에 보여줄 뿐 파일에 남기지 않는다.
맞다고 한 이름이 없으면 억지로 고르지 않고 "아직 모르겠다"로 둔다.
이웃 취향은 지도에서 이어진 것 가운데 가중치가 기준값을 넘는 것만 보여준다.
맞다고 한 이름이 있든 없든, 결과 지도에 그릴 것(mapview)을 함께 담는다.
자유 라이선스 사진이 있는 이름에는 사진과 출처 표기를 함께 담는다(pictures). 대표 사진 한 장과, 설명과 대표 예에 나오는 것의 사진들이다.
"""

from __future__ import annotations

from pathlib import Path

from . import config, links, mapview, pictures, vault
from .agent import Agent, Session, shift


def source_info(name: str, vault_dir: Path = vault.VAULT) -> dict:
    """출처 노트의 서지 정보를 한 줄로 만든다. 노트가 없으면 이름만 준다."""
    path = Path(vault_dir) / "sources" / f"{name}.md"
    if not path.exists():
        return {"name": name, "text": name, "url": ""}
    meta = vault.read_note(path).meta
    authors = meta.get("authors", "")
    if isinstance(authors, list):
        authors = ", ".join(authors)
    text = f"{authors} ({meta.get('year', '')}). {meta.get('title', '')}".strip()
    return {"name": name, "text": text, "url": str(meta.get("url", ""))}


def places(taste: vault.Taste) -> dict[str, list[str]]:
    """출처마다 참고한 곳. 페이지에 보이는 문장(특징, 뿌리)에 적힌 위치를 나온 순서대로 모은다."""
    found: dict[str, list[str]] = {}
    for line in [*taste.features, *taste.roots]:
        for source, where in taste.cites.get(line, []):
            if where and where not in found.setdefault(source, []):
                found[source].append(where)
    return {source: wheres for source, wheres in found.items() if wheres}


def read_from(session: Session, name: str) -> dict | None:
    """이 이름을 어느 답에서 읽었는지. 가중치를 가장 크게 올린 답 하나와 그 답을 받은 질문이 물은 특징을 준다.

    올린 크기가 같으면 이 취향을 바로 물은 질문의 답을 먼저 고른다. 물은 특징을 함께 보여줄 수 있기 때문이다.
    이 취향을 바로 물었는데 가중치를 내린 답이 있으면, 그 질문이 물은 특징을 '맞지 않은 특징'으로 준다.
    가중치를 올린 답이 없으면 None이다.
    """
    moves = [(shift(turn.seen[name], turn.question.taste == name), turn) for turn in session.turns if name in turn.seen]
    ups = [(move, turn) for move, turn in moves if move > 0]
    if not ups:
        return None
    _, best = max(ups, key=lambda item: (item[0], item[1].question.taste == name))
    direct = best.question.taste == name
    return {
        "answer": best.answer,
        "asked": best.question.taste,  # 그 답을 받은 질문이 물은 취향. 여는 질문이면 None, 이웃을 물은 질문이면 이웃의 이름
        "features": list(best.question.lines) if direct else [],
        "less": [line for move, turn in moves if move < 0 for line in turn.question.lines],
    }


def picture_of(taste: vault.Taste, shown: dict[str, list[pictures.Picture]]) -> dict | None:
    """화면에 보여줄 대표 사진: 파일 경로, 출처 표기, 다른 사진을 찾는 링크. 사진이 없는 이름이면 None이다."""
    found = shown.get(taste.name)
    if not found:
        return None
    return {"path": str(found[0].path), "credit": found[0].credit, "more": links.more_pictures(taste)}


def other_pictures(taste: vault.Taste, shown: dict[str, list[pictures.Picture]]) -> list[dict]:
    """대표 사진 말고 더 보여줄 사진들: 설명과 대표 예에 나오는 것의 사진. 파일 경로와 출처 표기."""
    return [{"path": str(picture.path), "credit": picture.credit} for picture in shown.get(taste.name, [])[1:]]


def build(
    bot: Agent, session: Session, vault_dir: Path = vault.VAULT, shown: dict[str, list[pictures.Picture]] | None = None
) -> dict:
    weights = bot.weights(session)
    shown = pictures.read_pictures() if shown is None else shown
    cards = []
    for name in session.confirmed:
        taste = bot.tastes[name]
        near = []
        for other in bot.neighbors(name):
            if other in session.rejected or weights[other] < config.NEIGHBOR_WEIGHT:
                continue
            field = bot.tastes[other].field
            near.append({"name": other, "field": field, "other_field": field != taste.field, "weight": round(weights[other], 3)})
        cards.append(
            {
                "name": taste.name,
                "name_en": taste.name_en,
                "field": taste.field,
                "summary": taste.summary,
                "picture": picture_of(taste, shown),  # 자유 라이선스 사진, 출처 표기, 다른 사진 링크. 없으면 None
                "pictures": other_pictures(taste, shown),  # 설명과 대표 예에 나오는 것의 사진(있을 때만)
                "read": read_from(session, name),  # 어느 답에서 읽었는지
                "features": list(taste.features),
                "roots": list(taste.roots),
                "neighbors": near,
                # 더 알아가기: 영상, 대표 예, 검색어(더 찾아보려면과 이름), 최근 한 달 소식(최근 한 달의 검색 결과)
                "videos": links.videos(taste),
                "examples": [{"text": item, "links": links.for_example(taste, item)} for item in taste.examples[: config.PAGE_EXAMPLES]],
                "more": [{"text": item, "links": links.for_item(taste, item)} for item in taste.more],
                "links": links.for_taste(taste),
                "recent": links.recent(taste),
                "sources": [source_info(source, vault_dir) for source in taste.sources],
                "places": places(taste),  # 출처 노트 이름 → 참고한 곳
            }
        )
    return {"unknown": not cards, "questions": len(session.turns), "cards": cards, "map": mapview.build(bot, session, cards)}
