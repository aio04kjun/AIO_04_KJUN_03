# Python 3.13이 들어 있는 이미지에서 시작한다.
FROM python:3.13-slim

# 컨테이너 안에서 코드를 넣고 실행할 폴더다.
WORKDIR /app

# Docker가 /health를 확인할 때 쓰는 curl을 설치한다.
RUN apt-get update && apt-get install -y --no-install-recommends curl

# 이미지를 만들 때 필요한 패키지를 먼저 설치한다.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 7교시 앱 코드만 복사한다.
COPY 07_2_two_desks.py .

# 3초 간격으로 /health를 확인한다. -f를 붙여 503이 오면 실패로 센다.
# 한 번에 3초까지 기다리고 두 번 연속 실패하면 unhealthy가 뜬다.
HEALTHCHECK --interval=3s --timeout=3s --retries=2 CMD ["curl", "-f", "http://127.0.0.1:8000/health"]

# 컨테이너를 켤 때 앱을 실행한다. -u를 붙이면 로그가 바로 보인다.
CMD ["python", "-u", "07_2_two_desks.py"]