# 🎬 만화로 배우는 Supervisor 라우팅 & FastAPI 작업 분배 시뮬레이터 (261217 전체 복습)

> **비전공자를 위한 읽는 법**
> 어제 수업([U3-supervisor_router_261217](..))의 **[supervisor_fastapi_lab](../supervisor_fastapi_lab)** 전체 8개 실습 파일을 **"단순 키워드 분류의 한계에서 → 문맥을 읽는 AI Supervisor와 확신도 안전장치 → FastAPI 비동기 웹 서버와 20건 동시 일괄 시뮬레이터까지 완성하는 이야기"**로 정리했습니다.

---

## 1차시. 단어만 찾으면 엉뚱한 팀으로! 키워드 규칙 분배의 함정
- 원본 파일: [01_keyword_routing_limit.py](../supervisor_fastapi_lab/01_keyword_routing_limit.py)

![1차시 4컷 웹툰](./images/comic_01.jpg)

### 🔄 코드 흐름
`네이버 쇼핑 실제 리뷰 15건 랜덤 추출` → `keyword_route(특정 단어 포함 여부 확인)` → `첫 번째 if 조건에 걸린 팀으로 배정` → `혼합 의도 문장 오분류 발견!`

### 🔍 중요 코드 & 쉬운 통역
```python
def keyword_route(review_text: str) -> str:
    if any(word in review_text for word in ("배송", "택배", "도착", "포장")):
        return "delivery_team"
    if any(word in review_text for word in ("불량", "고장", "파손", "냄새", "실망")):
        return "quality_team"
    if any(word in review_text for word in ("환불", "반품", "교환", "취소")):
        return "cs_refund_team"
    return "general_team"
```
- **쉬운 통역**: 단순 단어 찾기는 문장의 진짜 뜻은 못 읽고 **먼저 적힌 `if` 조건**만 봅니다. *"배송은 하루 만에 왔는데 옷이 찢어져 있어서 환불 부탁합니다"*도 `"배송"` 단어 때문에 환불팀이 아닌 **배송팀(`delivery_team`)**으로 잘못 배정됩니다.

### 💬 실제 실행 예시
- **혼합 문장**: `"배송은 하루 만에 왔는데 옷이 찢어져 있어서 환불 부탁합니다."`
- **키워드 규칙 배정**: `delivery_team` (실제로는 `cs_refund_team` 또는 `quality_team` 필요!)

### 💡 추천 활용처
- AI를 도입하기 전, 기존 규칙 기반(Rule-based) 시스템의 오분류 사례를 빠르게 진단할 때
- 아주 명확한 고정 코드·오류 번호만 1차 필터링할 때

---

## 2차시. 문맥을 읽고 정해진 양식으로 보고! 구조화 AI 분류기 (`RouteDecision`)
- 원본 파일: [02_structured_router.py](../supervisor_fastapi_lab/02_structured_router.py)

![2차시 4컷 웹툰](./images/comic_02.jpg)

### 🔄 코드 흐름
`고객 문의 원문(<untrusted_user_input>)` → `ChatOpenAI.with_structured_output(RouteDecision)` → `담당 부서 + 확신도(0~1) + 이유 한 줄 반환`

### 🔍 중요 코드 & 쉬운 통역
```python
class RouteDecision(BaseModel):
    next_worker: WorkerTeam = Field(description="가장 적합한 담당 부서 1곳")
    confidence: float = Field(ge=0.0, le=1.0, description="분류 확신도 (0.0~1.0)")
    reason: str = Field(description="해당 부서를 선택한 이유 한 줄 요약")

structured = llm.with_structured_output(RouteDecision)
```
- **쉬운 통역**: AI에게 자유롭게 말하게 두지 않고 **`RouteDecision` 보고서 양식**에 딱 맞춰 답하게 강제합니다. 또한 사용자 입력을 `<untrusted_user_input>` 태그로 감싸 프롬프트 공격도 막습니다.

### 💬 실제 실행 예시
- **문의**: `"배송은 하루 만에 왔는데 옷이 찢어져 있어서 환불 부탁합니다."`
- **AI 판정**: `[cs_refund_team | 확신도 0.95] 상품 파손으로 인한 환불 요청입니다.`

### 💡 추천 활용처
- 쇼핑몰 고객 문의·이메일·사내 헬프데스크 티켓 자동 분류기
- 분류 결과에 **확신도 점수**와 **판단 근거**를 함께 남겨 운영자가 검증해야 할 때

---

