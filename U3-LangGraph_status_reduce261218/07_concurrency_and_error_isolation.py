from __future__ import annotations

import operator
import time
from typing import Annotated
from typing_extensions import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send


class ResilientState(TypedDict):
    task_ids: list[str]
    results: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
    report: str


class SingleTaskInput(TypedDict):
    task_id: str


def build_resilient_graph():
    def dispatch(state: ResilientState) -> list[Send]:
        return [Send("worker", {"task_id": tid}) for tid in state["task_ids"]]

    def worker(state: SingleTaskInput) -> dict[str, list[str]]:
        tid = state["task_id"]
        print(f"  [시작] {tid}")
        time.sleep(0.25)
        try:
            # 의도적으로 TASK-3에서만 일시적 장애를 발생시켜 오류 격리를 확인합니다.
            if tid == "TASK-3":
                raise ConnectionError("외부 API 응답 시간 초과")
            print(f"  [성공] {tid}")
            return {"results": [f"{tid}: 정상 처리 완료"]}
        except Exception as exc:
            print(f"  [격리] {tid} 실패 기록 -> {exc}")
            return {"errors": [f"{tid}: {exc}"]}

    def merge_summary(state: ResilientState) -> dict[str, str]:
        ok_count = len(state["results"])
        err_count = len(state["errors"])
        lines = [
            f"부분 실패 격리 집계: 성공 {ok_count}건 / 실패 {err_count}건",
            *[f"  - [OK] {r}" for r in sorted(state["results"])],
            *[f"  - [ERR] {e}" for e in sorted(state["errors"])],
        ]
        return {"report": "\n".join(lines)}

    builder = StateGraph(ResilientState)
    builder.add_node("worker", worker)
    builder.add_node("merge_summary", merge_summary, defer=True)
    builder.add_conditional_edges(START, dispatch, ["worker"])
    builder.add_edge("worker", "merge_summary")
    builder.add_edge("merge_summary", END)
    return builder.compile()


def main() -> None:
    graph = build_resilient_graph()
    tasks = ["TASK-1", "TASK-2", "TASK-3", "TASK-4", "TASK-5"]

    print("=== [7교시] max_concurrency=2 & 부분 실패 격리 테스트 ===")
    started = time.perf_counter()
    # [참여 미션] max_concurrency를 2 -> 5로 바꿔 총 소요 시간이 어떻게 줄어드는지 비교하세요.
    out = graph.invoke(
        {"task_ids": tasks, "results": [], "errors": [], "report": ""},
        config={"max_concurrency": 2},
    )
    elapsed = time.perf_counter() - started
    print(f"\n총 소요 시간: {elapsed:.2f}초")
    print(out["report"])


if __name__ == "__main__":
    main()
