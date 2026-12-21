from importlib import import_module
from typing import TypedDict, get_type_hints
from unittest.mock import Mock, patch

lab = import_module("04_langgraph_feedback_loop")
# 기본 get_type_hints는 Annotated의 부가 정보를 제거합니다.
PlainState = TypedDict("PlainState", get_type_hints(lab.LoopState))

for limit, schema in [(1, lab.LoopState), (3, lab.LoopState), (3, PlainState)]:
    writer, reviewer = Mock(), Mock()
    writer.invoke.side_effect = [
        Mock(content="배송 지연으로 불편을 드려 죄송합니다."),
        Mock(content="배송 지연으로 불편을 드려 죄송합니다. 주문번호를 고객센터로 보내 주시면 확인하겠습니다."),
    ]
    reviewer.invoke.side_effect = [
        lab.ReviewVerdict(score=70, passed=False, feedback="문의 경로 추가"),
        lab.ReviewVerdict(score=90, passed=True, feedback="통과"),
    ]
    # 그래프를 만들 때만 상태 형식을 교체하므로 원본 파일은 그대로입니다.
    with patch.object(lab, "LoopState", schema):
        graph = lab.build_feedback_graph(writer, reviewer)
        final = graph.invoke(dict(review_text="배송이 늦어요", draft="", revision_count=0,
                                  max_revisions=limit, latest_score=0, latest_feedback="",
                                  status="started", history=[]))
    count = final["revision_count"]
    print(f"한도 {limit} | {schema.__name__} | {count}회 | {final['latest_score']}점 | "
          f"{final['status']} | 이력 {len(final['history'])}개")
    assert len(final["history"]) == (1 if schema is PlainState else count * 2)
    if limit == 3:
        assert "문의 경로 추가" in writer.invoke.call_args_list[1].args[0][1].content
        assert count == 2 and final["status"] == "approved"
    else:
        assert count == 1 and final["status"] == "rejected_max_retries"
