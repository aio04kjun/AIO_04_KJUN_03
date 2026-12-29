"""7교시. 두 창구에서 같은 번호를 보내면 어느 창구가 저장했는지 확인한다."""
import time

import psycopg
import uvicorn
from fastapi import FastAPI, HTTPException

app = FastAPI()


@app.get("/health")
def health():
    """Docker가 DB에 연결할 수 있는지 확인할 때 쓴다."""
    try:
        with psycopg.connect(connect_timeout=2) as db:
            db.execute("SELECT 1")
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="DB ERROR")
    return {"db": "OK"}


@app.post("/tickets/{number}/{desk}", status_code=201)
def save_ticket(number: int, desk: str, hold: bool = False):
    """주소 끝에 ?hold=true를 붙이면 저장을 마치기 전에 15초 기다린다."""
    print("RECEIVED", desk, number)
    with psycopg.connect(connect_timeout=2) as db:
        # 기본 키는 티켓 번호 하나다. 창구가 달라도 같은 번호를 두 번 넣을 수 없다.
        result = db.execute(
            "INSERT INTO tickets (number, desk) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (number, desk),
        )
        if result.rowcount == 0:
            print("DUPLICATE", desk, number)
            raise HTTPException(status_code=409, detail="이미 저장한 번호입니다.")

        # 아직 with 안이다. 이때 다른 창구에서도 같은 번호를 보낸다.
        if hold:
            print("HOLD", desk, number)
            time.sleep(15)

    # with를 오류 없이 빠져나오면 저장이 끝난다.
    print("SAVED", desk, number)
    return {"ticket": number, "desk": desk}


# 두 터미널에서 들어온 요청을 같은 앱이 받는다.
uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False)