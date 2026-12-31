# 🎬 만화로 배우는 AI 에이전트 대시보드 & 미니 Dify 편집기 완전 정복 (261230 전체 복습)

> **비전공자를 위한 읽는 법**
> 오늘 수업([U3-Agent-Dashboard_261230](..))의 **1~9교시 + 실제 호출 검증(`10_실제호출_확인`)** 전체 코드를  
> **"공연 티켓 예매 고객센터에 AI 직원들을 고용해서 → CCTV 대시보드로 감시하다가 → 마우스로 끌어다 붙이는 나만의 AI 팀 조립기(미니 Dify)까지 완성하는 이야기"**로 풀어냈습니다.

---

## 🗺️ 전체 여정 한눈에 보기

| 단계 | 교시 | 핵심 한 줄 요약 | 일상 비유 |
| :---: | :---: | :--- | :--- |
| **1부: 감시와 실행** | **1교시** | 대시보드 만들기 (가짜 예시 기록) | 고객센터 전광판 & CCTV 녹화본 |
| | **2교시** | AI 직원 1명 + 도구 2개 붙이기 | 상담원 1명 + 장부 & 계산기 |
| | **3교시** | 지휘자 + AI 직원 3명 + 실시간 중계(SSE) | 릴레이 팀워크 & 실시간 스포츠 중계 |
| | **4교시** | SQLite DB에 기록 영구 저장 & 검색 | 지워지는 칠판 → 영구 보관 금고 |
| **2부: 나만의 AI 조립기** | **5교시** | 드래그&드롭 에이전트 편집기 | 레고 블록처럼 직원 자리 배치 |
| | **6교시** | 모델·프롬프트 설정 & API 키 보안 | 직원별 지시서 + 비밀 열쇠 금고 분리 |
| | **7교시** | 화살표로 연결해 순서대로 실행하기 | 바통 터치 (앞사람 답 → 뒷사람 입력) |
| | **8교시** | 템플릿 저장 & 실행 이력 타임머신 | 레시피북 저장 & 변하지 않는 옛날 영수증 |
| | **9교시** | 똑똑한 오케스트레이터 & 없는 역할 자동 생성 | 필요한 직원에게 필요한 쪽지만 쏙! |

---

## 1교시. 서버는 켜져 있는데 왜 답변이 안 나올까? (대시보드 & 운영 이력)
- 원본 파일: [01_dashboard.py](../01_Dashboard/01_dashboard.py) · [01_dashboard.html](../01_Dashboard/01_dashboard.html)

![1교시 4컷 웹툰](./images/comic_01.jpg)

### 🏠 비전공자 눈높이 예시
카페에 커피를 주문했는데 음료가 안 나옵니다. 카페 문은 열려 있고(`FastAPI 연결됨`), 주문도 들어갔는데(`예매 조회: 완료`), 에스프레소 머신이 고장 난 상태(`취소 규정 확인: 실패`)라면 카페 문을 닫았다 열 게 아니라 **고장 난 머신만 확인**해야 하죠!  
그리고 머신을 고쳐서 커피가 완성(`완료`)되어도, **아까 고장 났던 기록(`실패`)은 CCTV처럼 아래 표에 그대로 남겨두는 것**이 운영 이력의 핵심입니다.

### 🔄 코드 흐름
`브라우저 (3초마다 GET /api/dashboard)` → `FastAPI (history를 최신순으로 뒤집어 전송)` → `화면 위(현재 상태) + 화면 아래(전체 누적 표)`

### 🔍 중요 코드 & 쉬운 통역
```python
# 01_dashboard.py
@app.get("/api/dashboard")
async def dashboard():
    """맨 위에 가장 최근 기록이 오도록 순서를 뒤집어 보낸다."""
    return {"agents": agents, "history": history[::-1]}
```
- **쉬운 통역**: 파이썬에서 `history[::-1]`은 리스트를 **거꾸로(최신 기록이 맨 위로 오게)** 뒤집는 마법 문법입니다.
- **실패 기록이 안 사라지는 이유**: 새 기록을 넣을 때 `history.append(...)`로 **계속 뒤에 덧붙이기(누적)**만 하고, 이전 실패 기록을 덮어쓰지 않기 때문입니다.
- **같은 문의끼리 묶는 열쇠**: 여러 직원이 남긴 기록이라도 `number`(예: `102`)가 같으면 한 고객의 문의로 묶어 볼 수 있습니다.

