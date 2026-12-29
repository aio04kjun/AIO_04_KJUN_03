"""2교시. /panic으로 앱을 끈 뒤 Docker가 다시 켜는지 본다."""
import os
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


@app.post("/panic")
def panic():
    """실습용. 요청을 받으면 응답을 보내기 전에 앱을 끝낸다."""
    print("PANIC: exit 1")
    os._exit(1)


# Dockerfile의 CMD가 이 파일을 실행한다.
uvicorn.run(app, host="0.0.0.0", port=8000)