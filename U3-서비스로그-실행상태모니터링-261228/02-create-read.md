# 2교시 | 메모 등록과 조회

![브라우저에서 등록하고 다시 읽기](flow/02-create-read.png)

**50분 · 오늘 할 일**　한글 메모 두 개를 등록하고 새로고침 후에도 남아 있는지 확인한다.

[전체 지도](readme.md) · [환경 준비](readme.md#setup)　|　명령은 `memo_lab` 폴더에서 실행합니다.

## 1. 먼저 예상하기 · 5분

등록 버튼을 한 번 눌렀는데 요청 로그가 두 줄 생겼습니다. 두 번 저장된 것일까요?

## 2. 필요한 이론 · 10분

CRUD의 C는 Create(등록), R은 Read(조회)입니다. 화면은 [index.html](memo_lab/index.html), 요청 처리는 [02_create_read.py](memo_lab/02_create_read.py)가 담당합니다.

| 순서 | 브라우저와 서버 사이 | SQLite에서 하는 일 |
| --- | --- | --- |
| 1 | GET / 로 첫 화면 열기 | SELECT로 목록 읽기 |
| 2 | POST /add 로 입력 보내기 | INSERT로 한 행 추가 |
| 3 | 서버가 303으로 / 를 안내 | 저장은 이미 끝남 |
| 4 | 브라우저가 GET / 요청 | 최신 목록 다시 읽기 |

HTML의 `name="text"`와 Python의 `text`가 한 쌍입니다. `Form(...)`은 폼에서 값을 꺼냅니다. `?`는 SQL에 값을 넣을 자리입니다. 값을 별도로 전달하면 따옴표가 들어간 메모도 처리할 수 있습니다.

## 3. 같이 실습하기 · 30분

### A. 화면에서 요청 경로 찾기 · 5분

[index.html](memo_lab/index.html)에서 `action="/add"`와 `name="text"`를 찾으세요. 폼 전송 방식은 POST입니다. 화면의 색상과 배치 코드는 그대로 두어도 됩니다.

### B. 1교시에 추가된 함수 두 개 읽기 · 10분

아래는 [02_create_read.py](memo_lab/02_create_read.py)의 뒷부분입니다. 파일 앞부분의 import와 DB 준비 코드를 포함한 완성 파일을 실행합니다.

```python
@app.get("/")
def home(request: Request):
    memos = query("SELECT id, text FROM memos ORDER BY id DESC")
    return templates.TemplateResponse(
        request=request, name="index.html",
        context={"memos": memos, "server": gethostname(), "editable": False}
    )


@app.post("/add")
def add(text: str = Form(...)):
    if not text.strip():
        raise HTTPException(400, "메모를 입력하세요.")
    query("INSERT INTO memos(text) VALUES (?)", (text.strip(),))
    print("CREATE", flush=True)
    return RedirectResponse("/", status_code=303)
```

`ORDER BY id DESC`는 번호가 큰 메모를 먼저 보여 줍니다. `(text.strip(),)`의 마지막 쉼표는 한 값을 담은 튜플을 만듭니다. `editable=False`라서 아직 수정과 삭제 버튼을 숨깁니다.

### C. 두 행 저장하기 · 10분

1교시 서버를 Ctrl+C로 종료한 뒤 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m uvicorn 02_create_read:app --port 18500
```

1. [한 줄 메모](http://127.0.0.1:18500/)에서 **우유 사기**를 입력하고 등록합니다.
2. **로그 읽기**를 입력하고 등록합니다.
3. 새로고침하고 위에서부터 읽습니다. 새 DB에서 시작했다면 `#2 로그 읽기`, `#1 우유 사기`가 보입니다.
4. 터미널에서 `CREATE` 다음에 `POST /add … 303`, `GET / … 200`을 찾습니다.

### 마지막 5분은 짝과 바꿔서 실습

공백 세 칸만 입력해 등록하세요. 오류가 나오면 브라우저 뒤로 가기로 돌아가 목록 수를 확인하세요.

<details>
<summary>미션 확인 기준</summary>

공백만 남은 입력은 서버에서 400으로 거절합니다. 두 행은 그대로입니다. 입력 칸이 완전히 비어 있으면 브라우저가 먼저 전송을 막습니다.

</details>

## 4. 확인 퀴즈 · 5분

① 등록 후 303이 보이면 저장 실패인가요? ② 새로고침으로 메모가 늘지 않는 이유는 무엇인가요?

<details>
<summary>정답과 해설</summary>

① 303은 목록으로 다시 이동하라는 응답입니다. ② 현재 페이지의 요청은 GET이므로 목록을 읽기만 합니다.

</details>

**다음 단계**　Ctrl+C로 서버를 끄고 memo.db는 그대로 두세요. 3교시가 이 두 행을 사용합니다.

[← 1교시](01-start.md) · [목차](readme.md) · [3교시 →](03-update-delete.md)
