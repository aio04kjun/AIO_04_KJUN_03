from __future__ import annotations

import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from unicodedata import normalize


DB_PATH = Path(__file__).resolve().parent / "naver_reviews.sqlite3"

# '배송'이나 '제품'만으로는 불만인지 알 수 없으므로 불만 표현을 함께 찾습니다.
CLEAR_PROBLEM = re.compile(
    r"(?:배송|택배|도착).{0,12}(?:늦|지연|누락|분실|안\s*왔|안\s*오|못\s*받)"
    r"|(?:아직도|아직).{0,8}(?:안\s*왔|안\s*오|못\s*받)"
    r"|(?:포장|박스|상자).{0,12}(?:찢|파손|깨졌|찌그러|터졌)"
    r"|(?:오배송|불량|고장|작동이?\s*안|마감.{0,6}(?:엉망|불량|아쉽))"
    r"|(?:환불|반품|교환).{0,12}(?:거부|늦|지연|신청|요청|안\s*되|안\s*해)"
    r"|(?:고객\s*센터|상담|응대).{0,12}(?:불친절|연락.{0,5}안|연결.{0,5}안)"
)
GENERAL_COMPLAINT = re.compile(
    r"별로|실망|최악|불만|불편|후회|비추|비추천|엉망|불친절|기대\s*이하|아쉬"
)

# 반대 뜻으로 자주 쓰이는 표현은 검사할 문장에서 먼저 가립니다.
REASSURING_PHRASES = re.compile(
    r"(?:늦|실망하|불편하|아쉽)지\s*않"
    r"|(?:늦을|불량일|고장\s*날)\s*줄\s*알았"
    r"|(?:불량|고장|파손|불만|불편)(?:은|는|이|가|도)?\s*(?:없|아니)"
    r"|별로\s*(?:불편|나쁘|아쉽)지\s*않"
    r"|불만족스럽지\s*않"
)


def normalize_body(body: str) -> str:
    """같은 본문을 묶을 수 있도록 문자 형태와 공백을 정리합니다."""
    return " ".join(normalize("NFKC", body).split()).casefold()


def complaint_confidence(body: str, rating: int) -> int:
    """불만 표현이 없으면 0점, 있으면 규칙에 따라 2~4점을 반환합니다."""
    text = REASSURING_PHRASES.sub(" ", body)
    if CLEAR_PROBLEM.search(text):
        score = 3
    elif GENERAL_COMPLAINT.search(text):
        score = 2
    else:
        return 0

    # 본문에 근거가 있고 별점도 낮으면 1점을 더합니다. 확률이 아닌 규칙 점수입니다.
    return score + int(rating in (1, 2))


def extract_complaints(connection: sqlite3.Connection) -> dict[str, int]:
    """전체 리뷰를 검사하고, 같은 불만 본문은 대표 리뷰 한 건으로 저장합니다."""
    counts = {
        "scanned": 0,
        "low_star": 0,
        "low_star_unmatched": 0,
        "other_matched": 0,
        "matched": 0,
        "unique": 0,
    }

    # 처리 도중 실패하면 이전 추출 결과로 되돌아갑니다.
    connection.execute("PRAGMA foreign_keys = ON")
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS complaints (
                normalized_body TEXT PRIMARY KEY,
                review_id INTEGER NOT NULL,
                rating INTEGER NOT NULL,
                body TEXT NOT NULL,
                confidence INTEGER NOT NULL,
                occurrences INTEGER NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS complaint_recheck_queue (
                review_id INTEGER PRIMARY KEY,
                body TEXT NOT NULL
            )
        """)
        connection.execute("DELETE FROM complaints")
        # 후보를 새로 만들면 이전 후보의 벡터 분류 결과도 함께 비워집니다.
        connection.execute("DELETE FROM complaint_recheck_queue")

        # 높은 별점에도 불만이 섞일 수 있어 모든 본문을 한 번씩 검사합니다.
        reviews = connection.execute("SELECT id, rating, body FROM review_sentiment ORDER BY id")
        for review_id, rating, body in reviews:
            counts["scanned"] += 1
            low_star = rating in (1, 2)
            if low_star:
                counts["low_star"] += 1

            normalized = normalize_body(body)
            confidence = complaint_confidence(normalized, rating)
            if confidence == 0:
                if low_star:
                    counts["low_star_unmatched"] += 1
                    connection.execute(
                        "INSERT INTO complaint_recheck_queue (review_id, body) VALUES (?, ?)",
                        (review_id, normalized),
                    )
                continue

            counts["matched"] += 1
            if not low_star:
                counts["other_matched"] += 1

            # 같은 본문은 횟수를 올리고, 점수가 더 높을 때만 대표 리뷰를 바꿉니다.
            connection.execute("""
                INSERT INTO complaints
                    (normalized_body, review_id, rating, body, confidence, occurrences)
                VALUES (?, ?, ?, ?, ?, 1)
                ON CONFLICT(normalized_body) DO UPDATE SET
                    occurrences = complaints.occurrences + 1,
                    review_id = CASE WHEN excluded.confidence > complaints.confidence
                        THEN excluded.review_id ELSE complaints.review_id END,
                    rating = CASE WHEN excluded.confidence > complaints.confidence
                        THEN excluded.rating ELSE complaints.rating END,
                    body = CASE WHEN excluded.confidence > complaints.confidence
                        THEN excluded.body ELSE complaints.body END,
                    confidence = MAX(complaints.confidence, excluded.confidence)
            """, (normalized, review_id, rating, body, confidence))

        counts["unique"] = connection.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]

    return counts


def main() -> None:
    if not DB_PATH.is_file():
        raise FileNotFoundError("01_prepare_reviews.py를 먼저 실행해 SQLite 파일을 만들어 주세요.")

    started = time.perf_counter()
    with closing(sqlite3.connect(DB_PATH)) as connection:
        counts = extract_complaints(connection)
    elapsed = time.perf_counter() - started

    print(f"=== 네이버 리뷰 본문 불만 후보 추출 (소요 {elapsed:.2f}초) ===")
    print(f"전체 검사: {counts['scanned']:,}건")
    print(f"저평점 리뷰: {counts['low_star']:,}건")
    print(f"저평점 중 불만 규칙 미일치(재검토 대상): {counts['low_star_unmatched']:,}건")
    print(f"저평점 이외에서 찾은 불만 후보: {counts['other_matched']:,}건")
    print(f"본문 불만 후보: {counts['matched']:,}건")
    print(f"중복으로 합친 항목: {counts['matched'] - counts['unique']:,}건")
    print(f"고유 불만 후보: {counts['unique']:,}건")
    print("SQLite의 complaints 테이블에 대표 리뷰와 반복 횟수를 저장했습니다.")


if __name__ == "__main__":
    main()
