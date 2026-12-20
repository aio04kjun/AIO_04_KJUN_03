from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Annotated, TypedDict
from unicodedata import normalize

from langgraph.graph import END, START, StateGraph

DB_PATH = Path(__file__).resolve().parent / "naver_reviews.sqlite3"
DELIVERY, QUALITY, REFUND = "배송·포장팀", "상품품질팀", "교환·환불팀"

# 각 행은 부서, 이슈 이름, 본문에서 찾을 표현입니다.
COMPLAINT_RULES = (
    (DELIVERY, "배송 지연", r"(?:배송|택배|도착).{0,10}(?:늦|지연|느리|느려|안\s*(?:왔|오))|아직도.{0,10}(?:안\s*(?:왔|오)|못\s*받)"),
    (DELIVERY, "배송 누락·오배송", r"(?:배송|택배).{0,10}(?:누락|분실)|오배송|다른\s*(?:상품|제품)이?\s*왔"),
    (DELIVERY, "포장 파손", r"(?:포장|박스|상자).{0,12}(?:찢|파손|깨졌|찌그러|망가|터졌)"),
    (QUALITY, "제품 불량·고장", r"불량|고장|작동(?:이|을)?\s*안|켜지지\s*않"),
    (QUALITY, "마감·내구성 문제", r"마감.{0,8}(?:엉망|불량|아쉽|거칠)|허술|쉽게\s*(?:깨|찢|부러)"),
    (QUALITY, "기대 이하 품질", r"품질.{0,8}(?:별로|낮|나쁘|실망)|기대\s*이하|사진(?:이랑|과)\s*다르"),
    (REFUND, "교환·환불 처리 문제", r"(?:환불|반품|교환).{0,12}(?:거부|지연|늦|안\s*(?:되|해)|어렵|오래\s*걸)"),
    (REFUND, "고객 응대 불만", r"(?:고객\s*센터|상담|응대).{0,12}(?:불친절|연락.{0,5}안|연결.{0,5}안|답.{0,5}없)"),
)
PRAISE_RULES = (
    (DELIVERY, "빠른 배송", r"(?:배송|택배).{0,8}(?:빨|빠르|빠른)|빨리\s*(?:받|왔|도착)"),
    (DELIVERY, "꼼꼼한 포장", r"(?:포장|박스).{0,10}(?:꼼꼼|깔끔|튼튼|정성)"),
    (QUALITY, "제품 품질 만족", r"(?:품질|상품|제품).{0,8}(?:좋|만족|훌륭)|(?:튼튼|견고)하"),
    (QUALITY, "깔끔한 마감·디자인", r"(?:마감|디자인).{0,10}(?:깔끔|예쁘|예뻐|훌륭)"),
    (QUALITY, "원활한 작동", r"잘\s*작동|작동(?:이|도)?\s*잘|성능.{0,8}(?:좋|만족)"),
    (REFUND, "신속한 교환·환불", r"(?:교환|환불|반품).{0,15}(?:신속|빠르|빨리|수월)"),
    (REFUND, "친절한 고객 응대", r"(?:상담|응대|직원|고객\s*센터).{0,12}(?<!불)친절"),
)

CLAUSE_BREAK = re.compile(r"(?<=지만)\s+|(?<=는데)\s+|[.!?]+")
REASSURING = re.compile(
    r"늦지\s*않|지연(?:은|이|도)?\s*없|(?:늦을|불량일)\s*줄\s*알았"
    r"|(?:불량|고장|파손|오배송)(?:은|이|가|도)?\s*(?:없|아니)"
)
NEGATED_PRAISE = re.compile(
    r"(?:빠르|좋|깔끔하|친절하|튼튼하|만족스럽)지\s*않|(?:작동|배송).{0,5}안\s*되"
)

Review = tuple[int, str, str]
IssueMatch = tuple[str, str, str, str, int, str]


def merge_issue_matches(left: list[IssueMatch], right: list[IssueMatch]) -> list[IssueMatch]:
    """두 팀 결과를 합치고, 같은 분류·부서·이슈·본문은 한 건만 남깁니다."""
    by_issue: dict[tuple[str, str, str, str], IssueMatch] = {}
    for match in (*left, *right):
        category, team, issue, normalized_body, _, _ = match
        by_issue.setdefault((category, team, issue, normalized_body), match)
    return list(by_issue.values())


class IssueState(TypedDict):
    complaints: list[Review]
    reviews: list[Review]
    # 추가: 팀별 결과의 병합과 중복 처리를 직접 만든 함수에 맡깁니다.
    matches: Annotated[list[IssueMatch], merge_issue_matches]


def find_issues(body: str, rules: tuple, ignore: re.Pattern) -> set[str]:
    """이슈마다 한 번만 기록하고, 흔한 반대 표현은 검사 전에 가립니다."""
    clauses = [ignore.sub(" ", clause) for clause in CLAUSE_BREAK.split(body)]
    return {
        issue for issue, pattern in rules
        if any(pattern.search(clause) for clause in clauses)
    }


def load_reviews(connection: sqlite3.Connection, query: str) -> list[Review]:
    return [
        (review_id, body, " ".join(normalize("NFKC", body).split()).casefold())
        for review_id, body in connection.execute(query)
    ]


