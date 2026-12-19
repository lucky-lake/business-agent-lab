"""내 취향 페이지에 보여줄 내용을 만드는 코드. 화면(app.py)과 따로 두어 자동으로 시험한다.

사용자가 맞다고 한 이름마다 이름, 한 줄 설명, 특징, 뿌리, 이웃 취향, 더 찾아보려면, 검색 링크, 출처를 담는다.
한 줄 설명, 특징, 뿌리의 문장에는 노트에 적힌 근거(출처와 그 안의 위치)를 함께 담는다.
맞다고 한 이름이 없으면 억지로 고르지 않고 "아직 모르겠다"로 둔다.
이웃 취향은 지도에서 이어진 것 가운데 가중치가 기준값을 넘는 것만 보여준다.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import config, links, vault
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


def short_source(name: str, vault_dir: Path = vault.VAULT) -> dict:
    """문장 옆에 붙일 짧은 출처 표기: 첫 저자(여럿이면 '외')와 연도. 출처 노트가 없으면 이름만 준다."""
    path = Path(vault_dir) / "sources" / f"{name}.md"
    if not path.exists():
        return {"label": name, "url": ""}
    meta = vault.read_note(path).meta
    authors = meta.get("authors", "")
    people = authors if isinstance(authors, list) else [part.strip() for part in str(authors).split(";") if part.strip()]
    first = re.sub(r"\s*\(.*?\)", "", str(people[0])).strip() if people else name  # 괄호 안의 로마자 표기나 '엮음'은 뗀다
    label = f"{first}{' 외' if len(people) > 1 else ''} {meta.get('year', '')}".strip()
    return {"label": label, "url": str(meta.get("url", ""))}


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
        cites = {
            line: [{**short_source(source, vault_dir), "where": where} for source, where in taste.cites[line]]
            for line in [taste.summary, *taste.features, *taste.roots]
            if taste.cites.get(line)
        }
        cards.append(
            {
                "name": taste.name,
                "name_en": taste.name_en,
                "field": taste.field,
                "summary": taste.summary,
                "features": list(taste.features),
                "roots": list(taste.roots),
                "cites": cites,  # 문장 → 근거 [{label, url, where}]
                "neighbors": near,
                "more": [{"text": item, "links": links.for_item(taste, item)} for item in taste.more],
                "links": links.for_taste(taste),
                "sources": [source_info(source, vault_dir) for source in taste.sources],
            }
        )
    return {"unknown": not cards, "questions": len(session.turns), "cards": cards}