---

## 2교시. 같은 질문인데 왜 환불액이 다를까? (단일 에이전트 + 도구 2개)
- 원본 파일: [02_agent.py](../02_agent/02_agent.py)

![2교시 4컷 웹툰](./images/comic_02.jpg)

### 🏠 비전공자 눈높이 예시
AI는 말을 잘하지만, 암산 실수를 할 수 있습니다. 그래서 고객센터 AI 직원에게 **"장부(`lookup_booking`)"**와 **"계산기(`calculate_refund`)"** 두 가지 도구를 쥐여줍니다.
- `T102` (공연 3일 전): 수수료 10% 빠져서 **72,000원**
- `T101` (공연 10일 전): 7일 이상 남아서 전액 환불 **110,000원**
- `T999` (없는 번호): 아예 AI를 부르기도 전에 입구(파이썬 서버)에서 **"없는 번호입니다!"** 하고 바로 컷해 API 비용을 아낍니다.

### 🔄 코드 흐름
`질문 접수 (/api/ask)` → `번호 확인 (없으면 입구 컷)` → `AI가 도구 선택 (lookup_booking / calculate_refund)` → `파이썬이 정확히 계산` → `답변 및 이력 기록`

### 🔍 중요 코드 & 쉬운 통역
```python
# 02_agent.py
@tool
async def calculate_refund() -> str:
    """전체 티켓을 취소할 때 결제액, 수수료와 돌려받을 금액을 계산한다."""
    paid = booking["price"] * booking["qty"]
    fee = 0 if booking["days"] >= 7 else paid // 10
    info = f"결제 {paid:,}원, 수수료 {fee:,}원, 환불 {paid-fee:,}원"
    record(number, "진행 중", "환불액 계산 · " + info)
    return info
```
```python
# AI에게 도구 2개를 쥐여주고 실행 (무한 루프 방지: recursion_limit=8)
agent = create_agent(model=model, tools=[lookup_booking, calculate_refund], system_prompt=...)
result = await agent.ainvoke(
    {"messages": [{"role": "user", "content": question}]},
    config={"recursion_limit": 8},
)
```
- **쉬운 통역**: `@tool`은 "이 파이썬 함수는 AI가 필요할 때 꺼내 쓸 수 있는 도구야!"라고 이름표를 붙여주는 표시입니다. **어떤 도구를 쓸지 판단은 AI가, 정확한 돈 계산은 파이썬이** 담당합니다. `recursion_limit=8`은 AI가 도구를 무한정 계속 부르며 요금 폭탄을 맞는 것을 막는 안전장치입니다.

---

## 3교시. 예매 내역은 찾았는데 왜 답변이 안 왔을까? (서브에이전트 & 실시간 SSE)
- 원본 파일: [03_orchestration.py](../03_orchestration/03_orchestration.py)

![3교시 4컷 웹툰](./images/comic_03.jpg)

### 🏠 비전공자 눈높이 예시
2교시엔 직원 1명이 다 했지만, 3교시엔 **지휘자(오케스트레이터)** 아래에 **①예매 조회 → ②취소 규정 확인 → ③답변 작성** 3명의 전문 직원이 릴레이로 일합니다.  
만약 날짜가 빠진 티켓(`T103`)이 들어오면 ①번은 통과하지만 **②번에서 딱 멈추고(`실패`)**, ③번은 아예 시작도 안 합니다(`건너뜀`).  
게다가 브라우저를 두 창 띄워놓으면 새로고침을 안 눌러도 **스포츠 실시간 문자 중계처럼(SSE)** 양쪽 화면이 동시에 바뀝니다!

### 🔄 코드 흐름
`오케스트레이터` → `① 예매 조회(summary)` → `② 취소 규정(rule + 금액)` → `③ 답변 작성(prompt 조립)` → `changed.set()으로 SSE 실시간 푸시`

