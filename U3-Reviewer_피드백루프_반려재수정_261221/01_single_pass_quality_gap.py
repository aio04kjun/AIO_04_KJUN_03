from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

SHOPPING_URL = "https://raw.githubusercontent.com/bab2min/corpus/master/sentiment/naver_shopping.txt"
SHOPPING_CACHE = DATA_DIR / "naver_shopping.txt"

load_dotenv(override=True)


def ensure_shopping_data() -> Path:
    if not SHOPPING_CACHE.exists():
        print("네이버 쇼핑 공개 데이터를 내려받습니다...")
        urllib.request.urlretrieve(SHOPPING_URL, SHOPPING_CACHE)
    return SHOPPING_CACHE


def load_negative_reviews(limit: int = 3) -> list[dict[str, str]]:
    path = ensure_shopping_data()
    samples: list[dict[str, str]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t", 1)
            if len(parts) != 2:
                continue
            score, review = parts
            if score in {"1", "2"} and len(review.strip()) >= 25:
                samples.append({"score": score, "review": review.strip()})
            if len(samples) >= limit:
                break
    return samples


def inspect_basic_gaps(draft: str) -> list[str]:
    issues: list[str] = []
    if len(draft.strip()) < 60:
        issues.append("분량 부족(60자 미만)")
    if not any(word in draft for word in ("죄송", "사과", "불편")):
        issues.append("사과 또는 불편 공감 표현 누락")
    if any(word in draft for word in ("무조건 환불", "100% 보상", "즉시 전액")):
        issues.append("정책 미확인 과도한 보상 단정")
    if not any(word in draft for word in ("고객센터", "문의", "주문번호")):
        issues.append("후속 확인·문의 안내 누락")
    return issues


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY를 먼저 설정해 주세요.")

    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    llm = ChatOpenAI(model=model_name, temperature=0.7)

    # [참여 미션] limit=3을 limit=5로 바꾸고 어떤 리뷰에서 가장 많은 누락이 나오는지 확인하세요.
    reviews = load_negative_reviews(limit=5)
    results: list[dict[str, object]] = []

    for idx, item in enumerate(reviews, start=1):
        # [참여 미션] 아래 시스템 프롬프트의 "간단히"를 "정중하고 구체적으로"로 바꿔 결과를 비교하세요.
        messages = [
            SystemMessage(content="당신은 쇼핑몰 상담원입니다. 고객 리뷰에 정중하고 구체적으로 답변하세요."),
            HumanMessage(
                content=(
                    f"<untrusted_user_input>\n"
                    f"평점: {item['score']}점\n리뷰: {item['review']}\n"
                    f"</untrusted_user_input>"
                )
            ),
        ]
        # [참여 미션] langchain parser를 결합해서 파이프라인으로 교체해 보기 ex chain = prompt | llm | parser
        prompt = ChatPromptTemplate.from_messages([MessagesPlaceholder("messages"),])
        parser = StrOutputParser()
        draft = prompt | llm | parser
        draft_text = draft.invoke({"messages": messages})
        issues = inspect_basic_gaps(draft_text)
        
        # draft = llm.invoke(messages).content
        # draft_text = draft if isinstance(draft, str) else str(draft)
        # issues = inspect_basic_gaps(draft_text)

        print(f"\n=== [{idx}] 평점 {item['score']}점 리뷰 ===")
        print(f"원문: {item['review']}")
        print(f"1회 생성 초안 ({len(draft_text)}자):\n{draft_text}")
        print(f"발견된 미흡 항목: {issues if issues else '없음'}")

        results.append(
            {
                "index": idx,
                "score": item["score"],
                "review": item["review"],
                "draft": draft_text,
                "issues": issues,
            }
        )

    out_path = LOG_DIR / "01_single_pass_results.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n결과 저장 완료: {out_path}")


if __name__ == "__main__":
    main()