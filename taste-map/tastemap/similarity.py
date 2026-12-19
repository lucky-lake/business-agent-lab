"""취향 쌍의 유사도를 Jev에게 묻고, 내가 매긴 값과 견주고, 노트의 이웃을 정하는 코드.

유사도는 3단계다. 0 비슷하지 않다, 1 조금 비슷하다, 2 많이 비슷하다.
내가 매길 때와 Jev에게 물을 때 같은 기준(LEVELS)을 쓴다.
"""

from __future__ import annotations

import csv
import itertools
import random
from pathlib import Path

from . import jev
from .vault import Taste

LEVELS = [
    "비슷하지 않다: 한쪽에 끌리는 사람이 다른 쪽에도 끌릴 이유가 거의 없다.",
    "조금 비슷하다: 끌리는 이유에 닮은 점이 한두 가지 있다.",
    "많이 비슷하다: 끌리는 이유가 대부분 겹친다.",
]
PAIR_SEED = 1  # 다른 묶음끼리의 쌍을 뽑을 때 쓰는 값. 바꾸면 뽑히는 쌍이 달라진다

Pair = tuple[str, str]


def all_pairs(names: list[str]) -> list[Pair]:
    return list(itertools.combinations(names, 2))


def pick_pairs(tastes: list[Taste], count: int, seed: int = PAIR_SEED) -> list[Pair]:
    """내가 매길 쌍을 고른다. 같은 묶음 안의 쌍을 모두 넣고, 나머지는 다른 묶음끼리의 쌍에서 뽑는다."""
    group = {taste.name: taste.group for taste in tastes}
    pairs = all_pairs([taste.name for taste in tastes])
    inside = [pair for pair in pairs if group[pair[0]] == group[pair[1]]]
    across = [pair for pair in pairs if group[pair[0]] != group[pair[1]]]
    if len(inside) >= count:
        return inside[:count]
    return inside + random.Random(seed).sample(across, min(count - len(inside), len(across)))


def rest_pairs(names: list[str], rated: list[Pair]) -> list[Pair]:
    """아직 매기지 않은 쌍. 순서가 뒤집혀 적힌 쌍도 매긴 것으로 본다."""
    done = {frozenset(pair) for pair in rated}
    return [pair for pair in all_pairs(names) if frozenset(pair) not in done]


def write_pairs(path: Path, pairs: list[Pair]) -> None:
    """쌍 목록을 적는다. mine 칸은 비워 두고 내가 0, 1, 2로 채운다."""
    with open(path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["a", "b", "mine"])
        writer.writerows([a, b, ""] for a, b in pairs)


def read_pairs(path: Path) -> list[dict]:
    """쌍 목록을 읽는다. mine은 0, 1, 2 중 하나이고 비어 있으면 None이다."""
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            text = (row.get("mine") or "").strip()
            if text not in ("", "0", "1", "2"):
                raise ValueError(f"{row['a']} | {row['b']}: mine은 0, 1, 2 중 하나여야 합니다 ({text!r})")
            rows.append({"a": row["a"].strip(), "b": row["b"].strip(), "mine": int(text) if text else None})
    return rows


def question_name(pair: Pair) -> str:
    return f"{pair[0]} | {pair[1]}"


def ask(asker: jev.Jev, tastes: list[Taste], pairs: list[Pair], batch: int) -> dict[Pair, jev.Answer]:
    """쌍마다 유사도를 묻는다. 한 요청에 batch쌍씩 담는다."""
    described = {taste.name: taste.description for taste in tastes}
    answers: dict[Pair, jev.Answer] = {}
    for start in range(0, len(pairs), batch):
        chunk = pairs[start : start + batch]
        names = sorted({name for pair in chunk for name in pair})
        state = {"tastes": {name: described[name] for name in names}}
        questions = {
            question_name(pair): jev.score(
                f"`tastes`의 '{pair[0]}'에 끌리는 감각과 '{pair[1]}'에 끌리는 감각은 얼마나 비슷한가? "
                "분야가 달라도 끌리는 이유가 닮았으면 비슷하다고 본다.",
                LEVELS,
            )
            for pair in chunk
        }
        result = asker.ask(state, questions)
        for pair in chunk:
            answers[pair] = result.answers[question_name(pair)]
    return answers


def level(answer: jev.Answer) -> int:
    """Jev가 가장 그럴듯하다고 본 단계. 확률이 같으면 낮은 단계를 고른다."""
    return max(sorted(answer.probabilities), key=lambda step: answer.probabilities[step])


def compare(rows: list[dict], answers: dict[Pair, jev.Answer], needed: float) -> dict:
    """내가 매긴 단계와 Jev의 단계가 같은 쌍의 비율을 센다."""
    compared = []
    for row in rows:
        pair = (row["a"], row["b"])
        if row["mine"] is None or pair not in answers:
            continue
        answer = answers[pair]
        compared.append(
            {
                "a": row["a"],
                "b": row["b"],
                "mine": row["mine"],
                "jev": level(answer),
                "jev_score": round(float(answer.value), 3),
                "same": row["mine"] == level(answer),
            }
        )
    agree = sum(item["same"] for item in compared)
    ratio = agree / len(compared) if compared else 0.0
    return {"pairs": compared, "rated": len(compared), "agree": agree, "ratio": round(ratio, 4), "needed": needed, "passed": bool(compared) and ratio >= needed}


def neighbors(names: list[str], scores: dict[Pair, float], min_score: float, limit: int) -> dict[str, list[tuple[str, float]]]:
    """이름마다 유사도가 min_score 이상인 다른 이름을 높은 순서로 limit개까지 고른다."""
    found: dict[str, list[tuple[str, float]]] = {name: [] for name in names}
    for (a, b), value in scores.items():
        if value >= min_score:
            found[a].append((b, value))
            found[b].append((a, value))
    return {name: sorted(items, key=lambda item: (-item[1], names.index(item[0])))[:limit] for name, items in found.items()}
