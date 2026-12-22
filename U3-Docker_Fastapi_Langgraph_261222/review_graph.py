from typing import TypedDict
from langgraph.graph import END, START, StateGraph


class State(TypedDict):
    review: str
    draft: str
    limit: int
    attempt: int
    issues: list[str]
    status: str


def inspect(state: State):   # review 배송 지연  draft 확인 중입니다.
                                                # 배송 문제로 불편을 드려 죄송합니다. 고객센터로 주문번호를 보내 주시면 확인하겠습니다.                        
    text = state["draft"]
    issues = []
    if "죄송" not in text:
        issues.append("사과")
    if "고객센터" not in text:
        issues.append("문의 경로")
    if "무조건 환불" in text:
        issues.append("보상 단정")

    if not any(word in state["review"] for word in ("배송", "파손")):
        issues.append("담당자 확인")
    attempt = state["attempt"] + 1
    if not issues:
        status = "approved"
    elif "담당자 확인" in issues or attempt >= state["limit"]:
        status = "escalated"
    else:
        status = "revising"
    return {"attempt": attempt, "issues": issues, "status": status}


def revise(state: State):
    topic = "파손" if "파손" in state["review"] else "배송"
    return {"draft": f"{topic} 문제로 불편을 드려 죄송합니다. 고객센터로 주문번호를 보내 주시면 확인하겠습니다."}


builder = StateGraph(State)
builder.add_node("inspect", inspect)
builder.add_node("revise", revise)
builder.add_edge(START, "inspect")
builder.add_conditional_edges("inspect", lambda s: s["status"],
                              {"approved": END, "revising": "revise", "escalated": END})
builder.add_edge("revise", "inspect")
graph = builder.compile()


def run_review(review: str, draft: str, limit: int = 2):
    state = graph.invoke({"review": review, "draft": draft, "limit": limit,
                          "attempt": 0, "issues": [], "status": "started"})
    return {k: state[k] for k in ("status", "attempt", "issues", "draft")}


if __name__ == "__main__":
    for limit in (1, 2, 3):
        result = run_review("배송 지연", "확인 중입니다.", limit)
        print(limit, result["status"], result["attempt"], result["issues"])