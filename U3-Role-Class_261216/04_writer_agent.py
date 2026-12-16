import json
import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

load_dotenv()

# AudienceType = Literal["executive", "technical"]
AudienceType = Literal["executive", "technical", "customer"]


class ResearchBrief(BaseModel):
    topic: str
    key_findings: list[str]
    evidence_quotes: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    confidence: float = 0.8


class DraftDocument(BaseModel):
    title: str = Field(description="독자에게 알맞은 문서 제목")
    audience: AudienceType = Field(description="대상 독자 유형")
    body: str = Field(description="자연스러운 한국어 본문")
    used_findings_count: int = Field(ge=0, description="본문에 반영한 조사 항목 수")


class WriterAgent:
    """ResearchBrief만 입력으로 받아 독자별 초안을 쓰는 라이터 클래스."""

    TONE_GUIDE: dict[AudienceType, str] = {
        "executive": (
            "경영진이 30초 안에 핵심 성과와 의사결정 포인트를 잡을 수 있게 "
            "결론부터 4~5문장으로 간결하게 쓴다."
        ),
        "technical": (
            "실무 담당자가 바로 운영 계획을 짤 수 있도록 제약 조건과 "
            "추가 확인 항목(open_questions)을 빼놓지 않고 정리한다."
        ),
        "customer": (
            "고객이 체감할 수 있는 서비스 개선을 먼저 설명하고, "
            "조사 내용에 이용 방법이 있으면 따라 하기 쉽게 안내한다. "
            "내부 운영비, 예산, 비용 절감률은 본문에 포함하지 않고 "
            "친절하고 이해하기 쉬운 한국어로 쓴다."
        ),
    }

    def __init__(self, llm: ChatOpenAI) -> None:
        self.structured_llm = llm.with_structured_output(DraftDocument)

    def write(
        self,
        brief: ResearchBrief,
        audience: AudienceType = "executive",
        revision_feedback: str = "",
    ) -> DraftDocument:
        system_prompt = (
            "너는 사내 비즈니스 문서를 쓰는 전문 라이터다.\n"
            f"- 독자 맞춤 규칙: {self.TONE_GUIDE[audience]}\n"
            "- 반드시 전달된 ResearchBrief 내용만 쓰고, 없는 수치나 일정을 지어내지 마라.\n"
            "- 번역투('~를 통해', '~에 대해', '결론적으로')나 딱딱한 한자어 반복을 피하고 자연스러운 한국어로 써라."
            "너는 대상 독자에 맞춰 비즈니스 문서와 서비스 안내문을 쓰는 전문 라이터다.\n"
        )
        feedback_block = f"\n[반영할 수정 지시]\n{revision_feedback}\n" if revision_feedback else ""
        user_prompt = (
            f"대상 독자: {audience}\n"
            f"[ResearchBrief JSON]\n{brief.model_dump_json(indent=2)}"
            f"{feedback_block}"
        )
        doc: DraftDocument = self.structured_llm.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )
        return doc


def load_brief_or_sample() -> ResearchBrief:
    saved = Path(__file__).parent / "logs" / "03_research_brief.json"
    if saved.exists():
        return ResearchBrief.model_validate_json(saved.read_text(encoding="utf-8"))
    return ResearchBrief(
        topic="고객문의 자동화 파일럿 성과와 2분기 확대 점검",
        key_findings=[
            "1차 응답 대기 시간이 평균 18분에서 4분으로 단축됨",
            "자동 분류 정확도 91.4%, 복합 환불 건은 담당자 검수 필요",
            "월 운영비 120만 원으로 기존 외주 보조비보다 약 35% 절감",
        ],
        open_questions=["2분기 확대 예산 상한 미확정"],
        confidence=0.85,
    )


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY가 비어 있습니다.")

    llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0.2)
    writer = WriterAgent(llm=llm)
    brief = load_brief_or_sample()

    saved_docs: list[dict[str, object]] = []
    for audience in ("executive", "technical", "customer"):
    # for audience in ("executive", "technical"):
        draft = writer.write(brief=brief, audience=audience)
        print(f"\n=== [{audience.upper()} 초안] {draft.title} ===")
        print(draft.body)
        print(f"(반영된 조사 항목 수: {draft.used_findings_count})")
        saved_docs.append(draft.model_dump())

    logs_dir = Path(__file__).parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    out_path = logs_dir / "04_draft_documents.json"
    out_path.write_text(json.dumps(saved_docs, ensure_ascii=False, indent=2), encoding="utf-8")
    # print(f"\n초안 2종 저장 완료: {out_path}")
    print(f"\n초안 {len(saved_docs)}종 저장 완료: {out_path}")


if __name__ == "__main__":
    main()