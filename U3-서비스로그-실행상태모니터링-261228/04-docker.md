# 4교시 | Docker 이미지 하나를 만들고 실행하기

![소스에서 실행 중인 웹까지](flow/04-docker.png)

**50분 · 오늘 할 일**　완성한 앱을 이미지로 만들고 memo1 컨테이너로 실행한다.

[전체 지도](readme.md) · [환경 준비](readme.md#setup)　|　명령은 `memo_lab` 폴더에서 실행합니다.

## 1. 먼저 예상하기 · 5분

로컬 서버에서는 ‘두유 사기’가 보였습니다. 컨테이너를 시작하면 이 메모도 따라올까요? [Dockerfile](memo_lab/Dockerfile)의 COPY 줄을 보고 예상하세요.

## 2. 필요한 이론 · 10분

**이미지**는 앱을 실행할 파일과 설치된 패키지를 묶은 결과물입니다. **컨테이너**는 그 이미지에서 만들어 실행하는 환경입니다. 이미지 한 개로 컨테이너 여러 개를 만들 수 있습니다.

| 구분 | 오늘 사용할 값 |
| --- | --- |
| 이미지 이름과 태그 | day53-memo:1 |
| 컨테이너 이름과 내부 호스트 이름 | memo1 |
| 내 PC에서 여는 포트 | 18501 |
| 컨테이너 안의 서버 포트 | 8000 |

`127.0.0.1:18501:8000`은 내 PC의 18501번으로 들어온 연결을 컨테이너의 8000번에 전달합니다. 컨테이너 안의 Uvicorn은 `0.0.0.0`에 연결을 받아야 외부 포트에서 접근할 수 있습니다.

## 3. 같이 실습하기 · 30분

**4교시 실습 파일**　[04_docker.ps1](memo_lab/04_docker.ps1)

아래 A에서 Dockerfile을 읽은 뒤, B와 C의 명령을 한 줄씩 실행하거나 아래 파일로 한 번에 진행하세요. 둘 중 한 방법만 쓰면 됩니다. 이미 있는 실습 이미지와 memo1은 재사용합니다.

```powershell
.\04_docker.ps1
```

### A. 재료 확인 · 5분

PowerShell을 열고 `memo_lab`에서 [Dockerfile](memo_lab/Dockerfile)을 확인합니다. 파일명 뒤에 .txt가 붙지 않아야 합니다.

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY 03_update_delete.py ./app.py
COPY index.html ./
RUN chown 10001:10001 /app
USER 10001:10001
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

PC의 `03_update_delete.py`는 이미지 안에서 `/app/app.py`로 복사됩니다. 그래서 컨테이너 안의 실행 명령은 `app:app`입니다.

`WORKDIR`은 내부 작업 위치입니다. `COPY`는 필요한 파일을 넣습니다. `chown`은 앱 사용자가 DB 파일을 만들 수 있게 하고 `USER`는 실행 사용자를 지정합니다. `CMD`는 컨테이너가 시작할 때 실행합니다. [.dockerignore](memo_lab/.dockerignore)에도 로컬 DB와 가상환경을 포함하지 않도록 허용 파일을 정했습니다.

### B. 이미지 준비 · 10분

Docker Desktop을 켜고 PowerShell에서 아래 두 줄을 실행합니다.

```powershell
docker version
docker image ls day53-memo
```

Server 정보가 있는지 확인합니다. **이미 day53-memo의 태그 1이 있으면 빌드를 건너뜁니다.** 처음 사용하는 PC에서는 아래 명령을 한 번만 실행합니다. 마지막 점은 현재 폴더입니다.

```powershell
docker build -t day53-memo:1 .
```

`-t`로 이름을 붙입니다. 빌드 중에는 패키지를 내려받습니다. 다음 교시에서는 같은 이미지를 계속 사용합니다.

### C. 첫 번째 웹 실행 · 10분

아래 첫 줄은 memo1을 처음 만들 때만 실행합니다. 기존 이름이 있다면 [재시작 안내](readme.md#restart)를 확인하세요.

```powershell
docker run -d --name memo1 --hostname memo1 -p 127.0.0.1:18501:8000 day53-memo:1
docker ps
docker port memo1
```

`-d`는 백그라운드 실행, `--name`은 Docker에서 부를 이름, `--hostname`은 웹 화면에 표시할 내부 이름입니다. 포트 조회 결과는 `8000/tcp -> 127.0.0.1:18501`입니다.

[첫 번째 웹](http://127.0.0.1:18501/)에서 **memo1**과 빈 목록을 확인하고 **컨테이너 실습** 한 건을 등록합니다. 5교시에서 사용할 메모이므로 남겨 두세요.

### 마지막 5분은 짝과 바꿔서 실습

같은 브라우저에서 [컨테이너 상태 주소](http://127.0.0.1:18501/health)를 엽니다. 첫 화면과 상태 주소가 같은 컨테이너인지 포트로 설명하세요.

<details>
<summary>미션 확인 기준</summary>

두 주소 모두 18501이고 Docker가 memo1의 8000으로 전달합니다. 상태 주소에서는 ok가 true입니다.

</details>

## 4. 확인 퀴즈 · 5분

① 로컬에서 쓰던 메모가 보이지 않는 이유는 무엇인가요? ② 다음 컨테이너를 만들 때 이미지를 다시 만들어야 하나요?

<details>
<summary>정답과 해설</summary>

① 로컬 memo.db를 복사하지 않았고 컨테이너가 새 DB를 생성했습니다. ② 같은 앱을 쓰므로 기존 이미지에서 새 컨테이너만 만들면 됩니다.

</details>

**다음 단계**　memo1을 켜 둡니다. 다음 교시에는 내부 셸에 직접 들어갑니다.

[← 3교시](03-update-delete.md) · [목차](readme.md) · [5교시 →](05-inside.md)
