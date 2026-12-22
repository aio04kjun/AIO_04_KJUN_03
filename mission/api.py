from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Body, FastAPI, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from audit_store import init_db, list_audits, record_audit
from pii_graph import RULES, run_security_review

STATIC_INDEX = Path(__file__).resolve().parent / "static" / "index.html"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="PII Guard & Document Security API",
    version="1.0.0",
    description=(
        "규칙 기반 LangGraph로 문서 내 개인정보(PII)와 기밀 키워드를 탐지하고, "
        "자동 마스킹 후 재검증 또는 보안 격리(quarantined)를 수행하는 API입니다.\n\n"
        "`POST /inspect`에서 **Try it out** → **Examples** 선택 → **Execute**로 바로 테스트할 수 있습니다."
    ),
    lifespan=lifespan,
)


DocType = Literal["notice", "cs_reply", "log", "confidential"]


class InspectRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    doc_type: DocType = Field(
        default="cs_reply",
        description="문서 유형 (notice, cs_reply, log는 자동 마스킹 허용 / confidential은 즉시 격리)",
    )
    content: str = Field(
        min_length=1,
        max_length=2000,
        description="보안 검수할 문서 본문",
    )
    limit: int = Field(
        default=2,
        ge=1,
        le=3,
        strict=True,
        description="최초 검사를 포함한 최대 검사 횟수 (1~3)",
    )


class InspectResult(BaseModel):
    status: Literal["approved", "quarantined"] = Field(description="최종 판정 (승인 또는 보안 격리)")
    risk_level: Literal["low", "medium", "high"] = Field(description="최종 위험도")
    attempt: int = Field(description="실제 검사 횟수")
    masked_count: int = Field(description="자동 마스킹 처리된 PII 건수")
    findings: list[str] = Field(description="마지막 검사에서 발견된 미해결 보안 이슈")
    sanitized_content: str = Field(description="최종 정제(마스킹)된 문서 본문")


class AuditRecord(BaseModel):
    id: int
    created_at: str
    doc_type: str
    status: str
    risk_level: str
    attempt: int
    masked_count: int
    findings: list[str]


INSPECT_EXAMPLES = {
    "auto_masked_approved": {
        "summary": "자동 마스킹 후 승인 (200, approved, 2회)",
        "value": {
            "doc_type": "cs_reply",
            "content": "담당자 연락처는 010-1234-5678, 이메일은 support@example.com 입니다.",
            "limit": 2,
        },
    },
    "high_risk_pii_masked": {
        "summary": "주민번호·카드번호 자동 마스킹 후 승인 (200, approved, 2회)",
        "value": {
            "doc_type": "log",
            "content": "verify user rrn=900101-1234567 card=1234-5678-9012-3456",
            "limit": 2,
        },
    },
    "immediate_approved": {
        "summary": "개인정보 없음 - 즉시 승인 (200, approved, 1회)",
        "value": {
            "doc_type": "notice",
            "content": "내일 오전 2시부터 3시까지 정기 시스템 점검이 진행됩니다.",
            "limit": 2,
        },
    },
    "limit_reached_quarantined": {
        "summary": "검사 한도 도달로 격리 (200, quarantined, 1회)",
        "value": {
            "doc_type": "cs_reply",
            "content": "고객 연락처 010-9876-5432 확인 요청",
            "limit": 1,
        },
    },
    "secret_keyword_quarantined": {
        "summary": "기밀 키워드 탐지로 즉시 격리 (200, quarantined, 1회)",
        "value": {
            "doc_type": "notice",
            "content": "[대외비] 신규 API_SECRET 키 발급 내역 공유드립니다.",
            "limit": 3,
        },
    },
    "confidential_doc_quarantined": {
        "summary": "기밀 문서(confidential) 내 PII 즉시 격리 (200, quarantined, 1회)",
        "value": {
            "doc_type": "confidential",
            "content": "임원 연락처: 010-5555-7777",
            "limit": 3,
        },
    },
    "blank_content_error": {
        "summary": "공백 본문 입력 오류 (422, content 검증 실패)",
        "value": {
            "doc_type": "notice",
            "content": "   ",
            "limit": 2,
        },
    },
}


@app.get("/", include_in_schema=False)
def root():
    return FileResponse(STATIC_INDEX)


@app.get("/health", summary="서비스 상태 확인")
def health():
    return {
        "service": "pii-guard-api",
        "ok": True,
        "pii_rule_count": len(RULES["pii_patterns"]),
        "secret_keyword_count": len(RULES["secret_keywords"]),
    }


@app.get("/rules", summary="적용 중인 보안 검수 규칙 요약")
def get_rules():
    return {
        "doc_types": RULES["doc_types"],
        "auto_maskable_doc_types": RULES["auto_maskable_doc_types"],
        "pii_types": list(RULES["pii_patterns"].keys()),
        "high_risk_pii": RULES["high_risk_pii"],
        "secret_keyword_count": len(RULES["secret_keywords"]),
    }


@app.post("/inspect", summary="문서 개인정보(PII) 탐지 및 자동 마스킹 검수", response_model=InspectResult)
def inspect_document(body: Annotated[InspectRequest, Body(openapi_examples=INSPECT_EXAMPLES)]):
    result = run_security_review(body.doc_type, body.content, body.limit)
    record_audit(body.doc_type, result)
    return result


@app.get("/audits", summary="최근 보안 검수 감사 이력 조회", response_model=list[AuditRecord])
def get_audits(limit: int = Query(default=20, ge=1, le=100, description="조회할 최근 이력 개수")):
    return list_audits(limit=limit)


if __name__ == "__main__":
    import uvicorn

    print("Swagger UI: http://127.0.0.1:8000/docs", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=8000)
