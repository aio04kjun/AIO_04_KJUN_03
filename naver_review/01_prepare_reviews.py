from __future__ import annotations

import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
DATA_PATH = PROJECT_DIR.parent / "U3-LangGraph_status_reduce261218" / "data" / "naver_shopping.txt"
DB_PATH = PROJECT_DIR / "naver_reviews.sqlite3"


def load_reviews(data_path: Path) -> Iterator[tuple[int, int, str]]:
    """파일을 한 줄씩 읽어 리뷰 ID, 별점, 본문을 넘깁니다."""
    with data_path.open(encoding="utf-8-sig") as source:
        for review_id, line in enumerate(source, start=1):
            rating, separator, body = line.partition("\t")
            rating, body = rating.strip(), body.strip()
            if not separator or rating not in ("1", "2", "3", "4", "5") or not body:
                raise ValueError(f"{review_id:,}번째 줄의 별점 또는 본문을 확인해 주세요.")

            # 본문 길이 제한을 두지 않아 '배송 늦음' 같은 짧은 리뷰도 저장합니다.
            yield review_id, int(rating), body


def save_reviews(connection: sqlite3.Connection, data_path: Path) -> None:
    """원본 리뷰를 저장하고 별점 기준 분류를 SQL 뷰로 만듭니다."""
    # 한 번에 반영하므로 읽기 도중 오류가 나면 기존 데이터로 되돌아갑니다.
    with connection:
        connection.execute("BEGIN")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY,
                rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
                body TEXT NOT NULL
            )
        """)

        # 다시 실행해도 행이 누적되지 않도록 현재 원본 파일로 갱신합니다.
        connection.execute("DELETE FROM reviews")
        connection.executemany(
            "INSERT INTO reviews (id, rating, body) VALUES (?, ?, ?)",
            load_reviews(data_path),
        )

        # 뷰는 조회할 때 CASE 규칙을 적용하므로 리뷰 원문을 별도 테이블에 복사할 필요가 없습니다.
        connection.execute("""
            CREATE VIEW IF NOT EXISTS review_sentiment AS
            SELECT id, rating, body,
                   CASE
                       WHEN rating IN (1, 2) THEN '부정 후보'
                       WHEN rating IN (4, 5) THEN '긍정 후보'
                       ELSE '보류'
                   END AS rating_sentiment
            FROM reviews
        """)


def count_reviews(connection: sqlite3.Connection) -> dict[str, int]:
    """SQL GROUP BY로 별점 기준 분류별 리뷰 수를 셉니다."""
    rows = connection.execute("""
        SELECT rating_sentiment, COUNT(*)
        FROM review_sentiment
        GROUP BY rating_sentiment
    """)
    return dict(rows)


def main() -> None:
    started = time.perf_counter()
    with closing(sqlite3.connect(DB_PATH)) as connection:
        save_reviews(connection, DATA_PATH)
        counts = count_reviews(connection)

    total = sum(counts.values())
    elapsed = time.perf_counter() - started
    print(f"=== 네이버 리뷰 별점 기준 분류 (소요 {elapsed:.2f}초) ===")
    print(f"전체 리뷰: {total:,}건")
    for label in ("부정 후보", "긍정 후보", "보류"):
        count = counts.get(label, 0)
        percent = 100 * count / total if total else 0
        print(f"{label}: {count:,}건 ({percent:.2f}%)")
    print(f"SQLite 저장 위치: {DB_PATH}")


if __name__ == "__main__":
    main()
