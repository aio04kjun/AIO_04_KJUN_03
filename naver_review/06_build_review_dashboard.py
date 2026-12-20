from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass, replace
from html import escape
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
DB_PATH = PROJECT_DIR / "naver_reviews.sqlite3"
HTML_PATH = PROJECT_DIR / "06_review_dashboard.html"
PASS_SCORE = 85
MAX_REVISIONS = 3

# 고객이 겪은 문제별 개선 행동과 실행 후 확인할 지표입니다.
ACTIONS = {
    "제품 불량·고장": ("반복 불량 상품의 출고 전 작동 검사를 강화", "상품별 초기 불량률"),
    "배송 지연": ("예정일이 지난 주문을 매일 확인하고 변경 일정을 먼저 안내", "배송 예정일 초과율"),
    "교환·환불 처리 문제": ("접수 후 처리 기한을 알리고 기한이 지난 요청을 우선 배정", "기한 내 교환·환불 완료율"),
    "포장 파손": ("파손 신고가 잦은 상품의 완충재와 박스 규격을 점검", "상품별 배송 파손률"),
    "마감·내구성 문제": ("반복 불만 상품의 입고 검수에 마감 및 내구성 항목을 추가", "검수 부적합률"),
    "배송 누락·오배송": ("포장 단계에서 주문과 상품 바코드를 대조", "누락·오배송률"),
    "기대 이하 품질": ("상품 설명과 실제 상품이 다른 부분을 점검하고 수정", "설명 불일치 문의율"),
    "고객 응대 불만": ("미응답 문의를 매일 확인해 담당자에게 다시 배정", "문의 최초 응답 시간"),
}


@dataclass(frozen=True)
class Issue:
    category: str
    team: str
    name: str
    count: int
    quote: str


@dataclass(frozen=True)
class Draft:
    team: str
    issues: tuple[Issue, ...]
    actions: dict[str, tuple[str, str]]


@dataclass(frozen=True)
class Review:
    score: int
    passed: bool
    feedback: str
    fix_evidence: bool
    fix_actions: bool


def load_issues(connection: sqlite3.Connection) -> tuple[Issue, ...]:
    """집계 수치와 해당 이슈에 속한 고객 원문을 함께 조회합니다."""
    return tuple(Issue(*row) for row in connection.execute("""
        WITH evidence AS (
            SELECT category, team, issue, COUNT(*) OVER (
                PARTITION BY category, team, issue
            ) AS review_count, body, ROW_NUMBER() OVER (
                PARTITION BY category, team, issue ORDER BY review_id
            ) AS sample_rank
            FROM review_issue_matches
        )
        SELECT category, team, issue, review_count, body
        FROM evidence WHERE sample_rank = 1
        ORDER BY review_count DESC, issue
    """))


def write_team_draft(
    team: str, facts: tuple[Issue, ...], previous: Draft | None = None,
    review: Review | None = None,
) -> Draft:
    """팀별 근거를 보고서 초안으로 옮깁니다."""
    actions = {issue.name: ACTIONS[issue.name] for issue in facts
               if issue.category == "불만" and issue.name in ACTIONS}
    if previous is None or review is None:
        return Draft(team, facts, actions)
    # 검토에서 지적된 부분을 원본과 대조해 다시 작성합니다.
    return replace(
        previous,
        team=team if review.fix_evidence else previous.team,
        issues=facts if review.fix_evidence else previous.issues,
        actions=actions if review.fix_actions else previous.actions,
    )


def review_team_draft(team: str, facts: tuple[Issue, ...], draft: Draft) -> Review:
    """팀별 수치, 인용, 개선 조치와 확인 지표를 독립적으로 검사합니다."""
    problems: list[str] = []
    bad_counts = draft.team != team or tuple((i.category, i.team, i.name, i.count) for i in draft.issues) != tuple(
        (i.category, i.team, i.name, i.count) for i in facts
    )
    if bad_counts:
        problems.append("부서·이슈·건수를 SQLite 집계와 일치시키세요.")
    bad_quotes = tuple(i.quote for i in draft.issues) != tuple(i.quote for i in facts) or any(
        not i.quote.strip() for i in draft.issues
    )
    if bad_quotes:
        problems.append("각 이슈에 실제 대표 리뷰를 붙이세요.")
    missing_actions = any(
        not all(draft.actions.get(issue.name, ("", "")))
        for issue in facts if issue.category == "불만"
    )
    if missing_actions:
        problems.append("각 불만에 개선 조치와 확인 지표를 입력하세요.")

    score = max(0, 100 - 20 * len(problems))
    return Review(
        score, score >= PASS_SCORE, " ".join(problems) or "수치·원문·개선 조치 검수 통과",
        bad_counts or bad_quotes, missing_actions,
    )


