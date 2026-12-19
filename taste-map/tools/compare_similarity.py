"""합격 기준 2(Jev 유사도 검증) 확인 도구와 노트 연결 도구.

taste-map 폴더에서 실행한다.

    python tools/compare_similarity.py --make-pairs   내가 매길 쌍 목록(data/similarity_pairs.csv)을 만든다
    python tools/compare_similarity.py                내가 매긴 단계와 Jev의 단계를 비교한다
    python tools/compare_similarity.py --link         노트의 "이웃 취향"을 채운다
    python tools/compare_similarity.py --make-rest    비교가 기준에 못 미쳤을 때, 나머지 쌍 목록(data/similarity_pairs_rest.csv)을 만든다
    python tools/compare_similarity.py --all          참고용으로, 매긴 모든 쌍을 Jev와 견준다(기준 2의 결과는 바꾸지 않는다)
    python tools/compare_similarity.py --replay       Jev를 부르지 않고 저장된 답만 쓴다(--link와 함께 쓸 수 있다)

순서: 쌍 목록을 만든다 → mine 칸에 0, 1, 2를 내가 먼저 적는다 → 비교한다 → 연결한다.
단계의 뜻은 tastemap/similarity.py의 LEVELS에 있다.
비교가 기준을 넘으면 모든 쌍을 Jev에게 물어 연결하고, 넘지 못하면 내가 매긴 값으로 연결한다.
넘지 못했을 때는 나머지 쌍도 내가 매겨야 모든 쌍을 따질 수 있다. 나머지 쌍 목록은 연결에만 쓰고 비교에는 쓰지 않는다.
Jev에게 보내는 것은 취향 노트의 한 줄 설명과 특징뿐이다. 받은 답은 data/jev_cache/similarity.jsonl에 저장한다.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tastemap import config, jev, similarity, vault  # noqa: E402

PAIRS = ROOT / "data" / "similarity_pairs.csv"
REST = ROOT / "data" / "similarity_pairs_rest.csv"  # 비교에 쓰지 않은 나머지 쌍. 연결에만 쓴다
CACHE = jev.CACHE_DIR / "similarity.jsonl"
RESULT = ROOT / "data" / "results" / "similarity.json"
LINKS = ROOT / "data" / "results" / "links.json"
ALL_RESULT = ROOT / "data" / "results" / "similarity_all.json"  # 참고용. 기준 2의 결과는 RESULT다


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_pairs(tastes: list[vault.Taste]) -> int:
    if PAIRS.exists():
        print(f"이미 있어서 그대로 둠: {PAIRS}")
        return 1
    pairs = similarity.pick_pairs(tastes, config.SIMILARITY_PAIRS)
    similarity.write_pairs(PAIRS, pairs)
    print(f"쌍 {len(pairs)}개를 적음: {PAIRS}")
    print("mine 칸에 0(비슷하지 않다), 1(조금 비슷하다), 2(많이 비슷하다)를 적은 뒤 비교한다.")
    return 0


def make_rest(tastes: list[vault.Taste]) -> int:
    if REST.exists():
        print(f"이미 있어서 그대로 둠: {REST}")
        return 1
    rated = [(row["a"], row["b"]) for row in similarity.read_pairs(PAIRS)]
    pairs = similarity.rest_pairs([taste.name for taste in tastes], rated)
    similarity.write_pairs(REST, pairs)
    print(f"나머지 쌍 {len(pairs)}개를 적음: {REST}")
    print("mine 칸에 0, 1, 2를 적은 뒤 --link로 연결한다.")
    return 0


def compare(tastes: list[vault.Taste], asker: jev.Jev) -> int:
    rows = similarity.read_pairs(PAIRS)
    empty = [f"{row['a']} | {row['b']}" for row in rows if row["mine"] is None]
    if empty:
        print(f"mine 칸이 빈 쌍이 {len(empty)}개 있어 비교하지 않음. 먼저 채운다:")
        for name in empty:
            print(f"  {name}")
        return 2
    answers = similarity.ask(asker, tastes, [(row["a"], row["b"]) for row in rows], config.SIMILARITY_BATCH)
    result = similarity.compare(rows, answers, config.SIMILARITY_AGREEMENT)
    for item in result["pairs"]:
        mark = "같음" if item["same"] else "다름"
        print(f"  {mark}  {item['a']} | {item['b']}: 나 {item['mine']}, Jev {item['jev']} (위치 {item['jev_score']})")
    verdict = "충족" if result["passed"] else "미달"
    print(f"\n기준 2: {verdict} (같은 쌍 {result['agree']}개 / {result['rated']}개 = {result['ratio']:.0%}, 필요 {result['needed']:.0%})")
    save(RESULT, {"date": date.today().isoformat(), "model": asker.model, **result})
    print(f"결과를 적음: {RESULT}")
    return 0 if result["passed"] else 1


def compare_all(tastes: list[vault.Taste], asker: jev.Jev) -> int:
    """참고용: 처음 쌍과 나머지 쌍을 모두 Jev와 견준다. 기준 2의 결과(RESULT)는 건드리지 않는다."""
    first = [row for row in similarity.read_pairs(PAIRS) if row["mine"] is not None]
    rest = [row for row in (similarity.read_pairs(REST) if REST.exists() else []) if row["mine"] is not None]
    rows = first + rest
    answers = similarity.ask(asker, tastes, [(row["a"], row["b"]) for row in rows], config.SIMILARITY_BATCH)
    result = similarity.compare(rows, answers, config.SIMILARITY_AGREEMENT)
    rest_keys = {(row["a"], row["b"]) for row in rest}
    rest_items = [item for item in result["pairs"] if (item["a"], item["b"]) in rest_keys]
    rest_agree = sum(item["same"] for item in rest_items)
    print(f"매긴 쌍 전체: 같은 쌍 {result['agree']}개 / {result['rated']}개 = {result['ratio']:.0%}")
    print(f"  처음 쌍: {result['agree'] - rest_agree}개 / {len(first)}개")
    if rest_items:
        print(f"  나머지 쌍: {rest_agree}개 / {len(rest_items)}개 = {rest_agree / len(rest_items):.0%}")
    note = "참고용이다. 기준 2의 결과는 similarity.json이고, 나머지 쌍은 처음 쌍의 비교 결과를 본 뒤에 매겼다."
    save(ALL_RESULT, {"date": date.today().isoformat(), "model": asker.model, "note": note, "rest_rated": len(rest_items), "rest_agree": rest_agree, **result})
    print(f"결과를 적음: {ALL_RESULT}")
    return 0


def link(tastes: list[vault.Taste], asker: jev.Jev) -> int:
    if not RESULT.exists():
        print("비교 결과가 없음. 먼저 비교한다.")
        return 2
    names = [taste.name for taste in tastes]
    field = {taste.name: taste.field for taste in tastes}
    if json.loads(RESULT.read_text(encoding="utf-8"))["passed"]:
        basis = "Jev"
        answers = similarity.ask(asker, tastes, similarity.all_pairs(names), config.SIMILARITY_BATCH)
        scores = {pair: float(answer.value) for pair, answer in answers.items()}
    else:
        rows = similarity.read_pairs(PAIRS) + (similarity.read_pairs(REST) if REST.exists() else [])
        scores = {(row["a"], row["b"]): float(row["mine"]) for row in rows if row["mine"] is not None}
        basis = f"내가 매긴 값({len(similarity.all_pairs(names))}쌍 중 {len(scores)}쌍)"
    found = similarity.neighbors(names, scores, config.LINK_SCORE, config.MAX_NEIGHBORS)
    print(f"연결 근거: {basis} (유사도 위치 {config.LINK_SCORE} 이상, 노트마다 {config.MAX_NEIGHBORS}개까지)")
    for name in names:
        lines = [f"- [[{other}]] ({field[other]})" for other, _ in found[name]]
        vault.write_section(vault.VAULT / "tastes" / f"{name}.md", "이웃 취향", lines)
        print(f"  {name}: {', '.join(other for other, _ in found[name]) or '이웃 없음'}")
    save(
        LINKS,
        {
            "date": date.today().isoformat(),
            "basis": basis,
            "link_score": config.LINK_SCORE,
            "scores": [{"a": a, "b": b, "score": round(value, 3)} for (a, b), value in scores.items()],
            "neighbors": {name: [other for other, _ in items] for name, items in found.items()},
        },
    )
    print(f"결과를 적음: {LINKS}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="합격 기준 2(Jev 유사도 검증)와 노트 연결")
    parser.add_argument("--make-pairs", action="store_true", help="내가 매길 쌍 목록을 만든다")
    parser.add_argument("--link", action="store_true", help='노트의 "이웃 취향"을 채운다')
    parser.add_argument("--make-rest", action="store_true", help="나머지 쌍 목록을 만든다")
    parser.add_argument("--all", action="store_true", help="참고용으로, 매긴 모든 쌍을 Jev와 견준다")
    parser.add_argument("--replay", action="store_true", help="Jev를 부르지 않고 저장된 답만 쓴다")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    tastes = vault.read_tastes()
    if args.make_pairs:
        return make_pairs(tastes)
    if not PAIRS.exists():
        print("쌍 목록이 없음. 먼저 --make-pairs로 만든다.")
        return 2
    if args.make_rest:
        return make_rest(tastes)
    asker = jev.Jev(jev.REPLAY if args.replay else jev.RECORD, CACHE, pause=config.JEV_PAUSE)
    try:
        if args.all:
            return compare_all(tastes, asker)
        return link(tastes, asker) if args.link else compare(tastes, asker)
    except jev.JevError as error:
        print(f"확인하지 못함: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
