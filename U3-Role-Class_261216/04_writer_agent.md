## 1. 이론: 리서처-라이터 핸드오프 계약과 문체 분리

### 1.1 라이터가 원문 전체가 아니라 `ResearchBrief`만 받아야 하는 이유

라이터에게 날것의 원문 문서를 통째로 넘기면 글쓰기와 사실 선별을 동시에 하느라 중요한 수치를 빼먹거나 엉뚱한 해석을 덧붙이기 쉽습니다. 3차시 리서처가 정리한 `ResearchBrief`만 넘기면 역할 경계가 뚜렷해집니다.

* **리서처 책임**: 사실 확인, 원문 근거 인용, 빠진 항목(`open_questions`) 표시 (`temperature=0.0`)
* **라이터 책임**: 독자 눈높이에 맞춘 문장 구성, 두괄식 요약, 자연스러운 한국어 다듬기 (`temperature=0.2`)

```mermaid
flowchart LR
    B["ResearchBrief (3차시 산출물)"] --> W["WriterAgent (temperature=0.2)"]
    P["StyleProfile (독자·분량·문체 규칙)"] --> W
    FB["revision_feedback (선택: 수정 지시)"] --> W
    W -->|"with_structured_output"| D["DraftDocument (제목·본문·반영 항목 수)"]
```

### 1.2 독자 유형별 문체 설계 기준

| 독자 유형 | 핵심 관심사 | 문체·구성 전략 |
| --- | --- | --- |
| 경영진(`executive`) | 비용 절감, 핵심 성과, 의사결정 쟁점 | 결론부터 4\~5문장, 핵심 수치 강조 |
| 실무팀(`technical`) | 운영 제약, 수동 검수 조건, 미확인 과제 | 실행 조건과 `open_questions` 빠짐없이 명시 |
| 고객(`customer`) | 서비스 개선 체감, 이용 안내 | 내부 비용 수치는 빼고 친절한 안내 문체 |

## 2. 실습 1: `WriterAgent` 클래스로 독자별 초안 생성 (`04_writer_agent.py`)

### 이 코드에서 import한 라이브러리 역할

| 라이브러리 / 심볼 | 왜 필요하고 우리 코드에서 어떤 역할을 하나요? |
| --- | --- |
| `json` | 생성된 2종의 초안(`DraftDocument`)을 UTF-8 JSON 파일(`logs/04_draft_documents.json`)로 묶어 저장합니다. |
| `os`, `pathlib.Path` | `.env` 파일과 3차시 결과물(`logs/03_research_brief.json`) 경로를 Windows에서도 안전하게 찾습니다. |
| `typing.Literal` | `AudienceType`을 `"executive"`, `"technical"` 두 값으로만 제한해 오타로 잘못된 문체가 요청되는 일을 막습니다. |
| `dotenv.load_dotenv` | `.env`에서 `OPENAI_API_KEY`와 `OPENAI_MODEL`을 읽어 환경변수로 올립니다. |
| `pydantic.BaseModel`, `Field` | 입력 계약(`ResearchBrief`)과 출력 계약(`DraftDocument`)의 필드 타입을 검사하고, `model_validate_json()`으로 3차시 JSON 파일을 바로 객체로 복원합니다. |
| `langchain_core.messages` (`SystemMessage`, `HumanMessage`) | 독자별 글쓰기 규칙(시스템)과 조사 노트 데이터(사용자)를 분리해 모델에 전달합니다. |
| `langchain_openai.ChatOpenAI` | `temperature=0.2`로 자연스러운 문장 흐름을 살리되, `.with_structured_output(DraftDocument)`로 출력 형식을 고정합니다. |
