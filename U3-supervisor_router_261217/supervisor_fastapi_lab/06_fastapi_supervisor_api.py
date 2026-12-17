from __future__ import annotations

import importlib.util
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

load_dotenv(override=True)


def _load_graph_builder():
    module_path = Path(__file__).with_name("04_supervisor_4workers_graph.py")
    if not module_path.exists():
        raise FileNotFoundError(f"필수 파일이 없습니다: {module_path}")
    spec = importlib.util.spec_from_file_location("sup_graph_mod", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("04_supervisor_4workers_graph.py를 불러오지 못했습니다.")
    module = importlib.util.module_from_spec(spec)
    sys.modules["sup_graph_mod"] = module
    spec.loader.exec_module(module)
    return module.build_supervisor_graph


class DispatchRequest(BaseModel):
    request_id: str = Field(default="REQ-101", description="요청 추적 번호")
    user_query: str = Field(min_length=2, max_length=1000, description="고객 문의 원문")


class DispatchResponse(BaseModel):
    request_id: str
    selected_team: str
    confidence: float
    routing_reason: str
    fallback_triggered: bool
    worker_response: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY가 비어 있습니다.")
    build_graph = _load_graph_builder()
    app.state.dispatch_graph = build_graph()
    yield


app = FastAPI(title="Supervisor 작업 분배 API", version="1.0.0", lifespan=lifespan)
dispatch_router = APIRouter(prefix="/api/v1/dispatch", tags=["Dispatch"])


@dispatch_router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@dispatch_router.post("/route", response_model=DispatchResponse)
async def route_inquiry(payload: DispatchRequest, request: Request) -> DispatchResponse:
    # [참여 미션] Swagger UI에서 request_id 접두사를 바꾸거나 응답 필드에 처리 시각을 추가해 보세요.
    graph = request.app.state.dispatch_graph
    try:
        out = await graph.ainvoke(
            {
                "request_id": payload.request_id,
                "user_query": payload.user_query,
                "selected_team": "",
                "confidence": 0.0,
                "routing_reason": "",
                "fallback_triggered": False,
                "worker_response": "",
            }
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"분배 처리 오류: {exc}") from exc

    return DispatchResponse(
        request_id=out["request_id"],
        selected_team=out["selected_team"],
        confidence=out["confidence"],
        routing_reason=out["routing_reason"],
        fallback_triggered=out["fallback_triggered"],
        worker_response=out["worker_response"],
    )


app.include_router(dispatch_router)