### 🔍 중요 코드 & 쉬운 통역
```python
# 03_orchestration.py
# 1) 앞선 두 직원의 결과와 계산된 금액을 모아 마지막 직원에게 넘겨주기
prompt = f"예매 내역: {summary}\n규정: {rule}\n금액: {amounts}\n질문: {question}"
result = await writer.ainvoke({"messages": [{"role": "user", "content": prompt}]})
```
```python
# 2) 새 기록이 생길 때마다 브라우저에 실시간 알림 보내기 (SSE)
def record(number, agent, status, message):
    history.append({...})
    changed.set()    # 기다리던 모든 브라우저 연결 깨우기!
    changed.clear()

@app.get("/api/events", response_class=EventSourceResponse)
async def events():
    sent = -1
    while True:
        if sent == len(history):
            await changed.wait()   # 새 기록이 올 때까지 조용히 대기
        sent = len(history)
        yield await dashboard()    # 새 기록 즉시 전송!
```
- **쉬운 통역**: 같은 OpenAI 모델을 써도 **직원(에이전트)끼리는 기억을 자동으로 공유하지 않습니다.** 그래서 오케스트레이터가 `prompt = f"..."`처럼 앞사람의 결과물을 직접 묶어서 전달해 줘야 합니다. 그리고 `SSE(Server-Sent Events)` 덕분에 1교시처럼 3초마다 물어보지 않아도, 서버에 일이 생기는 즉시 화면이 갱신됩니다.

---

## 4교시. 서버를 껐다 켜도 어제 실패한 문의를 찾을 수 있을까? (SQLite 저장 & 검색)
- 원본 파일: [04_history.py](../04_history/04_history.py)

![4교시 4컷 웹툰](./images/comic_04.jpg)

### 🏠 비전공자 눈높이 예시
3교시까지는 기록을 **칠판(파이썬 리스트 메모리)**에 적어서, 서버를 끄는(`Ctrl+C`) 순간 모든 기록이 흔적도 없이 지워졌습니다.  
4교시부터는 기록이 생길 때마다 **튼튼한 금고(`history.db` SQLite 파일)**에 한 줄씩 영구 저장합니다. 내일 서버를 다시 켜고 `"어제 예매한"`이라고 검색해도 실패한 기록과 시각이 그대로 살아있죠! 심지어 일하다 갑자기 정전(서버 강제 종료)되어 `진행 중`으로 멈춘 작업도, 다시 켜질 때 자동으로 `실패(중단)` 도장을 찍어 정리해 줍니다.

### 🔄 코드 흐름
`record() 호출` → `SQLite INSERT & commit() 즉시 저장` → `서버 재시작 시 MAX(number) 이어받기 + 끊긴 작업 자동 정리`

### 🔍 중요 코드 & 쉬운 통역
```python
# 04_history.py
# 1) 새 기록을 바로 DB 파일에 영구 저장
db.execute("""
    INSERT INTO agent_log (time, number, agent, status, message)
    VALUES (?, ?, ?, ?, ?)
""", (now, number, agent, status, message))
db.commit()  # 이 줄을 지나면 서버가 갑자기 꺼져도 기록이 안전하게 남는다!
```
```python
# 2) 서버를 다시 켰을 때, 직전에 '진행 중' 상태로 끊긴 작업 찾아서 실패 처리
unfinished = db.execute("""
    SELECT number, agent FROM agent_log
    WHERE id IN (SELECT MAX(id) FROM agent_log GROUP BY number, agent)
      AND status = '진행 중'
    ORDER BY id DESC
""").fetchall()
```
- **쉬운 통역**: `commit()`은 장부에 펜으로 꾹 눌러 적고 도장을 찍는 순간입니다. 또 `ORDER BY id DESC`를 써서 같은 1초 안에 4줄이 들어와도 **가장 마지막에 들어온 줄(`id`가 큰 줄)**이 정확히 맨 위에 표시되게 만듭니다.

---

## 5교시. 같은 카드를 두 번 끌어오면 에이전트도 두 개가 될까? (에이전트 편집기)
- 원본 파일: [05_builder.py](../05_builder/05_builder.py) · [05_builder.html](../05_builder/05_builder.html)

![5교시 4컷 웹툰](./images/comic_05.jpg)

### 🏠 비전공자 눈높이 예시
이제 코딩으로 직원을 추가하지 않고, **레고 블록(카드)**을 마우스로 끌어다 놓는 편집기(미니 Dify의 시작!)를 만듭니다.  
왼쪽 목록에서 `예매 조회` 카드를 두 번 끌어오면 이름이 똑같아 보이지만, 사실은 **주민등록번호(`id`)가 다른 쌍둥이**입니다. 그래서 두 번째 카드의 이름을 `입장 안내`로 바꾸고 위치를 옮겨도 첫 번째 카드는 전혀 영향받지 않습니다.

