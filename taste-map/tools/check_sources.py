"""합격 기준 1(취향지도) 확인 도구.

taste-map 폴더에서 실행한다.

    python tools/check_sources.py            지도에 넣을 이름마다 확인된 출처를 센다
    python tools/check_sources.py --verify   출처 노트를 자동으로 확인해 노트에 적은 뒤 센다
    python tools/check_sources.py --verify --recheck   이미 통과한 출처도 다시 확인한다

자동 확인은 DOI 등록 정보(doi.org)나 출처의 주소에 접속한다. 보내는 것은 DOI와 주소뿐이다.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tastemap import config, sources, vault  # noqa: E402

AGENT = "taste-map-source-check/0.1"


def fetch(kind: str, target: str) -> object:
    """DOI면 등록된 서지 정보(dict)를, 주소면 페이지 글(str)을 가져온다."""
    if kind == "doi":
        url = "https://doi.org/" + urllib.parse.quote(target, safe="/")
        headers = {"User-Agent": AGENT, "Accept": "application/vnd.citationstyles.csl+json"}
    else:
        url, headers = target, {"User-Agent": AGENT}
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read(2_000_000)
    except urllib.error.HTTPError as error:
        raise OSError(f"HTTP {error.code}") from error
    text = raw.decode("utf-8", errors="replace")
    if kind != "doi":
        return text
    try:
        record = json.loads(text)
    except ValueError as error:
        raise OSError("서지 정보를 읽지 못함") from error
    if not isinstance(record, dict):
        raise OSError("서지 정보를 읽지 못함")
    return record


def map_names(path: Path) -> list[str]:
    with open(path, encoding="utf-8-sig", newline="") as file:
        return [row["name_ko"] for row in csv.DictReader(file)]


def main() -> int:
    parser = argparse.ArgumentParser(description="합격 기준 1(취향지도) 확인")
    parser.add_argument("--verify", action="store_true", help="출처 노트를 자동으로 확인해 노트에 적는다")
    parser.add_argument("--recheck", action="store_true", help="이미 통과한 출처도 다시 확인한다")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if args.verify:
        print("자동 확인")
        for item in sources.verify_notes(vault.VAULT / "sources", fetch, recheck=args.recheck):
            print(f"  {item['result']}  {item['source']}: {item['note']}")
        print()

    rows, passed = sources.criterion1(vault.VAULT, map_names(ROOT / "data" / "map_names.csv"))
    print(f"이름별 출처 (필요: 확인된 출처 {config.MIN_SOURCES}개 이상, 그중 학술 {config.MIN_ACADEMIC}개 이상)")
    for row in rows:
        if not row["note"]:
            print(f"  미달  {row['name']}: 노트 없음")
            continue
        extra = f", 출처 노트 없음: {', '.join(row['missing'])}" if row["missing"] else ""
        mark = "충족" if row["ok"] else "미달"
        print(f"  {mark}  {row['name']}: 링크 {row['linked']}, 확인된 출처 {row['usable']}, 그중 학술 {row['academic']}{extra}")
    done = sum(row["ok"] for row in rows)
    print(f"\n기준 1: {'충족' if passed else '미달'} (충족한 노트 {done}개 / 필요 {config.MIN_NOTES}개)")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
