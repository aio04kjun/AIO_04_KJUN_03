# 6교시 | 밖에서 실시간 로그 읽기

![메모 한 건이 로그로 보이기까지](flow/06-logs.png)

**50분 · 오늘 할 일**　docker logs -f로 메모 변경을 따라가고 최근 로그를 PC 파일로 저장한다.

[전체 지도](readme.md) · [환경 준비](readme.md#setup)　|　명령은 `memo_lab` 폴더에서 실행합니다.

## 1. 먼저 예상하기 · 5분

한 명이 브라우저를 보고 다른 한 명은 터미널만 봅니다. 로그만 보고 상대가 어떤 버튼을 눌렀는지 맞혀 보세요.

## 2. 필요한 이론 · 10분

[03_update_delete.py](memo_lab/03_update_delete.py)의 `print`는 변경 동작을 표준 출력에 씁니다. `flush=True`는 버퍼에 쌓인 출력을 바로 내보냅니다. Uvicorn은 요청 경로와 상태 코드도 남깁니다. Docker가 컨테이너의 표준 출력과 표준 오류를 수집하며, 이 실습에서는 PC의 Docker CLI로 읽습니다.

| 찾아볼 줄 | 의미 |
| --- | --- |
| CREATE | 등록 처리 |
| UPDATE 1 | 1번 수정 요청 처리 |
| DELETE 1 | 1번 삭제 요청 처리 |
| POST /add … 303 | 등록 뒤 목록으로 이동 안내 |
| GET / … 200 | 목록 조회 성공 |

등록 버튼 한 번에 앱 메시지, POST, GET이 함께 보일 수 있습니다. 로그 줄 수와 등록 건수는 다릅니다. 메모 본문은 직접 출력하지 않습니다. [Docker 로그 안내](https://docs.docker.com/engine/logging/)

## 3. 같이 실습하기 · 30분

**6교시 실습 파일**　[06_logs.ps1](memo_lab/06_logs.ps1)

다음 명령으로 B의 실시간 조회를 시작할 수 있습니다. 같은 작업을 직접 하려면 아래 B의 Docker 명령을 사용하세요.

```powershell
.\06_logs.ps1
```

Ctrl+C로 조회를 마친 뒤, 아래 명령을 실행하면 C와 같은 방식으로 최근 20줄을 memo1.log에 저장합니다.

```powershell
.\06_logs.ps1 -Save
```

### A. 이미 지나간 기록 읽기 · 5분

왼쪽에 [memo1 웹](http://127.0.0.1:18501/), 오른쪽에 **PC PowerShell**을 둡니다.

```powershell
docker logs --tail 10 memo1
```

최근 기록을 보고 프롬프트가 돌아옵니다. 브라우저가 자동으로 요청한 `/favicon.ico`에 404가 보일 수 있습니다. 탭 아이콘 요청이므로 메모 등록 경로와 구분합니다.

### B. 새 기록을 실시간으로 보기 · 12분

```powershell
docker logs --tail 0 -f memo1
```

`--tail 0`은 이전 줄을 생략하고 `-f`는 새 줄을 기다립니다. 처음에 화면이 비어 있어도 정상입니다.

1. 브라우저에서 ‘점심 메뉴’를 새로 등록합니다.
2. 그 줄을 ‘점심 메뉴 정하기’로 수정합니다.
3. 방금 만든 실습용 행만 삭제합니다. 기존 메모는 보존합니다.
4. 터미널에서 CREATE, UPDATE, DELETE 순서를 읽습니다.

```text
CREATE
INFO:     172.17.0.1:55806 - "POST /add HTTP/1.1" 303 See Other
INFO:     172.17.0.1:55822 - "GET / HTTP/1.1" 200 OK
UPDATE 1
INFO:     172.17.0.1:55824 - "POST /edit/1 HTTP/1.1" 303 See Other
```

실측 일부입니다. 주소, 메모 번호와 클라이언트 포트는 바뀝니다. **Ctrl+C**로 실시간 조회만 끝냅니다.

### C. 로그를 내 PC에 보관하기 · 8분

아래는 PowerShell에서 실행합니다. 같은 이름의 실습 로그가 있으면 새 내용으로 덮어씁니다.

```powershell
docker logs --tail 20 memo1 2>&1 | Set-Content -Encoding utf8 memo1.log
Get-Content .\memo1.log -Tail 5
```

`2>&1`은 표준 오류도 표준 출력에 합칩니다. 저장한 파일은 그 순간의 기록입니다. 이후의 로그는 명령을 다시 실행해야 반영됩니다.

### 마지막 5분은 짝과 바꿔서 실습

조회 명령을 다시 시작하고 짝에게 동작 하나를 부탁합니다. 새로고침만 했을 때와 등록했을 때의 차이를 말하세요. Ctrl+C로 조회를 마치세요.

<details>
<summary>미션 확인 기준</summary>

새로고침에는 GET이 보이고 등록하면 CREATE와 POST /add가 추가됩니다. 로그 조회를 멈춰도 웹은 계속 열립니다.

</details>

## 4. 확인 퀴즈 · 5분

① -f는 어떤 일을 하나요? ② 컨테이너를 지운 뒤에도 제출할 수 있는 파일은 무엇인가요?

<details>
<summary>정답과 해설</summary>

① 새 출력이 생길 때마다 계속 표시합니다. ② PC의 memo1.log입니다. 지우기 전에 필요한 내용을 수집해야 합니다.

</details>

**다음 단계**　memo1을 유지하세요. 이제 같은 이미지를 두 번 더 실행합니다.

[← 5교시](05-inside.md) · [목차](readme.md) · [7교시 →](07-multiple.md)
