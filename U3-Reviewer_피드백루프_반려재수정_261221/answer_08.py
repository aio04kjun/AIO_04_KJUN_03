import json
from importlib import import_module

lab = import_module("08_feedback_loop_tests_and_cli")
lab.run_mock_tests()  # 기존 4개 시나리오도 다시 실행합니다.


def writer(review, feedback, n):
    return f"[{n}차] 불편을 드려 죄송합니다. 고객센터로 주문번호를 보내 주시면 교환 절차를 확인해 안내하겠습니다."


def judge(review, draft, n):
    score = {1: 60, 2: 84, 3: 70}[n]
    return lab.JudgeOutput(score=score, passed=(score >= 80),
                           feedback="통과" if score >= 80 else "추가 보완 필요")


graph = lab.build_qa_graph(writer, judge)
for threshold in (85, 80):
    initial = lab.make_initial_state("옵션이 잘못 왔습니다.", max_attempts=3, pass_threshold=threshold)
    state = graph.invoke(initial)
    print(f"기준 {threshold}점 | {state['status']} | 시도 {state['attempt']}회 | "
          f"최고 {state['best_attempt']}차 {state['best_score']}점")
    assert state["best_attempt"] == 2 and state["best_score"] == 84
    if threshold == 80:
        assert state["status"] == "approved" and state["attempt"] == 2
    else:
        assert state["status"] == "escalated" and state["attempt"] == 3
print("[PASS] 시나리오 5 | 기준 80점에서 2차 승인")

# 저장된 실전 보고서를 읽습니다. API를 새로 호출하지 않습니다.
report = json.loads((lab.LOG_DIR / "08_capstone_report.json").read_text(encoding="utf-8"))
print("실전 기록", report["status"], "| 채택", report["best_attempt"], "차", report["best_score"], "점")
assert 1 <= report["best_attempt"] <= report["attempt"]
assert report["best_score"] >= report["latest_score"]
if report["status"] == "approved":
    assert report["latest_score"] >= report["pass_threshold"]
if report["best_attempt"] == report["attempt"]:
    assert report["best_draft"] == report["draft"] and report["best_score"] == report["latest_score"]
