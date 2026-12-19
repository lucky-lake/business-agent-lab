"""내 취향 페이지에 보여줄 내용을 만드는 코드. 화면(app.py)과 따로 두어 자동으로 시험한다.

사용자가 맞다고 한 이름마다 이름, 한 줄 설명, 특징, 뿌리, 이웃 취향, 더 알아가기(대표 예, 찾아볼 말, 요즘 소식), 출처를 담는다.
출처마다, 한 줄 설명·특징·뿌리의 문장이 그 자료의 어디를 참고했는지(노트에 적힌 위치)를 함께 담는다.
맞다고 한 이름이 없으면 억지로 고르지 않고 "아직 모르겠다"로 둔다.
이웃 취향은 지도에서 이어진 것 가운데 가중치가 기준값을 넘는 것만 보여준다.
맞다고 한 이름이 있든 없든, 결과 지도에 그릴 것(mapview)을 함께 담는다.
"""

from __future__ import annotations

from pathlib import Path

from . import config, links, mapview, vault
from .agent import Agent, Session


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
    """출처마다 참고한 곳. 페이지에 보이는 문장(한 줄 설명, 특징, 뿌리)에 적힌 위치를 나온 순서대로 모은다."""
    found: dict[str, list[str]] = {}
    for line in [taste.summary, *taste.features, *taste.roots]:
        for source, where in taste.cites.get(line, []):
            if where and where not in found.setdefault(source, []):
                found[source].append(where)
    return {source: wheres for source, wheres in found.items() if wheres}


def build(bot: Agent, session: Session, vault_dir: Path = vault.VAULT) -> dict:
    weights = bot.weights(session)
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
                "features": list(taste.features),
                "roots": list(taste.roots),
                "neighbors": near,
                # 더 알아가기: 대표 예, 찾아볼 말(더 찾아보려면과 이름), 요즘 소식(최근 한 달의 검색 결과)
                "examples": [{"text": item, "links": links.for_example(taste, item)} for item in taste.examples[: config.PAGE_EXAMPLES]],
                "more": [{"text": item, "links": links.for_item(taste, item)} for item in taste.more],
                "links": links.for_taste(taste),
                "recent": links.recent(taste),
                "sources": [source_info(source, vault_dir) for source in taste.sources],
                "places": places(taste),  # 출처 노트 이름 → 참고한 곳
            }
        )
    return {"unknown": not cards, "questions": len(session.turns), "cards": cards, "map": mapview.build(bot, session, cards)}
