from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class DraftSnapshot:
    attempt: int
    score: int
    draft: str
    note: str


class BestDraftTracker:
    def __init__(self) -> None:
        self.best: DraftSnapshot | None = None
        self.all_versions: list[DraftSnapshot] = []

    def record(self, attempt: int, score: int, draft: str, note: str) -> bool:
        snap = DraftSnapshot(attempt=attempt, score=score, draft=draft, note=note)
        self.all_versions.append(snap)
        # [참여 미션] 아래 ">"를 ">="로 바꾸면 동점일 때 최신 버전을 고르도록 동작이 바뀝니다.
        if self.best is None or score > self.best.score:
            self.best = snap
            return True
        return False

    def get_final(self) -> DraftSnapshot:
        if self.best is None:
            raise ValueError("기록된 초안 버전이 없습니다.")
        return self.best


def main() -> None:
    tracker = BestDraftTracker()

    # 재수정 도중 점수가 하락하는 실제 빈발 패턴(62 -> 83 -> 74 -> 81)을 검증합니다.
    attempts = [
        (1, 62, "불편을 드려 죄송합니다. 확인 후 연락드리겠습니다.", "구체적 문제 언급 부족"),
        (2, 83, "배송 지연으로 불편을 드려 진심으로 죄송합니다. 현재 택배사 집하 상태를 확인 중이며, 주문번호를 고객센터 1:1 문의로 남겨 주시면 신속히 안내드리겠습니다.", "정중하고 정책 준수 우수"),
        (3, 74, "죄송합니다. 무조건 환불과 100% 보상을 검토하겠습니다. 고객센터로 연락 주세요.", "과도한 보상 단정으로 감점"),
        (4, 81, "배송 지연 불편을 드려 죄송합니다. 주문번호를 남겨 주시면 확인 후 처리 절차를 안내하겠습니다.", "안전하나 2차보다 공감 부족"),
    ]

    for attempt, score, draft, note in attempts:
        updated = tracker.record(attempt, score, draft, note)
        tag = "최고 점수 갱신" if updated else "기존 최고점 유지"
        print(f"[{attempt}차] 점수={score}점 | {tag} | 메모={note}")

    final = tracker.get_final()
    last = tracker.all_versions[-1]
    print("\n=== 최종 버전 비교 ===")
    print(f"마지막 버전(단순 반환): {last.attempt}차 ({last.score}점) -> {last.draft}")
    print(f"최고 스냅샷(권장 반환): {final.attempt}차 ({final.score}점) -> {final.draft}")

    out_path = LOG_DIR / "06_best_snapshot.json"
    out_path.write_text(
        json.dumps(
            {
                "selected_best": asdict(final),
                "last_version": asdict(last),
                "all_versions": [asdict(v) for v in tracker.all_versions],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n스냅샷 비교 로그 저장 완료: {out_path}")


if __name__ == "__main__":
    main()