def approve_team(team: str, facts: tuple[Issue, ...]) -> tuple[Draft | None, list[Review]]:
    """초안이 반려되면 다시 작성하고, 최대 3차까지만 검토합니다."""
    draft = None
    review = None
    history = []
    for _ in range(MAX_REVISIONS):
        draft = write_team_draft(team, facts, draft, review)
        review = review_team_draft(team, facts, draft)
        history.append(review)
        print(f"{team} {len(history)}차 검토 | {review.score}점 | {review.feedback}")
        if review.passed:
            return draft, history
    return None, history


CSS = """
:root{--ink:#152f32;--muted:#486365;--paper:#f2f7f5;--line:#d3e2de;
      --green:#14634d;--red:#a43b32;--white:#fff}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);
font:16px/1.6 "Malgun Gothic","Noto Sans KR",sans-serif}
header{padding:2.7rem 1.4rem;background:var(--ink);color:var(--white)}
header div,main{max-width:1100px;margin:auto}header p{margin:0;color:#c0ded7}
h1{margin:0 0 .5rem;font-size:clamp(1.9rem,6vw,3.2rem);line-height:1.2;letter-spacing:-.06em}
h2{line-height:1.3;margin:0 0 1rem}h3{margin:.1rem 0 .35rem}
main{padding:1.5rem 1.4rem 4rem}section{margin:0 0 1.5rem}
.metrics,.pair{display:grid;gap:1rem}.metrics{grid-template-columns:repeat(4,1fr)}
.pair{grid-template-columns:repeat(2,minmax(0,1fr))}
.metric,.panel{background:white;border:1px solid var(--line);border-radius:14px;padding:1.1rem}
.metric span,small,.note{color:var(--muted)}.metric strong{display:block;font-size:1.6rem}
.praise{border-top:5px solid var(--green)}.complaint{border-top:5px solid var(--red)}
ol{padding:0;margin:0;list-style:none}li{border-top:1px solid var(--line);padding:.7rem 0}
.row{display:flex;justify-content:space-between;gap:1rem}.row strong:last-child{white-space:nowrap}
.track{height:.45rem;margin:.35rem 0;background:#e0ebe7;border-radius:12px;overflow:hidden}
.track span{height:100%;display:block;background:var(--green)}.complaint .track span{background:var(--red)}
details{font-size:.9rem}summary{cursor:pointer;color:var(--green)}summary:focus-visible{outline:2px solid var(--green)}
blockquote{margin:.45rem 0;padding:.5rem .8rem;background:var(--paper);border-left:3px solid var(--line);overflow-wrap:anywhere}
.action{padding:.8rem 0;border-top:1px solid var(--line)}.action p,.verification p{margin:.25rem 0}
@media(max-width:680px){.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.pair{grid-template-columns:1fr}}
"""


def render_ranking(title: str, css_class: str, issues: list[Issue]) -> str:
    top = issues[:5]
    rows = []
    for rank, issue in enumerate(top, start=1):
        width = 100 * issue.count / top[0].count
        rows.append(f"""
          <li><div class="row"><strong>{rank}. {escape(issue.name)}</strong><strong>{issue.count:,}건</strong></div>
          <div class="track" aria-hidden="true"><span style="width:{width:.2f}%"></span></div>
          <small>{escape(issue.team)}</small>
          <details><summary>대표 리뷰</summary><blockquote>{escape(issue.quote)}</blockquote></details></li>
        """)
    return f'<section class="panel {css_class}"><h2>{title}</h2><ol>{"".join(rows)}</ol></section>'


