from __future__ import annotations

import csv
import random
import sqlite3
from contextlib import closing
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
DB_PATH = PROJECT_DIR / "naver_reviews.sqlite3"
CSV_PATH = PROJECT_DIR / "04_held_review_sample.csv"
SAMPLES_PER_GROUP = 100


def sample_reviews(connection: sqlite3.Connection) -> list[tuple[int, str]]:
    """보류 리뷰를 다섯 점수 구간으로 나누고 각 구간에서 100건씩 뽑습니다."""
    groups: dict[str, list[int]] = {group: [] for group in "ABCDE"}
    rows = connection.execute("""
        WITH scores AS (
            SELECT review_id, positive_similarity, negative_similarity,
                   MAX(positive_similarity, negative_similarity) AS best,
                   ABS(positive_similarity - negative_similarity) AS gap
            FROM complaint_recheck_results
            WHERE sentiment = '보류'
        )
        SELECT review_id,
               CASE
                   WHEN best < 0.40 THEN 'A'
                   WHEN best < 0.60 AND positive_similarity >= negative_similarity THEN 'B'
                   WHEN best < 0.60 THEN 'C'
                   WHEN gap < 0.10 THEN 'D'
                   ELSE 'E'
               END AS review_group
        FROM scores
        ORDER BY review_id
    """)

    for review_id, group in rows:
        groups[group].append(review_id)

    # 고정 시드를 사용해 같은 DB에서 다시 실행하면 같은 표본을 고릅니다.
    randomizer = random.Random(42)
    sample = [
        (review_id, group)
        for group, ids in groups.items()
        for review_id in randomizer.sample(ids, min(SAMPLES_PER_GROUP, len(ids)))
    ]
    # 검토할 때 특정 구간이 연달아 나오지 않도록 순서를 섞습니다.
    randomizer.shuffle(sample)
    return sample


def write_sample(
    connection: sqlite3.Connection, sample: list[tuple[int, str]], csv_path: Path
) -> None:
    """검토자가 감성과 근거를 직접 적을 수 있도록 CSV로 저장합니다."""
    placeholders = ", ".join("?" for _ in sample)
    rows = connection.execute(
        f"SELECT id, rating, body FROM reviews WHERE id IN ({placeholders})",
        [review_id for review_id, _ in sample],
    )
    reviews = {review_id: (rating, body) for review_id, rating, body in rows}
    if len(reviews) != len(sample):
        raise RuntimeError("원본 리뷰와 재검토 결과가 맞지 않습니다. 02번과 03번을 다시 실행해 주세요.")

    # x 모드로 열어 이미 검토를 시작한 CSV를 덮어쓰지 않습니다.
    with csv_path.open("x", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["리뷰_ID", "본문", "감성_직접판정", "문제_유형", "판정_근거", "별점", "표본_구간"])
        for review_id, group in sample:
            rating, body = reviews[review_id]
            # 리뷰 본문이 Excel에서 수식으로 실행되지 않도록 텍스트로 표시합니다.
            if body.startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
                body = "'" + body
            writer.writerow([review_id, body, "", "", "", rating, group])


def main() -> None:
    with closing(sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)) as connection:
        sample = sample_reviews(connection)
        if not sample:
            raise RuntimeError("03번 결과에 보류 리뷰가 없습니다.")
        write_sample(connection, sample, CSV_PATH)
    print(f"검토 표본 {len(sample):,}건을 저장했습니다: {CSV_PATH}")


if __name__ == "__main__":
    main()
