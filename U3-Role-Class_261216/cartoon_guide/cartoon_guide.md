# 🎬 만화로 배우는 AI 역할 분리 & VoC 멀티 에이전트 파이프라인 (261216 전체 복습)

> **비전공자를 위한 읽는 법**
> 오늘 수업([U3-Role-Class_261216](..))의 **1~6차시 + 종합 데모(`demo.py`)** 전체 코드를 **"만능 1인 프롬프트에서 → 실제 고객 리뷰를 분석·작성·이중 검수하는 3인조 VoC 자동화 팀으로 완성하는 이야기"**로 정리했습니다.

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
- **쉬운 통역**: 한 사람에게 조사·글쓰기·검수를 다 시키면 **지시 충돌**이 일어납니다. `RoleSpec` 4대 요소로 업무 분장표를 만들어 리서처와 라이터를 나누면 품질과 재사용성이 확 올라갑니다.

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
- **쉬운 통역**: 보안 규칙·실행·소요시간 측정을 **공통 붕어빵 틀(`BaseRoleAgent`)**에 모아두고, 각 AI 직원은 자기 질문법만 채워 넣으면 모두 동일한 보고 양식(`AgentResult`)으로 결과를 돌려줍니다.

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
- **쉬운 통역**: AI의 환각(거짓말)을 막기 위해 문서에 없는 정보(예: *2분기 예산 한도*)는 절대 추측하지 않고 **`open_questions(추가 확인 필요)`** 칸으로 분리해 솔직하게 보고합니다.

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
- **쉬운 통역**: 똑같은 조사 결과(`ResearchBrief`)로 사장님용 30초 결론 요약과 실무팀용 상세 체크리스트를 한 번에 맞춤 작성합니다.

### 💡 추천 활용처
- 임원 보고서 + 실무 공유 문서 동시 생성
- 고객용 공지 + 내부 CS 대응 매뉴얼 동시 작성

---

## 5차시. 깐깐한 하이브리드 리뷰어! 파이썬 규칙 + LLM 이중 검수 (`VoCReviewerAgent`)
- 원본 파일: [05_voc_reviewer.lab.py](../05_voc_reviewer.lab.py)

![5차시 4컷 웹툰](./images/comic_05.jpg)

### 🔄 코드 흐름
`네이버 쇼핑 1~2점 실제 불만 리뷰` → `파이썬 규칙 검사(글자 수·금지 번역투 -10점)` + `LLM 맥락·환각 검사` → `ReviewCard(최종 점수·통과 여부·피드백)`

### 🔍 중요 코드 & 쉬운 통역
```python
BANNED_WORDS = ("를 통해", "을 통해", "결론적으로", "시사하는 바")

final_score = max(0, llm_res.score - 10 * len(rule_issues))
passed = final_score >= self.pass_score and not llm_res.hallucination and not rule_issues
```
- **쉬운 통역**: 파이썬은 **글자 수·금지어 같은 칼같은 규칙**을 검사하고, LLM은 **실제 리뷰에 없는 과장("반품률 90% 급증!") 같은 환각**을 잡아냅니다. 두 검사를 모두 통과해야만 합격 도장을 찍어줍니다!

### 💡 추천 활용처
- 이커머스 VoC(고객 불만) 보고서 품질 자동 검수
- 마케팅 광고 문구의 과장 표현·금칙어 이중 필터링
- 언론 보도자료 팩트체크 및 사내 문체 가이드 검증

---

## 6차시. 3인조 드림팀 총지휘! VoC 오케스트레이터 (`VoCOrchestrator`)
- 원본 파일: [06_voc_orchestrator_lab.py](../06_voc_orchestrator_lab.py)

![6차시 4컷 웹툰](./images/comic_06.jpg)

### 🔄 코드 흐름
`네이버 불만 리뷰 12건` → `VoCResearcher(불만 3가지 추출)` → `VoCWriter(부서 맞춤 초안)` ↔ `VoCReviewer(100자 미만 -15점 / 금지어 -10점 반려)` → `최종 보고서 & JSON 이력 저장`

