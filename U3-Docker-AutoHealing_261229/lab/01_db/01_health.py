"""1교시. /health를 열어 PostgreSQL에 연결할 수 있는지 본다."""
import psycopg
import uvicorn
from fastapi import FastAPI, HTTPException

app = FastAPI()


@app.get("/health")
def health():
    """DB가 쿼리에 답하면 200, 연결할 수 없으면 503을 보낸다."""
    try:
        # db는 compose.yaml에 적은 PostgreSQL 서비스 이름이다.
        with psycopg.connect("host=db user=postgres password=class connect_timeout=2") as db:
            db.execute("SELECT 1")
        return {"db": "OK"}
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="DB ERROR")


# Dockerfile의 CMD가 이 파일을 실행한다.
uvicorn.run(app, host="0.0.0.0", port=8000)