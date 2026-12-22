from pathlib import Path
import re
from typing import Any, TypedDict

import yaml
from langgraph.graph import END, START, StateGraph

RULES_PATH = Path(__file__).resolve().parent / "rules.yaml"


def load_rules(path: Path = RULES_PATH) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


RULES = load_rules()
COMPILED_PATTERNS: dict[str, re.Pattern[str]] = {
    name: re.compile(pattern)
    for name, pattern in RULES["pii_patterns"].items()
}


class SecurityState(TypedDict):
    doc_type: str
    content: str
    limit: int
    attempt: int
    findings: list[str]
    masked_count: int
    risk_level: str
    status: str


def _mask_value(pii_type: str, match: re.Match[str]) -> str:
    if pii_type == "rrn":
        return f"{match.group(1)}-{match.group(2)}******"
    if pii_type == "phone":
        return f"{match.group(1)}-****-{match.group(3)}"
    if pii_type == "card":
        return f"****-****-****-{match.group(1)}"
    if pii_type == "email":
        return f"{match.group(1)}***@{match.group(2)}"
    return "***"


def classify(state: SecurityState) -> dict[str, Any]:
    """문서 등급과 초기 리스크 수준을 분류합니다."""
    risk = "high" if state["doc_type"] == "confidential" else "low"
    return {"risk_level": risk}


def inspect(state: SecurityState) -> dict[str, Any]:
    """규칙 기반으로 기밀 키워드 및 개인정보(PII)를 탐지하고 다음 상태를 결정합니다."""
    text = state["content"]
    findings: list[str] = []
    has_secret = False
    has_high_risk_pii = False

    for keyword in RULES["secret_keywords"]:
        if keyword in text:
            findings.append(f"secret_keyword:{keyword}")
            has_secret = True

    for pii_type, pattern in COMPILED_PATTERNS.items():
        if pattern.search(text):
            findings.append(f"pii:{pii_type}")
            if pii_type in RULES["high_risk_pii"]:
                has_high_risk_pii = True

    attempt = state["attempt"] + 1

    if has_secret or has_high_risk_pii or state["doc_type"] == "confidential":
        risk_level = "high"
    elif findings:
        risk_level = "medium"
    else:
        risk_level = "low"

    can_auto_mask = state["doc_type"] in RULES["auto_maskable_doc_types"]

    if not findings:
        status = "approved"
    elif has_secret or not can_auto_mask or attempt >= state["limit"]:
        status = "quarantined"
    else:
        status = "masking"

    return {
        "attempt": attempt,
        "findings": findings,
        "risk_level": risk_level,
        "status": status,
    }


def mask(state: SecurityState) -> dict[str, Any]:
    """탐지된 PII 패턴을 규칙에 따라 자동 마스킹합니다."""
    text = state["content"]
    masked_now = 0

    for pii_type, pattern in COMPILED_PATTERNS.items():
        text, count = pattern.subn(
            lambda m, t=pii_type: _mask_value(t, m),
            text,
        )
        masked_now += count

    return {
        "content": text,
        "masked_count": state["masked_count"] + masked_now,
    }


builder = StateGraph(SecurityState)
builder.add_node("classify", classify)
builder.add_node("inspect", inspect)
builder.add_node("mask", mask)

builder.add_edge(START, "classify")
builder.add_edge("classify", "inspect")
builder.add_conditional_edges(
    "inspect",
    lambda s: s["status"],
    {
        "approved": END,
        "masking": "mask",
        "quarantined": END,
    },
)
builder.add_edge("mask", "inspect")
graph = builder.compile()


def run_security_review(doc_type: str, content: str, limit: int = 2) -> dict[str, Any]:
    initial_state: SecurityState = {
        "doc_type": doc_type,
        "content": content,
        "limit": limit,
        "attempt": 0,
        "findings": [],
        "masked_count": 0,
        "risk_level": "low",
        "status": "started",
    }
    final_state = graph.invoke(initial_state)
    return {
        "status": final_state["status"],
        "risk_level": final_state["risk_level"],
        "attempt": final_state["attempt"],
        "masked_count": final_state["masked_count"],
        "findings": final_state["findings"],
        "sanitized_content": final_state["content"],
    }


if __name__ == "__main__":
    sample = "고객 홍길동(010-1234-5678, hong@example.com) 환불 계좌 확인 바랍니다."
    for limit in (1, 2):
        res = run_security_review("cs_reply", sample, limit)
        print(f"limit={limit}", res)
