from __future__ import annotations

import urllib.request
from pathlib import Path
from typing_extensions import TypedDict
from typing import Annotated
from langgraph.errors import InvalidUpdateError
from langgraph.graph import END, START, StateGraph
import operator

SHOPPING_URL = "https://raw.githubusercontent.com/bab2min/corpus/master/sentiment/naver_shopping.txt"


def load_shopping_reviews(limit: int = 6) -> list[str]:
    """실제 네이버 쇼핑 공개 데이터에서 한글 리뷰 본문을 가져옵니다."""
    data_path = Path(__file__).parent / "data" / "naver_shopping.txt"
    data_path.parent.mkdir(parents=True, exist_ok=True)
    if not data_path.exists():
        print("네이버 쇼핑 공개 데이터를 내려받는 중입니다 (최초 1회)...")
        urllib.request.urlretrieve(SHOPPING_URL, data_path)

    rows: list[str] = []
    for line in data_path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t", maxsplit=1)
        if len(parts) == 2 and len(parts[1].strip()) >= 15:
            rows.append(parts[1].strip())
        if len(rows) >= limit:
            break
    return rows


class BrokenState(TypedDict):
    reviews: list[str]
    # [참여 미션] 2교시에서 이 줄을 Annotated[list[str], operator.add]로 바꾸기 전 오류를 먼저 확인하세요.
    # findings: list[str]
    findings :Annotated[list[str], operator.add]


def build_conflicting_graph():
    def delivery_node(state: BrokenState) -> dict[str, list[str]]:
        hits = [r for r in state["reviews"] if any(k in r for k in ("배송", "택배", "포장"))]
        return {"findings": [f"[배송팀] 관련 리뷰 {len(hits)}건 확인"]}

    def quality_node(state: BrokenState) -> dict[str, list[str]]:
        hits = [r for r in state["reviews"] if any(k in r for k in ("불량", "고장", "실망", "냄새"))]
        return {"findings": [f"[품질팀] 관련 리뷰 {len(hits)}건 확인"]}

    builder = StateGraph(BrokenState)
    builder.add_node("delivery_node", delivery_node)
    builder.add_node("quality_node", quality_node)

    builder.add_edge(START, "delivery_node")
    builder.add_edge(START, "quality_node")
    builder.add_edge("delivery_node", END)
    builder.add_edge("quality_node", END)
    # builder.add_edge(START, "delivery_node")
    # builder.add_edge("delivery_node", "quality_node")
    # builder.add_edge("quality_node", END)

    return builder.compile()


def main() -> None:
    reviews = load_shopping_reviews(limit=6)
    graph = build_conflicting_graph()

    print("=== [1교시] 리듀서 없는 병렬 상태 업데이트 충돌 테스트 ===")
    try:
        out = graph.invoke({"reviews": reviews, "findings": []})
        print("결과:", out["findings"])
    except InvalidUpdateError as exc:
        print("\n[예상된 충돌 발생]")
        print(f"오류 종류: {type(exc).__name__}")
        print(f"상세 내용: {exc}")


if __name__ == "__main__":
    main()