"""Jev 반복 확인 도구. 같은 질문을 여러 번 물어 답이 같은지 본다.

taste-map 폴더에서 실행한다. Jev를 실제로 부르므로 OpenRouter 키가 있어야 한다.

    python tools/check_jev_consistency.py

보내는 것은 아래의 확인용 글과 질문뿐이다. 글과 설명은 확인용으로 지어낸 것이고 지도의 내용이 아니다.
결과는 data/results/jev_consistency.json에 적는다.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tastemap import config, consistency, jev  # noqa: E402

OUT = ROOT / "data" / "results" / "jev_consistency.json"

ORDER = "격자와 산세리프 글꼴로 정보를 정돈하는 그래픽 디자인"
STATE = {
    "user_text": "글자는 산세리프 하나만 쓰고, 격자에 맞춰 여백을 넉넉히 둔 포스터를 보면 마음이 놓인다. 장식이 많은 것은 금방 질린다.",
    "taste": ORDER,
    "taste_a": ORDER,
    "taste_b": "장식을 덜어 내고 단순한 형태와 기능을 앞세운 건축",
}


def sample_questions() -> dict[str, dict]:
    """에이전트가 쓸 세 종류의 질문을 하나씩 담는다."""
    return {
        "fits": jev.noul("`user_text`를 쓴 사람은 `taste`에 적힌 것을 좋아한다."),
        "closest": jev.choice(
            "`user_text`를 쓴 사람이 가장 좋아할 것은 무엇인가?",
            {
                "정돈": ORDER,
                "반항": "거칠고 직접 만든 듯한 옷차림과 빠르고 시끄러운 음악",
                "귀여움": "작고 둥글고 여린 것을 사랑스럽게 여기는 감각",
                "없음": "위의 어느 것도 아니다",
            },
        ),
        "similar": jev.score(
            "`taste_a`를 좋아하는 감각과 `taste_b`를 좋아하는 감각은 얼마나 비슷한가?",
            ["비슷하지 않다", "조금 비슷하다", "많이 비슷하다"],
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="같은 질문을 여러 번 물어 Jev의 답이 같은지 확인")
    parser.add_argument("--out", type=Path, default=OUT, help="결과를 적을 파일")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        result = consistency.run_check(
            STATE, sample_questions(), config.JEV_REPEATS, config.JEV_SPREAD_LIMIT, pause=config.JEV_PAUSE
        )
    except jev.JevError as error:
        print(f"확인하지 못함: {error}")
        return 2
    result = {"date": date.today().isoformat(), "asked_model": config.JEV_MODEL, **result}

    print(f"모델: {result['model']} (같은 질문 {result['repeats']}번, 허용 폭 {result['limit']})")
    for row in result["questions"]:
        mark = "같음" if row["same"] else "다름"
        print(f"  {mark}  {row['name']} ({row['type']}): 답 {row['values']}, 가장 큰 차이 {row['spread']}")
    print(f"걸린 시간(초): {result['seconds']}   비용(USD): {result['cost']}")
    print(f"반복 확인: {'같은 답' if result['same'] else '답이 달라짐'}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"결과를 적음: {args.out}")
    return 0 if result["same"] else 1


if __name__ == "__main__":
    sys.exit(main())
