from __future__ import annotations

import operator
from typing import Annotated, Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class EscalationState(TypedDict):
    review_text: str
    draft: str
    revision_count: int
    max_revisions: int
    score: int
    feedback: str
    status: str
    history: Annotated[list[str], operator.add]


def simulated_writer(state: EscalationState) -> dict[str, object]:
    attempt = state["revision_count"] + 1
    if attempt == 1:
        draft = "불편을 드려 죄송합니다. 확인하겠습니다."
    elif attempt == 2:
        draft = "이용에 불편을 드려 죄송합니다. 상품 파손 여부를 확인 중입니다."
    else:
        draft = "불편을 드려 죄송합니다. 주문번호를 남겨 주시면 확인 후 안내하겠습니다."
    msg = f"[{attempt}차 작성] {draft}"
    print(msg)
    return {"draft": draft, "revision_count": attempt, "history": [msg]}


def simulated_reviewer(state: EscalationState) -> Command[Literal["writer", "human_review", "__end__"]]:
    # 실습 비용 0원을 위해 결정론적 채점으로 3회 연속 기준(85점) 미달 상황을 재현합니다.
    score_map = {1: 55, 2: 72, 3: 79}
    score = score_map.get(state["revision_count"], 80)
    pass_line = 85

    if score >= pass_line:
        msg = f"[{state['revision_count']}차 검증] {score}점 -> 자동 승인"
        print(msg)
        return Command(goto=END, update={"score": score, "status": "approved", "history": [msg]})

    if state["revision_count"] >= state["max_revisions"]:
        msg = f"[{state['revision_count']}차 검증] {score}점 -> 재시도 예산 소진, 사람 검토 이관"
        print(msg)
        return Command(
            goto="human_review",
            update={
                "score": score,
                "feedback": "보상 절차 안내와 사과 강도를 보강해야 합니다.",
                "status": "escalated",
                "history": [msg],
            },
        )

    msg = f"[{state['revision_count']}차 검증] {score}점 -> 반려(재수정 요청)"
    print(msg)
    return Command(
        goto="writer",
        update={
            "score": score,
            "feedback": "고객 문제 요약과 후속 안내 경로를 더 구체적으로 작성하세요.",
            "status": "revising",
            "history": [msg],
        },
    )


def human_review_node(state: EscalationState) -> dict[str, object]:
    payload = {
        "reason": "최대 재시도 횟수 초과에도 품질 기준 미달",
        "score": state["score"],
        "draft": state["draft"],
        "feedback": state["feedback"],
    }
    decision = interrupt(payload)
    edited_text = str(decision).strip()
    msg = f"[사람 검토 완료] 최종 문안 확정 ({len(edited_text)}자)"
    print(msg)
    return {"draft": edited_text, "status": "human_approved", "history": [msg]}


def main() -> None:
    builder = StateGraph(EscalationState)
    builder.add_node("writer", simulated_writer)
    builder.add_node("reviewer", simulated_reviewer)
    builder.add_node("human_review", human_review_node)
    builder.add_edge(START, "writer")
    builder.add_edge("writer", "reviewer")
    builder.add_edge("human_review", END)

    checkpointer = InMemorySaver()
    graph = builder.compile(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "qa-escalation-001"}}

    # [참여 미션] max_revisions를 2로 줄여 더 일찍 사람 검토로 넘어가는지 확인하세요.
    initial_state: EscalationState = {
        "review_text": "포장이 찢어진 채 도착했고 제품 표면에도 흠집이 많습니다.",
        "draft": "",
        "revision_count": 0,
        "max_revisions": 3,
        "score": 0,
        "feedback": "",
        "status": "started",
        "history": [],
    }

    print("--- 1단계: 자동 루프 실행 ---")
    paused = graph.invoke(initial_state, config=config)
    print("현재 중단 정보:", paused.get("__interrupt__"))

    # [참여 미션] 아래 담당자 확정 문안을 실제 고객응대 톤에 맞게 직접 수정해 보세요.
    print("\n--- 2단계: 담당자 검토 결과 전달 후 재개 ---")
    human_edited = (
        "포장 훼손과 제품 흠집으로 큰 불편을 드려 진심으로 죄송합니다. "
        "파손 부위 사진과 주문번호를 고객센터 1:1 문의로 보내 주시면 확인 후 교환 또는 반품 절차를 신속히 안내하겠습니다."
    )
    final_state = graph.invoke(Command(resume=human_edited), config=config)
    print(f"\n최종 상태: {final_state['status']}")
    print(f"최종 문안: {final_state['draft']}")


if __name__ == "__main__":
    main()
