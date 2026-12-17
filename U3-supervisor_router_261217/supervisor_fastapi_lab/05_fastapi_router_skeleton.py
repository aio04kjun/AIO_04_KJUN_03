from __future__ import annotations

from fastapi import APIRouter, FastAPI
from pydantic import BaseModel, Field

app = FastAPI(
    title="고객 문의 자동 분배 API (뼈대)",
    version="1.0.0",
)

dispatch_router = APIRouter(prefix="/api/v1/dispatch", tags=["Dispatch"])


class DispatchRequest(BaseModel):
    request_id: str = Field(default="REQ-100", description="요청 추적 번호")
    user_query: str = Field(min_length=2, max_length=1000, description="고객 문의 원문")


class DispatchResponse(BaseModel):
    request_id: str
    selected_team: str
    confidence: float
    routing_reason: str
    fallback_triggered: bool
    worker_response: str


@dispatch_router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@dispatch_router.post("/route", response_model=DispatchResponse)
async def route_preview(payload: DispatchRequest) -> DispatchResponse:
    # [참여 미션] 6교시 LangGraph 연동 전, 문구 길이나 특정 단어에 따라 임시 응답을 바꿔 보세요.
    return DispatchResponse(
        request_id=payload.request_id,
        selected_team="delivery_team",
        confidence=0.95,
        routing_reason="5교시 FastAPI 라우터 연결 테스트 응답",
        fallback_triggered=False,
        worker_response=f"[테스트 응답] '{payload.user_query}' 문의를 정상 접수했습니다.",
    )


app.include_router(dispatch_router)