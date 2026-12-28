# 8교시 | 세 컨테이너의 상태와 로그를 웹에서 보기

![8교시 흐름도 · Docker와 메모 웹을 조회해 상태와 로그를 표시하는 과정](flow/08-monitor.png)

**50분 · 오늘 할 일**　세 메모 웹을 한 화면에서 관찰하고, 한 대가 중단된 시점과 다시 시작한 흔적을 로그로 찾습니다.

[전체 지도](readme.md) · [7교시](07-multiple.md) · [8교시 Python](memo_lab/08_monitor.py) · [8교시 화면](memo_lab/dashboard.html) · [검증 기록](검증결과.md)

## 1. 먼저 예상하기 · 5분

메모 웹이 세 개입니다. memo2만 꺼졌을 때 나머지 두 웹과 대시보드도 같이 꺼질까요? 그림에서 대시보드가 실행되는 위치를 찾고 이유를 말해 보세요.

## 2. 필요한 이론 · 10분

대시보드는 **내 PC에서 실행하는 별도 FastAPI 웹**입니다. 브라우저가 `/api/status`를 요청하면 [08_monitor.py](memo_lab/08_monitor.py)가 다음 세 가지를 확인합니다.

| 무엇을 볼까 | 데이터를 얻는 곳 | 화면에서 볼 위치 |
| --- | --- | --- |
| 프로세스가 실행 중인가 | docker ps -a | 카드 오른쪽의 running, exited 등 |
| 웹과 DB가 응답하는가 | 각 포트의 GET /health | 웹 응답과 응답 시간(ms) |
| 그동안 어떤 일이 있었나 | docker logs --timestamps --tail 200 | 하단에 시각, 컨테이너 이름, 메시지 |

아래쪽 로그는 컴퓨터의 현지 시각으로 바꿔 **최신 줄부터** 보여 줍니다. 서버가 중지돼도 그 컨테이너가 남아 있으면 종료 직전 기록을 읽을 수 있습니다.

| Docker | 웹 응답 | 다음 확인 |
| --- | --- | --- |
| running | 200 OK | 상태 주소와 DB 조회 성공. 실제 메모 동작도 눌러 보기 |
| running | FAIL 또는 HTTP 오류 | 앱 시작 중인지, 포트가 맞는지, 오류 로그가 있는지 확인 |
| exited | FAIL | 컨테이너는 남아 있음. 종료 로그와 중단 시점 확인 |
| missing | FAIL | 해당 이름의 컨테이너가 없음. 4·7교시 실행 여부 확인 |
| unknown | 별도 표시 | Docker 조회 자체가 실패함. Docker Desktop과 CLI 확인 |

이 수업의 웹 응답 시간은 PC가 `/health`를 호출해 본문을 확인하는 데 걸린 시간입니다. 메모를 등록하는 데 걸린 시간과 다릅니다.

## 3. 같이 실습하기 · 30분

### A. 대시보드 열기 · 5분

PC에서 PowerShell 두 개를 열고 둘 다 `memo_lab` 폴더로 이동합니다. **터미널 A**에서 세 이름이 running인지 확인합니다.

```powershell
docker ps -a --format "{{.Names}} {{.State}}"
```

컨테이너가 없다면 [4교시 파일](memo_lab/04_docker.ps1)과 [7교시 파일](memo_lab/07_multiple.ps1)을 순서대로 실행합니다. 7교시까지 했다면 그대로 진행하세요.

**대시보드가 이미 열려 있으면 아래 명령을 반복하지 않습니다.** 첫 실행 때는 A에 다음을 입력하고 창을 열어 둡니다.

```powershell
.\.venv\Scripts\python.exe -X utf8 08_monitor.py
```

