# 깐깐한 리뷰어
# 파이썬 : 규칙기반 - 정확
# LLM : 의미또는 문맥을 통한 맥락파악 - 환각

# 평가 : 규칙위반이 N건 나올때마다 점수에서 10점씩 차감 간단한 공식

import json
import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

load_dotenv()

SHOPPING_URL = "https://raw.githubusercontent.com/bab2min/corpus/master/sentiment/naver_shopping.txt"

import urllib.request as ur

def load_real_low_star_reviews(limit:int = 8) -> list[str]:
    '''네이버 리뷰 공개데이터중에서 별점이 1~2인 불만 리뷰를 가져온다'''
    data_path = Path(__file__).parent / "data" / "naver_shopping.txt"     
    data_path.parent.mkdir(parents=True, exist_ok=True)
    if not data_path.exists():
        ur.urlretrieve(SHOPPING_URL,data_path)
    reviews:list[str] = []
    for line in data_path.read_text(encoding='utf-8').splitlines():
        parts = line.split('\t',maxsplit=1)
        if len(parts) != 2:
            continue
        score_str, text =  parts
        if score_str in ("1","2") and len(text) >= 20:
            reviews.append(f'[별점 {score_str}점] {text}')
        if len(reviews) >= limit:
            break
    return reviews

class LLMCheck(BaseModel):
    score:int = Field(ge=0, le=100, description='실제 리뷰 반영도와 문장 완성도(0~100)')
    hallucination : bool = Field(description='실제 리뷰에 없는 수치나 사실을 지어냈으면 True')
    feedback:str = Field(description='작성자가 바로 고칠수 있는 구체적 한 줄 피드백')

class ReviewCard(BaseModel):
    passed:bool
    final_score:int
    hallucination:bool
    rule_issues: list[str]
    feedback : str

class VoCReviewerAgent:
    '''실제 고객 리뷰 요약보고서를 규칙 + llm 검수'''    
    BANNED_WORDS = ("를 통해", "을 통해","결론적으로","시사하는 바")
    def __init__(self,llm:ChatOpenAI, pass_score: int=85, max_chars:int = 300) ->None:
        self.checker = llm.with_structured_output(LLMCheck); 
        self.pass_score = pass_score; self.max_chars = max_chars

    def _rule_check(self, draft:str)->list[str]:
        issues : list[str] = []
        if len(draft) > self.max_chars:
            issues.append(f'글자 수 초과 ({len(draft)}자 > {self.max_chars}자)')
        if len(draft) < 40:
            issues.append(f'분량 너무 짧음 ({len(draft)}자 >  40')
        found = [w for w in  self.BANNED_WORDS if w in draft]
        if found:
            issues.append(f"어색한 표현 포함: {', '.join(found)}")
        return issues
    def review(self, raw_reviews: list[str], draft: str) -> ReviewCard:
        rule_issues = self._rule_check(draft)
        joined = "\n".join(f"- {r}" for r in raw_reviews)
        llm_res: LLMCheck = self.checker.invoke(
            [
                SystemMessage(
                    content=(
                        "너는 이커머스 CX팀 리뷰어다. 실제 고객 리뷰와 요약 초안을 대조해 채점하라. "
                        "실제 리뷰에 없는 수치나 과장된 전망이 있으면 hallucination=True로 표시하라."
                    )
                ),
                HumanMessage(
                    content=(
                        f"[실제 고객 불만 리뷰]\n<untrusted_source_docs>\n{joined}\n</untrusted_source_docs>\n\n"
                        f"[검수할 보고서 초안]\n<untrusted_user_input>{draft}</untrusted_user_input>"
                    )
                ),
            ]
        )        
        final_score = max(0, llm_res.score - 10 * len(rule_issues))
        passed = final_score >= self.pass_score and not llm_res.hallucination and not rule_issues
        return ReviewCard(
            passed=passed,
            final_score=final_score,
            hallucination=llm_res.hallucination,
            rule_issues=rule_issues,
            feedback=llm_res.feedback,
        )


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY가 비어 있습니다.")

    reviews = load_real_low_star_reviews(limit=8)
    print("=== 실제 네이버 쇼핑 불만 리뷰 샘플 (상위 3건 미리보기) ===")
    for item in reviews[:3]:
        print(" ", item)

    llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    reviewer = VoCReviewerAgent(llm=llm)

    # 테스트 초안 2개: 하나는 번역투+과장, 하나는 담백한 요약
    bad_draft = (
        "결론적으로 이번 리뷰 분석을 통해 배송과 품질 불만이 확인됐으며 "
        "다음 달 반품률이 90% 급증할 예정입니다."
    )
    good_draft = (
        "별점 1~2점 고객 리뷰를 모아 보니 배송 지연, 상품 불량, 기대와 다른 마감 품질에 대한 불만이 반복됩니다. "
        "출고 전 검수 기준을 강화하고 배송 지연 시 사전 안내 문자를 보내는 개선이 시급합니다."
    )

    for name, text in (("과장+번역투 초안", bad_draft), ("담백한 초안", good_draft)):
        card = reviewer.review(reviews, text)
        print(f"\n[{name}] 통과={card.passed} | 점수={card.final_score} | 환각={card.hallucination}")
        print(f"  규칙 지적: {card.rule_issues}")
        print(f"  피드백: {card.feedback}")


if __name__ == "__main__":
    main()