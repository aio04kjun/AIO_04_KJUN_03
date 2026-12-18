from __future__ import annotations

import operator
from pathlib import Path
from typing import Annotated
from typing_extensions import TypedDict

from langgraph.graph import END, START, StateGraph


def load_cached_reviews(limit: int = 12) -> list[str]:
    data_path = Path(__file__).parent / "data" / "naver_shopping.txt"
    if not data_path.exists():
        return [
            "배송이 하루 만에 도착했고 포장도 튼튼했습니다.",
            "상품 마감에 실망해서 반품과 환불을 신청했습니다.",
            "배송은 빠른데 박스가 찢어져 왔어요.",
        ]
    rows: list[str] = []
    for line in data_path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t", maxsplit=1)
        if len(parts) == 2 and len(parts[1].strip()) >= 15:
            rows.append(parts[1].strip())
        if len(rows) >= limit:
            break
    return rows


class SafeAddState(TypedDict):
    reviews: list[str]
    findings: Annotated[list[str], operator.add]
    # [참여 미션] total_checked 키를 Annotated[int, operator.add]로 추가해 각 노드가 읽은 건수를 합산해 보세요.
    total_checked: Annotated[int, operator.add]


def build_add_reducer_graph():
    def delivery_node(state: SafeAddState) -> dict[str, list[str]]:
        hits = [r for r in state["reviews"] if any(k in r for k in ("배송", "택배", "포장"))]
        return {"findings": [f"[배송팀] {len(hits)}건"],
                "total_checked":len(hits)
                }

    def quality_node(state: SafeAddState) -> dict[str, list[str]]:
        hits = [r for r in state["reviews"] if any(k in r for k in ("불량", "고장", "실망", "냄새"))]
        return {"findings": [f"[품질팀] {len(hits)}건"],
                "total_checked":len(hits)}

    def refund_node(state: SafeAddState) -> dict[str, list[str]]:
        hits = [r for r in state["reviews"] if any(k in r for k in ("환불", "반품", "교환"))]
        return {"findings": [f"[환불팀] {len(hits)}건"],
                "total_checked":len(hits)}

    builder = StateGraph(SafeAddState)
    builder.add_node("delivery_node", delivery_node)
    builder.add_node("quality_node", quality_node)
    builder.add_node("refund_node", refund_node)

    for node in ("delivery_node", "quality_node", "refund_node"):
        builder.add_edge(START, node)
        builder.add_edge(node, END)
    return builder.compile()


def main() -> None:
    reviews = load_cached_reviews(limit=12)
    graph = build_add_reducer_graph()

    out = graph.invoke({"reviews": reviews, "findings":[], "total_checked":0})
    print("=== [2교시] operator.add 병렬 병합 결과 ===")
    print(f"분석 대상 리뷰: {len(reviews)}건")    
    print(out["findings"])
    print(f'total_checked : {out["total_checked"]}건')    


if __name__ == "__main__":
    main()