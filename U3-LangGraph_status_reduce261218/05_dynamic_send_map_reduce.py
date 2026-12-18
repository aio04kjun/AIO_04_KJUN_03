from __future__ import annotations

from pathlib import Path
from typing import Annotated
from typing_extensions import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send


def merge_chunk_reports(
    left: list[dict[str, object]],
    right: list[dict[str, object]],
) -> list[dict[str, object]]:
    by_id = {int(item["chunk_id"]): item for item in (*left, *right)}
    return sorted(by_id.values(), key=lambda x: int(x["chunk_id"]))


class MapReduceState(TypedDict):
    all_reviews: list[str]
    chunk_size: int
    chunk_reports: Annotated[list[dict[str, object]], merge_chunk_reports]
    final_summary: str


class ChunkInput(TypedDict):
    chunk_id: int
    items: list[str]


def load_scored_reviews(limit: int = 24) -> list[str]:
    data_path = Path(__file__).parent / "data" / "naver_shopping.txt"
    if not data_path.exists():
        return [f"1\t배송이 느립니다 {i}" for i in range(limit)]
    rows: list[str] = []
    for line in data_path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t", maxsplit=1)
        if len(parts) == 2 and len(parts[1].strip()) >= 12:
            rows.append(f"{parts[0].strip()}\t{parts[1].strip()}")
        if len(rows) >= limit:
            break
    return rows


def build_map_reduce_graph():
    def dispatch_chunks(state: MapReduceState) -> list[Send]:
        size = max(1, state["chunk_size"])
        reviews = state["all_reviews"]
        sends: list[Send] = []
        for idx in range(0, len(reviews), size):
            chunk_id = idx // size
            sends.append(Send("chunk_worker", {"chunk_id": chunk_id, "items": reviews[idx : idx + size]}))
        print(f"[dispatch_chunks] 리뷰 {len(reviews)}건을 {len(sends)}개 묶음으로 동적 분배")
        return sends

    def chunk_worker(state: ChunkInput) -> dict[str, list[dict[str, object]]]:
        low = 0
        high = 0
        for row in state["items"]:
            score = int(row.split("\t", maxsplit=1)[0])
            if score <= 2:
                low += 1
            elif score >= 4:
                high += 1
        return {
            "chunk_reports": [
                {"chunk_id": state["chunk_id"], "total": len(state["items"]), "low_star": low, "high_star": high}
            ]
        }

    def reduce_node(state: MapReduceState) -> dict[str, str]:
        total = sum(int(r["total"]) for r in state["chunk_reports"])
        low_sum = sum(int(r["low_star"]) for r in state["chunk_reports"])
        high_sum = sum(int(r["high_star"]) for r in state["chunk_reports"])
        lines = [f"동적 병렬 집계 완료: 총 {total}건 (저평점 1~2점: {low_sum}건 / 고평점 4~5점: {high_sum}건)"]
        for r in state["chunk_reports"]:
            lines.append(f"  - Chunk #{r['chunk_id']}: {r['total']}건 (저평점 {r['low_star']} / 고평점 {r['high_star']})")
        return {"final_summary": "\n".join(lines)}

    builder = StateGraph(MapReduceState)
    builder.add_node("chunk_worker", chunk_worker)
    builder.add_node("reduce_node", reduce_node, defer=True)

    builder.add_conditional_edges(START, dispatch_chunks, ["chunk_worker"])
    builder.add_edge("chunk_worker", "reduce_node")
    builder.add_edge("reduce_node", END)
    return builder.compile()


def main() -> None:
    reviews = load_scored_reviews(limit=24)
    graph = build_map_reduce_graph()

    # [참여 미션] chunk_size를 6 -> 4 또는 8로 바꾸고 동적으로 생성되는 작업자 수가 바뀌는지 확인하세요.
    out = graph.invoke(
        # {"all_reviews": reviews, "chunk_size": 4, "chunk_reports": [], "final_summary": ""}
        {"all_reviews": reviews, "chunk_size": 6, "chunk_reports": [], "final_summary": ""}
        # {"all_reviews": reviews, "chunk_size": 8, "chunk_reports": [], "final_summary": ""}
    )
    print("\n=== [5교시] Send 동적 Map-Reduce 결과 ===")
    print(out["final_summary"])


if __name__ == "__main__":
    main()