## 3차시. 상태 저장과 팀 이동을 한 번에! LangGraph `Command` 라우터
- 원본 파일: [03_langgraph_command_router.py](../supervisor_fastapi_lab/03_langgraph_command_router.py)

![3차시 4컷 웹툰](./images/comic_03.jpg)

### 🔄 코드 흐름
`START` → `supervisor_router(의도 분류 + Command 반환)` → `4개 팀 노드 중 1곳 자동 이동` → `담당자·처리 기한 안내 응답` → `END`

### 🔍 중요 코드 & 쉬운 통역
```python
return Command(
    goto=decision.next_worker,
    update={
        "selected_team": decision.next_worker,
        "confidence": round(decision.confidence, 3),
        "reason": decision.reason,
    },
)
```
- **쉬운 통역**: `Command`는 **한 손으로는 공유 장부(`RoutingState`)에 기록(`update`)하고, 다른 손으로는 다음 부서 레일을 전환(`goto`)**하는 만능 지휘봉입니다. 각 부서 노드(`make_worker_node`)는 담당자 이름·직급과 예상 처리 기한(예: 교환·환불팀 박지훈 주임, 2영업일 이내)까지 자동으로 붙여 접수합니다.

### 💬 실제 실행 예시
- **문의**: `"박스 열자마자 컵 손잡이가 깨져 있어서 교환하고 싶습니다."`
- **응답**: `[교환·환불팀 | 박지훈 주임] 접수 완료 -> ... ※ 예상 처리 기한: 2영업일 이내`

### 💡 추천 활용처
- 접수 → 부서 배정 → 담당자 자동 배당까지 이어지는 사내 워크플로우 자동화
- 상태 기록과 분기 조건을 한곳에서 깔끔하게 관리하고 싶을 때

---

## 4차시. 애매하면 안전하게 우회! 확신도 임계값(0.90) & 비동기 4개 AI 워커
- 원본 파일: [04_supervisor_4workers_graph.py](../supervisor_fastapi_lab/04_supervisor_4workers_graph.py)

![4차시 4컷 웹툰](./images/comic_04.jpg)

### 🔄 코드 흐름
`문의 입력` → `비동기 supervisor_router(ainvoke)` → `확신도 < 0.90이면 general_team 우회(Fallback)` → `선택된 AI 부서 워커 답변 생성` → `JSON Trace 로그 저장`

### 🔍 중요 코드 & 쉬운 통역
```python
CONFIDENCE_THRESHOLD = 0.90

fallback_triggered = decision.confidence < CONFIDENCE_THRESHOLD
target: WorkerTeam = "general_team" if fallback_triggered else decision.next_worker
```
- **쉬운 통역**: AI가 확신이 부족한데(`0.90` 미만) 억지로 전문 부서에 넘기면 오분류 사고가 납니다. 이 안전장치는 애매한 문의를 자동으로 **`general_team`(일반안내팀)**으로 우회시켜 추가 정보를 정중히 묻도록 보호합니다. 모든 노드가 `async/await` 비동기로 동작해 다음 단계 FastAPI 서버에 그대로 연결할 수 있습니다.

### 💬 실제 실행 예시
- **명확한 문의(`Q-01`)**: `"택배가 일주일째 오지 않고..."` → `delivery_team` (Fallback=False)
- **애매한 문의(`Q-03`)**: `"음 그냥 그런 것 같기도 하고 잘 모르겠네요."` → 확신도 0.90 미만 → `general_team` 안전 우회 (`Fallback=True`)

### 💡 추천 활용처
- 오분류 시 고객 불만이 커지는 CS·금융·의료 상담 자동화 안전망
- 실행 결과를 `logs/04_supervisor_graph_trace.json`처럼 감사 이력으로 남겨야 할 때

---

## 5차시. 웹 서버의 뼈대 세우기! FastAPI `APIRouter` & 입출력 계약
- 원본 파일: [05_fastapi_router_skeleton.py](../supervisor_fastapi_lab/05_fastapi_router_skeleton.py)

![5차시 4컷 웹툰](./images/comic_05.jpg)

### 🔄 코드 흐름
`FastAPI 앱 생성` → `APIRouter(/api/v1/dispatch) 분리` → `DispatchRequest/Response 입출력 규격 검증` → `/health · /route 테스트 응답 반환`

