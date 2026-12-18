from __future__ import annotations

from pathlib import Path
from typing import Annotated
from typing_extensions import TypedDict

from langgraph.graph import END, START, StateGraph


def merge_dept_stats(left: list[dict[str, object]], right: list[dict[str, object]]) -> list[dict[str, object]]:
    merged = {str(item["dept"]): item for item in (*left, *right)}
    return sorted(merged.values(), key=lambda x: str(x["dept"]))


class FanOutState(TypedDict):
    reviews: list[str]
    dept_stats: Annotated[list[dict[str, object]], merge_dept_stats]
    summary_text: str


def load_shopping_batch(limit: int = 30) -> list[str]:
    data_path = Path(__file__).parent / "data" / "naver_shopping.txt"
    if not data_path.exists():
        return [
            "배송이 늦고 박스가 젖어 왔습니다.",
            "제품 마감이 불량이라 환불 요청합니다.",
            "생각보다 튼튼하고 배송도 빠릅니다.",
        ]
    rows: list[str] = []
    for line in data_path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t", maxsplit=1)
        if len(parts) == 2 and len(parts[1].strip()) >= 12:
            rows.append(parts[1].strip())
        if len(rows) >= limit:
            break
    return rows


def build_fanout_graph():
    def make_dept_node(dept: str, keywords: tuple[str, ...]):
        def _node(state: FanOutState) -> dict[str, list[dict[str, object]]]:
            matched = [r for r in state["reviews"] if any(k in r for k in keywords)]
            return {"dept_stats": [{"dept": dept, "count": len(matched), "sample": matched[0][:40] if matched else "없음"}]}

        return _node

    def aggregate_node(state: FanOutState) -> dict[str, str]:
        # defer=True 덕분에 3개 병렬 노드가 모두 끝난 뒤 딱 1번만 실행됩니다.
        print("[aggregate_node] 모든 병렬 노드 완료 확인 -> 집계 1회 실행")
        lines = [f"분석 대상 리뷰 총 {len(state['reviews'])}건"]
        for row in state["dept_stats"]:
            lines.append(f"- {row['dept']}: {row['count']}건 (예: {row['sample']})")
        return {"summary_text": "\n".join(lines)}

    builder = StateGraph(FanOutState)
    builder.add_node("delivery_node", make_dept_node("1_배송·포장팀", ("배송", "택배", "포장", "도착")))
    builder.add_node("quality_node", make_dept_node("2_상품품질팀", ("불량", "고장", "파손", "냄새", "실망")))
    builder.add_node("refund_node", make_dept_node("3_교환·환불팀", ("환불", "반품", "교환", "취소")))
    builder.add_node("affirmation_node", make_dept_node("4_긍정칭찬팀", ("만족", "추천", "좋아", "재구매")))
    # [참여 미션] defer=True를 제거했을 때 실행 로그가 달라지는지, 그리고 노드를 1개 더 추가할 때 어떻게 연결하는지 확인하세요.
    builder.add_node("aggregate_node", aggregate_node, defer=True)

    for node in ("delivery_node", "quality_node", "refund_node", "affirmation_node"):
        builder.add_edge(START, node)
        builder.add_edge(node, "aggregate_node")
    builder.add_edge("aggregate_node", END)
    return builder.compile()


def main() -> None:
    reviews = load_shopping_batch(limit=30)
    graph = build_fanout_graph()
    out = graph.invoke({"reviews": reviews, "dept_stats": [], "summary_text": ""})
    print("\n=== [4교시] 정적 팬아웃·팬인 집계 결과 ===")
    print(out["summary_text"])


if __name__ == "__main__":
    main()