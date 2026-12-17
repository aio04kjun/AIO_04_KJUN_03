from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

load_dotenv(override=True)

WorkerTeam = Literal["delivery_team", "quality_team", "cs_refund_team", "general_team"]


class RouteDecision(BaseModel):
    next_worker: WorkerTeam
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str


class RoutingState(TypedDict):
    inquiry: str
    selected_team: str
    confidence: float
    reason: str
    worker_reply: str


def build_command_router_graph():
    llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    router_llm = llm.with_structured_output(RouteDecision)

    def supervisor_router(state: RoutingState) -> Command[WorkerTeam]:
        decision: RouteDecision = router_llm.invoke(
            [
                SystemMessage(
                    content=(
                        "고객 문의를 delivery_team, quality_team, cs_refund_team, general_team 중 하나로 배정하라.\n"
                        "- delivery_team: 배송·택배·포장\n"
                        "- quality_team: 불량·파손·품질\n"
                        "- cs_refund_team: 환불·반품·교환\n"
                        "- general_team: 칭찬·일반 문의"
                    )
                ),
                HumanMessage(content=f"<untrusted_user_input>{state['inquiry']}</untrusted_user_input>"),
            ]
        )
        return Command(
            goto=decision.next_worker,
            update={
                "selected_team": decision.next_worker,
                "confidence": round(decision.confidence, 3),
                "reason": decision.reason,
            },
        )

    # def make_worker_node(team_label: str):
    #     def _worker(state: RoutingState) -> dict[str, str]:
    #         # [참여 미션] 각 팀 노드가 단순 안내 대신 담당자 이름이나 처리 기한 문구를 덧붙여 보도록 수정해 보세요.
    #         return {
    #             "worker_reply": f"[{team_label}] 접수 완료 -> '{state['inquiry'][:35]}...' 건을 검토하겠습니다."
    #         }

    #     return _worker

    def make_worker_node(team_label: str, name: str, title: str, deadline: str):    
        def _worker(state: RoutingState) -> dict[str, str]:
            return {
                "worker_reply": (
                    f"[{team_label} | {name} {title}] 접수 완료 -> "
                    f"'{state['inquiry'][:35]}...' 건을 검토하겠습니다.\n"
                    f"※ 예상 처리 기한: {deadline}"
                )
            }

        return _worker

    builder = StateGraph(RoutingState)
    builder.add_node("supervisor_router", supervisor_router)
    # builder.add_node("delivery_team", make_worker_node("배송·포장팀"))
    # builder.add_node("quality_team", make_worker_node("상품품질팀"))
    # builder.add_node("cs_refund_team", make_worker_node("교환·환불팀"))
    # builder.add_node("general_team", make_worker_node("일반안내팀"))

    builder.add_node("delivery_team", make_worker_node("배송·포장팀", "김민수", "대리", "1영업일 이내"))
    builder.add_node("quality_team", make_worker_node("상품품질팀", "이서연", "과장", "3영업일 이내"))
    builder.add_node("cs_refund_team", make_worker_node("교환·환불팀", "박지훈", "주임", "2영업일 이내"))
    builder.add_node("general_team", make_worker_node("일반안내팀", "최유진", "사원", "당일"))

    builder.add_edge(START, "supervisor_router")
    for team in ("delivery_team", "quality_team", "cs_refund_team", "general_team"):
        builder.add_edge(team, END)

    return builder.compile()


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY가 비어 있습니다.")

    graph = build_command_router_graph()
    test_cases = [
        "주문한 지 5일이 지났는데 아직도 배송 준비 중이네요.",
        "박스 열자마자 컵 손잡이가 깨져 있어서 교환하고 싶습니다.",
        "색감도 예쁘고 마감도 깔끔해서 재구매하려고요.",
        "배송은 5일 걸렸고 제품 퀄리티가 마음에 안들지만 저렴한 가격으로 교환이나 환불은 안할것같아요"
    ]

    print("======== [3교시] LangGraph Command 라우팅 실행 ========")
    for text in test_cases:
        out = graph.invoke(
            {
                "inquiry": text,
                "selected_team": "",
                "confidence": 0.0,
                "reason": "",
                "worker_reply": "",
            }
        )
        print(f"\n \n• 문의: {text}")
        print(f"\n• 배정: {out['selected_team']} (확신도 {out['confidence']}) | 사유: {out['reason']}")
        print(f"• 응답: {out['worker_reply']}")


if __name__ == "__main__":
    main()