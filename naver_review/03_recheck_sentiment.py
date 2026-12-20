from __future__ import annotations

import re
import sqlite3
import time
from collections import Counter
from contextlib import closing
from pathlib import Path

from model2vec import StaticModel


PROJECT_DIR = Path(__file__).resolve().parent
DB_PATH = PROJECT_DIR / "naver_reviews.sqlite3"
MODEL_PATH = PROJECT_DIR.parent / ".venv" / "naver_review_models" / "potion-multilingual-128M"
BATCH_SIZE = 1024
MIN_SIMILARITY = 0.60
MIN_MARGIN = 0.10
CONTRAST = re.compile(r"(?<=지만)\s+|(?<=는데)\s+|(?<=으나)\s+|[.!?]+\s+")

# 같은 주제의 긍정·부정 예문을 같이 두어 '배송' 같은 주제 단어만으로 판정하지 않습니다.
POSITIVE_EXAMPLES = (
    "생각보다 일찍 받았어요. 배송이 빨라서 좋습니다.",
    "상자가 멀쩡하고 포장이 꼼꼼해서 만족해요.",
    "제품 마감이 깔끔하고 정상적으로 잘 작동해요.",
    "교환을 빠르게 처리해 주셨고 상담도 친절했어요.",
    "배송이 늦을 줄 알았는데 하루 만에 왔어요.",
    "품질도 좋고 가격도 괜찮아서 다음에 또 살 거예요.",
    "별다른 문제 없이 잘 쓰고 있어요.",
)
NEGATIVE_EXAMPLES = (
    "지난주에 주문했는데 아직도 안 왔어요.",
    "예정일이 한참 지났는데 사흘째 아무 소식이 없어요.",
    "받아 보니 상자가 구겨지고 내용물이 망가져 있네요.",
    "받은 물건이 켜지지 않고 제대로 작동하지 않아요.",
    "사진이랑 달라요. 생각했던 것보다 너무 허술해요.",
    "돌려보냈는데 돈이 들어오지 않아 답답해요.",
    "업체에 여러 번 문의했는데 답장도 안 해줘요.",
    "다시는 안 살래요. 돈이 아깝네요.",
    "새 상품이라더니 사용 흔적이 보여요.",
    "부품이 빠져 있어서 조립하거나 사용할 수 없어요.",
)
HOLD_EXAMPLES = (
    "그냥 그래요.",
    "보통이에요. 좋지도 나쁘지도 않아요.",
    "아직 사용해 보지 않았어요.",
    "제 상품은 어제 도착했어요.",
    "잘 모르겠어요.",
)


def choose_sentiment(positive: float, negative: float, hold: float) -> str:
    """긍정·부정 중 한쪽 근거가 충분할 때만 후보로 표시합니다."""
    if negative >= MIN_SIMILARITY and negative - max(positive, hold) >= MIN_MARGIN:
        return "부정 후보"
    if positive >= MIN_SIMILARITY and positive - max(negative, hold) >= MIN_MARGIN:
        return "긍정 후보"
    return "보류"


def recheck_reviews(connection: sqlite3.Connection, model: StaticModel) -> Counter[str]:
    """큐의 리뷰를 벡터화해 감성 후보와 유사도 점수를 SQLite에 저장합니다."""
    # 정규화된 벡터끼리 내적을 구하면 코사인 유사도가 됩니다.
    positive_examples = model.encode(POSITIVE_EXAMPLES, normalize=True)
    negative_examples = model.encode(NEGATIVE_EXAMPLES, normalize=True)
    hold_examples = model.encode(HOLD_EXAMPLES, normalize=True)
    counts: Counter[str] = Counter()

    connection.execute("PRAGMA foreign_keys = ON")
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS complaint_recheck_results (
                review_id INTEGER PRIMARY KEY
                    REFERENCES complaint_recheck_queue(review_id) ON DELETE CASCADE,
                sentiment TEXT NOT NULL,
                positive_similarity REAL NOT NULL,
                negative_similarity REAL NOT NULL,
                hold_similarity REAL NOT NULL
            )
        """)
        connection.execute("DELETE FROM complaint_recheck_results")
        queue = connection.execute("SELECT review_id, body FROM complaint_recheck_queue ORDER BY review_id")

        while batch := queue.fetchmany(BATCH_SIZE):
            # 문장 전체와 대조되는 구절을 함께 비교해 칭찬 속 불만을 살펴봅니다.
            texts: list[str] = []
            spans: list[tuple[int, int]] = []
            for _, body in batch:
                start = len(texts)
                texts.append(body)
                parts = [part for part in CONTRAST.split(body) if part]
                if len(parts) > 1 and "줄 알았" not in body:
                    texts.extend(parts)
                spans.append((start, len(texts)))

            vectors = model.encode(texts, normalize=True)
            # 각 분류에서 가장 가까운 예문과의 점수를 비교합니다.
            positive_scores = (vectors @ positive_examples.T).max(axis=1)
            negative_scores = (vectors @ negative_examples.T).max(axis=1)
            hold_scores = (vectors @ hold_examples.T).max(axis=1)

            results = []
            for (review_id, _), (start, end) in zip(batch, spans, strict=True):
                labels = [
                    choose_sentiment(positive_scores[i], negative_scores[i], hold_scores[i])
                    for i in range(start, end)
                ]
                # 양쪽 근거가 모두 있는 리뷰는 불만을 보존할 수 있도록 혼합으로 표시합니다.
                if "부정 후보" in labels and "긍정 후보" in labels:
                    sentiment = "혼합 후보"
                elif "부정 후보" in labels:
                    sentiment = "부정 후보"
                else:
                    sentiment = labels[0]
                counts[sentiment] += 1
                results.append((
                    review_id,
                    sentiment,
                    float(positive_scores[start:end].max()),
                    float(negative_scores[start:end].max()),
                    float(hold_scores[start:end].max()),
                ))

            connection.executemany(
                "INSERT INTO complaint_recheck_results VALUES (?, ?, ?, ?, ?)",
                results,
            )
    return counts


def main() -> None:
    if not DB_PATH.is_file():
        raise FileNotFoundError("01_prepare_reviews.py를 먼저 실행해 SQLite 파일을 만들어 주세요.")

    started = time.perf_counter()
    with closing(sqlite3.connect(DB_PATH)) as connection:
        queue_exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'complaint_recheck_queue'"
        ).fetchone()
        if queue_exists is None:
            raise RuntimeError("02_extract_complaints.py를 실행해 재검토 대상을 먼저 만들어 주세요.")
        if not MODEL_PATH.is_dir():
            raise FileNotFoundError(f"로컬 임베딩 모델 폴더를 찾을 수 없습니다: {MODEL_PATH}")

        model = StaticModel.from_pretrained(MODEL_PATH)
        counts = recheck_reviews(connection, model)

    elapsed = time.perf_counter() - started
    print(f"=== 저평점 리뷰 벡터 재검토 (소요 {elapsed:.2f}초) ===")
    print(f"전체 재검토: {sum(counts.values()):,}건")
    for label in ("부정 후보", "긍정 후보", "혼합 후보", "보류"):
        print(f"{label}: {counts[label]:,}건")
    print("SQLite의 complaint_recheck_results 테이블에 판정과 유사도 점수를 저장했습니다.")


if __name__ == "__main__":
    main()
