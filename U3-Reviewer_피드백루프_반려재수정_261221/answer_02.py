import json
from importlib import import_module

lab = import_module("02_deterministic_qa_gate")
check = lab.evaluate_draft_rules
rows = json.loads((lab.LOG_DIR / "01_single_pass_results.json").read_text(encoding="utf-8"))
for r in rows:
    draft = r["draft"]
    print(f"초안 {r['index']} | {len(draft)}자 | 70자 기준 {check(draft).score}점 | 100자 기준 {check(draft, min_chars=100).score}점")

# 공감과 후속 안내는 있지만 연락 경로는 빠진 문장입니다.
sample = ("배송이 늦어져 불편을 드려 진심으로 죄송합니다. 지금 택배사에 배송 상황을 확인하고 있습니다. "
          "확인되는 대로 예상 도착일을 다시 안내하겠습니다.")
print("비교 문장 길이", len(sample))
for minimum in (70, 100):
    result = check(sample, min_chars=minimum)
    print(minimum, "자 기준", result.score, result.passed)
assert check(sample).passed and not check(sample, min_chars=100).passed

# 기존 금칙어와 새 금칙어를 모두 시험합니다.
base = sample + " 고객센터로 문의해 주세요."
print("기존 금칙어", check(base + " 무조건 환불해 드립니다.").passed)
lab.BANNED_PATTERNS.append((r"당일\s*배송\s*확정", "확인 전 배송일 단정", 10))
result = check(base + " 당일 배송 확정입니다.")
print("새 금칙어", result.score, result.passed, result.reasons)
assert result.score == 90 and not result.passed
