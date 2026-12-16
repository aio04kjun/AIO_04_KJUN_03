# 🎬 만화로 배우는 AI 역할 분리 & 클래스 설계 (261216 수업 복습)

> **비전공자를 위한 읽는 법**
> 오늘 수업([U3-Role-Class_261216](..))의 4개 실습 코드를 **"만능 1인 프롬프트에서 → 역할이 딱 나뉜 팩트체크·맞춤 글쓰기 AI 팀으로 진화하는 이야기"**로 정리했습니다.

---

## 1차시. 혼자 다 하면 헷갈려! 역할 분리와 4대 요소 (`RoleSpec`)
- 원본 파일: [01_single_vs_role_prompt.py](../01_single_vs_role_prompt.py)

![1차시 4컷 웹툰](./images/comic_01.jpg)

### 🔄 코드 흐름
`주제 입력` → `Researcher(역할 명세서로 사실만 조사)` → `조사 메모 전달` → `Writer(메모만 보고 경영진 1분 보고서 작성)`

### 🔍 중요 코드 & 쉬운 통역
```python
class RoleSpec(BaseModel):
    name: str              # 역할: 누구의 관점으로 일하나?
    goal: str              # 목표: 무엇을 끝내야 성공인가?
    constraints: list[str] # 제약: 절대 하지 말아야 할 일은?
    output_format: str     # 출력 형식: 다음 담당자가 바로 읽을 형태는?
```
- **쉬운 통역**: 한 사람에게 *"건조하게 조사하고 + 설득력 있게 쓰고 + 검수까지 해!"*라고 하면 **지시 충돌**이 일어납니다. `RoleSpec`이라는 **업무 분장표 4대 요소**로 리서처와 라이터를 깔끔하게 나누면 품질도 올라가고 문제 원인도 바로 찾을 수 있습니다.

### 💡 추천 활용처
- 경영 보고서·기획서 작성 파이프라인 (자료 조사 → 요약 작성)
- 뉴스레터·마케팅 콘텐츠 제작 (트렌드 수집 → 카피라이팅)

---

## 2차시. 붕어빵 틀로 AI 직원 찍어내기 (`BaseRoleAgent` & `AgentResult`)
- 원본 파일: [02_base_agent_abc.py](../02_base_agent_abc.py)

![2차시 4컷 웹툰](./images/comic_02.jpg)

### 🔄 코드 흐름
`BaseRoleAgent(공통 설계도)` → `BriefResearchAgent / SummaryWriteAgent(각자 입력 방식만 구현)` → `run() 실행` → `통일된 AgentResult(역할·내용·소요시간)`

### 🔍 중요 코드 & 쉬운 통역
```python
class BaseRoleAgent(ABC):
    @abstractmethod
    def build_user_prompt(self, payload: dict[str, Any]) -> str:
        ...  # 자식 클래스마다 자기 역할에 맞게 반드시 작성!

    def run(self, payload: dict[str, Any]) -> AgentResult:
        ...  # 실행 + 소요시간(elapsed_sec) 측정 후 공통 규격으로 반환
```
- **쉬운 통역**: 여러 AI 직원을 만들 때마다 보안 규칙·실행 코드·시간 측정을 매번 복붙하면 실수하기 쉽습니다. **공통 붕어빵 틀(`BaseRoleAgent`)**을 만들어두고 각 직원은 자기만의 질문법(`build_user_prompt`)만 채워 넣으면, 누구나 똑같은 보고서 양식(`AgentResult`)으로 결과를 돌려줍니다.

### 💡 추천 활용처
- 사내 여러 AI 에이전트를 팀 단위로 표준화해 운영할 때
- 각 AI 단계별 응답 속도(`elapsed_sec`) 모니터링 및 성능 관리

---

## 3차시. 지어내기 절대 금지! 팩트체크 리서처 (`ResearcherAgent`)
- 원본 파일: [03_researcher_agent.py](../03_researcher_agent.py)

