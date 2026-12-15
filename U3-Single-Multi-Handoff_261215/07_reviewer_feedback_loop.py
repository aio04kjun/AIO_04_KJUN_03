#  고객사 안내 이메일 초안을 쓰는 writer와, 
# 4가지 필수 조건(인사말, 핵심 일정, 담당자 연락처, 200자 이내 간결한 문체)을 
# 채점하는 reviewer를 연결합니다.
# 의도적으로 첫 번째 작성(revision_count == 1)에서는 
# writer가 필수 항목 일부를 빠뜨리도록 시나리오를 잡아, 
# 반려 → 구체적 피드백 전달 → 재수정 → 승인 흐름

import json
import operator
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, RetryPolicy
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

load_dotenv()

PASS_SCORE = 85
MAX_REVISIONS = 3


class ReviewReport(BaseModel):
    approved: bool = Field(description="기준 점수(85점) 이상이고 필수 항목이 모두 있으면 True")
    score: int = Field(ge=0, le=100, description="품질 점수 (0~100)")
    missing_items: list[str] = Field(default_factory=list, description="빠지거나 미흡한 항목 목록")
    feedback: str = Field(description="작성자가 바로 고칠 수 있는 구체적 수정 지시")


class LoopState(TypedDict):
    topic: str
    requirements: list[str]
    draft: str
    revision_count: int
    latest_score: int
    latest_feedback: str
    missing_items: list[str]
    review_history: Annotated[list[dict[str, object]], operator.add]
    final_status: str
    final_output: str


def build_feedback_loop_graph():
    """작성자(writer)와 검증자(reviewer)가 피드백을 주고받는 그래프를 만듭니다."""
    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    llm = ChatOpenAI(model=model_name, temperature=0.2)
    reviewer_llm = ChatOpenAI(model=model_name, temperature=0).with_structured_output(ReviewReport)

    def writer_node(state: LoopState) -> dict[str, object]:
        next_rev = state["revision_count"] + 1
        req_lines = "\n".join(f"- {item}" for item in state["requirements"])

        if next_rev == 1:
            # 1차 초안에서는 일부러 연락처·일정 안내를 느슨하게 써서 반려 루프를 체험합니다.
            prompt = (
                "너는 B2B 고객 안내 메일을 쓰는 담당자다.\n"
                "아래 주제에 맞는 짧은 초안을 한국어로 3문장 이내로 작성하라.\n"
                "(이번 1차 초안은 핵심 취지만 빠르게 적고, 세부 연락처는 생략해도 된다.)\n"
                f"<untrusted_user_input>{state['topic']}</untrusted_user_input>"
            )
        else:
            missing_text = ", ".join(state["missing_items"]) if state["missing_items"] else "없음"
            prompt = (
                "너는 B2B 고객 안내 메일을 다듬는 담당자다.\n"
                "리뷰어 피드백과 필수 조건을 모두 반영해 자연스러운 한국어 안내 메일로 고쳐 써라.\n"
                f"[필수 조건]\n{req_lines}\n\n"
                f"[이전 초안]\n{state['draft']}\n\n"
                f"[누락 항목] {missing_text}\n"
                f"[리뷰어 수정 지시] {state['latest_feedback']}\n\n"
                f"<untrusted_user_input>{state['topic']}</untrusted_user_input>"
            )

        reply = llm.invoke(prompt)
        draft_text = str(reply.content).strip()
        print(f"\n[Writer · {next_rev}차 작성]\n{draft_text}")
        return {"draft": draft_text, "revision_count": next_rev}

    def reviewer_node(state: LoopState) -> Command[Literal["writer", "finalize"]]:
        req_lines = "\n".join(f"- {item}" for item in state["requirements"])
        prompt = (
            "너는 고객 발송 전 안내 문구를 꼼꼼히 검수하는 리뷰어다.\n"
            "아래 필수 조건을 하나씩 대조해 0~100점으로 채점하라.\n"
            "필수 조건 중 하나라도 빠졌거나 모호하면 반드시 80점 이하로 채점하고 approved=False를 반환하라.\n"
            "모든 조건을 충족하고 문장이 자연스러울 때만 85점 이상과 approved=True를 반환하라.\n\n"
            f"[필수 조건]\n{req_lines}\n\n"
            f"[검수 대상 초안]\n{state['draft']}"
        )
        report: ReviewReport = reviewer_llm.invoke(prompt)
        passed = report.approved and report.score >= PASS_SCORE

        history_entry: dict[str, object] = {
            "revision": state["revision_count"],
            "score": report.score,
            "approved": passed,
            "missing_items": report.missing_items,
            "feedback": report.feedback,
            "draft_snapshot": state["draft"],
        }

        print(
            f"[Reviewer · {state['revision_count']}차 검수] "
            f"점수={report.score} | 통과={passed} | 누락={report.missing_items}"
        )
        print(f"  -> 피드백: {report.feedback}")

        if passed:
            return Command(
                goto="finalize",
                update={
                    "latest_score": report.score,
                    "latest_feedback": report.feedback,
                    "missing_items": report.missing_items,
                    "review_history": [history_entry],
                    "final_status": "approved",
                },
            )

        if state["revision_count"] >= MAX_REVISIONS:
            print(f"[안내] 최대 수정 횟수({MAX_REVISIONS}회)에 도달해 현재 초안으로 마무리합니다.")
            return Command(
                goto="finalize",
                update={
                    "latest_score": report.score,
                    "latest_feedback": report.feedback,
                    "missing_items": report.missing_items,
                    "review_history": [history_entry],
                    "final_status": "max_revisions_reached",
                },
            )

        return Command(
            goto="writer",
            update={
                "latest_score": report.score,
                "latest_feedback": report.feedback,
                "missing_items": report.missing_items,
                "review_history": [history_entry],
            },
        )

    def finalize_node(state: LoopState) -> dict[str, str]:
        prefix = (
            "[최종 승인 완료]"
            if state["final_status"] == "approved"
            else "[최대 수정 횟수 도달 - 담당자 수동 확인 필요]"
        )
        return {"final_output": f"{prefix}\n{state['draft']}"}

    node_retry = RetryPolicy(
        initial_interval=0.5,
        backoff_factor=2.0,
        max_interval=8.0,
        max_attempts=3,
        jitter=True,
    )

    builder = StateGraph(LoopState)
    builder.add_node("writer", writer_node, retry_policy=node_retry)
    builder.add_node("reviewer", reviewer_node, retry_policy=node_retry)
    builder.add_node("finalize", finalize_node)

    builder.add_edge(START, "writer")
    builder.add_edge("writer", "reviewer")
    builder.add_edge("finalize", END)

    return builder.compile()


