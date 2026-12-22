from typing import Annotated, Literal

from fastapi import Body, FastAPI
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from review_graph import run_review

app = FastAPI(
    title="Day 50 Review API",
    description=(
        "POST /review에서 **Try it out**을 누르고 **Examples**에서 예제를 선택한 뒤 "
        "**Execute**를 누르세요. HTTP 200이면 응답의 status와 attempt를 확인하세요. "
        "입력값이 잘못되면 HTTP 422가 반환됩니다."
    ),
)


class Request(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    review: str = Field(min_length=1, max_length=500, description="고객 리뷰")
    draft: str = Field(min_length=1, max_length=500, description="답변 초안")
    limit: int = Field(default=2, ge=1, le=3, strict=True, description="최초 검사를 포함한 최대 검사 횟수")


class ReviewResult(BaseModel):
    status: Literal["approved", "escalated"] = Field(description="승인 또는 담당자 이관")
    attempt: int = Field(description="실제 검사 횟수")
    issues: list[str] = Field(description="마지막 검사에서 발견한 문제")
    draft: str = Field(description="마지막으로 검사한 답변")


REVIEW_EXAMPLES = {
    "revised": {
        "summary": "재작성 후 승인 (200, approved, 2회)",
        "value": {"review": "배송 지연", "draft": "확인 중입니다.", "limit": 2},
    },
    "approved": {
        "summary": "즉시 승인 (200, approved, 1회)",
        "value": {"review": "상품 파손", "draft": "죄송합니다. 고객센터로 연락해 주세요."},
    },
    "limit_reached": {
        "summary": "검사 한도 도달로 이관 (200, escalated, 1회)",
        "value": {"review": "배송 지연", "draft": "확인 중입니다.", "limit": 1},
    },
    "unsupported": {
        "summary": "미지원 주제로 이관 (200, escalated, 1회)",
        "value": {"review": "결제 오류", "draft": "죄송합니다. 고객센터로 연락해 주세요."},
    },
    "blank_draft": {
        "summary": "공백뿐인 초안 (422, draft 입력 오류)",
        "value": {"review": "배송 지연", "draft": "  ", "limit": 2},
    },
}


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/health", summary="서비스 상태 확인")
def health():
    return {"service": "day50-review", "ok": True}


@app.post("/review", summary="고객 리뷰 답변 검토", response_model=ReviewResult)
def review(body: Annotated[Request, Body(openapi_examples=REVIEW_EXAMPLES)]):
    return run_review(body.review, body.draft, body.limit)


if __name__ == "__main__":
    import uvicorn

    print("Swagger UI: http://127.0.0.1:8000/docs", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=8000)