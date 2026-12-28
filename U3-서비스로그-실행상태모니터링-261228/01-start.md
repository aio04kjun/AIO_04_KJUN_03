# 1교시 | FastAPI와 SQLite 시작하기

![첫 상태 확인](flow/01-start.png)

**50분 · 오늘 할 일**　서버를 켜서 빈 메모 테이블을 만들고 브라우저에서 상태를 확인한다.

[전체 지도](readme.md) · [환경 준비](readme.md#setup)　|　명령은 `memo_lab` 폴더에서 실행합니다.

## 1. 먼저 예상하기 · 5분

아직 한 건도 등록하지 않았습니다. 메모가 0개라면 서버가 고장 난 것일까요? 짝과 ‘비어 있는 경우’와 ‘열 수 없는 경우’를 구분해 보세요.

## 2. 필요한 이론 · 10분

브라우저가 주소를 요청하면 **Uvicorn**이 요청을 받아 **FastAPI**에 전달합니다. FastAPI는 주소에 맞는 Python 함수를 실행합니다. 오늘 만들 `/health`는 SQLite 테이블을 읽어 보고 성공하면 `{"ok":true}`를 돌려줍니다.

**SQLite**는 파일 하나에 데이터를 저장합니다. Python에 `sqlite3`가 들어 있어 별도 DB 서버를 켤 필요가 없습니다. `memo.db` 안의 `memos` 테이블은 두 열만 사용합니다.

| id | text |
| --- | --- |
| 1 | 우유 사기 |
| 2 | 로그 읽기 |

이 표는 다음 시간에 만들 예입니다. 지금은 두 열의 이름만 정합니다. `id`는 메모를 구분하는 번호입니다. 같은 내용을 두 번 적어도 서로 다른 행이 됩니다.

## 3. 같이 실습하기 · 30분

### A. 준비 확인 · 5분

[처음 설치](readme.md#setup)를 마치고 VS Code에서 [01_start.py](memo_lab/01_start.py)를 엽니다. 첫 교시에는 홈페이지 대신 상태 확인 주소를 사용합니다.

### B. 코드 따라 쓰기 · 10분

```python
import sqlite3
from contextlib import closing
from fastapi import FastAPI

app = FastAPI()


def query(sql, values=()):
    with closing(sqlite3.connect("memo.db")) as db:
        rows = db.execute(sql, values).fetchall()
        db.commit()
        return rows


query("CREATE TABLE IF NOT EXISTS memos (id INTEGER PRIMARY KEY, text TEXT NOT NULL)")


@app.get("/health")
def health():
    query("SELECT id FROM memos LIMIT 1")
    return {"ok": True}
```

- `query`는 파일 열기 → SQL 실행 → 결과 받기 → 저장을 한 번에 처리합니다. `closing`은 작업이 끝나면 DB 연결을 닫습니다.
- `CREATE TABLE IF NOT EXISTS`는 테이블이 없을 때만 만듭니다. 서버를 껐다 켜도 기존 행은 남습니다.
- `SELECT ... LIMIT 1`은 최대 한 행만 읽습니다. 한 행도 없으면 빈 목록이 돌아오고 조회는 성공합니다.

### C. 서버 실행 · 10분

```powershell
.\.venv\Scripts\python.exe -m uvicorn 01_start:app --port 18500
```

`01_start:app`에서 왼쪽은 파일 이름 `01_start.py`, 오른쪽은 그 안의 `app = FastAPI()`입니다. 터미널을 열어 둔 채 [상태 확인](http://127.0.0.1:18500/health)을 엽니다.

```json
{"ok":true}
```

왼쪽 파일 목록에 `memo.db`가 생겼는지 보고, 브라우저를 한 번 새로고침하세요. 터미널에 `GET /health`와 `200 OK`가 다시 나타납니다.

### 마지막 5분은 짝과 바꿔서 실습

브라우저에서 주소 끝의 /health를 지워 첫 화면을 열어 보세요. 다시 /health를 붙이면 어떻게 달라지나요?

<details>
<summary>미션 확인 기준</summary>

1교시에는 첫 화면 경로를 아직 만들지 않아 /는 404입니다. /health는 200입니다. 주소마다 실행되는 함수가 다릅니다.

</details>

## 4. 확인 퀴즈 · 5분

① 메모가 0개이면 /health가 실패하나요? ② 01_start:app의 app은 어떤 이름인가요?

<details>
<summary>정답과 해설</summary>

① 테이블 조회가 가능하므로 성공합니다. ② 01_start.py에서 만든 FastAPI 객체의 변수명입니다.

</details>

**다음 단계**　터미널에서 Ctrl+C를 눌러 서버를 끄세요. 다음 시간에는 같은 포트로 메모 등록 화면을 엽니다.

[목차](readme.md) · [2교시 →](02-create-read.md)
