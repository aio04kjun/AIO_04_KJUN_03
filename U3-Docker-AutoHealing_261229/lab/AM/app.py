"""PostgreSQL 상태 확인, 티켓 검사, Docker 재시작 통합 실습."""

import os
import time
from uuid import uuid4

import psycopg
import uvicorn
from fastapi import FastAPI, HTTPException

app = FastAPI()
boot = uuid4().hex[:8]


def require_db():
    """PostgreSQL이 쿼리에 답하지 않으면 503을 보낸다."""
    try:
        with psycopg.connect(connect_timeout=2) as db:
            db.execute("SELECT 1")
    except psycopg.Error as error:
        raise HTTPException(status_code=503, detail="DB ERROR") from error


@app.get("/health")
def health():
    require_db()
    return {"db": "OK"}


@app.get("/tickets/{number}")
def check_ticket(number: int):
    if number < 1:
        raise HTTPException(status_code=400, detail="번호는 1부터 시작합니다.")

    require_db()
    return {"ticket": number, "db": "OK", "boot": boot}


@app.post("/panic")
def panic():
    """응답을 보내기 전에 앱을 종료해 Docker 재시작을 확인한다."""
    print("PANIC: exit 1", flush=True)
    os._exit(1)


if __name__ == "__main__":
    print("START", os.environ["PGDATABASE"])
    try:
        with psycopg.connect(connect_timeout=2):
            print("DB OK")
    except psycopg.Error as error:
        print(error)
        # 4교시와 같이 종료를 늦춰 Docker의 재시작 횟수를 관찰한다.
        time.sleep(11)
        raise SystemExit(1) from None

    uvicorn.run(app, host="0.0.0.0", port=8000)
