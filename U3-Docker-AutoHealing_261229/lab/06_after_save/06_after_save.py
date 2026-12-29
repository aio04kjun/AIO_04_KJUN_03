"""6교시. 티켓 번호를 저장한 뒤 201을 보내기 직전에 앱을 꺼 본다."""
import os

import psycopg
import uvicorn
from fastapi import FastAPI, HTTPException

app = FastAPI()


@app.get("/health")
def health():
    """앱이 DB에 연결되는지 확인한다. 티켓 번호는 따로 조회한다."""
    try:
        with psycopg.connect(connect_timeout=2) as db:
            db.execute("SELECT 1")
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="DB ERROR")
    return {"db": "OK"}


@app.post("/tickets/{number}", status_code=201)
def save_ticket(number: int, panic: bool = False):
    """처음 받은 번호는 저장한다. 이미 저장한 번호가 오면 409를 보낸다."""
    print("RECEIVED", number)

    with psycopg.connect(connect_timeout=2) as db:
        # 같은 번호가 있으면 새 줄을 쓰지 않는다.
        result = db.execute(
            "INSERT INTO tickets (number) VALUES (%s) ON CONFLICT DO NOTHING",
            (number,),
        )
        if result.rowcount == 0:
            print("DUPLICATE", number)
            raise HTTPException(status_code=409, detail="이미 저장한 번호입니다.")

    # with 블록을 오류 없이 벗어나면 PostgreSQL에 저장이 끝난다.
    print("SAVED", number)

    # 5교시와 달라진 곳이다. 저장은 끝났지만 아직 201을 보내지 않았다.
    if panic:
        print("PANIC", number)
        os._exit(1)

    return {"ticket": number}


# 컨테이너 안에서 앱을 켠다. 요청마다 찍는 로그는 위의 print로 읽는다.
uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False)