import time
from typing_extensions import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy


class ApiCallState(TypedDict):
    query: str
    failures_before_success: int
    result: str
    used_fallback: bool


def build_resilient_graph():
    """RetryPolicy가 붙은 호출 노드를 포함한 그래프를 만듭니다."""
    attempt_counter = {"count": 0}

    def unstable_api_node(state: ApiCallState) -> dict[str, object]:
        attempt_counter["count"] += 1
        current = attempt_counter["count"]
        print(f"  [unstable_api_node] {current}번째 시도 중...")

        if current <= state["failures_before_success"]:
            raise ConnectionError(f"외부 응답 지연 (시도 {current}회차 실패)")

        return {
            "result": f"정상 응답 수신 완료 (총 {current}회 시도): '{state['query']}' 처리됨",
            "used_fallback": False,
        }

    retry_policy = RetryPolicy(
        initial_interval=0.2,
        backoff_factor=2.0,
        max_interval=2.0,
        max_attempts=3,
        jitter=False,
        retry_on=(ConnectionError, TimeoutError),
    )

    builder = StateGraph(ApiCallState)
    builder.add_node("unstable_api", unstable_api_node, retry_policy=retry_policy)
    builder.add_edge(START, "unstable_api")
    builder.add_edge("unstable_api", END)
    return builder.compile(), attempt_counter


def invoke_with_fallback(query: str, failures_before_success: int) -> dict[str, object]:
    """그래프를 실행하고 재시도 한도를 넘기면 안전한 대체 응답을 돌려줍니다."""
    graph, counter = build_resilient_graph()
    counter["count"] = 0
    started = time.perf_counter()

    try:
        out = graph.invoke(
            {
                "query": query,
                "failures_before_success": failures_before_success,
                "result": "",
                "used_fallback": False,
            }
        )
        elapsed = time.perf_counter() - started
        print(f"  -> 성공 (소요 {elapsed:.2f}초): {out['result']}")
        return out
    except (ConnectionError, TimeoutError) as exc:
        elapsed = time.perf_counter() - started
        fallback = {
            "query": query,
            "failures_before_success": failures_before_success,
            "result": (
                "일시적인 서버 지연으로 실시간 분석이 어렵습니다. "
                "잠시 뒤 다시 요청하거나 고객센터(support@example.com)로 문의해 주세요."
            ),
            "used_fallback": True,
        }
        print(f"  -> 재시도 3회 모두 실패 (소요 {elapsed:.2f}초, 원인: {exc})")
        print(f"  -> Fallback 전환: {fallback['result']}")
        return fallback


def run_retry_demo() -> None:
    print("=== [실습 2] RetryPolicy 지수 백오프 & Fallback 테스트 ===")

    print("\n[시나리오 A] 2번 실패 후 3번째에 복구 (max_attempts=3 이내)")
    res_a = invoke_with_fallback("Pro 요금제 월간 리포트 생성", failures_before_success=2)
    assert res_a["used_fallback"] is False

    print("\n[시나리오 B] 3번 연속 실패 → 재시도 소진 후 Fallback 전환")
    res_b = invoke_with_fallback("Pro 요금제 월간 리포트 생성", failures_before_success=3)
    assert res_b["used_fallback"] is True

    print("\n모든 재시도·Fallback 검증을 통과했습니다.")


if __name__ == "__main__":
    run_retry_demo()