### 🔍 중요 코드 & 쉬운 통역
```python
dispatch_router = APIRouter(prefix="/api/v1/dispatch", tags=["Dispatch"])

class DispatchRequest(BaseModel):
    request_id: str = Field(default="REQ-100", description="요청 추적 번호")
    user_query: str = Field(min_length=2, max_length=1000, description="고객 문의 원문")

@dispatch_router.post("/route", response_model=DispatchResponse)
async def route_preview(payload: DispatchRequest) -> DispatchResponse: ...
```
- **쉬운 통역**: 비싼 AI를 바로 붙이기 전에 **웹 창구(API)의 뼈대와 입출력 약속**부터 세웁니다. `min_length=2, max_length=1000` 규칙으로 1글자짜리 잘못된 요청은 서버 입구에서 자동 차단하고, Swagger UI(`/docs`)에서 무료로 연결 테스트를 끝낼 수 있습니다.

### 💬 실제 실행 예시
- **요청**: `POST /api/v1/dispatch/route` (`{"request_id": "REQ-100", "user_query": "배송 언제 오나요?"}`)
- **응답**: `[테스트 응답] '배송 언제 오나요?' 문의를 정상 접수했습니다.`

### 💡 추천 활용처
- 프론트엔드(웹/앱) 팀과 백엔드(AI) 팀이 API 규격을 먼저 합의하고 병렬 개발할 때
- 서버 상태 확인(`/health`)과 버전별 API 경로(`/api/v1/...`)를 깔끔하게 관리할 때

---

## 6차시. 서버 켤 때 딱 1번 준비! `lifespan` & LangGraph 비동기 API 연동
- 원본 파일: [06_fastapi_supervisor_api.py](../supervisor_fastapi_lab/06_fastapi_supervisor_api.py)

![6차시 4컷 웹툰](./images/comic_06.jpg)

### 🔄 코드 흐름
`서버 시작(lifespan)` → `4차시 Supervisor 그래프 1회 로드 → app.state 저장` → `POST /route 요청` → `await graph.ainvoke() 실시간 AI 분배 응답`

### 🔍 중요 코드 & 쉬운 통역
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    build_graph = _load_graph_builder()
    app.state.dispatch_graph = build_graph()  # 서버 시작 시 딱 1번만 준비!
    yield

@dispatch_router.post("/route", response_model=DispatchResponse)
async def route_inquiry(payload: DispatchRequest, request: Request):
    out = await request.app.state.dispatch_graph.ainvoke({...})
```
- **쉬운 통역**: 손님이 올 때마다 AI 그래프를 새로 조립하면 서버가 느려집니다. **`lifespan`**을 쓰면 아침에 가게 문을 열 때(서버 시작) AI 엔진을 **딱 한 번만 켜서 `app.state`에 올려두고**, 들어오는 모든 웹 요청이 빠르게 재사용합니다.

### 💬 실제 실행 예시
- **요청**: `POST /api/v1/dispatch/route` (`{"request_id": "REQ-101", "user_query": "지퍼가 고장 났어요"}`)
- **응답**: `selected_team: "quality_team"`, 실제 상품품질팀 AI 담당자의 사과·검수 안내 문장 반환!

### 💡 추천 활용처
- 쇼핑몰·사내 포털·챗봇 프론트엔드에 실시간 LangGraph AI 백엔드를 연결할 때
- AI 모델·그래프·DB 커넥션을 서버 수명주기에 맞춰 효율적으로 관리할 때

---

## 7차시. 여러 건을 한꺼번에 초고속 처리! `asyncio.gather` 일괄 시뮬레이터 & 통계
- 원본 파일: [07_fastapi_batch_simulator.py](../supervisor_fastapi_lab/07_fastapi_batch_simulator.py)

![7차시 4컷 웹툰](./images/comic_07.jpg)

### 🔄 코드 흐름
`최대 20건 문의(또는 네이버 리뷰 1~2점 자동 로드)` → `asyncio.gather 동시 병렬 실행` → `부서 분포·평균 확신도·Fallback 집계` → `07_api_simulation_summary.json 저장`

### 🔍 중요 코드 & 쉬운 통역
```python
results = await asyncio.gather(*(_run_one(item) for item in payload.items))

