from importlib import import_module
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, END, StateGraph
from langgraph.types import Command

lab = import_module("05_retry_budget_and_human_gate")
builder = StateGraph(lab.EscalationState)
builder.add_node("writer", lab.simulated_writer)
builder.add_node("reviewer", lab.simulated_reviewer)
builder.add_node("human_review", lab.human_review_node)
builder.add_edge(START, "writer")
builder.add_edge("writer", "reviewer")
builder.add_edge("human_review", END)
graph = builder.compile(checkpointer=InMemorySaver())

config = {"configurable": {"thread_id": "claim-002"}}
initial = dict(review_text="포장이 찢어지고 제품에 흠집이 났습니다.", draft="",
               revision_count=0, max_revisions=2, score=0, feedback="",
               status="started", history=[])
paused = graph.invoke(initial, config=config)
payload = paused["__interrupt__"][0].value
for key in ("score", "reason", "draft", "feedback"):
    print(key, payload[key])
assert paused["revision_count"] == 2 and payload["score"] == 72

human_edited = ("포장이 찢어지고 제품에 흠집이 생겨 속상하셨겠습니다. 불편을 드려 죄송합니다. "
                "고객센터 1:1 문의로 주문번호와 흠집 사진을 보내 주시면 확인 후 교환·반품 절차를 안내하겠습니다.")
final = graph.invoke(Command(resume=human_edited), config=config)
print("최종 상태", final["status"], "| 수정안 일치", final["draft"] == human_edited)
assert final["status"] == "human_approved" and final["draft"] == human_edited
