"""5교시. 티켓 번호를 받은 직후, DB에 쓰기 전에 앱을 꺼 본다."""
import os

import psycopg
import uvicorn
from fastapi import FastAPI, HTTPException

app = FastAPI()


@app.get("/health")
def health():
    """DB가 답하는지만 확인한다. 특정 번호가 저장됐는지는 알 수 없다."""
    try:
        with psycopg.connect(connect_timeout=2) as db:
            db.execute("SELECT 1")
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="DB ERROR")
    return {"db": "OK"}


@app.post("/tickets/{number}", status_code=201)
def save_ticket(number: int, panic: bool = False):
    """주소에 ?panic=true를 붙인 요청만 INSERT 직전에 멈춘다."""
    print("RECEIVED", number)
    if panic:
        print("PANIC", number)
        os._exit(1)

    # 같은 번호는 기본 키가 막는다. 이미 있으면 새 줄을 쓰지 않는다.
    with psycopg.connect(connect_timeout=2) as db:
        result = db.execute(
            "INSERT INTO tickets (number) VALUES (%s) ON CONFLICT DO NOTHING",
            (number,),
        )
        if result.rowcount == 0:
            raise HTTPException(status_code=409, detail="이미 저장한 번호입니다.")

    # with를 오류 없이 빠져나오면 PostgreSQL에 저장이 끝난다.
    print("SAVED", number)
    return {"ticket": number}


# 이 프로세스가 오류로 끝나면 Docker가 compose.yaml의 restart 설정을 따른다.
uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False)