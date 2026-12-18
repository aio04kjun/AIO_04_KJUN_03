from __future__ import annotations

import asyncio
import os
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from typing_extensions import TypedDict

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph

load_dotenv(override=True)

TEAM_SAMPLE_SIZE = 100
TEAMS = (
    (1, "배송·포장팀", "배송 지연, 택배 분실, 포장 파손",
     ("배송", "택배", "포장", "박스", "도착", "송장")),
    (2, "상품품질팀", "제품 불량, 마감 문제, 기대 이하 품질",
     ("불량", "고장", "마감", "품질", "파손", "작동")),
    (3, "교환·환불팀", "환불, 반품, 교환, 고객 응대",
     ("환불", "반품", "교환", "취소", "고객센터")),
)


class TeamMatches(TypedDict):
    count: int
    samples: list[str]


def merge_agent_notes(left: list[dict[str, object]], right: list[dict[str, object]]) -> list[dict[str, object]]:
    by_order = {int(item["order"]): item for item in (*left, *right)}
    return sorted(by_order.values(), key=lambda x: int(x["order"]))


class CollabState(TypedDict):
    team_matches: dict[int, TeamMatches]
    agent_notes: Annotated[list[dict[str, object]], merge_agent_notes]
    final_report: str


def scan_low_star_reviews() -> tuple[int, int, dict[int, TeamMatches]]:
    data_path = Path(__file__).parent / "data" / "naver_shopping.txt"
    matches: dict[int, TeamMatches] = {
        order: {"count": 0, "samples": []} for order, _, _, _ in TEAMS
    }
    randomizer = random.Random(42)
    total = eligible = 0
    with data_path.open(encoding="utf-8") as source:
        for line in source:
            total += 1
            rating, separator, review = line.partition("\t")
            rating, review = rating.strip(), review.strip()
            if not separator or rating not in ("1", "2") or len(review) < 18:
                continue

            eligible += 1
            for order, _, _, keywords in TEAMS:
                if not any(keyword in review for keyword in keywords):
                    continue
                team = matches[order]
                team["count"] += 1
                samples = team["samples"]
                excerpt = f"[별점 {rating}] {review[:300]}"
                if len(samples) < TEAM_SAMPLE_SIZE:
                    samples.append(excerpt)
                else:
                    # 뒤에서 읽은 리뷰도 같은 확률로 표본에 들어갈 수 있습니다.
                    index = randomizer.randrange(team["count"])
                    if index < TEAM_SAMPLE_SIZE:
                        samples[index] = excerpt
    return total, eligible, matches


def build_collab_graph():
    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    llm = ChatOpenAI(model=model_name, temperature=0)

    def make_analyst(order: int, team_name: str, focus: str):
        async def _node(state: CollabState) -> dict[str, list[dict[str, object]]]:
            matched_reviews = state["team_matches"][order]["samples"]
            if not matched_reviews:
                return {"agent_notes": [{
                    "order": order,
                    "team": team_name,
                    "note": "키워드와 일치하는 리뷰가 없습니다.",
                }]}

            joined = "\n".join(f"- {review}" for review in matched_reviews)
            reply = await llm.ainvoke(
                [
                    SystemMessage(
                        content=(
                            f"너는 {team_name} 분석가다. {focus} 관점의 불만만 골라 "
                            "사실 위주로 자연스러운 한국어 2문장으로 정리하라. 없는 내용은 지어내지 마라."
                        )
                    ),
                    HumanMessage(content=f"<untrusted_source_docs>\n{joined}\n</untrusted_source_docs>"),
                ]
            )
            return {"agent_notes": [{"order": order, "team": team_name, "note": str(reply.content).strip()}]}

        return _node

    async def synthesizer_node(state: CollabState) -> dict[str, str]:
        notes_text = "\n\n".join(f"### {n['team']}\n{n['note']}" for n in state["agent_notes"])
        # [참여 미션] 종합 보고서 프롬프트에 '우선 조치 TOP 2' 항목을 추가해 결과 형식을 확장해 보세요.
        reply = await llm.ainvoke(
            [
                SystemMessage(
                    content=(
                        "너는 VoC 종합 보고서 작성 담당자다. 3개 팀의 표본 분석 메모만 근거로 "
                        "경영진이 1분 안에 읽는 핵심 요약 4~5문장을 자연스러운 한국어로 작성하라."
                        "마지막에 이번 주 우선 조치 TOP 2를 번호 목록으로 덧붙여라"
                    )
                ),
                HumanMessage(content=notes_text),
            ]
        )
        return {"final_report": f"{notes_text}\n\n### 종합 요약\n{str(reply.content).strip()}"}

    builder = StateGraph(CollabState)
    builder.add_node("synthesizer_node", synthesizer_node, defer=True)

    for order, team_name, focus, _ in TEAMS:
        node = f"analyst_{order}"
        builder.add_node(node, make_analyst(order, team_name, focus))
        builder.add_edge(START, node)
        builder.add_edge(node, "synthesizer_node")
    builder.add_edge("synthesizer_node", END)
    return builder.compile()


async def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY가 비어 있습니다.")

    started = time.perf_counter()
    total, eligible, matches = scan_low_star_reviews()
    graph = build_collab_graph()

    out = await graph.ainvoke({"team_matches": matches, "agent_notes": [], "final_report": ""})
    elapsed = time.perf_counter() - started

    scan_summary = "\n".join([
        f"- 전체 스캔 {total:,}줄 | 별점 1~2점·본문 18자 이상 {eligible:,}건",
        *(
            f"- {team_name} 키워드 일치 {matches[order]['count']:,}건 | "
            f"AI 표본 {len(matches[order]['samples']):,}건"
            for order, team_name, _, _ in TEAMS
        ),
    ])
    print(f"=== [6교시] 3개 AI 분석 노드 병렬 실행 + 종합 보고서 (소요 {elapsed:.2f}초) ===")
    print(scan_summary)
    print(out["final_report"])

    logs_dir = Path(__file__).parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    md_path = logs_dir / "06_integrated_report_02.md"
    md_body = (
        f"# 48일차 분산 협업 AI 종합 분석 보고서\n\n"
        f"- 생성 시각(UTC): {datetime.now(timezone.utc).isoformat()}\n"
        f"- 총 소요 시간: {elapsed:.2f}초\n"
        f"{scan_summary}\n\n"
        f"{out['final_report']}\n"
    )
    md_path.write_text(md_body, encoding="utf-8")
    print(f"\n마크다운 보고서 저장 완료: {md_path}")


if __name__ == "__main__":
    asyncio.run(main())
