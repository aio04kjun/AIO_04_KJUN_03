# 이 파일은 PC에서 00_lab.py build를 실행하면 Docker가 읽는다.
# 만들 이미지에는 FastAPI만 담는다. PostgreSQL은 compose.yaml에서 따로 켠다.

# 컨테이너에서 사용할 Python 버전과 가벼운 Linux 환경을 고른다.
FROM python:3.13-slim

# 뒤에 나오는 복사, 설치, 실행 명령의 기준 폴더다.
WORKDIR /app

# 목록을 먼저 복사해 두면 앱 코드만 고쳤을 때 설치 결과를 다시 쓸 수 있다.
COPY requirements.txt .

# 이미지를 만드는 동안 필요한 패키지를 설치한다.
# 서로 맞지 않는 버전이 있으면 pip check에서 빌드가 멈춘다.
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check

# API 코드, 상태 확인 프로그램, 브라우저 화면을 /app에 넣는다.
# PC에서 실행하는 실습 제어 파일은 이미지에 넣지 않는다.
COPY app.py healthcheck.py index.html ./

# 설치는 끝났다. 앱과 healthcheck.py는 root 권한 없이 실행한다.
USER 10001:10001

# 앱이 컨테이너 안에서 8000번을 쓴다는 표시다.
# PC에서 접속할 18701번 포트는 compose.yaml의 ports에서 연결한다.
EXPOSE 8000

# 1교시. 앱이 켜진 뒤 Docker가 별도 프로그램으로 /health를 확인한다.
# 검사 뒤 3초를 기다리고 다음 검사를 시작한다. 한 번에 3초 넘게 기다리지 않는다.
# 처음 6초는 준비 시간이다. 준비가 끝난 후 두 번 연속 실패하면 unhealthy로 표시한다.
# 이 줄 자체는 앱을 다시 켜지 않는다.
HEALTHCHECK --interval=3s --timeout=3s --start-period=6s --retries=2 CMD ["python", "healthcheck.py"]

# 2교시. 컨테이너가 시작될 때 Python이 메인 프로세스(PID 1)가 된다.
# -u는 로그를 바로 출력한다. 앱이 꺼지면 Docker가 compose.yaml의 restart 설정을 보고 다시 켤지 정한다.
CMD ["python", "-u", "app.py"]