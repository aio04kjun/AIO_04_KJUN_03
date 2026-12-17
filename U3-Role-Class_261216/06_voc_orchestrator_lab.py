import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).with_name(".env"), override=True)

SHOPPING_URL = "https://raw.githubusercontent.com/bab2min/corpus/master/sentiment/naver_shopping.txt"


def fetch_shopping_reviews(target_scores: tuple[str, ...] = ("1", "2"), limit: int = 12) -> list[str]:
    data_path = Path(__file__).parent / "data" / "naver_shopping.txt"
    data_path.parent.mkdir(parents=True, exist_ok=True)
    if not data_path.exists():
        urllib.request.urlretrieve(SHOPPING_URL, data_path)

    rows: list[str] = []
    for line in data_path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t", maxsplit=1)
        if len(parts) == 2 and parts[0].strip() in target_scores and len(parts[1].strip()) >= 18:
            rows.append(f"[별점 {parts[0].strip()}] {parts[1].strip()}")
        if len(rows) >= limit:
            break
    return rows


class VoCTask(BaseModel):
    task_id: str
    target_team: str
    reviews: list[str]
    pass_score: int = 85
    max_revisions: int = 3


class VoCBrief(BaseModel):
    top_issues: list[str] = Field(min_length=1, description="리뷰에서 반복된 핵심 불만 유형 3가지")
    sample_quotes: list[str] = Field(default_factory=list, description="대표 고객 원문 2~3개")


class VoCDraft(BaseModel):
    title: str
    body: str


class VoCReview(BaseModel):
    score: int = Field(ge=0, le=100)
    passed: bool
    feedback: str


class VoCResearcher:
    def __init__(self, llm: ChatOpenAI) -> None:
        self.llm = llm.with_structured_output(VoCBrief)

    def run(self, task: VoCTask) -> VoCBrief:
        joined = "\n".join(f"- {r}" for r in task.reviews)
        return self.llm.invoke(
            [
                SystemMessage(content="너는 쇼핑몰 VoC 리서처다. 고객 리뷰에서만 핵심 불만 3가지와 대표 인용구를 뽑아라."),
                HumanMessage(content=f"<untrusted_source_docs>\n{joined}\n</untrusted_source_docs>"),
            ]
        )


class VoCWriter:
    def __init__(self, llm: ChatOpenAI) -> None:
        self.llm = llm.with_structured_output(VoCDraft)

    def run(self, task: VoCTask, brief: VoCBrief, feedback: str = "", revision: int = 1) -> VoCDraft:
        fb_text = f"\n[리뷰어 수정 요청]\n{feedback}" if feedback else ""
        # 1차 작성에서는 일부러 조금 느슨하게 적어 반려 -> 재수정 흐름을 눈으로 확인합니다.
        extra_hint = "1차 메모이므로 간단히 2문장으로만 빠르게 적어라." if revision == 1 else "피드백을 모두 반영해 4문장 이내 자연스러운 한국어 보고서로 완성하라."
        return self.llm.invoke(
            [
                SystemMessage(
                    content=(
                        f"너는 {task.target_team}에 보낼 VoC 개선 보고서를 쓰는 라이터다. "
                        f"{extra_hint} 번역투('~를 통해', '결론적으로')는 쓰지 마라."
                    )
                ),
                HumanMessage(content=f"[리서처 분석]\n{brief.model_dump_json(indent=2)}{fb_text}"),
            ]
        )