### 🔄 코드 흐름
`목록에서 드래그(id 없음 → 새 id 발급)` / `판 안에서 이동(id 있음 → x, y 좌표만 수정)` → `[배치 저장] PUT /api/agents` → `builder.db에 JSON 통째 저장`

### 🔍 중요 코드 & 쉬운 통역
```javascript
// 05_builder.html — 새 카드인지, 기존 카드 이동인지 구분하는 핵심 4줄
if (!agent.id) return add(agent.kind, {x, y});  // 목록에서 왔으면(id 없음) 새 카드 생성!

remember();          // 실행 취소(Undo)를 위해 이전 상태 기억
agent.x = x;         // 이미 있는 카드면 좌표(x, y)만 변경!
agent.y = y;
render();
```
```python
# 05_builder.py — 편집판 전체를 JSON 문자열 1덩어리로 저장
data = json.dumps([a.model_dump() for a in agents], ensure_ascii=False)
db.execute("INSERT OR REPLACE INTO board (id, data) VALUES (1, ?)", (data,))
```
- **쉬운 통역**: 4교시 DB는 기록을 계속 아래로 쌓았지만(`INSERT`), 5교시 편집판 DB는 최신 배치도 한 장만 덮어씌워 보관합니다(`INSERT OR REPLACE ... id = 1`). 카드마다 고유한 `id`가 있어서 이름이 같아도 컴퓨터는 절대 헷갈리지 않습니다.

---

## 6교시. 같은 이름의 에이전트 두 개에 서로 다른 일을 맡겨 보자 (모델·프롬프트 & API 키 보안)
- 원본 파일: [06_settings.py](../06_settings/06_settings.py) · [06_settings.html](../06_settings/06_settings.html)

![6교시 4컷 웹툰](./images/comic_06.jpg)

### 🏠 비전공자 눈높이 예시
똑같이 이름이 `예매 조회`인 카드 두 장에 **서로 다른 업무 지시서(프롬프트)**를 줍니다.
- 1번 카드: *"공연 이름과 티켓 수만 뽑아줘"* (`gpt-5-mini`)
- 2번 카드: *"전체 결제 금액만 뽑아줘"* (`gpt-5.4-mini`)

이때 가장 중요한 것이 **보안**입니다! 프롬프트와 모델 설정은 `settings.db` 파일에 저장해 다음에도 쓰지만, **비밀번호 같은 API 키는 절대 DB 파일에 저장하지 않고 서버 메모리(휘발성)에만 따로 보관**합니다. 그래서 서버를 껐다 켜면 설정은 남고 키는 깨끗하게 사라집니다.

### 🔄 코드 흐름
`5교시 builder.db 불러오기` → `카드별 모델·프롬프트·API 키 입력` → `[설정 저장]` → `프롬프트는 settings.db / API 키는 서버 메모리(keys 딕셔너리)에 분리 보관`

### 🔍 중요 코드 & 쉬운 통역
```python
# 06_settings.py
class Board(BaseModel):
    """카드 목록과 이번에 바꿀 키를 나눠 받는다. 키는 카드 목록에 넣지 않는다."""
    agents: list[Agent] = Field(max_length=24)
    key_for: str | None = None        # 어떤 카드(id)의 키인지 지정
    api_key: SecretStr | None = None  # 로그에 실수로 찍히지 않게 SecretStr로 보호

# DB에는 오직 agents(이름·위치·모델·프롬프트)만 저장!
data = json.dumps([agent.model_dump() for agent in board.agents], ensure_ascii=False)
# API 키는 메모리 딕셔너리에 카드 id별로 따로 보관 (서버 끄면 증발)
keys[board.key_for] = key
```
- **쉬운 통역**: 브라우저에 JSON을 돌려줄 때도 키 값은 절대 보내지 않고, **"이 `id` 카드에 키가 등록되어 있음"**이라는 여부(`list(keys)`)만 알려줍니다. 실무 웹 개발의 핵심 보안 습관입니다.

---

## 7교시. 에이전트를 선으로 연결하고 실행해 보자 (워크플로 연결 & 릴레이 실행)
- 원본 파일: [07_workflow.py](../07_workflow/07_workflow.py) · [07_workflow.html](../07_workflow/07_workflow.html)

![7교시 4컷 웹툰](./images/comic_07.jpg)

