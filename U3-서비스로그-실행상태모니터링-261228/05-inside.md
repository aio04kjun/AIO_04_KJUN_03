# 5교시 | 컨테이너 안에서 직접 점검하기

![컨테이너 안에서 확인하기](flow/05-inside.png)

**50분 · 오늘 할 일**　셸에 들어가 실행 위치, 프로세스, 파일, DB, 내부 HTTP 응답을 확인한다.

[전체 지도](readme.md) · [환경 준비](readme.md#setup)　|　명령은 `memo_lab` 폴더에서 실행합니다.

## 1. 먼저 예상하기 · 5분

브라우저에서 저장한 메모는 내 PC의 memo.db에 있을까요, 컨테이너 안의 memo.db에 있을까요?

## 2. 필요한 이론 · 10분

**셸**은 명령을 받아 실행하는 프로그램입니다. `docker exec`는 실행 중인 컨테이너 안에서 명령을 추가로 실행합니다. `-i`는 입력을 받을 수 있게 하고 `-t`는 대화형 터미널을 붙입니다. 여기서는 이미지에 포함된 `sh`를 사용합니다.

| 위치 | 보이는 표시 예 | 웹 상태를 확인할 주소 |
| --- | --- | --- |
| PC의 PowerShell | PS …> | 127.0.0.1:18501/health |
| memo1 내부의 sh | $ | 127.0.0.1:8000/health |

같은 127.0.0.1도 명령을 실행하는 장소에 따라 가리키는 환경이 달라집니다. 아래 명령에는 프롬프트 기호를 붙이지 마세요.

## 3. 같이 실습하기 · 30분

**5교시 실습 파일**　[05_inside.ps1](memo_lab/05_inside.ps1)

첫 줄은 내부 점검 명령을 한 번에 실행합니다. 두 번째 줄은 직접 셸을 여는 방법입니다. 두 번째 줄로 접속했다면 A를 건너뛰고 B로 이동하세요.

```powershell
.\05_inside.ps1
.\05_inside.ps1 -Shell
```

### A. PC에서 안으로 들어가기 · 5분

4교시에서 실행한 memo1이 필요합니다. **PC PowerShell**에서 입력하세요.

```powershell
docker exec -it memo1 sh
```

### B. 내부 셸에서 네 가지 단서 찾기 · 10분

**memo1 내부**에서 한 줄씩 실행하세요.

```sh
pwd
hostname
ls -l
cat /proc/1/comm
```

| 명령 | 확인할 단서 | 실측 결과 |
| --- | --- | --- |
| pwd | 현재 위치 | /app |
| hostname | 내부 호스트 이름 | memo1 |
| ls -l | 실행 코드와 데이터 | app.py, index.html, memo.db 등 |
| cat /proc/1/comm | PID 1의 프로세스명 | python |

PID 1은 이 컨테이너의 주 프로세스입니다. 이름만으로 HTTP 응답 여부까지 알 수 없으므로 다음 단계에서 직접 요청합니다.

### C. 내부에서 DB와 웹 확인 후 나오기 · 10분

**계속 내부 셸**입니다. 긴 명령은 줄 하나씩 통째로 복사합니다. 별도 sqlite3 명령이나 curl 설치 없이 Python을 사용합니다.

```sh
python -c "import sqlite3; print(sqlite3.connect('memo.db').execute('SELECT * FROM memos').fetchall())"
python -c "from urllib.request import urlopen; print(urlopen('http://127.0.0.1:8000/health').read().decode())"
exit
```

```text
[(1, '컨테이너 실습')]
{"ok":true}
```

메모 번호와 내용은 직접 입력한 값에 따라 달라집니다. `exit`는 추가로 연 셸을 닫습니다. **PC PowerShell**로 돌아온 뒤 확인합니다.

```powershell
docker inspect --format '{{.State.Status}}' memo1
```

`running`이면 웹 서버가 계속 실행 중입니다.

### 마지막 5분은 짝과 바꿔서 실습

짝이 첫 번째 웹에서 기존 메모를 고치고 다른 학생은 셸에 다시 들어가 같은 SELECT를 실행합니다. 수정된 DB 값과 번호를 대조한 뒤 exit로 나옵니다.

<details>
<summary>미션 확인 기준</summary>

내용은 바뀌고 번호는 유지됩니다. 내부에서 파일을 다시 열어도 수정 결과가 보입니다.

</details>

## 4. 확인 퀴즈 · 5분

① 컨테이너 안에서는 왜 18501을 쓰지 않나요? ② exit 후에도 브라우저가 열리는 이유는 무엇인가요?

<details>
<summary>정답과 해설</summary>

① 18501은 PC 쪽 포트이고 안에서는 8000을 사용합니다. ② 닫은 것은 추가 셸입니다. PID 1인 Python은 계속 실행됩니다.

</details>

**다음 단계**　PC PowerShell로 돌아오세요. 다음 시간에는 내부에 들어가지 않고 새 로그를 관찰합니다.

[← 4교시](04-docker.md) · [목차](readme.md) · [6교시 →](06-logs.md)