def build_issue_graph():
    """부서별 노드의 결과를 matches 리듀서로 병합합니다."""
    def make_team_node(team: str):
        complaint_rules = tuple(
            (issue, re.compile(rule)) for owner, issue, rule in COMPLAINT_RULES if owner == team
        )
        praise_rules = tuple(
            (issue, re.compile(rule)) for owner, issue, rule in PRAISE_RULES if owner == team
        )

        def classify(state: IssueState) -> dict[str, list[IssueMatch]]:
            matches: list[IssueMatch] = []
            sources = (
                ("불만", state["complaints"], complaint_rules, REASSURING),
                ("칭찬", state["reviews"], praise_rules, NEGATED_PRAISE),
            )
            for category, reviews, rules, ignore in sources:
                for review_id, body, normalized in reviews:
                    for issue in find_issues(normalized, rules, ignore):
                        matches.append((category, team, issue, normalized, review_id, body))
            return {"matches": matches}

        return classify

    builder = StateGraph(IssueState)
    for node_name, team in (("delivery", DELIVERY), ("quality", QUALITY), ("refund", REFUND)):
        builder.add_node(node_name, make_team_node(team))
        builder.add_edge(START, node_name)
        builder.add_edge(node_name, END)
    return builder.compile()


def save_issues(connection: sqlite3.Connection) -> None:
    """리듀서가 병합한 결과를 SQLite에 저장하고 TOP 5를 집계합니다."""
    complaint_query = """
        SELECT review_id, body FROM complaints
        UNION ALL
        SELECT q.review_id, q.body
        FROM complaint_recheck_queue q
        JOIN complaint_recheck_results r USING (review_id)
        WHERE r.sentiment IN ('부정 후보', '혼합 후보')
    """
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        # SQLite는 메인 함수에서 읽고 쓰며, 병렬 노드는 전달받은 리뷰만 검사합니다.
        complaints = load_reviews(connection, complaint_query)
        reviews = load_reviews(connection, "SELECT id, body FROM reviews ORDER BY id")
        outcome = build_issue_graph().invoke({
            "complaints": complaints, "reviews": reviews, "matches": [],
        })
        complaint_count = len({normalized for _, _, normalized in complaints})
        connection.execute("""
            CREATE TABLE IF NOT EXISTS review_issue_matches (
                category TEXT, team TEXT, issue TEXT, normalized_body TEXT,
                review_id INTEGER, body TEXT,
                PRIMARY KEY (category, team, issue, normalized_body)
            )
        """)
        connection.execute("DELETE FROM review_issue_matches")
        connection.executemany(
            "INSERT INTO review_issue_matches VALUES (?, ?, ?, ?, ?, ?)",
            outcome["matches"],
        )
        connection.execute("""
            CREATE VIEW IF NOT EXISTS review_issue_top5 AS
            WITH counts AS (
                SELECT category, team, issue, COUNT(*) AS review_count,
                       MIN(review_id) AS example_review_id
                FROM review_issue_matches
                GROUP BY category, team, issue
            ), ranked AS (
                SELECT *, ROW_NUMBER() OVER (
                    PARTITION BY category ORDER BY review_count DESC, issue, team
                ) AS rank
                FROM counts
            )
            SELECT * FROM ranked WHERE rank <= 5
        """)
        # 같은 팀의 이슈가 여러 개여도 팀별 비율에서는 한 리뷰로 셉니다.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS complaint_team_summary (
                team TEXT PRIMARY KEY, review_count INTEGER, candidate_count INTEGER,
                percentage REAL
            )
        """)
        connection.execute("DELETE FROM complaint_team_summary")
        connection.executemany("""
            INSERT INTO complaint_team_summary
            SELECT ?, COUNT(DISTINCT normalized_body), ?,
                   COALESCE(ROUND(100.0 * COUNT(DISTINCT normalized_body) / NULLIF(?, 0), 2), 0)
            FROM review_issue_matches
            WHERE category = '불만' AND team = ?
        """, ((team, complaint_count, complaint_count, team)
              for team in (DELIVERY, QUALITY, REFUND)))


def main() -> None:
    if not DB_PATH.is_file():
        raise FileNotFoundError("01~03번을 먼저 실행해 분석용 SQLite 파일을 만들어 주세요.")

    with closing(sqlite3.connect(DB_PATH)) as connection:
        save_issues(connection)
        for category in ("칭찬", "불만"):
            print(f"=== 잠정 {category} TOP 5 ===")
            for rank, team, issue, count in connection.execute("""
                SELECT rank, team, issue, review_count
                FROM review_issue_top5 WHERE category = ? ORDER BY rank
            """, (category,)):
                print(f"{rank}. {issue} ({team}) {count:,}건")
        print("=== 고유 불만 후보 기준 부서별 비율 ===")
        for team, count, total, percent in connection.execute(
            "SELECT * FROM complaint_team_summary ORDER BY review_count DESC, team"
        ):
            print(f"{team}: {count:,}/{total:,}건 ({percent:.2f}%)")


if __name__ == "__main__":
    main()
