from __future__ import annotations

import argparse
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from typing_extensions import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

SHOPPING_URL = "https://raw.githubusercontent.com/bab2min/corpus/master/sentiment/naver_shopping.txt"
MOVIE_URL = "https://raw.githubusercontent.com/e9t/nsmc/master/ratings_test.txt"


def merge_dataset_stats(
    left: list[dict[str, object]],
    right: list[dict[str, object]],
) -> list[dict[str, object]]:
    """dataset_id 기준 중복 제거 + negative_ratio 내림차순 정렬 리듀서."""
    by_id: dict[str, dict[str, object]] = {}
    for item in (*left, *right):
        key = str(item["dataset_id"])
        existing = by_id.get(key)
        # 같은 ID가 다시 들어오면 분석 건수(total)가 큰 쪽을 유지합니다.
        if existing is None or int(item["total"]) >= int(existing["total"]):
            by_id[key] = item
    return sorted(by_id.values(), key=lambda x: (-float(x["negative_ratio"]), str(x["dataset_id"])))


class CombinedState(TypedDict):
    sources: list[dict[str, str]]
    stats: Annotated[list[dict[str, object]], merge_dataset_stats]
    summary: str


class SourceInput(TypedDict):
    dataset_id: str
    kind: str


def _fetch_if_needed(url: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        print(f"공개 데이터 내려받는 중: {path.name}")
        urllib.request.urlretrieve(url, path)


def analyze_dataset(dataset_id: str, kind: str, limit: int = 200) -> dict[str, object]:
    data_dir = Path(__file__).parent / "data"
    total = 0
    neg = 0

    if kind == "shopping":
        path = data_dir / "naver_shopping.txt"
        _fetch_if_needed(SHOPPING_URL, path)
        for line in path.read_text(encoding="utf-8").splitlines():
            parts = line.split("\t", maxsplit=1)
            if len(parts) == 2:
                total += 1
                if parts[0].strip() in ("1", "2"):
                    neg += 1
            if total >= limit:
                break
    else:
        path = data_dir / "ratings_test.txt"
        _fetch_if_needed(MOVIE_URL, path)
        for line in path.read_text(encoding="utf-8").splitlines()[1:]:
            parts = line.split("\t")
            if len(parts) == 3:
                total += 1
                if parts[2].strip() == "0":
                    neg += 1
            if total >= limit:
                break

    ratio = round((neg / total) * 100, 1) if total > 0 else 0.0
    return {"dataset_id": dataset_id, "kind": kind, "total": total, "negative": neg, "negative_ratio": ratio}


def build_combined_graph():
    def fanout(state: CombinedState) -> list[Send]:
        return [Send("dataset_worker", s) for s in state["sources"]]

    def dataset_worker(state: SourceInput) -> dict[str, list[dict[str, object]]]:
        return {"stats": [analyze_dataset(state["dataset_id"], state["kind"], limit=200)]}

    def reduce_summary(state: CombinedState) -> dict[str, str]:
        total_all = sum(int(s["total"]) for s in state["stats"])
        neg_all = sum(int(s["negative"]) for s in state["stats"])
        lines = [f"통합 분석 완료: 총 {total_all}건 중 부정 {neg_all}건"]
        for s in state["stats"]:
            lines.append(
                f"  - [{s['dataset_id']}] 총 {s['total']}건 | 부정 {s['negative']}건 ({s['negative_ratio']}%)"
            )
        return {"summary": "\n".join(lines)}

    builder = StateGraph(CombinedState)
    builder.add_node("dataset_worker", dataset_worker)
    builder.add_node("reduce_summary", reduce_summary, defer=True)
    builder.add_conditional_edges(START, fanout, ["dataset_worker"])
    builder.add_edge("dataset_worker", "reduce_summary")
    builder.add_edge("reduce_summary", END)
    return builder.compile()


def run_unit_tests() -> None:
    print("=== [8교시] 커스텀 리듀서 무료 단위 테스트 ===")
    a = [{"dataset_id": "shopping", "kind": "shopping", "total": 100, "negative": 40, "negative_ratio": 40.0}]
    b = [{"dataset_id": "movie", "kind": "movie", "total": 100, "negative": 55, "negative_ratio": 55.0}]

    # 테스트 1: 순서 불변성 (A+B == B+A)
    assert merge_dataset_stats(a, b) == merge_dataset_stats(b, a)
    print("  [PASS] 테스트 1: 순서 불변성 (교환 법칙) 통과")

    # 테스트 2: 중복 제거 (같은 ID는 total이 큰 항목 유지)
    dup_bigger = [{"dataset_id": "shopping", "kind": "shopping", "total": 200, "negative": 90, "negative_ratio": 45.0}]
    merged_dup = merge_dataset_stats(a, dup_bigger)
    assert len(merged_dup) == 1 and int(merged_dup[0]["total"]) == 200
    print("  [PASS] 테스트 2: 중복 제거 및 최신 큰 값 유지 통과")

    # 테스트 3: 빈 리스트 항등원
    assert merge_dataset_stats([], a) == a and merge_dataset_stats(a, []) == a
    print("  [PASS] 테스트 3: 빈 입력 안전 처리 통과")

    # [참여 미션] 테스트 4를 추가해 보세요: negative_ratio가 55.0(movie) -> 40.0(shopping) 순서로 정렬되는지 assert!


def run_live() -> None:
    graph = build_combined_graph()
    sources = [
        {"dataset_id": "naver-shopping-200", "kind": "shopping"},
        {"dataset_id": "nsmc-movie-200", "kind": "movie"},
    ]
    out = graph.invoke(
        {"sources": sources, "stats": [], "summary": ""},
        config={"max_concurrency": 2},
    )
    print("=== [실전 공개 데이터 2종 분산 병합 결과] ===")
    print(out["summary"])

    logs_dir = Path(__file__).parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    save_path = logs_dir / "08_combined_reduce_report.json"
    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "stats": out["stats"],
        "summary": out["summary"],
    }
    save_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장 완료: {save_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="LangGraph Reduce 단위 테스트 및 공개 데이터 통합 CLI")
    parser.add_argument("--mode", choices=("test", "live"), default="test")
    args = parser.parse_args()

    if args.mode == "test":
        run_unit_tests()
    else:
        run_live()


if __name__ == "__main__":
    main()