dist = dict(Counter(r.selected_team for r in results))
avg_conf = round(sum(r.confidence for r in results) / len(results), 3)
fb_count = sum(1 for r in results if r.fallback_triggered)
```
- **쉬운 통역**: 20건을 한 건씩 차례대로 기다리면 시간이 오래 걸립니다. **`asyncio.gather`**로 20건을 **동시에 병렬 처리**한 뒤, 부서별 건수·평균 확신도·우회(Fallback) 횟수를 한눈에 보는 성적표로 요약해 JSON 로그까지 저장합니다.

### 💬 실제 실행 예시
- **요청**: `POST /api/v1/dispatch/simulate-shopping-sample?limit=8`
- **응답**: `total_count: 8`, `avg_confidence: 0.91`, `fallback_count: 1`, `team_distribution: {"quality_team": 4, "delivery_team": 2, ...}`

### 💡 추천 활용처
- 운영 배포 전 실제 고객 리뷰 수십 건을 한 번에 돌려 AI 분류 품질과 부서 부하를 점검할 때
- 일간/주간 CS 문의 대량 배치 분류 및 경영진용 통계 대시보드 생성

---

## 8차시. 테스트용 불만 리뷰 20건 공정 추출! 랜덤 샘플링 미니 데모 (`08_demo.py`)
- 원본 파일: [08_demo.py](../supervisor_fastapi_lab/08_demo.py)

![8차시 4컷 웹툰](./images/comic_08.jpg)

### 🔄 코드 흐름
`naver_shopping.txt(20만 건 로드)` → `별점 1~2점 & 15자 이상 필터링` → `random.sample(bad_reviews, 20)` → `편향 없는 테스트용 불만 리뷰 20건 출력`

### 🔍 중요 코드 & 쉬운 통역
```python
for idx, line in enumerate(total_reviews, start=1):
    parts = line.split("\t", maxsplit=1)
    if len(parts) == 2 and len(parts[1].strip()) >= 15 and parts[0] in ("1", "2"):
        bad_reviews.append(parts[1].strip())

random_bed_reviews_20 = random.sample(bad_reviews, 20)
```
- **쉬운 통역**: 20만 건 리뷰를 맨 위에서부터 자르면 비슷한 데이터만 뽑히거나, `"별로예요"` 같은 너무 짧은 글이 섞입니다. **별점 1~2점 + 15자 이상** 조건으로 실질적인 불만만 거른 뒤 **`random.sample`**로 20건을 공정하게 무작위 추출해 테스트 세트를 만드는 실습입니다.

### 💬 실제 실행 예시
- **필터 조건**: 평점 `1` 또는 `2`점 AND 길이 `15자` 이상
- **결과**: 매 실행마다 편향 없이 뽑힌 실제 고객 불만 리뷰 20건 리스트 출력!

### 💡 추천 활용처
- AI 라우터·감성 분석 모델의 품질 검증용 미니 테스트 데이터셋을 빠르게 만들 때
- 대규모 로그/리뷰 파일에서 특정 조건(불만·오류 등)만 걸러 샘플링 점검할 때

---

## 🎯 상황별 추천 치트시트 (오늘 배운 8가지, 언제 쓸까?)

| 해결하고 싶은 문제 | 추천 차시 | 핵심 이유 |
| :--- | :--- | :--- |
| 규칙 기반 분류의 한계(혼합 의도 오분류)를 검증할 때 | **1차시** · `keyword_route` | 단순 단어 매칭의 오분류 원인을 직관적으로 확인 |
| 문맥을 읽고 부서·확신도·이유를 규격대로 받을 때 | **2차시** · `RouteDecision` | `with_structured_output`으로 안정적 구조화 출력 |
| 상태 업데이트와 다음 부서 이동을 한 번에 처리할 때 | **3차시** · `Command` 라우터 | `Command(goto, update)`로 깔끔한 분기 제어 |
| 애매한 문의를 억지 배정하지 않고 안전하게 우회할 때 | **4차시** · 임계값 `0.90` & AI 워커 | `fallback_triggered` 안전망 + 4개 부서 비동기 AI |
| AI 연동 전 웹 API 규격과 테스트 창구를 먼저 만들 때 | **5차시** · `APIRouter` 뼈대 | Pydantic 입력 검증 + Swagger UI 무료 사전 테스트 |
| LangGraph 그래프를 FastAPI 실서비스에 효율 연결할 때 | **6차시** · `lifespan` API | 서버 시작 시 1회 초기화 후 `app.state` 재사용 |
| 대량 문의를 병렬 처리하고 부서별 통계를 뽑을 때 | **7차시** · `asyncio.gather` 시뮬레이터 | 동시 병렬 실행 + 평균 확신도·분포·JSON 로그 저장 |
| 20만 건 리뷰에서 테스트용 불만 샘플만 공정 추출할 때 | **8차시** · `08_demo.py` | 1~2점·15자 이상 필터 + `random.sample(20)` 추출 |