class VoCReviewer:
    BANNED = ("를 통해", "을 통해", "결론적으로")

    def __init__(self, llm: ChatOpenAI) -> None:
        self.llm = llm.with_structured_output(VoCReview)

    def run(self, task: VoCTask, brief: VoCBrief, draft: VoCDraft) -> VoCReview:
        bad = [b for b in self.BANNED if b in draft.body]
        too_short = len(draft.body) < 100
        res: VoCReview = self.llm.invoke(
            [
                SystemMessage(
                    content=(
                        "너는 VoC 보고서 리뷰어다. 리서처가 뽑은 불만 3가지와 구체적 개선 행동이 모두 들어가야 85점 이상을 줘라."
                    )
                ),
                HumanMessage(
                    content=(
                        f"[리서처 분석]\n{brief.model_dump_json(indent=2)}\n\n"
                        f"[초안 제목] {draft.title}\n[초안 본문] {draft.body}"
                    )
                ),
            ]
        )
        penalty = 10 * len(bad) + (15 if too_short else 0)
        final_score = max(0, res.score - penalty)
        passed = res.passed and final_score >= task.pass_score and not bad and not too_short
        notes: list[str] = []
        if too_short:
            notes.append("본문이 100자 미만으로 너무 짧음(구체적 개선안 보강 필요)")
        if bad:
            notes.append(f"어색한 표현 제거({', '.join(bad)})")
        notes.append(res.feedback)
        return VoCReview(score=final_score, passed=passed, feedback=" / ".join(notes))


class VoCOrchestrator:
    def __init__(self, researcher: VoCResearcher, writer: VoCWriter, reviewer: VoCReviewer) -> None:
        self.researcher = researcher
        self.writer = writer
        self.reviewer = reviewer

    def execute(self, task: VoCTask) -> dict[str, object]:
        print(f"=== [{task.task_id}] {task.target_team} VoC 분석 파이프라인 시작 ===")
        brief = self.researcher.run(task)
        print("[1. 리서처 핵심 불만]", brief.top_issues)

        history: list[dict[str, object]] = []
        feedback = ""
        final_draft: VoCDraft | None = None
        final_review: VoCReview | None = None

        for rev in range(1, task.max_revisions + 1):
            draft = self.writer.run(task, brief, feedback=feedback, revision=rev)
            review = self.reviewer.run(task, brief, draft)
            print(f"[2. {rev}차 작성·검수] 점수={review.score} | 통과={review.passed} | 길이={len(draft.body)}자")
            print(f"    피드백: {review.feedback}")
            history.append(
                {
                    "revision": rev,
                    "title": draft.title,
                    "body": draft.body,
                    "score": review.score,
                    "passed": review.passed,
                    "feedback": review.feedback,
                }
            )
            final_draft, final_review = draft, review
            if review.passed:
                break
            feedback = review.feedback

        return {
            "task_id": task.task_id,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "target_team": task.target_team,
            "brief": brief.model_dump(),
            "revisions_used": len(history),
            "passed": final_review.passed if final_review else False,
            "final_title": final_draft.title if final_draft else "",
            "final_body": final_draft.body if final_draft else "",
            "history": history,
        }


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY가 비어 있습니다.")

    # [참여 미션 1] target_scores를 ("5",)로 바꾸면 긍정 리뷰 칭찬 포인트 분석으로 바뀝니다!
    reviews = fetch_shopping_reviews(target_scores=("1", "2"), limit=12)

    base_llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    write_llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0.2)

    orchestrator = VoCOrchestrator(
        researcher=VoCResearcher(base_llm),
        writer=VoCWriter(write_llm),
        reviewer=VoCReviewer(base_llm),
    )

    # [참여 미션 2] target_team을 "물류배송팀"이나 "상품기획팀"으로 바꿔 보고서 톤 변화를 확인해 보세요!
    task = VoCTask(
        task_id="VOC-2026-01",
        target_team="상품품질팀",
        reviews=reviews,
        pass_score=85,
        max_revisions=3,
    )
    result = orchestrator.execute(task)

    print(f"\n=== 최종 보고서 ({result['revisions_used']}차 완료, 통과={result['passed']}) ===")
    print(f"제목: {result['final_title']}\n{result['final_body']}")

    logs_dir = Path(__file__).parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / "06_voc_orchestrator_trace.json"
    log_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n실행 이력 저장: {log_path}")


if __name__ == "__main__":
    main()