**[대시보드 열기 · http://127.0.0.1:18510/](http://127.0.0.1:18510/)**

세 카드에 running과 200 OK가 보이고 최근 갱신 시각이 바뀌는지 확인합니다. [상태 데이터 원본](http://127.0.0.1:18510/api/status)에서는 같은 정보를 JSON으로 볼 수 있습니다. HTML 파일을 더블클릭하면 Python 서버에 연결되지 않습니다.

### B. 두 파일의 역할 읽기 · 7분

[08_monitor.py](memo_lab/08_monitor.py)에서 `read_server`를 찾으세요. 아래 함수가 서버 한 대에서 수집하는 네 가지 값을 표시해 봅니다. 이 코드는 원본 일부이므로 위의 전체 파일을 실행하세요.

```python
def read_server(name, state):
    port = servers[name]
    web, ms = check_web(port)
    logs = []
    if state not in ("missing", "unknown"):
        try:
            logs = docker("logs", "--timestamps", "--tail", "200", name)
        except (OSError, subprocess.SubprocessError):
            logs = None
    return dict(name=name, port=port, state=state, web=web, ms=ms, logs=logs)
```

- `name`과 `port`는 7교시의 표와 같습니다. `check_web`은 응답이 정상인지 확인합니다.
- `logs`에는 시각을 포함한 최근 200줄이 들어갑니다. 조회에 실패한 경우에는 화면에 경고가 표시됩니다.
- PC가 세 서버를 함께 조회합니다. 웹 요청마다 Docker와 HTTP를 순서대로 확인하므로 상태 전환 중에는 한 번 더 관찰합니다.

[dashboard.html](memo_lab/dashboard.html)의 `refresh`는 약 3초마다 요청합니다. `showCards`가 상태를 표시하고 `showLogs`가 로그를 시간순으로 정리합니다. 이전 요청이 오래 걸리면 응답을 기다리므로 갱신 간격은 길어질 수 있습니다.

### C. 내가 누른 버튼을 로그에서 찾기 · 8분

1. 위쪽 **memo2 ↗**를 누릅니다. 새 탭에 두 번째 메모 웹이 열립니다.
2. ‘8교시 실습’을 등록합니다. 대시보드로 돌아와 하단의 **memo2**를 누르고 `CREATE`를 검색합니다.
3. 검색어를 지우고 그 메모를 수정합니다. `UPDATE`와 `POST /edit/`가 나타나는지 확인합니다.
4. **일시정지**를 누릅니다. 다른 탭의 메모 웹은 계속 동작합니다. **새로고침**은 한 번만 조회하고 **계속 보기**는 자동 조회를 재개합니다.
5. **정상 /health 포함**을 켜면 상태 점검 요청도 표시됩니다. 기본 화면은 반복되는 정상 점검 줄을 숨깁니다. 전체를 눌러 다른 서버 로그와 비교하세요.

로그 검색은 화면에 가져온 최근 범위에서만 동작합니다. 오래 보관할 기록은 [6교시](06-logs.md) 방법으로 따로 저장하세요.

### D. 한 대만 멈췄다가 다시 켜기 · 5분

먼저 검색어를 지우고 자동 갱신이 켜져 있는지 확인합니다. **터미널 B**에서 다음 한 줄만 실행합니다.

```powershell
docker stop memo2
```

memo2가 **exited / FAIL**로 변할 때까지 기다리세요. memo1과 memo3의 200 OK도 확인합니다. 하단의 memo2 탭에서 `Shutting down` 또는 `Application shutdown complete.`를 찾습니다. 화면을 기록한 뒤 B에서 실행합니다.

```powershell
docker start memo2
```

memo2의 `Application startup complete.`와 **running / 200 OK**를 확인합니다. 메모 웹도 새로고침해 기존 메모가 남았는지 확인합니다.

### E. 짝과 관찰 결과 정리 · 5분

한 명은 상태 카드를, 다른 한 명은 로그를 담당합니다. 아래 표에 자기 PC에서 관찰한 시각과 메시지를 적습니다.

| 관찰 시점 | memo1 | memo2 | memo3 | memo2의 근거 로그 |
| --- | --- | --- | --- | --- |
| 시작 전 정상 | | | | |
| 중단 후 | | | | |
| 복구 후 | | | | |

<details>
<summary>미션 확인 기준</summary>

세 대가 모두 정상인 상태에서 memo2만 exited와 FAIL로 바뀌어야 합니다. 다시 시작한 뒤에는 세 대가 모두 정상이어야 합니다. 갱신 시각과 로그 발생 시각은 다를 수 있습니다. 중단을 처음 본 시각과 복구를 처음 본 시각의 차이는 정확한 장애 지속 시간이 아닙니다.

</details>

## 4. 확인 퀴즈 · 5분

1. memo2를 멈췄는데 어떻게 대시보드에서 종료 로그를 볼 수 있나요?
2. 일시정지 후 메모를 추가해도 대시보드에 나타나지 않습니다. 메모 저장이 실패했다고 판단해도 될까요?

<details>
<summary>정답과 해설</summary>

1. 모니터는 PC에서 따로 실행됩니다. Docker가 삭제되지 않은 컨테이너의 기록을 보관하므로 기존 출력을 읽을 수 있습니다.
2. 일시정지는 대시보드의 자동 조회만 멈춥니다. 검색어나 탭 필터를 확인하고 계속 보기를 누른 뒤 등록 로그와 메모 웹을 함께 확인합니다.

</details>

수업이 끝나면 터미널 A에서 Ctrl+C로 대시보드를 종료합니다. [제출과 정리](readme.md#cleanup)에서 메모 컨테이너를 별도로 정리합니다.
