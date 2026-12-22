# 50일차 | Docker로 FastAPI·LangGraph 리뷰 서비스 만들고 실행하기

**2026년 12월 22일 · 서비스 배포 및 자동화 운영 · 8교시 × 50분**

고객이 “상품이 파손됐어요”라고 남겼는데 초안은 “무조건 환불”입니다. 49일차에 배운 리뷰어는 이 문안을 돌려보냈습니다. 오늘은 다른 프로그램도 그 검토를 요청할 수 있도록 **API를 만들고, Docker로 실행하고, 새 컨테이너에서도 같은 판단이 나오는지** 확인합니다.

![전체 웹툰 · 검토 요청을 API로 받아 이미지로 포장하고 실행 결과를 비교하는 과정](images/webtoon/00-overview.png)

**웹툰 읽기**  왼쪽 위의 두 장은 고객 원문과 초안입니다. 오른쪽 위의 창구는 다른 프로그램이 검토를 요청하는 API입니다. 아래쪽에서는 실행에 필요한 코드와 라이브러리를 함께 담고, 마지막에 노트북에서 얻은 결과와 컨테이너의 결과를 나란히 비교합니다.

## 0. 여덟 교시 학습 지도

![전체 아키텍처 · 로컬 서비스와 테스트를 만든 뒤 Docker 이미지 빌드, 실행, 응답 비교까지](images/architecture/00-overview.png)

**구조도 읽기**  위쪽은 왼쪽에서 오른쪽으로 1~4교시를 읽습니다. 서비스와 비교 기준을 만드는 과정입니다. 오른쪽에서 아래로 내려가 5~8교시를 따라오면 실행 환경을 옮기고 같은 기준으로 검증하는 과정을 볼 수 있습니다.

> **49일차와 연결하기**  작성 → 검토 → 재작성 → 승인 또는 이관이라는 흐름을 사용합니다. 배포 전후를 정확히 비교하기 위해 이번 서비스는 작성과 검토에 고정 문구와 규칙을 씁니다. OpenAI API 키와 외부 모델 호출은 필요 없습니다. 실제 고객에게 발송하거나 담당자에게 전송하는 기능은 포함하지 않습니다.

[그림 18장 모아 보기](images/README.md) · [실습 및 정답 폴더](docker_review_lab/) · [실행 기록](docker_review_lab/logs/results.md)

