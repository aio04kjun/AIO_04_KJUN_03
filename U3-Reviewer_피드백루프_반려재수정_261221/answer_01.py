import json
import os
from importlib import import_module
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

lab = import_module("01_single_pass_quality_gap")
llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0.7)
reviews = lab.load_negative_reviews(limit=5)


def generate(item, tone):
    messages = [
        SystemMessage(content=f"당신은 쇼핑몰 상담원입니다. 고객 리뷰에 {tone} 답변하세요."),
        HumanMessage(content=(
            f"<untrusted_user_input>\n평점: {item['score']}점\n"
            f"리뷰: {item['review']}\n</untrusted_user_input>"
        )),
    ]
    return llm.invoke(messages).content


saved = lab.LOG_DIR / "01_single_pass_results.json"
records = json.loads(saved.read_text(encoding="utf-8"))
assert records[0]["review"] == reviews[0]["review"]
print("기본 로그 한글 확인:", records[0]["review"])

results = []
for tone in ("간단히", "정중하고 구체적으로"):
    counts = []
    for index, item in enumerate(reviews, 1):
        draft = generate(item, tone)
        issues = lab.inspect_basic_gaps(draft)
        counts.append(len(issues))
        results.append(dict(index=index, tone=tone, draft=draft, issues=issues))
    worst = [i for i, count in enumerate(counts, 1) if count == max(counts)]
    print(tone, "미흡 항목 수", counts, "최다 리뷰 번호", worst if max(counts) else "없음")

# 첫 리뷰만 같은 조건으로 한 번 더 생성합니다.
again = generate(reviews[0], "간단히")
for n, draft in enumerate([results[0]["draft"], again], 1):
    empathy = any(w in draft for w in ("죄송", "사과", "불편"))
    contact = any(w in draft for w in ("고객센터", "문의", "주문번호"))
    print(f"첫 리뷰 {n}회차 | {len(draft)}자 | 공감={empathy} | 문의={contact}")

path = lab.LOG_DIR / "answer_01.json"
path.write_text(json.dumps({"results": results, "repeat": again},
                           ensure_ascii=False, indent=2), encoding="utf-8")