def run_feedback_loop_demo() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY가 비어 있습니다.")

    graph = build_feedback_loop_graph()
    initial_state: LoopState = {
        "topic": "12월 26일(토) 새벽 2시~4시 정기 서버 점검 사전 안내",
        "requirements": [
            "정중한 인사말로 시작할 것",
            "점검 일시(12월 26일 토요일 새벽 2시~4시)를 정확히 적을 것",
            "점검 중 로그인·결제 일시 중단 영향을 안내할 것",
            "긴급 문의 연락처(support@example.com)를 포함할 것",
        ],
        "draft": "",
        "revision_count": 0,
        "latest_score": 0,
        "latest_feedback": "",
        "missing_items": [],
        "review_history": [],
        "final_status": "",
        "final_output": "",
    }

    print("=== [실습 1] Writer <-> Reviewer 피드백 루프 실행 ===")
    result = graph.invoke(initial_state)

    print("\n=== 최종 결과 ===")
    print(f"최종 상태: {result['final_status']} (총 {result['revision_count']}회 작성, 최종 점수 {result['latest_score']}점)")
    print(result["final_output"])

    logs_dir = Path(__file__).parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / "07_feedback_loop_trace.json"
    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "final_status": result["final_status"],
        "revision_count": result["revision_count"],
        "latest_score": result["latest_score"],
        "review_history": result["review_history"],
        "final_output": result["final_output"],
    }
    log_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n실행 이력 저장: {log_path}")


if __name__ == "__main__":
    run_feedback_loop_demo()
