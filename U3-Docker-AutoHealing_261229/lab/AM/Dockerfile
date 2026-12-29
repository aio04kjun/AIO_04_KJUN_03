FROM python:3.13-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

# 3·4교시와 같이 101번으로 앱 응답과 DB 연결을 확인한다.
HEALTHCHECK --interval=3s --timeout=3s --retries=2 CMD ["curl", "-f", "http://127.0.0.1:8000/tickets/101"]

CMD ["python", "-u", "app.py"]