| 교시 | 오늘 만드는 것 | 실습 파일 | 미션 풀이 |
| --- | --- | --- | --- |
| [1교시](#lesson-1) | Docker 실행 환경과 이미지·컨테이너 구분 | [01_engine.py](docker_review_lab/01_engine.py) | [정답](#answer-1) |
| [2교시](#lesson-2) | LangGraph로 리뷰 검토 로직 분리 | [review_graph.py](docker_review_lab/review_graph.py) | [정답](#answer-2) |
| [3교시](#lesson-3) | FastAPI로 검토 요청과 응답 만들기 | [api.py](docker_review_lab/api.py) | [정답](#answer-3) |
| [4교시](#lesson-4) | 로컬에서 네 가지 응답을 기준으로 기록하기 | [local_checks.py](docker_review_lab/local_checks.py) | [정답](#answer-4) |
| [5교시](#lesson-5) | Dockerfile 작성과 빌드 입력 선별 | [05_context.py](docker_review_lab/05_context.py) | [정답](#answer-5) |
| [6교시](#lesson-6) | 리뷰 서비스 이미지 빌드와 내부 검증 | [06_build.py](docker_review_lab/06_build.py) | [정답](#answer-6) |
| [7교시](#lesson-7) | 컨테이너 실행과 호스트 포트 연결 | [serve.py](docker_review_lab/serve.py) | [정답](#answer-7) |
| [8교시](#lesson-8) | 로컬·컨테이너 응답 대조와 재실행 | [08_compare.py](docker_review_lab/08_compare.py) | [정답](#answer-8) |

### 실습 준비

**이 교안이 있는 폴더** 에서 Windows PowerShell을 엽니다. Docker Desktop에서 Linux 컨테이너 엔진이 실행 중이어야 합니다. 1교시와 6교시의 최초 다운로드에는 네트워크가 필요합니다. 이 실습에서 사용하는 호스트 포트는 18550과 18551입니다.

**기존 수업 환경** 에서 실행할 때는 다음 명령을 사용합니다.

```powershell
Set-Location .\docker_review_lab
& ..\..\.venv\Scripts\Activate.ps1
$env:PYTHONUTF8 = '1'
docker version
```

**별도 실습 환경** 을 만들 때는 대신 아래 명령을 교안 폴더에서 실행합니다.

```powershell
Set-Location .\docker_review_lab
py -3.13 -m venv .venv
& .\.venv\Scripts\Activate.ps1
$env:PYTHONUTF8 = '1'
python -m pip install -r requirements-dev.txt
docker version
```

[requirements-dev.txt](docker_review_lab/requirements-dev.txt)는 앱용 네 패키지와 로컬 테스트용 HTTPX를 설치합니다. 각 교시 명령은 모두 `docker_review_lab` 안에서 실행합니다. `assert` 검사도 실행되어야 하므로 일반 `python` 명령을 사용합니다.

### 실습을 진행하는 방법

1. **1~4교시** 에는 배포 전의 기준을 만듭니다. 3교시의 `api.py`가 2교시의 `review_graph.py`를 불러오며, 4교시의 `local_checks.py`가 3교시 앱을 검사합니다.
2. **5~6교시** 에는 파일 목록과 빌드 순서를 확인하고 `day50-review:1.0` 이미지를 만듭니다. 앱이나 Dockerfile을 수정하면 6교시를 다시 실행합니다.
3. **7~8교시** 에는 같은 이미지를 사용합니다. 각 프로그램은 이번에 만든 컨테이너만 자동으로 종료합니다. 포트가 겹치므로 한 번에 하나씩 실행하세요.
4. 먼저 미션의 결과를 예상한 뒤 **정답 코드와 실행 결과 펼치기** 를 누르세요. 기본 실습과 정답은 별도 파일입니다. 결과는 이 PC에서 확인한 값이며 내려받은 버전과 빌드 시간은 환경에 따라 달라집니다.

**이번 검증 환경**  호스트는 Windows와 Python 3.13.17, Docker 엔진은 29.9.2, 컨테이너는 Linux amd64와 Python 3.13.18입니다. 기본 실습 8개와 정답 8개를 모두 실행했습니다.

---

<a id="lesson-1"></a>

## 1교시 · Docker 실행 환경과 이미지·컨테이너 구분 (50분)

**학습 목표**  내 PC가 어떤 Docker 엔진에 명령을 보냈는지 확인하고 이미지와 실행 인스턴스를 구분합니다.

### 실무 상황 열기 (5분)

동료가 같은 코드를 받았는데 패키지를 찾을 수 없다고 합니다. 노트북 두 대의 차이를 그림에서 찾아보세요.

![웹툰 · 내 노트북에서는 잘 됐는데…](images/webtoon/01-engine.png)

**웹툰 읽기**  두 번째 컷에서 빠진 퍼즐 조각은 동료 환경에 없는 패키지입니다. 세 번째 컷의 설계도대로 실행 환경을 이미지에 담아 두면, 네 번째 컷처럼 한 이미지에서 여러 컨테이너를 만들 수 있습니다.

### 쉬운 이론 (10분)

터미널의 `docker`는 요청을 보내는 클라이언트입니다. 현재 선택한 **컨텍스트** 가 어느 엔진에 요청할지 결정합니다. 엔진은 이미지를 내려받거나 빌드하고, 그 이미지로 컨테이너를 실행합니다.

| 구분 | 확인할 대상 | 실습 명령 |
| --- | --- | --- |
| 클라이언트와 엔진 | 양쪽 모두 응답하는가 | `docker version` |
| 이미지 | 실행에 필요한 파일과 설정이 저장됐는가 | `docker image ls` |
| 컨테이너 | 지금 무엇이 실행 중인가 | `docker ps` |

![아키텍처 · Docker 실행 환경과 이미지·컨테이너 구분](images/architecture/01-engine.png)

**구조도 읽기**  위쪽은 명령이 전달되는 순서입니다. 아래쪽 두 화살표는 같은 이미지를 두 번 실행한 경우를 보여 줍니다. 컨테이너마다 ID와 쓰기 영역이 따로 생깁니다.

### 참여형 실습 (30분) · [01_engine.py](docker_review_lab/01_engine.py)

`sys`로 호스트 Python 버전을 읽고 `subprocess.check_output()`으로 Docker 명령의 출력을 받습니다. 먼저 `docker version`을 실행해 Client와 Server가 모두 표시되는지 확인하세요.

```python
import subprocess
import sys


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, encoding="utf-8").strip()


if __name__ == "__main__":
    print("Python", sys.version.split()[0])
    print("context", docker("context", "show"))
    print("client / server", docker("version", "--format",
                                    "{{.Client.Version}} / {{.Server.Version}}"))
    print("engine", docker("info", "--format", "{{.OSType}} / {{.Architecture}}"))
```

**실행 명령**

```powershell
python 01_engine.py
```

**실제 실행 결과**

```text
Python 3.13.17
context desktop-linux
client / server 29.9.2 / 29.9.2
engine linux / x86_64
```

첫 줄은 Windows에서 실행한 Python 버전입니다. `desktop-linux` 컨텍스트를 거쳐 Linux 엔진에 연결했습니다. 서버 버전까지 나왔으므로 빌드를 요청할 수 있습니다. PC에 따라 버전과 아키텍처는 달라질 수 있습니다.

<a id="answer-1"></a>

#### 실습 미션

공식 `python:3.13-slim` 이미지를 내려받아 운영체제와 아키텍처를 출력하세요. 임시 컨테이너에서 Python 버전을 확인하고 종료 후 컨테이너만 자동 제거하세요.

<details>
<summary>정답 코드와 실행 결과 펼치기</summary>

**정답 파일**  [answer_01.py](docker_review_lab/answer_01.py)

```python
import subprocess

subprocess.run(["docker", "pull", "python:3.13-slim"], check=True)
subprocess.run(["docker", "image", "inspect", "python:3.13-slim", "--format",
                "{{.Os}}/{{.Architecture}}"], check=True)
subprocess.run(["docker", "run", "--rm", "--network", "none",
                "python:3.13-slim", "python", "--version"], check=True)
```

```powershell
python answer_01.py
```

**정답 실행 결과 중 환경 확인 부분**

```text
linux/amd64
Python 3.13.18
```

**풀이**  `pull`은 로컬 이미지 저장소를 준비합니다. 이번에는 같은 이미지가 이미 있어 최신 상태라고 나왔습니다. 컨테이너 안의 Python은 3.13.18이고 호스트는 3.13.17입니다. 버전을 따로 읽어야 하는 이유입니다. `--rm`은 이 실행으로 생긴 컨테이너를 종료할 때 제거합니다.

</details>

### 확인 퀴즈와 해설 (5분)

**확인 퀴즈 1. `docker --version`이 출력되면 바로 빌드할 수 있을까요?**

**정답**  엔진 연결도 확인해야 합니다.

**해설**  클라이언트만 설치돼 있어도 명령 버전은 보입니다. `docker version`에서 Server 항목까지 확인하세요.

**확인 퀴즈 2. 같은 이미지로 컨테이너 두 개를 만들고 하나를 종료하면 어떻게 될까요?**

**정답**  다른 컨테이너와 원본 이미지는 남습니다.

**해설**  두 실행은 각각 별도 ID로 관리됩니다. 종료할 때 어떤 ID를 지정했는지 확인하는 습관을 들이세요.

---

<a id="lesson-2"></a>

## 2교시 · LangGraph로 리뷰 검토 로직 분리 (50분)

**학습 목표**  입력과 검사 횟수에 따라 승인·재작성·이관으로 나뉘는 함수를 만듭니다.

### 실무 상황 열기 (5분)

‘상품이 파손됐어요’라는 문의에 ‘무조건 환불’이라고 답했습니다. 수정 기회가 한 번 남은 경우와 전혀 없는 경우에 각각 어떤 결정을 내려야 할까요?

![웹툰 · 무조건 환불하겠다는 답변, 보내도 될까요?](images/webtoon/02-graph.png)

**웹툰 읽기**  빨간 표시가 붙은 초안에는 사과와 문의 방법이 없고 보상을 단정하는 표현도 있습니다. 수정 기회가 남아 있으면 안내문을 다시 쓰고 검토합니다. 마지막의 노란 폴더는 담당자 확인이 필요한 건입니다.

### 쉬운 이론 (10분)

49일차의 작성자·리뷰어 역할을 두 노드로 줄였습니다. `inspect`가 현재 초안을 검사하고 `revise`가 정해진 문안으로 교체합니다. `State`는 두 노드가 공유하는 작업 기록입니다.

* `review`는 고객이 쓴 원문, `draft`는 검토할 답변입니다.
* `attempt`는 검사를 마칠 때마다 1씩 늘어납니다. `limit`은 첫 검사를 포함한 상한입니다.
* `issues`는 가장 최근에 발견한 문제입니다. `status`는 다음 노드를 결정합니다.

이 예제는 단어를 기준으로 검사합니다. ‘무조건 환불은 불가합니다’도 해당 구절이 있어 걸릴 수 있습니다. 문맥 판단이나 실제 고객 발송에 쓰기 전에 별도 평가가 필요합니다.

![아키텍처 · LangGraph로 리뷰 검토 로직 분리](images/architecture/02-graph.png)

**구조도 읽기**  먼저 문제 목록이 비었는지 봅니다. 문제가 남으면 지원 주제와 한도를 확인합니다. 배송·파손이면서 검사 기회가 있어야 `revise`로 이동합니다. 이 실습의 `escalated`는 이관 표시까지만 수행합니다.

### 참여형 실습 (30분) · [review_graph.py](docker_review_lab/review_graph.py)

`TypedDict`는 상태 필드를 설명하고 `StateGraph`는 노드와 이동 경로를 연결합니다. `graph.invoke()`에 첫 상태를 넣기 전에 `limit=1`과 `2`의 결과를 각각 예상해 보세요.

```python
from typing import TypedDict
from langgraph.graph import END, START, StateGraph


class State(TypedDict):
    review: str
    draft: str
    limit: int
    attempt: int
    issues: list[str]
    status: str


def inspect(state: State):
    text = state["draft"]
    issues = []
    if "죄송" not in text:
        issues.append("사과")
    if "고객센터" not in text:
        issues.append("문의 경로")
    if "무조건 환불" in text:
        issues.append("보상 단정")
    if not any(word in state["review"] for word in ("배송", "파손")):
        issues.append("담당자 확인")
    attempt = state["attempt"] + 1
    if not issues:
        status = "approved"
    elif "담당자 확인" in issues or attempt >= state["limit"]:
        status = "escalated"
    else:
        status = "revising"
    return {"attempt": attempt, "issues": issues, "status": status}


def revise(state: State):
    topic = "파손" if "파손" in state["review"] else "배송"
    return {"draft": f"{topic} 문제로 불편을 드려 죄송합니다. 고객센터로 주문번호를 보내 주시면 확인하겠습니다."}


builder = StateGraph(State)
builder.add_node("inspect", inspect)
builder.add_node("revise", revise)
builder.add_edge(START, "inspect")
builder.add_conditional_edges("inspect", lambda s: s["status"],
                              {"approved": END, "revising": "revise", "escalated": END})
builder.add_edge("revise", "inspect")
graph = builder.compile()


def run_review(review: str, draft: str, limit: int = 2):
    state = graph.invoke({"review": review, "draft": draft, "limit": limit,
                          "attempt": 0, "issues": [], "status": "started"})
    return {k: state[k] for k in ("status", "attempt", "issues", "draft")}


if __name__ == "__main__":
    for limit in (1, 2):
        result = run_review("배송 지연", "확인 중입니다.", limit)
        print(limit, result["status"], result["attempt"], result["issues"])
```

**실행 명령**

```powershell
python review_graph.py
```

**실제 실행 결과**

```text
1 escalated 1 ['사과', '문의 경로']
2 approved 2 []
```

한도가 1이면 ‘사과’와 ‘문의 경로’가 빠진 채 검사가 종료됐습니다. 한도 2에서는 한 번 다시 쓰고 두 번째 검사에서 두 문제가 모두 해소됐습니다. 출력의 빈 리스트는 마지막 검사에서 남은 문제가 없다는 뜻입니다.

<a id="answer-2"></a>

#### 실습 미션

한도를 3으로 고정하고 동일한 ‘확인 중입니다.’ 초안에 ‘배송 지연’과 ‘결제 오류’를 차례로 넣어 보세요. 각각 몇 번째 검사에서 종료되는지 `assert`로 검증하세요.

<details>
<summary>정답 코드와 실행 결과 펼치기</summary>

**정답 파일**  [answer_02.py](docker_review_lab/answer_02.py)

```python
from review_graph import run_review

for review in ("배송 지연", "결제 오류"):
    result = run_review(review, "확인 중입니다.", limit=3)
    print(review, result["status"], result["attempt"], result["issues"])
    if review == "배송 지연":
        assert result["status"] == "approved" and result["attempt"] == 2
    else:
        assert result["status"] == "escalated" and result["attempt"] == 1
        assert "담당자 확인" in result["issues"]
```

```powershell
python answer_02.py
```

**정답 실행 결과**

```text
배송 지연 approved 2 []
결제 오류 escalated 1 ['사과', '문의 경로', '담당자 확인']
```

**풀이**  배송 문의는 두 번째에 해결됐습니다. 결제 오류는 지원 목록 밖이어서 첫 검사에서 바로 이관됐습니다. 한도 3은 사용할 수 있는 최대 검사 횟수입니다.

</details>

### 확인 퀴즈와 해설 (5분)

**확인 퀴즈 1. 검사 한도 2회는 초안을 두 번 고칠 수 있다는 뜻인가요?**

**정답**  고칠 기회는 최대 한 번입니다.

**해설**  첫 초안 검사에 한 번, 고친 문안 재검사에 한 번을 사용합니다.

**확인 퀴즈 2. 미지원 주제를 왜 바로 담당자에게 넘길까요?**

**정답**  잘못된 분야의 안내를 반복하는 일을 피하기 위해서입니다.

**해설**  결제 오류에 배송 안내를 넣으면 단어 검사를 통과하더라도 고객의 질문은 해결되지 않습니다.

---

<a id="lesson-3"></a>

## 3교시 · FastAPI로 검토 요청과 응답 만들기 (50분)

**학습 목표**  `GET /health`와 `POST /review`를 구현하고 입력 오류와 업무 판정을 구별합니다.

### 실무 상황 열기 (5분)

고객센터 화면에서 파이썬 함수를 직접 불러올 수 없습니다. 화면 개발자에게 어떤 주소로 어떤 데이터를 보내면 되는지 설명해 봅시다.

![웹툰 · 리뷰와 초안을 어디로 보내죠?](images/webtoon/03-api.png)

**웹툰 읽기**  봉투는 요청 본문, 창구는 API 경로입니다. 세 번째 컷처럼 초안이 비었다면 무엇을 채워야 하는지 먼저 알립니다. 정상 요청이 들어오면 마지막 컷의 결과표를 돌려줍니다.

### 쉬운 이론 (10분)

`GET /health`는 서비스 이름과 응답 가능 여부를 확인합니다. `POST /review`는 아래 형식으로 검토를 요청합니다. `Request` 모델이 입력을 검사한 다음 `run_review()`를 호출합니다.

```json
{"review": "배송 지연", "draft": "확인 중입니다.", "limit": 2}
```

| 필드 | 허용 조건 | 잘못된 입력 예 |
| --- | --- | --- |
| `review`, `draft` | 양끝 공백 제거 후 1~500자 | `"  "` |
| `limit` | 1~3 사이 정수, 생략하면 2 | `0`, `"2"` |
| 기타 필드 | 허용하지 않음 | `debug` |

![아키텍처 · FastAPI로 검토 요청과 응답 만들기](images/architecture/03-api.png)

**구조도 읽기**  보라색 입력 검사에서 실패하면 아래의 422 경로로 끝납니다. 오른쪽 끝 200 응답에서 `status`를 한 번 더 읽어야 실제 승인을 구분할 수 있습니다.

### 참여형 실습 (30분) · [api.py](docker_review_lab/api.py)

`FastAPI`는 경로와 함수를 연결합니다. Pydantic의 `Field`와 `ConfigDict`는 값의 범위와 추가 필드 정책을 지정합니다. `python api.py`는 내장 점검만 실행한 뒤 종료합니다. 계속 대기하는 서버는 7교시에서 실행합니다.

```python
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field
from review_graph import run_review

app = FastAPI(title="Day 50 Review API")


class Request(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    review: str = Field(min_length=1, max_length=500)
    draft: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=2, ge=1, le=3, strict=True)


@app.get("/health")
def health():
    return {"service": "day50-review", "ok": True}


@app.post("/review")
def review(body: Request):
    return run_review(body.review, body.draft, body.limit)


if __name__ == "__main__":
    from fastapi.testclient import TestClient

    with TestClient(app) as client:
        print(client.get("/health").json())
        response = client.post("/review", json={"review": "배송 지연", "draft": "확인 중입니다."})
        print(response.status_code, response.json())
```

**실행 명령**

```powershell
python api.py
```

**실제 실행 결과**

```text
{'service': 'day50-review', 'ok': True}
200 {'status': 'approved', 'attempt': 2, 'issues': [], 'draft': '배송 문제로 불편을 드려 죄송합니다. 고객센터로 주문번호를 보내 주시면 확인하겠습니다.'}
```

첫 출력은 상태 확인 결과입니다. 두 번째 응답의 `attempt=2`는 초안을 한 번 고쳤다는 뜻입니다. `draft`에서 사과와 문의 방법이 추가된 위치를 찾으세요. 출력은 `.json()`으로 변환한 파이썬 딕셔너리라 작은따옴표와 `True`가 보입니다.

<a id="answer-3"></a>

#### 실습 미션

검사 한도 0, 문자열 `"2"`, 공백뿐인 리뷰, 정의하지 않은 `debug`를 하나씩 보내세요. 네 응답이 모두 422인지 확인하고 잘못된 필드와 오류 유형을 출력하세요.

<details>
<summary>정답 코드와 실행 결과 펼치기</summary>

**정답 파일**  [answer_03.py](docker_review_lab/answer_03.py)

```python
from fastapi.testclient import TestClient
from api import app

with TestClient(app) as client:
    for field, bad in [("limit", 0), ("limit", "2"), ("review", "  "), ("debug", True)]:
        body = {"review": "배송 지연", "draft": "확인 중", field: bad}
        response = client.post("/review", json=body)
        assert response.status_code == 422
        error = response.json()["detail"][0]
        assert error["loc"][-1] == field
        print(field, repr(bad), response.status_code, error["type"])
```

```powershell
python answer_03.py
```

**정답 실행 결과**

```text
limit 0 422 greater_than_equal
limit '2' 422 int_type
review '  ' 422 string_too_short
debug True 422 extra_forbidden
```

**풀이**  첫 두 건은 같은 `limit` 오류라도 원인이 다릅니다. 0은 범위, 문자열은 자료형 문제입니다. 공백은 제거 후 길이가 0이 되며 `debug`는 허용된 필드가 아닙니다. `detail[0].loc`의 마지막 값을 보면 어느 입력을 고칠지 알 수 있습니다.

</details>

### 확인 퀴즈와 해설 (5분)

**확인 퀴즈 1. `/health`가 성공하면 재작성 분기도 정상일까요?**

**정답**  재작성 요청을 따로 시험해야 합니다.

**해설**  상태 확인은 그래프를 호출하지 않습니다. 빠진 항목이 있는 문안을 `/review`로 보내고 검사 횟수가 2인지 확인하세요.

**확인 퀴즈 2. 답변이 담당자에게 이관됐는데 HTTP 200이 올 수 있나요?**

**정답**  네. 이 서비스는 검토를 완료하면 200을 반환합니다.

**해설**  검토의 결론은 응답 안의 `status`입니다. `escalated`는 요청을 정상 처리한 뒤 담당자 확인을 선택한 결과입니다.

---

<a id="lesson-4"></a>

## 4교시 · 로컬에서 네 가지 응답을 기준으로 기록하기 (50분)

**학습 목표**  컨테이너로 옮기기 전에 각 사례의 상태 코드·판정·검사 횟수를 고정합니다.

### 실무 상황 열기 (5분)

컨테이너에서 이상한 답이 왔습니다. 원래 코드에도 같은 문제가 있었는지 확인하려면 무엇을 미리 기록해야 할까요?

![웹툰 · 상자에 담기 전에 네 가지를 시험해요](images/webtoon/04-local.png)

**웹툰 읽기**  테스트 장비가 노트북에 직접 연결돼 있습니다. 첫 승인과 수정 후 승인을 구분하고, 마지막 컷에서는 담당자에게 전달할 건과 입력 자체를 고쳐야 할 건을 따로 봅니다.

### 쉬운 이론 (10분)

[FastAPI의 TestClient](https://fastapi.tiangolo.com/tutorial/testing/)로 앱을 같은 프로세스에서 호출합니다. 이때 포트를 열 필요가 없습니다. `CASES`의 한 행은 사례 이름, 요청 본문, 기대 HTTP 코드, 업무 상태, 검사 횟수 순서입니다. 테스트가 틀리면 `assert`에서 해당 사례 이름과 함께 중단됩니다.

![아키텍처 · 로컬에서 네 가지 응답을 기준으로 기록하기](images/architecture/04-local.png)

**구조도 읽기**  표를 한 줄씩 왼쪽에서 오른쪽으로 읽습니다. 마지막 행의 422는 입력 검사에서 끝났으므로 `status`와 `attempt` 값이 없습니다. 이 경우 오류 위치가 `draft`인지 검사합니다.

### 참여형 실습 (30분) · [local_checks.py](docker_review_lab/local_checks.py)

`local_checks.py`의 `check()`는 실제 HTTP 코드와 본문을 돌려줍니다. 8교시에서도 같은 함수를 사용하도록 요청을 보내는 `client`를 매개변수로 받습니다.

```python
from fastapi.testclient import TestClient
from api import app

READY = "불편을 드려 죄송합니다. 고객센터로 연락 주세요."
CASES = [
    ("즉시 승인", {"review": "배송 지연", "draft": READY}, 200, "approved", 1),
    ("수정 후 승인", {"review": "상품 파손", "draft": "무조건 환불"}, 200, "approved", 2),
    ("한도 소진", {"review": "배송 지연", "draft": "확인 중", "limit": 1}, 200, "escalated", 1),
    ("입력 오류", {"review": "배송 지연", "draft": "  "}, 422, None, None),
]


def check(client, case):
    name, payload, code, status, attempt = case
    response = client.post("/review", json=payload)
    data = response.json()
    assert response.status_code == code, name
    if code == 200:
        assert (data["status"], data["attempt"]) == (status, attempt), name
    else:
        assert data["detail"][0]["loc"][-1] == "draft", name
    return response.status_code, data


if __name__ == "__main__":
    with TestClient(app) as client:
        for case in CASES:
            code, data = check(client, case)
            print("PASS", case[0], code, data.get("status", "validation_error"))
```

**실행 명령**

```powershell
python local_checks.py
```

**실제 실행 결과**

```text
PASS 즉시 승인 200 approved
PASS 수정 후 승인 200 approved
PASS 한도 소진 200 escalated
PASS 입력 오류 422 validation_error
```

네 줄이 모두 `PASS`입니다. 첫 두 줄은 결과가 `approved`로 같아도 코드가 각각 1회와 2회를 확인합니다. 마지막 줄은 공백 초안을 예상대로 거절해 통과한 테스트입니다.

<a id="answer-4"></a>

#### 실습 미션

공감과 문의 안내가 모두 있는 `READY` 뒤에 ‘무조건 환불’을 추가하세요. 한도 1과 2에서 상태가 어떻게 바뀌는지, 최종 문안에 금칙 표현이 남아 있는지 확인하세요.

<details>
<summary>정답 코드와 실행 결과 펼치기</summary>

**정답 파일**  [answer_04.py](docker_review_lab/answer_04.py)

```python
from fastapi.testclient import TestClient
from local_checks import app, check, READY

with TestClient(app) as client:
    for limit in (1, 2):
        payload = {"review": "배송 지연", "draft": READY + " 무조건 환불", "limit": limit}
        status = "escalated" if limit == 1 else "approved"
        code, data = check(client, ("보상 단정", payload, 200, status, limit))
        print(limit, code, data["status"], data["issues"])
        assert ("무조건 환불" in data["draft"]) == (limit == 1)
```

```powershell
python answer_04.py
```

**정답 실행 결과**

```text
1 200 escalated ['보상 단정']
2 200 approved []
```

**풀이**  첫 번째는 더 고칠 수 없어 이관됩니다. 두 번째는 문안을 새로 작성해 금칙어가 사라졌습니다. 최종 문안까지 검사하면 상태만 `approved`로 바뀌는 오류도 찾을 수 있습니다.

</details>

### 확인 퀴즈와 해설 (5분)

**확인 퀴즈 1. 왜 정상 응답과 함께 422도 테스트하나요?**

**정답**  잘못된 입력을 거절하는 동작도 서비스 약속에 포함됩니다.

**해설**  공백 초안이 통과하면 형식 검사가 빠졌다는 뜻입니다. 어떤 필드가 문제인지도 확인해야 합니다.

**확인 퀴즈 2. 로컬 테스트만 통과하면 포트 연결도 확인된 것인가요?**

**정답**  포트 연결은 컨테이너 실행 후 검증합니다.

**해설**  TestClient는 앱을 직접 호출하므로 서버 시작 명령이나 Docker 포트 연결에 문제가 있어도 성공할 수 있습니다.

---

<a id="lesson-5"></a>

## 5교시 · Dockerfile 작성과 빌드 입력 선별 (50분)

**학습 목표**  앱 실행용 파일과 개발용 파일을 구분하고 Dockerfile의 각 줄을 설명합니다.

### 실무 상황 열기 (5분)

실습 폴더에는 정답과 테스트 파일도 있습니다. 서버에서 리뷰를 검사할 때 이 파일들이 모두 필요할까요?

![웹툰 · 이 상자에 꼭 들어갈 파일은 무엇일까요?](images/webtoon/05-dockerfile.png)

**웹툰 읽기**  첫 컷의 부품은 라이브러리입니다. 다음 컷에서는 설정 파일과 연습 자료를 빼고, 마지막에 컨테이너가 시작할 명령을 정합니다. 실제 포장에 해당하는 빌드는 다음 교시에서 합니다.

### 쉬운 이론 (10분)

`docker build`에 전달할 파일의 범위를 [빌드 컨텍스트](https://docs.docker.com/build/concepts/context/)라고 합니다. 이 실습은 `.dockerignore`의 `**`로 모두 제외한 뒤 `!`로 지정한 이름만 다시 포함합니다. 그중 `COPY`에 적은 세 파일만 `/app`에 복사합니다.

| 지시어 | 이 실습에서 하는 일 |
| --- | --- |
| `FROM`, `WORKDIR` | Python 기본 환경을 정하고 작업 위치를 `/app`으로 지정합니다. |
| `ENV` | 바이트코드 생성을 끄고 Python 출력을 즉시 보냅니다. |
| `COPY`, `RUN` | 목록을 복사하고 패키지를 설치한 뒤 앱 코드를 복사합니다. |
| `USER` | 이후 앱을 숫자 UID와 GID가 각각 10001인 사용자로 실행합니다. |
| `EXPOSE`, `CMD` | 컨테이너 수신 포트를 표시하고 시작 시 실행할 명령을 정합니다. |

`RUN`은 빌드 중 실행합니다. `CMD`는 실행할 때 쓸 기본 명령을 저장합니다. [Dockerfile 지시어 설명](https://docs.docker.com/reference/dockerfile/)에서 두 지시어의 역할을 비교해 보세요.

![아키텍처 · Dockerfile 작성과 빌드 입력 선별](images/architecture/05-dockerfile.png)

**구조도 읽기**  빨간 상자는 빌드 입력에서 제외됩니다. 오른쪽 초록 상자에는 앱이 사용할 세 파일이 보입니다. Dockerfile과 `.dockerignore`는 빌드 과정에서 읽지만 `/app`으로 복사하지 않습니다.

### 참여형 실습 (30분) · [05_context.py](docker_review_lab/05_context.py)

아래 세 파일을 차례로 읽고 `05_context.py`로 허용 목록과 실제 파일의 존재 여부를 대조합니다. 검사 코드는 이 수업의 단순한 파일명 규칙을 확인합니다. 임의의 `.dockerignore` 패턴을 모두 해석하는 도구는 아닙니다.

#### [requirements.txt](docker_review_lab/requirements.txt)

```text
fastapi==0.168.1
langgraph==1.3.3
pydantic==2.14.4
uvicorn==0.57.0
```

#### [.dockerignore](docker_review_lab/.dockerignore)

```text
**
!requirements.txt
!review_graph.py
!api.py
!Dockerfile
!.dockerignore
```

#### [Dockerfile](docker_review_lab/Dockerfile)

```dockerfile
FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY review_graph.py api.py ./
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
```

#### 빌드 입력 점검 프로그램

```python
from pathlib import Path

root = Path(__file__).resolve().parent
rules = (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
assert rules[0] == "**"
allowed = sorted(line[1:] for line in rules if line.startswith("!"))
assert allowed == [".dockerignore", "Dockerfile", "api.py", "requirements.txt", "review_graph.py"]
assert all((root / name).is_file() for name in allowed)
print("빌드 입력", ", ".join(allowed))
for line in (root / "requirements.txt").read_text(encoding="utf-8").splitlines():
    print("의존성", line)
```

**실행 명령**

```powershell
python 05_context.py
```

**실제 실행 결과**

```text
빌드 입력 .dockerignore, Dockerfile, api.py, requirements.txt, review_graph.py
의존성 fastapi==0.168.1
의존성 langgraph==1.3.3
의존성 pydantic==2.14.4
의존성 uvicorn==0.57.0
```

빌드 입력에는 다섯 항목이 있고 직접 지정한 의존성은 네 가지입니다. 로컬 테스트에서 쓰는 `httpx`는 `requirements-dev.txt`에 따로 지정했습니다. Docker에 전달할 목록과 `/app`의 실제 내용은 6교시에서 다시 대조합니다.

<a id="answer-5"></a>

#### 실습 미션

패키지 목록 복사 → 설치 → 앱 코드 복사 순서가 맞는지 줄 번호로 확인하세요. `.env`, `answer_05.py`, `api.py` 중 어떤 파일을 빌드 입력으로 허용했는지도 출력하세요.

<details>
<summary>정답 코드와 실행 결과 펼치기</summary>

**정답 파일**  [answer_05.py](docker_review_lab/answer_05.py)

```python
from pathlib import Path

root = Path(__file__).resolve().parent
lines = (root / "Dockerfile").read_text(encoding="utf-8").splitlines()
deps = lines.index("COPY requirements.txt .")
install = next(i for i, line in enumerate(lines) if "pip install" in line)
source = lines.index("COPY review_graph.py api.py ./")
assert deps < install < source
print("줄 번호", deps + 1, install + 1, source + 1)

rules = (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
assert rules[0] == "**"
for name in (".env", "answer_05.py", "api.py"):
    included = "!" + name in rules
    print(name, "포함" if included else "제외")
    assert included == (name == "api.py")
```

```powershell
python answer_05.py
```

**정답 실행 결과**

```text
줄 번호 4 5 6
.env 제외
answer_05.py 제외
api.py 포함
```

**풀이**  4·5·6번째 줄이 순서대로 실행됩니다. 의존성 목록이 그대로라면 앱 코드만 수정했을 때 앞쪽 패키지 설치 단계의 캐시를 재사용할 수 있습니다. [Docker 빌드 캐시 설명](https://docs.docker.com/build/cache/optimize/)에서 자주 바뀌는 파일을 뒤에 복사하는 이유를 확인할 수 있습니다.

</details>

### 확인 퀴즈와 해설 (5분)

**확인 퀴즈 1. `requirements.txt`를 앱보다 먼저 복사하는 이유는 무엇인가요?**

**정답**  앱만 바꿨을 때 의존성 설치 결과를 재사용하기 위해서입니다.

**해설**  모든 파일을 한꺼번에 복사하면 앱을 한 줄 수정해도 그 복사 단계 이후의 패키지 설치를 다시 수행할 수 있습니다.

**확인 퀴즈 2. `.dockerignore`에 허용한 다섯 파일이 모두 `/app`에 생길까요?**

**정답**  이 Dockerfile은 세 파일만 `/app`에 복사합니다.

**해설**  허용 목록은 빌드에서 읽을 파일의 범위이고 `COPY`는 이미지 안에 넣을 파일을 지정합니다. 두 목록의 목적이 다릅니다.

---

<a id="lesson-6"></a>

## 6교시 · 리뷰 서비스 이미지 빌드와 내부 검증 (50분)

**학습 목표**  이미지에 태그를 붙여 빌드하고 설정과 실제 실행 환경을 대조합니다.

### 실무 상황 열기 (5분)

팀원이 ‘빌드가 끝났다’고 말했습니다. 지금 브라우저에서 요청을 보내기 전에 무엇을 더 해야 할까요?

![웹툰 · 설계도가 실행 이미지가 되는 순간](images/webtoon/06-build.png)

**웹툰 읽기**  첫 컷의 작은 공장이 Docker 빌더입니다. 준비한 파일과 설계도를 받아 층을 쌓고 마지막에 이름표를 붙입니다. 완성된 이미지는 프로그램을 시작하기 위한 재료입니다.

### 쉬운 이론 (10분)

`docker build -t day50-review:1.0 .`에서 `-t` 뒤에는 이미지 이름과 태그가 오고, 마지막 점은 현재 폴더를 뜻합니다. `docker image inspect`로 이미지의 설정을 읽을 수 있습니다. `day50-review:1.0`은 이 수업에서 정한 이름이므로 같은 태그로 다시 빌드하면 그 태그가 새 결과를 가리킬 수 있습니다.

![아키텍처 · 리뷰 서비스 이미지 빌드와 내부 검증](images/architecture/06-build.png)

**구조도 읽기**  위쪽은 빌드, 아래쪽은 확인 과정입니다. 오른쪽 `inspect`에서 본 설정을 왼쪽의 일회성 Python 실행 결과와 대조하세요. API를 시작하지 않고 내부에서 확인용 명령 하나만 실행할 수 있습니다.

### 참여형 실습 (30분) · [06_build.py](docker_review_lab/06_build.py)

`Path(__file__).resolve().parent`로 빌드 폴더를 선택합니다. `subprocess.run(..., check=True)`는 빌드가 실패하면 다음 확인 작업으로 넘어가지 않습니다. 빌드 로그에서 `COPY`, `RUN`, 이미지 이름을 찾아보세요.

아래 파이썬 파일이 실행할 Docker 명령을 먼저 살펴보세요. 두 방법 중 하나로 빌드하면 됩니다.

```powershell
docker build -t day50-review:1.0 .
docker image inspect day50-review:1.0 --format "{{index .RepoTags 0}} | {{.Os}}/{{.Architecture}} | {{.Config.WorkingDir}} | {{.Config.User}}"
```

```python
import subprocess
from pathlib import Path

IMAGE = "day50-review:1.0"
root = Path(__file__).resolve().parent
subprocess.run(["docker", "build", "-t", IMAGE, "."], cwd=root, check=True)
subprocess.run(["docker", "image", "inspect", IMAGE, "--format",
                "{{index .RepoTags 0}} | {{.Os}}/{{.Architecture}} | {{.Config.WorkingDir}} | {{.Config.User}}"],
               check=True)
```

**실행 명령**

```powershell
python 06_build.py
```

**실제 실행 결과 중 빌드 완료와 설정 확인 부분**

```text
#10 naming to docker.io/library/day50-review:1.0 done
#10 unpacking to docker.io/library/day50-review:1.0 2.1s done
day50-review:1.0 | linux/amd64 | /app | 10001:10001
```

`naming`은 태그가 붙었다는 뜻이고, `unpacking`은 로컬에서 사용할 수 있게 이미지가 풀리는 과정입니다. 마지막 줄에서 Linux amd64용 이미지, 작업 폴더 `/app`, 실행 사용자 `10001:10001`을 확인했습니다. 다른 CPU나 캐시 상태에서는 아키텍처, 단계 번호, 소요 시간이 달라질 수 있습니다.

<a id="answer-6"></a>

#### 실습 미션

웹 서버 대신 짧은 Python 검사 명령을 실행하세요. 컨테이너 실행 사용자의 UID·GID와 `/app`의 모든 항목을 출력하고, 의도한 세 파일만 있는지 검사하세요.

<details>
<summary>정답 코드와 실행 결과 펼치기</summary>

**정답 파일**  [answer_06.py](docker_review_lab/answer_06.py)

```python
import subprocess

script = """
import os
from pathlib import Path
files = sorted(p.name for p in Path('/app').iterdir())
print('UID', os.getuid(), 'GID', os.getgid())
print('앱 폴더', files)
assert (os.getuid(), os.getgid()) == (10001, 10001)
assert files == ['api.py', 'requirements.txt', 'review_graph.py']
"""
subprocess.run(["docker", "run", "--rm", "--network", "none",
                "day50-review:1.0", "python", "-c", script], check=True)
```

```powershell
python answer_06.py
```

**정답 실행 결과**

```text
UID 10001 GID 10001
앱 폴더 ['api.py', 'requirements.txt', 'review_graph.py']
```

**풀이**  사용자와 그룹 번호가 모두 10001입니다. `/app` 안에는 `api.py`, `requirements.txt`, `review_graph.py`만 있었습니다. 이 결과가 확인하는 범위는 `/app` 바로 아래의 목록입니다. `--network none`으로 포트 없이 검사하고 `--rm`으로 끝난 컨테이너를 제거했습니다.

</details>

### 확인 퀴즈와 해설 (5분)

**확인 퀴즈 1. 이미지 빌드가 성공했는데 `/health`가 열리지 않는 이유는 무엇인가요?**

**정답**  서버를 실행하고 호스트 포트를 연결해야 합니다.

**해설**  빌드는 실행에 필요한 파일과 설정을 저장합니다. 7교시에서 `docker run`을 호출할 때 기본 시작 명령이 실행됩니다.

**확인 퀴즈 2. 3교시의 `api.py`를 고치면 기존 이미지도 즉시 바뀔까요?**

**정답**  새 이미지로 빌드한 뒤 새 컨테이너를 만들어야 합니다.

**해설**  이 예제는 빌드 시점의 파일을 복사합니다. 로컬 폴더를 실행 중인 컨테이너와 연결해 두지 않았습니다.

---

<a id="lesson-7"></a>

## 7교시 · 컨테이너 실행과 호스트 포트 연결 (50분)

**학습 목표**  실제 HTTP 요청을 컨테이너에 전달하고 서비스 상태와 검토 결과를 확인합니다.

### 실무 상황 열기 (5분)

서비스는 8000번에서 기다린다는데 브라우저 주소에는 왜 18550을 쓸까요? 요청을 보내는 쪽에서 그림의 선을 따라가 보세요.

![웹툰 · 내 PC의 18550번에서 어디로 연결될까요?](images/webtoon/07-port.png)

**웹툰 읽기**  노트북에 꽂힌 케이블 끝은 18550이고, 상자 안쪽 끝은 8000입니다. 마지막 컷의 봉투는 검토가 끝난 실제 HTTP 응답입니다.

### 쉬운 이론 (10분)

`-p 127.0.0.1:18550:8000`은 내 PC의 루프백 주소 18550번을 컨테이너의 8000번과 잇습니다. Uvicorn은 컨테이너 안에서 `0.0.0.0:8000`으로 대기합니다. PC에서 사용하는 주소는 `http://127.0.0.1:18550`입니다. [Docker 포트 연결 설명](https://docs.docker.com/engine/network/port-publishing/)과 [EXPOSE 지시어](https://docs.docker.com/reference/dockerfile/#expose)를 함께 읽어 보세요.

`docker run -d`가 ID를 반환해도 앱이 준비되는 데 시간이 걸릴 수 있습니다. `running()`은 `/health`에서 서비스 이름까지 확인하고 나서 검토 요청을 보냅니다. 연결 오류가 있으면 0.5초 간격으로 최대 60번 시도합니다.

![아키텍처 · 컨테이너 실행과 호스트 포트 연결](images/architecture/07-port.png)

**구조도 읽기**  위쪽 화살표는 호스트에서 앱까지의 요청, 아래쪽은 JSON이 돌아오는 길입니다. 서버 응답을 받은 뒤 `finally`에서 이번 실행의 ID만 중지하고, `--rm` 옵션으로 종료된 컨테이너를 정리합니다.

### 참여형 실습 (30분) · [serve.py](docker_review_lab/serve.py)

`@contextmanager`는 `with running()` 블록 앞뒤에서 시작과 종료를 처리합니다. `httpx.Client`는 실제 TCP 연결로 요청합니다. 먼저 자동 실습을 끝낸 뒤 아래의 수동 실습을 진행하세요.

```python
import subprocess
import time
from contextlib import contextmanager
import httpx

IMAGE = "day50-review:1.0"


def docker(*args):
    return subprocess.check_output(["docker", *args], encoding="utf-8").strip()


@contextmanager
def running(port=18550):
    cid = docker("run", "-d", "--rm", "--label", "lab=day50-review",
                 "-p", f"127.0.0.1:{port}:8000", IMAGE)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False,
                          timeout=3) as client:
            for _ in range(60):
                try:
                    response = client.get("/health")
                    if response.status_code == 200 and response.json().get("service") == "day50-review":
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.5)
            else:
                raise RuntimeError("API 준비 실패: " + docker("logs", "--tail", "10", cid))
            yield client
    finally:
        docker("stop", "-t", "5", cid)  # 이번 호출이 만든 ID만 종료


if __name__ == "__main__":
    with running() as client:
        print("127.0.0.1:18550 -> 8000", client.get("/health").json())
        result = client.post("/review", json={"review": "상품 파손", "draft": "무조건 환불"})
        result.raise_for_status()
        print(result.status_code, result.json())
        assert result.json()["attempt"] == 2 and result.json()["status"] == "approved"
    print("실습 컨테이너 종료")
```

**실행 명령**

```powershell
python serve.py
```

**실제 실행 결과**

```text
127.0.0.1:18550 -> 8000 {'service': 'day50-review', 'ok': True}
200 {'status': 'approved', 'attempt': 2, 'issues': [], 'draft': '파손 문제로 불편을 드려 죄송합니다. 고객센터로 주문번호를 보내 주시면 확인하겠습니다.'}
실습 컨테이너 종료
```

호스트 18550번에서 상태 응답이 왔습니다. 파손 문의의 ‘무조건 환불’ 초안은 두 번째 검사에서 승인됐습니다. 원래 문안의 단정이 사라지고 주문번호를 보낼 곳이 추가됐습니다. 마지막 줄이 보이면 서버가 종료됐으므로 브라우저에서 다시 열려면 아래 수동 실행을 사용하세요.

#### 직접 브라우저에서 확인하기

자동 실습이 끝난 뒤 서버를 켜 둔 채 시험하려면 첫 번째 터미널에서 아래 명령을 실행하세요. `-d` 없이 실행하므로 이 창에 서버 로그가 나옵니다.

```powershell
docker run --rm -p 127.0.0.1:18550:8000 day50-review:1.0
```

브라우저에서 [상태 확인](http://127.0.0.1:18550/health) 또는 [API 문서](http://127.0.0.1:18550/docs)를 엽니다. 두 번째 터미널에서 아래 요청을 보내고 반환된 문안을 확인해 보세요.

```powershell
$body = @{ review = '상품 파손'; draft = '무조건 환불'; limit = 2 } | ConvertTo-Json
Invoke-RestMethod -Uri 'http://127.0.0.1:18550/review' -Method Post -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

확인이 끝나면 첫 번째 터미널에서 **Ctrl+C** 로 서버를 중지하세요. 이후 8교시에서 같은 호스트 포트를 다시 사용합니다.

이번 수동 점검에서 API 문서의 응답은 200이었습니다. PowerShell로 보낸 파손 요청의 출력도 아래와 같이 확인했습니다.

```text
status   attempt issues draft
------   ------- ------ -----
approved       2 {}     파손 문제로 불편을 드려 죄송합니다. 고객센터로 주문번호를 보내 주시면 확인하겠습니다.
```

<a id="answer-7"></a>

#### 실습 미션

컨테이너 쪽은 8000번으로 두고 호스트를 18551번으로 바꾸세요. 정상 경로, 존재하지 않는 경로, 잘못된 입력을 각각 요청해 200·404·422를 구분하세요.

<details>
<summary>정답 코드와 실행 결과 펼치기</summary>

**정답 파일**  [answer_07.py](docker_review_lab/answer_07.py)

```python
from serve import running

with running(port=18551) as client:
    print("호스트 18551 -> 컨테이너 8000")
    for path in ("/health", "/missing"):
        res = client.get(path)
        print(path, res.status_code)
        assert res.status_code == (200 if path == "/health" else 404)
    res = client.post("/review", json={"review": "파손", "draft": ""})
    print("/review", res.status_code)
    assert res.status_code == 422
```

```powershell
python answer_07.py
```

**정답 실행 결과**

```text
호스트 18551 -> 컨테이너 8000
/health 200
/missing 404
/review 422
```

**풀이**  `/health`의 200은 연결과 응답 성공을 확인합니다. `/missing`의 404는 경로를 찾지 못했다는 뜻입니다. `/review`의 422는 경로를 찾았지만 빈 초안이 허용되지 않았다는 뜻입니다. 두 오류 모두 서버로부터 응답을 받았습니다.

</details>

### 확인 퀴즈와 해설 (5분)

**확인 퀴즈 1. Dockerfile의 `EXPOSE 8000`만으로 PC에서 접속할 수 있나요?**

**정답**  실습에서는 `docker run`에 `-p`도 지정해야 합니다.

**해설**  `EXPOSE`는 내부 수신 포트를 알려 줍니다. PC의 어느 주소와 포트로 접속할지는 실행할 때 지정합니다.

**확인 퀴즈 2. 호스트 18550번을 다른 프로그램이 쓰고 있으면 어떻게 하나요?**

**정답**  사용 가능한 호스트 포트로 바꾸고 요청 주소도 맞춥니다.

**해설**  예를 들어 `127.0.0.1:18551:8000`으로 연결하면 클라이언트는 18551번을 사용합니다. 내부 8000번은 유지합니다.

---

<a id="lesson-8"></a>

## 8교시 · 로컬·컨테이너 응답 대조와 재실행 (50분)

**학습 목표**  동일한 요청의 HTTP 코드와 JSON 전체를 두 환경에서 비교하고 재실행 결과를 확인합니다.

### 실무 상황 열기 (5분)

첫 실행은 성공했습니다. 컨테이너를 새로 띄워도 승인과 이관, 입력 오류가 그대로 나올지 검증해 봅시다.

![웹툰 · 새 상자로 바꿔도 결과가 같을까요?](images/webtoon/08-parity.png)

**웹툰 읽기**  같은 봉투를 양쪽에 보낸 뒤 응답지를 나란히 둡니다. 세 번째 컷에서 사용을 마친 컨테이너를 정리해도 선반 위 이미지는 남습니다. 새 실행에서도 같은 기준을 적용할 수 있습니다.

### 쉬운 이론 (10분)

4교시의 네 요청에 대해 `TestClient` 결과를 먼저 얻습니다. `check()`가 기대한 상태 코드와 판정을 확인하고 `(HTTP 코드, JSON 본문)`을 반환합니다. 이어서 컨테이너를 두 번 새로 만들고 같은 네 건을 순서대로 보냅니다. 한 번 비교할 때마다 문안과 `issues`까지 대조합니다.

이 방식은 같은 입력에서 같은 결과가 나오는 이번 규칙형 예제에 알맞습니다. 생성 모델을 연결한 수업으로 확장하면 문장 전체의 일치 여부와 별개로 필수 필드, 금칙어, 이관 조건 같은 기준을 검사하세요.

![아키텍처 · 로컬·컨테이너 응답 대조와 재실행](images/architecture/08-parity.png)

**구조도 읽기**  두 경로가 합쳐지는 지점이 `assert left == right`입니다. 컨테이너 쪽 요청은 네 건씩 두 번, 총 여덟 건입니다. 로컬 기준 네 건과 준비 확인용 `/health` 호출은 이 숫자에서 제외합니다.

### 참여형 실습 (30분) · [08_compare.py](docker_review_lab/08_compare.py)

`local_checks.py`에서 입력 목록과 검사 함수를, `serve.py`에서 컨테이너 실행 도구를 가져옵니다. 6교시의 이미지가 준비돼 있고 별도 수동 서버가 정지돼 있어야 합니다.

```python
from fastapi.testclient import TestClient
from local_checks import app, CASES, check
from serve import running

with TestClient(app) as local:
    expected = [check(local, case) for case in CASES]

for round_no in (1, 2):
    with running() as remote:
        actual = [check(remote, case) for case in CASES]
        for case, left, right in zip(CASES, expected, actual):
            assert left == right, case[0]
            print(round_no, case[0], right[0], "일치")
    print(f"{round_no}번째 컨테이너 종료")
print("PASS 8/8")
```

**실행 명령**

```powershell
python 08_compare.py
```

**실제 실행 결과**

```text
1 즉시 승인 200 일치
1 수정 후 승인 200 일치
1 한도 소진 200 일치
1 입력 오류 422 일치
1번째 컨테이너 종료
2 즉시 승인 200 일치
2 수정 후 승인 200 일치
2 한도 소진 200 일치
2 입력 오류 422 일치
2번째 컨테이너 종료
PASS 8/8
```

두 번 모두 정상 세 건과 입력 오류 한 건의 결과가 일치했습니다. `422`도 예상된 입력 거절이므로 성공입니다. 각 회차가 끝나면 해당 컨테이너를 종료하고 다음 회차에는 같은 이미지로 새로 시작합니다.

<a id="answer-8"></a>

#### 실습 미션

‘결제 오류’에 사과와 고객센터 안내를 모두 넣어 요청하세요. 두 번의 독립 실행에서 미지원 주제 한 가지로만 이관되는지 로컬 결과와 대조하세요.

<details>
<summary>정답 코드와 실행 결과 펼치기</summary>

**정답 파일**  [answer_08.py](docker_review_lab/answer_08.py)

```python
from fastapi.testclient import TestClient
from local_checks import app, check, READY
from serve import running

extra = ("내용 확인 필요", {"review": "결제 오류", "draft": READY}, 200, "escalated", 1)
with TestClient(app) as local:
    expected = check(local, extra)
assert expected[1]["issues"] == ["담당자 확인"]

for n in (1, 2):
    with running() as remote:
        actual = check(remote, extra)
        assert actual == expected
        print(n, actual[0], actual[1]["status"], actual[1]["issues"], "일치")
```

```powershell
python answer_08.py
```

**정답 실행 결과**

```text
1 200 escalated ['담당자 확인'] 일치
2 200 escalated ['담당자 확인'] 일치
```

**풀이**  두 번 모두 200 응답에 `escalated`와 `['담당자 확인']`이 담겼습니다. 사과와 문의 경로가 이미 있어 이관의 원인은 주제 한 가지뿐입니다. 이 두 번은 기본 8건에 더해 별도로 수행한 비교입니다.

</details>

### 확인 퀴즈와 해설 (5분)

**확인 퀴즈 1. `PASS 8/8`은 서로 다른 고객 요청 여덟 건을 뜻하나요?**

**정답**  서로 다른 요청 네 건을 두 번씩 비교한 결과입니다.

**해설**  컨테이너를 새로 시작할 때마다 같은 기준을 재사용하므로 한 번만 통과한 경우와 구분할 수 있습니다.

**확인 퀴즈 2. 상태 코드 200끼리만 비교하면 어떤 오류를 놓칠까요?**

**정답**  잘못된 이관, 재검사 누락, 문안 차이를 놓칠 수 있습니다.

**해설**  승인과 담당자 이관 모두 200입니다. `status`, `attempt`, `issues`, `draft`까지 확인해야 같은 결과라고 판단할 수 있습니다.

---

## 마무리 점검

| 직접 설명해 볼 내용 | 모범 답안 |
| --- | --- |
| 이미지와 컨테이너 | 이미지는 실행할 파일과 기본 설정을 담고, 컨테이너는 그 이미지로 만든 독립 실행 단위입니다. |
| 빌드 입력과 복사 파일 | Docker가 읽을 수 있는 다섯 파일 중 앱 폴더에 복사한 파일은 세 개입니다. |
| 내부·외부 포트 | PC는 18550번에 요청하고 Docker가 컨테이너의 8000번으로 전달합니다. |
| 검토 결과 읽기 | HTTP 200이면 본문의 `status`를 읽어 승인과 이관을 구별합니다. |
| 새로 시작해도 같은지 확인하기 | 로컬에서 정한 요청 네 가지를 새 컨테이너 두 개에 차례대로 보내 코드와 본문을 비교합니다. |

**실습 후 확인**  아래 첫 명령은 자동 실습의 라벨이 달린 컨테이너를 조회합니다. 이번 실행에서는 남은 항목이 없었습니다. 두 번째 명령으로 다음 실습에 재사용할 이미지를 확인할 수 있습니다.

```powershell
docker ps -a --filter label=lab=day50-review
docker image ls day50-review:1.0
```

### 실행이 막힐 때

| 증상 | 먼저 확인할 곳 | 해결 방법 |
| --- | --- | --- |
| Client만 나오고 Server 연결 실패 | Docker Desktop 상태와 `docker context show` | Docker Desktop을 시작하고 Linux 엔진이 준비된 뒤 `docker version`을 다시 확인합니다. |
| 모듈을 찾지 못함 | 터미널의 Python과 작업 폴더 | 가상환경을 활성화한 뒤 실습 폴더에서 `python -m pip install -r requirements-dev.txt`를 실행합니다. |
| 기본 이미지나 패키지 다운로드 실패 | 네트워크와 빌드 로그의 첫 오류 | `docker pull python:3.13-slim`을 먼저 확인한 뒤 6교시 빌드를 다시 실행합니다. |
| 포트 사용 중 | 7교시 수동 실행 창 | 직접 시작한 서버를 Ctrl+C로 종료합니다. 다른 프로그램이 사용하는 포트라면 사용 가능한 호스트 포트로 바꾸세요. |
| 로컬과 컨테이너 결과가 다름 | 원본 앱 변경 시점과 이미지 태그 | 4교시의 기준을 먼저 확인하고, 6교시에서 이미지를 다시 빌드한 후 8교시를 실행합니다. |

다음 수업에서는 오늘 확인한 컨테이너를 AWS EC2에서 실행할 때 서버와 외부 네트워크를 어떻게 연결할지 다룹니다.
