# Python 3.13이 들어 있는 이미지에서 시작한다.
FROM python:3.13-slim

# 앱 파일을 넣고 실행할 폴더다.
WORKDIR /app

# Docker가 앱에 HTTP 요청을 보낼 때 쓰는 curl을 설치한다.
RUN apt-get update && apt-get install -y --no-install-recommends curl

# 패키지 목록부터 복사하고 앱에 필요한 패키지를 설치한다.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# DB 이름은 compose.yaml에서 넘긴다. 이미지에는 앱 코드만 넣는다.
COPY 04_retry.py .

# 101번으로 앱과 DB가 답하는지 확인한다. -f는 HTTP 오류가 오면 실패로 처리한다.
# 한 번에 3초까지 기다리고, 두 번 연속 실패하면 unhealthy가 뜬다.
# 여기서 두 번은 검사 횟수다. 앱을 다시 켜는 횟수는 compose.yaml에서 정한다.
HEALTHCHECK --interval=3s --timeout=3s --retries=2 CMD ["curl", "-f", "http://127.0.0.1:8000/tickets/101"]

# Docker가 컨테이너를 켤 때마다 이 명령이 실행된다. -u는 로그를 바로 보여 준다.
CMD ["python", "-u", "04_retry.py"]