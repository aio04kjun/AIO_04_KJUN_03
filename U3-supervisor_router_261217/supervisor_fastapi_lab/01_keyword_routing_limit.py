# from __future__ import 
import urllib.request
from collections import Counter
from pathlib import Path
import random

SHOPPING_URL = "https://raw.githubusercontent.com/bab2min/corpus/master/sentiment/naver_shopping.txt"

def load_shopping_samples(limit: int = 15) -> list[tuple[str, str]]:
    """실제 네이버 쇼핑 리뷰 공개 데이터에서 별점과 리뷰 본문을 가져옵니다."""
    data_path = Path(__file__).parent / "data" / "naver_shopping.txt"
    data_path.parent.mkdir(parents=True, exist_ok=True)
    if not data_path.exists():
        print("네이버 쇼핑 공개 데이터를 내려받는 중입니다 (최초 1회)...")
        urllib.request.urlretrieve(SHOPPING_URL, data_path)

    samples: list[tuple[str, str]] = []
    for line in data_path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t", maxsplit=1)
        if len(parts) == 2 and len(parts[1].strip()) >= 15:
            samples.append((parts[0].strip(), parts[1].strip()))
        # if len(samples) >= limit:
        #     break
    # return samples
    return random.sample(samples, k=min(limit, len(samples)))

def keyword_route(review_text: str) -> str:
    """단순 단어 포함 여부로 담당 부서를 고르는 규칙 함수."""
    # [참여 미션] 아래 키워드 조건 순서를 바꾸거나 단어를 추가해 분류 결과가 어떻게 달라지는지 확인하세요.
    if any(word in review_text for word in ("배송", "택배", "도착", "포장")):
        return "delivery_team"
    if any(word in review_text for word in ("불량", "고장", "파손", "냄새", "실망")):
        return "quality_team"
    if any(word in review_text for word in ("환불", "반품", "교환", "취소")):
        return "cs_refund_team"
    return "general_team"

def main() -> None:
    samples = load_shopping_samples(limit=15)
    counts: Counter[str] = Counter()

    print("=== [1교시] 실제 네이버 쇼핑 리뷰 키워드 분배 결과 ===")
    for idx, (score, text) in enumerate(samples, start=1):
        team = keyword_route(text)
        counts[team] += 1
        print(f"{idx:02d}. [별점 {score}] -> {team:15s} | {text[:45]}...")

    # 혼합 의도 문장 테스트
    tricky = "배송은 하루 만에 왔는데 옷이 찢어져 있어서 환불 부탁합니다."
    print(f"\n[혼합 문장 테스트] {tricky}")
    print(f"  -> 키워드 규칙 배정: {keyword_route(tricky)} (원래는 cs_refund_team 또는 quality_team 필요)")
    print("\n부서별 집계:", dict(counts))


if __name__ == "__main__":
    main()
