from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime, timezone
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

# [참여 미션] 임계값을 0.65에서 0.90으로 올려 보고, 애매한 문의가 general_team으로 빠지는지 확인하세요.
CONFIDENCE_THRESHOLD = 0.90


class RouteDecision(BaseModel):
    next_worker: WorkerTeam
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str


class DispatchState(TypedDict):
    request_id: str
    user_query: str
    selected_team: str
    confidence: float
    routing_reason: str
    fallback_triggered: bool
    worker_response: str


def build_supervisor_graph():
    """FastAPI에서도 그대로 재사용할 비동기 Supervisor 멀티 워커 그래프."""
    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    llm = ChatOpenAI(model=model_name, temperature=0)
    router_llm = llm.with_structured_output(RouteDecision)

    async def supervisor_router(state: DispatchState) -> Command[WorkerTeam]:
        decision: RouteDecision = await router_llm.ainvoke(
            [
                SystemMessage(
                    content=(
                        "너는 이커머스 고객 문의를 부서별로 분배하는 Supervisor다.\n"
                        "- delivery_team: 배송 지연, 택배 분실, 포장 파손\n"
                        "- quality_team: 상품 불량, 마감·크기·성능 불만\n"
                        "- cs_refund_team: 환불, 반품, 교환, 결제 취소\n"
                        "- general_team: 칭찬, 단순 문의, 의도가 불명확한 글\n"
                        "의도가 모호하면 억지로 높은 confidence를 주지 말고 0.4~0.6으로 낮춰라."
                    )
                ),
                HumanMessage(content=f"<untrusted_user_input>{state['user_query']}</untrusted_user_input>"),
            ]
        )

        fallback_triggered = decision.confidence < CONFIDENCE_THRESHOLD
        target: WorkerTeam = "general_team" if fallback_triggered else decision.next_worker
        reason = (
            f"{decision.reason} (확신도 {decision.confidence:.2f} < {CONFIDENCE_THRESHOLD}, 일반안내 전환)"
            if fallback_triggered
            else decision.reason
        )
        return Command(
            goto=target,
            update={
                "selected_team": target,
                "confidence": round(decision.confidence, 3),
                "routing_reason": reason,
                "fallback_triggered": fallback_triggered,
            },
        )

    def make_ai_worker(team_name: str, role_guide: str):
        async def _node(state: DispatchState) -> dict[str, str]:
            reply = await llm.ainvoke(
                [
                    SystemMessage(
                        content=f"너는 {team_name} 담당자다. {role_guide} 자연스러운 한국어 2~3문장으로 답하라."
                    ),
                    HumanMessage(content=f"<untrusted_user_input>{state['user_query']}</untrusted_user_input>"),
                ]
            )
            return {"worker_response": f"[{team_name}] {str(reply.content).strip()}"}

        return _node

    builder = StateGraph(DispatchState)
    builder.add_node("supervisor_router", supervisor_router)
    builder.add_node("delivery_team", make_ai_worker("배송·포장팀", "송장 확인, 배송 추적, 완충 포장 개선 안내를 하라."))
    builder.add_node("quality_team", make_ai_worker("상품품질팀", "불량 확인 사과와 검수 기준 개선 조치를 안내하라."))
    builder.add_node("cs_refund_team", make_ai_worker("교환·환불팀", "주문번호 확인 및 교환·환불 접수 절차를 안내하라."))
    builder.add_node("general_team", make_ai_worker("일반안내팀", "감사 인사를 전하거나 정확한 확인을 위해 추가 정보를 물어라."))

    builder.add_edge(START, "supervisor_router")
    for team in ("delivery_team", "quality_team", "cs_refund_team", "general_team"):
        builder.add_edge(team, END)

    return builder.compile()


async def run_demo() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY가 비어 있습니다.")

    graph = build_supervisor_graph()
    queries = [
        ("Q-01", "택배가 일주일째 오지 않고 배송 추적도 멈춰 있습니다."),
        ("Q-02", "받은 지 하루 만에 지퍼가 고장 났어요. 환불 처리해 주세요."),
        ("Q-03", "음 그냥 그런 것 같기도 하고 잘 모르겠네요."),
    ]

    records: list[dict[str, object]] = []
    print("=== [4교시] 비동기 Supervisor + 4개 부서 AI 워커 테스트 ===")
    for req_id, q in queries:
        out = await graph.ainvoke(
            {
                "request_id": req_id,
                "user_query": q,
                "selected_team": "",
                "confidence": 0.0,
                "routing_reason": "",
                "fallback_triggered": False,
                "worker_response": "",
            }
        )
        print(f"\n[{req_id}] {q}")
        print(f"  -> {out['selected_team']} (확신도 {out['confidence']}, Fallback={out['fallback_triggered']})")
        print(f"  -> {out['worker_response']}")
        records.append({"timestamp_utc": datetime.now(timezone.utc).isoformat(), **out})

    logs_dir = Path(__file__).parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / "04_supervisor_graph_trace.json"
    log_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장 완료: {log_path}")


if __name__ == "__main__":
    asyncio.run(run_demo())