FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 패키지 목록 복사
COPY requirements.txt ./

# Python 패키지 설치
RUN python -m pip install --no-cache-dir -r requirements.txt

# AWS RDS 서버 인증서 검증을 위한 CA 파일 다운로드
RUN python -c "import urllib.request; urllib.request.urlretrieve('https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem', '/app/global-bundle.pem')"

# FastAPI 소스코드 복사
COPY main.py ./

# 일반 사용자 권한으로 실행
USER 10001:10001

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]