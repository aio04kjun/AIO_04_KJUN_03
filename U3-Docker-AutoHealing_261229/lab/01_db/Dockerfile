# Python 3.13이 들어 있는 이미지에서 시작한다.
FROM python:3.13-slim

# 컨테이너 안에서 코드를 넣고 실행할 폴더다.
WORKDIR /app

# Docker가 /health를 확인할 때 쓸 curl을 설치한다.
RUN apt-get update && apt-get install -y --no-install-recommends curl

# 이미지를 만들 때 필요한 패키지를 설치하고 1교시 코드만 넣는다.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY 01_health.py .

# 3초 간격으로 검사한다. -f를 붙이면 503을 받았을 때 검사에 실패한다.
# 한 번에 3초까지 기다린다. 두 번 연속 실패하면 unhealthy로 바뀐다.
HEALTHCHECK --interval=3s --timeout=3s --retries=2 CMD ["curl", "-f", "http://localhost:8000/health"]

# 컨테이너를 켤 때 실행한다. -u는 로그가 바로 보이게 한다.
CMD ["python", "-u", "01_health.py"]