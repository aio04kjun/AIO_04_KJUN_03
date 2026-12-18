from __future__ import annotations

import asyncio
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from typing_extensions import TypedDict

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph

load_dotenv(override=True)


def merge_agent_notes(left: list[dict[str, object]], right: list[dict[str, object]]) -> list[dict[str, object]]:
    by_order = {int(item["order"]): item for item in (*left, *right)}
    return sorted(by_order.values(), key=lambda x: int(x["order"]))


class CollabState(TypedDict):
    reviews: list[str]
    agent_notes: Annotated[list[dict[str, object]], merge_agent_notes]
    final_report: str


def load_low_star_reviews(limit: int = 15) -> list[str]:
    data_path = Path(__file__).parent / "data" / "naver_shopping.txt"
    if not data_path.exists():
        return [
            "[별점 1] 배송이 일주일째 안 오고 박스가 찢어졌습니다.",
            "[별점 1] 제품 마감이 엉망이라 바로 환불 신청했어요.",
        ]
    rows: list[str] = []
    for line in data_path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t", maxsplit=1)
        if len(parts) == 2 and parts[0].strip() in ("1", "2") and len(parts[1].strip()) >= 18:
            rows.append(f"[별점 {parts[0].strip()}] {parts[1].strip()}")
        if len(rows) >= limit:
            break
    return rows


def build_collab_graph():
    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    llm = ChatOpenAI(model=model_name, temperature=0)

    def make_analyst(order: int, team_name: str, focus: str):
        async def _node(state: CollabState) -> dict[str, list[dict[str, object]]]:
            joined = "\n".join(f"- {r}" for r in state["reviews"])
            reply = await llm.ainvoke(
                [
                    SystemMessage(
                        content=(
                            f"너는 {team_name} 분석가다. {focus} 관점의 불만만 골라 "
                            "사실 위주로 자연스러운 한국어 2문장으로 정리하라. 없는 내용은 지어내지 마라."
                        )
                    ),
                    HumanMessage(content=f"<untrusted_source_docs>\n{joined}\n</untrusted_source_docs>"),
                ]
            )
            return {"agent_notes": [{"order": order, "team": team_name, "note": str(reply.content).strip()}]}

        return _node

    async def synthesizer_node(state: CollabState) -> dict[str, str]:
        notes_text = "\n\n".join(f"### {n['team']}\n{n['note']}" for n in state["agent_notes"])
        # [참여 미션] 종합 보고서 프롬프트에 '우선 조치 TOP 2' 항목을 추가해 결과 형식을 확장해 보세요.
        reply = await llm.ainvoke(
            [
                SystemMessage(
                    content=(
                        "너는 VoC 종합 보고서 작성 담당자다. 3개 팀의 병렬 분석 메모만 근거로 "
                        "경영진이 1분 안에 읽는 핵심 요약 4~5문장을 자연스러운 한국어로 작성하라."
                        "마지막에 이번 주 우선 조치 TOP 2를 번호 목록으로 덧붙여라"
                    )
                ),
                HumanMessage(content=notes_text),
            ]
        )
        return {"final_report": f"{notes_text}\n\n### 종합 요약\n{str(reply.content).strip()}"}

    builder = StateGraph(CollabState)
    builder.add_node("delivery_analyst", make_analyst(1, "배송·포장팀", "배송 지연, 택배 분실, 포장 파손"))
    builder.add_node("quality_analyst", make_analyst(2, "상품품질팀", "제품 불량, 마감 문제, 기대 이하 품질"))
    builder.add_node("refund_analyst", make_analyst(3, "교환·환불팀", "환불, 반품, 교환, 고객 응대"))
    builder.add_node("synthesizer_node", synthesizer_node, defer=True)

    for node in ("delivery_analyst", "quality_analyst", "refund_analyst"):
        builder.add_edge(START, node)
        builder.add_edge(node, "synthesizer_node")
    builder.add_edge("synthesizer_node", END)
    return builder.compile()


async def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY가 비어 있습니다.")

    reviews = load_low_star_reviews(limit=100)
    graph = build_collab_graph()

    started = time.perf_counter()
    out = await graph.ainvoke({"reviews": reviews, "agent_notes": [], "final_report": ""})
    elapsed = time.perf_counter() - started

    print(f"=== [6교시] 3개 AI 분석 노드 병렬 실행 + 종합 보고서 (소요 {elapsed:.2f}초) ===")
    print(out["final_report"])

    logs_dir = Path(__file__).parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    md_path = logs_dir / "06_integrated_report.md"
    md_body = (
        f"# 48일차 분산 협업 AI 종합 분석 보고서\n\n"
        f"- 생성 시각(UTC): {datetime.now(timezone.utc).isoformat()}\n"
        f"- 분석 리뷰 수: {len(reviews)}건 | 총 소요 시간: {elapsed:.2f}초\n\n"
        f"{out['final_report']}\n"
    )
    md_path.write_text(md_body, encoding="utf-8")
    print(f"\n마크다운 보고서 저장 완료: {md_path}")


if __name__ == "__main__":
    asyncio.run(main())