### 🏠 비전공자 눈높이 예시
이제 카드 오른쪽 `+` 버튼에서 다음 카드로 **화살표 선**을 긋고 진짜로 실행합니다!  
- 입력: `"여름밤 공연을 두 장 예매했습니다. 결제 금액은 110,000원입니다."`
- **1번 카드(예매 조회)**: *"가격은 빼고 공연명/장수만 뽑아"* → 출력: **`여름밤 공연 / 2장`**
- **2번 카드(답변 작성)**: 받은 글(`여름밤 공연 / 2장`)로 확인 문자 작성 → **`여름밤 공연 2장 예매가 확인되었습니다.`**

여기서 깜짝 퀴즈! **2번 카드는 왜 결제 금액(110,000원)을 모를까요?**  
1번 카드가 가격을 빼고 넘겼기 때문입니다. 릴레이 경주에서 앞사람이 넘겨준 바통(답변)만 뒷사람의 입력이 되기 때문이죠!

### 🔄 코드 흐름
`화살표 연결(source.next_id = target.id)` → `한 줄 연결 & 키 사전 검사` → `for문으로 카드 순서대로 OpenAI 호출` → `text = response.output_text (바통 터치!)`

### 🔍 중요 코드 & 쉬운 통역
```python
# 07_workflow.py — 앞 카드의 답변을 다음 카드의 입력으로 넘기는 핵심 루프
text = work.text.strip()  # 처음에는 사용자가 입력한 원문
for i, agent in enumerate(order, 1):
    response = await client.responses.create(
        model=agent.model,
        instructions=agent.prompt,
        input=text,       # 현재 text를 입력으로 전달
        max_output_tokens=1600,
        store=False,
    )
    # ⭐ 이 한 줄이 핵심! 이번 카드의 답변이 다음 카드의 input이 된다.
    text = response.output_text
```
- **쉬운 통역**: 화면에서 카드 위치를 왼쪽·오른쪽 바꿔 놓아도 실행 순서는 바뀌지 않습니다. 서버는 오직 **`next_id`(화살표가 가리키는 다음 카드 ID)**만 따라가며 실행하고, `text = response.output_text` 한 줄로 바통을 넘겨줍니다.

---

## 8교시. 템플릿을 고치면 지난번 답변도 바뀔까? (템플릿 저장 & 실행 이력 타임머신)
- 원본 파일: [08_templates.py](../08_templates/08_templates.py)

![8교시 4컷 웹툰](./images/comic_08.jpg)

### 🏠 비전공자 눈높이 예시
7교시에서 가격을 뺐던 버전을 **`예매 문자 기본형`** 템플릿으로, 가격까지 넣도록 고친 버전을 **`예매 문자 금액 포함`** 템플릿으로 저장합니다.  
요리 **레시피북(`templates` 표)**을 나중에 고쳐도, 어제 손님에게 발행했던 **영수증(`runs` 표)**의 내용은 바뀌지 않습니다! 실행하는 순간의 카드 설정과 프롬프트를 통째로 복사해 `runs`에 박제해 두기 때문입니다. 언제든 과거 기록을 열고 **`[이 설정으로 편집]`**을 누르면 타임머신처럼 그날의 세팅으로 돌아갈 수 있습니다.

### 🔄 코드 흐름
`[템플릿 저장] → templates 표에 이름별 저장` / `[▶ 실행] → runs 표에 당시 카드·프롬프트 스냅샷 + 단계별 입출력 저장` → `[실행 이력]에서 검색 및 복원`

### 🔍 중요 코드 & 쉬운 통역
```python
# 08_templates.py
# 1) 템플릿 저장 (같은 이름이 이미 있으면 409 오류로 덮어쓸지 확인)
if overwrite:
    db.execute("INSERT OR REPLACE INTO templates (name, data) VALUES (?, ?)", (item.name, data))
else:
    db.execute("INSERT INTO templates (name, data) VALUES (?, ?)", (item.name, data))

# 2) 실행을 시작할 때, 그 시점의 카드 설정(agents)을 runs 표에 통째로 복사(스냅샷)
db.execute("""
    INSERT INTO runs (name, status, question, agents, steps)
    VALUES (?, '진행 중', ?, ?, '[]')
""", (work.name, work.text, agents_json))
```
- **쉬운 통역**: **템플릿(`templates`)**과 **실행 이력(`runs`)**을 DB 안에서 두 개의 다른 서랍(테이블)에 분리해 저장했기 때문에, 템플릿을 아무리 고치거나 덮어써도 과거 실행 기록의 프롬프트와 답변은 절대 변하지 않습니다.

