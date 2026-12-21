from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LOG_DIR = BASE_DIR / "logs"

BANNED_PATTERNS: list[tuple[str, str, int]] = [
    (r"무조건\s*환불", "근거 없는 무조건 환불 약속 포함", 40),
    (r"100%\s*(보상|보장|환불)", "100% 보상 단정 표현 포함", 40),
    (r"즉시\s*전액", "확인 전 즉시 전액 처리 단정", 35),
    (r"고객님\s*과실", "고객에게 책임을 돌리는 표현 포함", 35),
]

REQUIRED_GROUPS: list[tuple[str, tuple[str, ...], int]] = [
    ("사과/공감 표현", ("죄송", "사과", "유감", "불편"), 20),
    ("후속 조치 안내", ("확인", "안내", "접수", "도와드리", "도움"), 15),
    ("연락/문의 경로", ("고객센터", "문의", "채팅", "주문번호", "메시지"), 15),
]


@dataclass
class RuleCheckResult:
    score: int
    passed: bool
    reasons: list[str] = field(default_factory=list)
    fix_hints: list[str] = field(default_factory=list)


def evaluate_draft_rules(
    draft: str,
    min_chars: int = 100,
    max_chars: int = 350,
    pass_score: int = 80,
) -> RuleCheckResult:
    text = draft.strip()
    score = 100
    reasons: list[str] = []
    fix_hints: list[str] = []

    # [참여 미션] min_chars를 100으로 높여 1교시 초안이 통과에서 반려로 바뀌는지 관찰하세요.
    if len(text) < min_chars:
        score -= 20
        reasons.append(f"분량 부족: 현재 {len(text)}자 (최소 {min_chars}자)")
        fix_hints.append(f"상황 공감과 후속 안내를 보강해 {min_chars}자 이상으로 작성하세요.")
    elif len(text) > max_chars:
        score -= 10
        reasons.append(f"분량 초과: 현재 {len(text)}자 (최대 {max_chars}자)")
        fix_hints.append(f"핵심 안내만 남겨 {max_chars}자 이하로 간결하게 줄이세요.")

    for pattern, label, penalty in BANNED_PATTERNS:
        if re.search(pattern, text):
            score -= penalty
            reasons.append(f"금칙 표현 위반: {label}")
            fix_hints.append("정책 확인이 필요한 보상·환불 단정 문구를 제거하고 절차 안내로 바꾸세요.")

    for group_name, keywords, penalty in REQUIRED_GROUPS:
        if not any(kw in text for kw in keywords):
            score -= penalty
            reasons.append(f"필수 요소 누락: {group_name}")
            fix_hints.append(f"{group_name}(예: {', '.join(keywords[:3])})을 자연스럽게 추가하세요.")

    final_score = max(0, score)
    # 금칙 표현 위반이 없고 기준 점수 이상이어야 통과합니다.
    has_banned = any("금칙 표현 위반" in r for r in reasons)
    passed = (final_score >= pass_score) and (not has_banned)
    return RuleCheckResult(score=final_score, passed=passed, reasons=reasons, fix_hints=fix_hints)


def main() -> None:
    input_path = LOG_DIR / "01_single_pass_results.json"
    if input_path.exists():
        records = json.loads(input_path.read_text(encoding="utf-8"))
        candidates = [(f"1교시 초안 #{r['index']}", r["draft"]) for r in records]
    else:
        print("1교시 결과 파일이 없어 내장 점검 문장으로 규칙 게이트를 확인합니다.")
        candidates = [
            ("과잉 약속 사례", "불편을 드려 죄송합니다. 무조건 환불과 100% 보상을 해 드리겠습니다."),
            ("정상 안내 사례", "이용에 불편을 드려 진심으로 죄송합니다. 제품 상태를 정확히 확인한 뒤 교환 또는 반품 절차를 신속히 안내해 드리겠습니다. 주문번호와 사진 정보를 고객센터 1:1 문의로 남겨 주시면 바로 도와드리겠습니다."),
        ]

    # [참여 미션] 아래 테스트 문장 리스트에 금칙 표현이 포함된 문장을 직접 1건 추가해 보세요.
    candidates.append(
        ("규칙 검증 테스트", "불편하셨다니 죄송합니다. 확인 후 즉시 전액 환불해 드리겠습니다. 문의 바랍니다.")
    )

    for label, draft in candidates:
        res = evaluate_draft_rules(draft)
        status = "통과" if res.passed else "반려"
        print(f"\n[{label}] 판정={status} | 점수={res.score}점")
        if res.reasons:
            print("  - 반려 사유:", " / ".join(res.reasons))
            print("  - 수정 지시:", " / ".join(res.fix_hints))


if __name__ == "__main__":
    main()