### 🔍 중요 코드 & 쉬운 통역
```python
for rev in range(1, task.max_revisions + 1):
    draft = self.writer.run(task, brief, feedback=feedback, revision=rev)
    review = self.reviewer.run(task, brief, draft)
    if review.passed:
        break
    feedback = review.feedback  # 반려 시 구체적 피드백을 라이터에게 전달!
```
- **쉬운 통역**: 지휘자(`VoCOrchestrator`)가 **리서처 → 라이터 ↔ 리뷰어** 3인조를 순서대로 돌립니다. 1차 초안이 너무 짧으면(-15점) 반려하고, 피드백을 반영해 85점을 넘길 때까지(최대 3회) 스스로 다듬은 뒤 전체 수정 이력을 JSON으로 남깁니다.

### 💡 추천 활용처
- 매주 상품품질팀·물류배송팀에 보내는 주간 고객 불만/칭찬 리포트 자동화
- 앱스토어·구글플레이 리뷰 분석 후 개발팀 개선 보고서 자동 생성

---

## 7차시(종합 데모). 아마존 게임 리뷰 CLI & 리서처까지 함께 도는 완전 루프 (`demo.py`)
- 원본 파일: [demo.py](../demo.py)

![7차시 종합 데모 4컷 웹툰](./images/comic_07.jpg)

### 🔄 코드 흐름
`CLI 옵션(--sentiment, --target-team)` → `아마존 게임 리뷰(.json.gz) 안전 추출` → `리서처 → 라이터 → 리뷰어 → 다시 리서처까지 피드백 재검증(3회)` → `최종 보고서 발행 & JSON 저장`

### 🔍 중요 코드 & 쉬운 통역
```python
# 6차시와 다른 업그레이드 포인트: 피드백이 라이터뿐 아니라 리서처에게도 전달됨!
for rev in range(1, task.max_revisions + 1):
    brief = self.researcher.run(task, feedback=feedback)  # 근거 재확인!
    draft = self.writer.run(task, brief, feedback=feedback, revision=rev)
    review = self.reviewer.run(task, brief, draft)
```
- **쉬운 통역**: 터미널에서 `--sentiment positive` 또는 `negative`, `--target-team 게임기획팀`처럼 옵션만 바꿔 실행할 수 있는 **실전 CLI 완성판**입니다. 특히 리뷰어의 피드백을 **리서처까지 다시 받아 원문 근거를 재확인**하는 완전한 품질 순환 구조를 갖췄습니다!

### 💡 추천 활용처
- 아마존·스팀·구글플레이 등 대용량 글로벌 리뷰 다국어 VoC 자동 분석기
- 스케줄러/터미널에서 부서명·긍부정 옵션만 바꿔 매일 자동 발행하는 배치 리포트 도구

---

## 🎯 상황별 추천 치트시트 (오늘 배운 코드, 언제 쓸까?)

| 해결하고 싶은 문제 | 추천 차시 | 핵심 이유 |
| :--- | :--- | :--- |
| 조사와 글쓰기가 섞여 결과물 톤이 꼬일 때 | **1차시** (`RoleSpec`) | 역할·목표·제약·출력형식 4대 요소로 분업 |
| 여러 AI 직원을 일관된 규격·속도로 관리할 때 | **2차시** (`BaseRoleAgent`) | 공통 설계도 상속으로 재사용성 & 결과 통일 |
| 환각(지어내기) 없이 원문 팩트만 정확히 뽑을 때 | **3차시** (`ResearcherAgent`) | 없는 정보는 `open_questions`로 안전 분리 |
| 같은 팩트를 경영진·실무자 맞춤 문체로 쓸 때 | **4차시** (`WriterAgent`) | `TONE_GUIDE`로 독자별 초안 동시 생성 |
| 글자 수·금칙어 + 과장/환각을 이중으로 거를 때 | **5차시** (`VoCReviewerAgent`) | 파이썬 규칙 감점 + LLM 환각 판정 결합 |
| 리뷰 수집→분석→작성→검수를 한 번에 자동화할 때 | **6차시** (`VoCOrchestrator`) | 3인조 드림팀 지휘 + 반려·재수정 루프 |
| 옵션만 바꿔 대용량 글로벌 리뷰를 팀별로 분석할 때 | **7차시 데모** (`demo.py`) | CLI 옵션 + `.json.gz` 안전 처리 + 리서처 재검증 루프 |
