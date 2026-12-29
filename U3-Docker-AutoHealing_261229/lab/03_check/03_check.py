"""3교시. 티켓 번호와 DB 연결을 차례로 확인한다. 번호는 저장하지 않는다."""
from uuid import uuid4

import psycopg
import uvicorn
from fastapi import FastAPI, HTTPException

app = FastAPI()
# 앱을 켤 때 한 번만 만든다. 같은 앱이 계속 답하는지 이 값으로 비교한다.
boot = uuid4().hex[:8]


@app.get("/tickets/{number}")
def check_ticket(number: int):
    """번호가 잘못됐으면 400, DB에 연결할 수 없으면 503을 보낸다."""
    # 티켓 번호는 1부터 시작한다. 여기서 걸리면 DB까지 가지 않는다.
    if number < 1:
        raise HTTPException(status_code=400, detail="번호는 1부터 시작합니다.")

    # 1교시처럼 PostgreSQL에 간단한 쿼리를 보낸다.
    try:
        with psycopg.connect("host=db user=postgres password=class connect_timeout=2") as db:
            db.execute("SELECT 1")
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="DB ERROR")

    return {"ticket": number, "db": "OK", "boot": boot}


# 컨테이너 안에서는 8000번 포트로 요청을 받는다.
uvicorn.run(app, host="0.0.0.0", port=8000)