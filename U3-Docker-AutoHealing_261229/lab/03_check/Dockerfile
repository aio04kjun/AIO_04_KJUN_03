# Python 3.13이 들어 있는 이미지에서 시작한다.
FROM python:3.13-slim

# 아래 파일을 복사하고 실행할 폴더다.
WORKDIR /app

# Docker가 컨테이너 안에서 티켓 번호 101로 요청을 보낼 때 쓴다.
RUN apt-get update && apt-get install -y --no-install-recommends curl

# 이미지를 만들 때 필요한 패키지를 설치한다.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 3교시에 쓰는 앱 파일 한 개를 넣는다.
COPY 03_check.py .

# Docker는 항상 101번으로 검사한다. 터미널에서 0번을 보내도 이 주소는 바뀌지 않는다.
# 3초 간격으로 확인하고 한 번에 3초까지 기다린다. -f는 503을 받으면 실패로 처리한다.
# 두 번 연속 실패하면 unhealthy가 뜬다.
HEALTHCHECK --interval=3s --timeout=3s --retries=2 CMD ["curl", "-f", "http://127.0.0.1:8000/tickets/101"]

# 컨테이너를 켤 때 앱을 실행한다. -u로 로그를 바로 볼 수 있다.
CMD ["python", "-u", "03_check.py"]