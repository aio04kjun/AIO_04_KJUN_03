import asyncio
import importlib.util
import os
import sys
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field



load_dotenv()



def _load_graph_builder():
    """숫자로 시작하는 실습 1 파일(05_supervisor_router_graph.py)에서 빌더 함수를 불러옵니다."""
    module_path = Path(__file__).with_name("05_supervisor_router_graph.py")
    if not module_path.exists():
        raise FileNotFoundError(f"필수 파일이 없습니다: {module_path}")
    spec = importlib.util.spec_from_file_location("supervisor_router_mod", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("05_supervisor_router_graph.py 모듈을 불러오지 못했습니다.")
    module = importlib.util.module_from_spec(spec)
    sys.modules["supervisor_router_mod"] = module
    spec.loader.exec_module(module)
    return module.build_supervisor_router_graph


class DispatchRequest(BaseModel):
    request_id: str = Field(default="REQ-100", description="요청 추적 번호")
    user_query: str = Field(min_length=2, max_length=1000, description="사용자 문의 원문")


class DispatchResponse(BaseModel):
    request_id: str
    selected_worker: str
    confidence: float
    routing_reason: str
    fallback_triggered: bool
    worker_response: str


class BatchSimulationRequest(BaseModel):
    items: list[DispatchRequest] = Field(min_length=1, max_length=10, description="일괄 시뮬레이션할 요청 목록")


class BatchSimulationResponse(BaseModel):
    total_count: int
    worker_distribution: dict[str, int]
    results: list[DispatchResponse]


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY를 먼저 설정하세요.")
    build_graph = _load_graph_builder()
    app.state.dispatch_graph = build_graph()
    yield


app = FastAPI(
    title="Supervisor 멀티 에이전트 작업 분배 API",
    version="1.0.0",
    lifespan=lifespan,
)

dispatch_router = APIRouter(prefix="/api/v1/dispatch", tags=["Dispatch"])


@dispatch_router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@dispatch_router.post("/route", response_model=DispatchResponse)
async def route_single_task(payload: DispatchRequest, request: Request) -> DispatchResponse:
    graph = request.app.state.dispatch_graph
    try:
        out = await graph.ainvoke(
            {
                "request_id": payload.request_id,
                "user_query": payload.user_query,
                "selected_worker": "",
                "confidence": 0.0,
                "routing_reason": "",
                "fallback_triggered": False,
                "worker_response": "",
            }
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"에이전트 분배 오류: {exc}") from exc

    return DispatchResponse(
        request_id=out["request_id"],
        selected_worker=out["selected_worker"],
        confidence=out["confidence"],
        routing_reason=out["routing_reason"],
        fallback_triggered=out["fallback_triggered"],
        worker_response=out["worker_response"],
    )


@dispatch_router.post("/simulate", response_model=BatchSimulationResponse)
async def simulate_batch(payload: BatchSimulationRequest, request: Request) -> BatchSimulationResponse:
    graph = request.app.state.dispatch_graph

    async def _run_one(item: DispatchRequest) -> DispatchResponse:
        out = await graph.ainvoke(
            {
                "request_id": item.request_id,
                "user_query": item.user_query,
                "selected_worker": "",
                "confidence": 0.0,
                "routing_reason": "",
                "fallback_triggered": False,
                "worker_response": "",
            }
        )
        return DispatchResponse(
            request_id=out["request_id"],
            selected_worker=out["selected_worker"],
            confidence=out["confidence"],
            routing_reason=out["routing_reason"],
            fallback_triggered=out["fallback_triggered"],
            worker_response=out["worker_response"],
        )

    try:
        responses = await asyncio.gather(*(_run_one(item) for item in payload.items))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"일괄 시뮬레이션 오류: {exc}") from exc

    counts = Counter(r.selected_worker for r in responses)
    return BatchSimulationResponse(
        total_count=len(responses),
        worker_distribution=dict(counts),
        results=list(responses),
    )


app.include_router(dispatch_router)