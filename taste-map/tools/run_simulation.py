"""합격 기준 3(질문 고르기) 확인 도구. 가상 사용자에게 에이전트와 무작위 질문을 돌려 비교한다.

taste-map 폴더에서 실행한다.

    python tools/run_simulation.py            저장된 답에 없는 것은 Jev를 불러 저장한다
    python tools/run_simulation.py --replay   Jev를 부르지 않고 저장된 답만 쓴다
    python tools/run_simulation.py --seed 2   가상 사용자를 새로 뽑아 돌린다. 결과는 simulation_seed2.json에 적는다

Jev에게 보내는 것은 질문, 가상 사용자의 정해 둔 답, 취향 노트의 한 줄 설명과 특징이다.
받은 답은 data/jev_cache/simulation.jsonl에 저장하고, 결과는 data/results/simulation.json에 적는다.
중간에 멈춰도 저장된 답은 남으므로 다시 실행하면 이어서 한다.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tastemap import config, jev, simulate, vault  # noqa: E402

CACHE = jev.CACHE_DIR / "simulation.jsonl"
RESULT = ROOT / "data" / "results" / "simulation.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="합격 기준 3(질문 고르기) 확인")
    parser.add_argument("--replay", action="store_true", help="Jev를 부르지 않고 저장된 답만 쓴다")
    parser.add_argument("--seed", type=int, default=config.SIM_SEED, help="가상 사용자를 뽑을 때 쓰는 값. 기준값과 다르면 결과를 따로 적는다")
    args = parser.parse_args()
    target = RESULT if args.seed == config.SIM_SEED else RESULT.with_name(f"simulation_seed{args.seed}.json")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    tastes = vault.read_tastes()
    users = simulate.make_users(tastes, config.SIM_USERS, args.seed)
    asker = jev.Jev(jev.REPLAY if args.replay else jev.RECORD, CACHE, pause=config.JEV_PAUSE)

    def progress(done: int, total: int) -> None:
        if done % 20 == 0 or done == total:
            print(f"  가상 사용자 {done}/{total}명, Jev를 부른 횟수 {asker.calls}", flush=True)

    try:
        result = simulate.compare(tastes, asker, users, args.seed, progress)
    except jev.JevError as error:
        print(f"확인하지 못함: {error}")
        print(f"여기까지 받은 답은 저장됨(Jev를 부른 횟수 {asker.calls}). 다시 실행하면 이어서 한다.")
        return 2

    summary = result["summary"]
    print(f"가상 사용자 {summary['users']}명")
    print(f"  평균 질문 수: 에이전트 {summary['agent_mean_questions']}, 무작위 {summary['random_mean_questions']} (줄어든 비율 {summary['reduction']:.0%}, 필요 {summary['needed_reduction']:.0%})")
    print(f"  정답을 찾은 비율: 에이전트 {summary['agent_hit_rate']:.0%}, 무작위 {summary['random_hit_rate']:.0%} (필요 {summary['needed_hit_rate']:.0%})")
    print(f"기준 3: {'충족' if summary['passed'] else '미달'}")
    target.parent.mkdir(parents=True, exist_ok=True)
    data = {"date": date.today().isoformat(), "model": asker.model, "seed": args.seed, **result}
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"결과를 적음: {target}")
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