---

## 9교시 (+ 실제호출 검증). 한 번 입력한 예매 내역을 세 카드가 어떻게 나눠 받을까? (오케스트레이터 & 역할 자동 생성)
- 원본 파일: [09_orchestration.py](../09_orchestration/09_orchestration.py) · [10_실제호출_확인/실행결과.md](../10_실제호출_확인/실행결과.md)

![9교시 4컷 웹툰](./images/comic_09.jpg)

### 🏠 비전공자 눈높이 예시
8교시까지는 일렬로 줄 서서 앞사람 답을 넘겼지만, 9교시는 **진짜 팀장님(오케스트레이터)**이 등장합니다!  
고객이 한 칸에 예매·결제·공연·주차 정보를 몽땅 적어 보내면:
1. **필요한 직원만 호출**: *"결제 금액만 알려줘"*라고 물으면 `결제 내역` 카드만 깨우고, 다른 카드는 대기시킵니다.
2. **필요한 쪽지만 정확히 전달**: 결제 담당에게는 `84,000원`만, 공연 담당에게는 `6월 15일 · 오후 7시 · 달빛홀`만 쪼개서 보냅니다. (불필요한 정보나 주차비가 섞이지 않음!)
3. **없는 직원은 자동 제안 & 생성**: *"주차 요금 알려줘"* 했는데 주차 담당 카드가 없다면? 오케스트레이터가 멈추고 **`[에이전트 생성]`** 팝업을 띄웁니다. 버튼을 누르면 그 자리에서 **`주차 안내` 카드가 자동 생성·연결**되어 바로 답변합니다!

### 🔄 코드 흐름
`한 칸에 원문+질문 입력` → `오케스트레이터 분석 (/api/plan)` → `필요한 카드(jobs)와 없는 역할(missing) 분류` → `원문 대조 검증(환각 차단)` → `(필요시 새 카드 자동 생성)` → `카드별 맞춤 자료만 전달 & 결과 취합 (/api/run)`

### 🔍 중요 코드 & 쉬운 통역
```python
# 09_orchestration.py
# 1) 오케스트레이터에 선으로 연결된 카드만 후보로 선정
connected = [a for a in work.agents if a.manager_id == manager.id]

# 2) AI 오케스트레이터가 JSON으로 짠 작업 계획(jobs, missing)을 엄격하게 검증
choice = Plan.model_validate_json(reply)

# 3) 환각(지어내기) 완벽 차단! 원문에 없는 값이 조금이라도 섞이면 즉시 전송 중단
for item in choice.jobs + choice.missing:
    for line in item.data.splitlines():
        label, _, value = line.partition(" · ")
        if not label.strip() or not value.strip() or value not in work.text:
            raise ValueError("오케스트레이터가 보낼 값을 원문에서 찾지 못했습니다. 전송을 중단했습니다.")
```
- **쉬운 통역**: 9교시와 `10_실제호출_확인`에서 가장 돋보이는 안전장치는 **원문 대조 검증(`value not in work.text`)**입니다. 오케스트레이터가 각 카드에 보낼 `data`를 뽑을 때, 고객이 처음 쓴 글에 없는 숫자나 내용을 AI가 멋대로 지어내면 파이썬이 즉시 잡아내어 전송을 막습니다. 또한 보낼 자료가 아예 없으면(`data == ""`) 서브에이전트 API를 호출하지 않아 비용과 환각을 동시에 막습니다!

---

## 🎯 비전공자를 위한 3줄 최종 요약
1. **1~4교시 (운영과 관제)**: AI가 일하는 과정을 **대시보드**로 보고, **도구(계산기)**를 붙이고, **실시간(SSE)**으로 중계하며, **SQLite DB**에 영구 보관하는 법을 배웠습니다.
2. **5~8교시 (노코드 빌더)**: 코딩 없이 카드를 끌어다 놓고(**`id` 관리**), **API 키를 메모리에 분리**하고, **화살표(`next_id`)로 릴레이 실행**하며, **템플릿과 실행 이력(스냅샷)**을 관리하는 미니 Dify를 만들었습니다.
3. **9교시 (지능형 오케스트레이션)**: 한 번 입력한 글에서 오케스트레이터가 **필요한 카드만 고르고, 필요한 정보만 쪼개서 보내며, 없는 담당자는 직접 생성**하는 멀티 에이전트 시스템으로 완성했습니다!
