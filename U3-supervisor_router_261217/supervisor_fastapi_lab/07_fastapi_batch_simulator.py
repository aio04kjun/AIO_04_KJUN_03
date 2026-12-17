from __future__ import annotations
import random
import asyncio
import importlib.util
import json
import os
import sys
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

load_dotenv(override=True)


def _load_graph_builder():
    module_path = Path(__file__).with_name("04_supervisor_4workers_graph.py")
    spec = importlib.util.spec_from_file_location("sup_graph_mod_7", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("04_supervisor_4workers_graph.py를 불러오지 못했습니다.")
    module = importlib.util.module_from_spec(spec)
    sys.modules["sup_graph_mod_7"] = module
    spec.loader.exec_module(module)
    return module.build_supervisor_graph


class DispatchItem(BaseModel):
    request_id: str
    user_query: str = Field(min_length=2, max_length=1000)


class BatchSimRequest(BaseModel):
    items: list[DispatchItem] = Field(min_length=1, max_length=20)


class DispatchResult(BaseModel):
    request_id: str
    selected_team: str
    confidence: float
    routing_reason: str
    fallback_triggered: bool
    worker_response: str


class BatchSimResponse(BaseModel):
    total_count: int
    avg_confidence: float
    fallback_count: int
    team_distribution: dict[str, int]
    results: list[DispatchResult]


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(".env 파일에 OPENAI_API_KEY가 비어 있습니다.")
    app.state.dispatch_graph = _load_graph_builder()()
    yield


app = FastAPI(title="Supervisor 일괄 분배 시뮬레이터", version="1.0.0", lifespan=lifespan)
sim_router = APIRouter(prefix="/api/v1/dispatch", tags=["Simulation"])


@sim_router.post("/simulate", response_model=BatchSimResponse)
async def simulate_batch(payload: BatchSimRequest, request: Request) -> BatchSimResponse:
    graph = request.app.state.dispatch_graph

    async def _run_one(item: DispatchItem) -> DispatchResult:
        out = await graph.ainvoke(
            {
                "request_id": item.request_id,
                "user_query": item.user_query,
                "selected_team": "",
                "confidence": 0.0,
                "routing_reason": "",
                "fallback_triggered": False,
                "worker_response": "",
            }
        )
        return DispatchResult(
            request_id=out["request_id"],
            selected_team=out["selected_team"],
            confidence=out["confidence"],
            routing_reason=out["routing_reason"],
            fallback_triggered=out["fallback_triggered"],
            worker_response=out["worker_response"],
        )

    try:
        results = await asyncio.gather(*(_run_one(item) for item in payload.items))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"일괄 시뮬레이션 오류: {exc}") from exc

    dist = dict(Counter(r.selected_team for r in results))
    avg_conf = round(sum(r.confidence for r in results) / len(results), 3)
    fb_count = sum(1 for r in results if r.fallback_triggered)

    summary = BatchSimResponse(
        total_count=len(results),
        avg_confidence=avg_conf,
        fallback_count=fb_count,
        team_distribution=dist,
        results=list(results),
    )

    logs_dir = Path(__file__).parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / "07_api_simulation_summary.json"
    log_path.write_text(
        json.dumps({"timestamp_utc": datetime.now(timezone.utc).isoformat(), **summary.model_dump()}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return summary


@sim_router.post("/simulate-shopping-sample", response_model=BatchSimResponse)
async def simulate_from_public_dataset(request: Request, limit: int = 8) -> BatchSimResponse:
    """로컬에 저장된 실제 네이버 쇼핑 리뷰 N건을 바로 읽어 시뮬레이션합니다."""
    # [참여 미션] Swagger UI에서 limit 값을 8 -> 12로 바꿔 보고 평균 확신도와 부서 분포 변화를 관찰하세요.
    data_path = Path(__file__).parent / "data" / "naver_shopping.txt"
    if not data_path.exists():
        raise HTTPException(status_code=404, detail="data/naver_shopping.txt가 없습니다. 1교시 스크립트를 먼저 실행하세요.")

    items: list[DispatchItem] = []
    for idx, line in enumerate(data_path.read_text(encoding="utf-8").splitlines(), start=1):
        parts = line.split("\t", maxsplit=1)
        if (len(parts) == 2 and parts[0].strip() in {"1", "2"} and len(parts[1].strip()) >= 15):
            items.append(DispatchItem(request_id=f"SHOP-{idx:03d}", user_query=parts[1].strip()[:300],))        # if len(parts) == 2 and len(parts[1].strip()) >= 15:
        #     items.append(DispatchItem(request_id=f"SHOP-{idx:03d}", user_query=parts[1].strip()[:300]))

        items = random.sample(items, k=min(max(limit, 1), 20, len(items)))
    return await simulate_batch(BatchSimRequest(items=items), request)


app.include_router(sim_router)