![3차시 4컷 웹툰](./images/comic_03.jpg)

### 🔄 코드 흐름
`참고 문서 3건(<untrusted_source_docs>)` → `ResearcherAgent(with_structured_output)` → `ResearchBrief(핵심사실 · 원문근거 · 추가확인 · 확신도)`

### 🔍 중요 코드 & 쉬운 통역
```python
class ResearchBrief(BaseModel):
    topic: str
    key_findings: list[str]     # 문서에서 확인된 핵심 사실
    evidence_quotes: list[str]  # 원문에서 직접 뽑은 근거 문장
    open_questions: list[str]   # 문서에 없어 추가 확인이 필요한 항목!
    confidence: float           # 자료 충분도 (0.0~1.0)
```
- **쉬운 통역**: AI의 가장 무서운 병은 **없는 사실을 그럴싸하게 지어내는 환각(Hallucination)**입니다. 이 코드는 참고 문서에 없는 정보(예: *2분기 예산 한도*)를 물어보면 절대 추측하지 않고 **`open_questions(추가 확인 필요)`** 칸으로 분리해 안전하게 보고합니다.

### 💡 추천 활용처
- 사내 규정·매뉴얼 Q&A (없는 규정을 지어내면 안 되는 업무)
- 계약서·법률 문서·논문에서 원문 근거와 함께 팩트만 추출할 때

---

## 4차시. 같은 자료, 독자에 따라 찰떡 변신! (`WriterAgent`)
- 원본 파일: [04_writer_agent.py](../04_writer_agent.py)

![4차시 4컷 웹툰](./images/comic_04.jpg)

### 🔄 코드 흐름
`ResearchBrief JSON 1개` → `WriterAgent(TONE_GUIDE 적용)` → `executive(경영진 30초 요약)` + `technical(실무자 제약·체크리스트)` 2종 동시 생성!

### 🔍 중요 코드 & 쉬운 통역
```python
TONE_GUIDE: dict[AudienceType, str] = {
    "executive": "경영진이 30초 안에 핵심 성과와 의사결정 포인트를 잡게 결론부터 4~5문장 요약",
    "technical": "실무 담당자가 운영 계획을 짤 수 있도록 제약 조건과 open_questions를 빠짐없이 정리",
}
```
- **쉬운 통역**: 똑같은 조사 결과(`ResearchBrief`)를 받아도 **사장님께는 30초 결론 요약**, **실무 팀장께는 제약 조건과 추가 확인 사항까지 꼼꼼히** 바꿔 써줍니다. 없는 수치는 절대 추가하지 않고, 반영한 조사 항목 수(`used_findings_count`)까지 세어 줍니다.

### 💡 추천 활용처
- 하나의 리서치로 **임원 보고서 + 실무 공유 문서**를 한 번에 동시 생성
- **고객용 친절 공지 + 내부 CS 대응 매뉴얼** 동시 작성
- 같은 내용을 초보자용·전문가용 교육 자료로 자동 변환

---

## 🎯 상황별 추천 치트시트

| 만들고 싶은 업무 | 추천 차시 | 핵심 이유 |
| :--- | :--- | :--- |
| 조사와 글쓰기가 섞여 결과물 톤이 꼬일 때 | **1차시** (`RoleSpec`) | 역할·목표·제약·출력형식 4대 요소로 분업 |
| 여러 AI 직원을 일관된 규격·속도 측정으로 관리할 때 | **2차시** (`BaseRoleAgent`) | 추상 클래스 상속으로 공통 기능 재사용 & 결과 통일 |
| 환각(지어내기) 없이 원문 팩트만 정확히 뽑을 때 | **3차시** (`ResearcherAgent`) | 없는 정보는 `open_questions`로 분리해 추측 차단 |
| 같은 팩트를 경영진·실무자·고객 맞춤 문체로 쓸 때 | **4차시** (`WriterAgent`) | `TONE_GUIDE`로 독자별 초안 2종 이상 동시 생성 |