def render_dashboard(connection: sqlite3.Connection, issues: tuple[Issue, ...]) -> str:
    teams = connection.execute("""
        SELECT team, review_count, candidate_count, percentage
        FROM complaint_team_summary ORDER BY review_count DESC, team
    """).fetchall()
    approved: list[Draft] = []
    audit = []
    for team, _, _, _ in teams:
        draft, history = approve_team(team, tuple(i for i in issues if i.team == team))
        if draft is not None:
            approved.append(draft)
        review = history[-1]
        status = "통과" if review.passed else "반려 · 보고서 제외"
        audit.append(f"<p><strong>{escape(team)}</strong> · {len(history)}차 · {review.score}점 · "
                     f"{status}<br><small>{escape(review.feedback)}</small></p>")

    all_review_count = connection.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
    issue_count = connection.execute("""
        SELECT COUNT(DISTINCT normalized_body) FROM review_issue_matches WHERE category = '불만'
    """).fetchone()[0]
    held = connection.execute("""
        SELECT COUNT(*) FROM complaint_recheck_results WHERE sentiment = '보류'
    """).fetchone()[0]
    candidate_count = teams[0][2] if teams else 0
    metrics = "".join(
        f'<div class="metric"><span>{label}</span><strong>{value:,}건</strong></div>'
        for label, value in (("전체 리뷰", all_review_count), ("고유 불만 후보", candidate_count),
                             ("이슈가 분류된 불만", issue_count), ("감성 판정 보류", held))
    )

    # 순위는 SQLite 집계 순서를 따르고, 검수에서 반려된 팀은 요약에서 제외합니다.
    allowed = {draft.team: draft for draft in approved}
    praise = [i for i in issues if i.category == "칭찬" and i.team in allowed]
    complaints = [i for i in issues if i.category == "불만" and i.team in allowed]
    actions = []
    for issue in complaints[:5]:
        action, metric = allowed[issue.team].actions[issue.name]
        actions.append(f'<div class="action"><h3>{escape(issue.name)}</h3>'
                       f'<p>{escape(action)}</p><small>확인 지표 · {escape(metric)}</small></div>')
    team_bars = "".join(
        f'<div class="row"><span>{escape(team)}</span><strong>{count:,}/{total:,}건 ({percent:.2f}%)</strong></div>'
        f'<div class="track" aria-hidden="true"><span style="width:{percent:.2f}%"></span></div>'
        for team, count, total, percent in teams
    )
    return f"""<!doctype html>
    <html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>네이버 리뷰 경영진 보고서 초안</title><style>{CSS}</style></head>
    <body><header><div><h1>고객 리뷰 경영진 보고서</h1>
    <p>잠정 초안 · 검토를 통과한 팀의 근거와 개선안</p></div></header>
    <main><section class="metrics" aria-label="분석 범위">{metrics}</section>
    <p class="note">순위는 규칙에 일치한 고유 리뷰 기준입니다. 감성 보류 리뷰는 불만 TOP 5 집계에서 제외됩니다.</p>
    <div class="pair">{render_ranking("칭찬 TOP 5", "praise", praise)}
    {render_ranking("불만 TOP 5", "complaint", complaints)}</div>
    <section class="panel"><h2>부서별 불만 비율</h2>{team_bars}
    <p class="note">분모는 고유 불만 후보 전체입니다. 한 리뷰는 여러 부서에 포함될 수 있습니다.</p></section>
    <section class="panel"><h2>우선 개선 조치</h2>{"".join(actions)}</section>
    <section class="panel verification"><h2>팀별 초안 검토</h2>{"".join(audit)}
    <small>통과 기준 {PASS_SCORE}점 · 최대 {MAX_REVISIONS}회 검토</small></section></main></body></html>
    """


def main() -> None:
    if not DB_PATH.is_file():
        raise FileNotFoundError("01~05번을 먼저 실행해 SQLite 집계 결과를 만들어 주세요.")
    with closing(sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)) as connection:
        dashboard = render_dashboard(connection, load_issues(connection))
    HTML_PATH.write_text(dashboard, encoding="utf-8")
    print(f"HTML 보고서 저장: {HTML_PATH}")


if __name__ == "__main__":
    main()
