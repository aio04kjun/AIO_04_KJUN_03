import json
import os
from importlib import import_module
from statistics import mean
from unittest.mock import Mock
from langchain_openai import ChatOpenAI

lab = import_module("07_hybrid_reviewer_pipeline")
model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
writer = ChatOpenAI(model=model, temperature=0.3)
reviewer = ChatOpenAI(model=model, temperature=0).with_structured_output(lab.DeepReview)


def summarize(rows):
    for source in ("naver_shopping", "nsmc_movie"):
        group = [r for r in rows if r["source"] == source]
        avg = mean(r["best_score"] for r in group)
        calls = sum(r["llm_review_calls"] for r in group)
        approved = sum(r["status"] == "approved" for r in group)
        escalated = sum(r["status"] == "escalated" for r in group)
        print(f"{source} {len(group)}건 | 평균 {avg:.1f}점 | 검토 {calls}회 | 승인 {approved} | 이관 {escalated}")


original = lab.LOG_DIR / "07_hybrid_pipeline_results.json"
summarize(json.loads(original.read_text(encoding="utf-8")))
samples = lab.load_mixed_negative_samples(per_source=3)
rows = [lab.run_hybrid_qa(s["source"], s["text"], writer, reviewer, max_revisions=2)
        for s in samples]
summarize(rows)
out = lab.LOG_DIR / "answer_07.json"
out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

# 규칙 위반이 두 번 반복되는 상황을 별도로 재현합니다.
bad_writer, judge = Mock(), Mock()
bad_writer.invoke.return_value.content = "무조건 환불"
blocked = lab.run_hybrid_qa("naver_shopping", "배송 지연", bad_writer, judge, max_revisions=2)
judge.invoke.assert_not_called()
assert blocked["llm_review_calls"] == 0 and blocked["status"] == "escalated"
print("모의 규칙 위반 | 작성", bad_writer.invoke.call_count, "회 | 검토", blocked["llm_review_calls"], "회 |", blocked["status"])
