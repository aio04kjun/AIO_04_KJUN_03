"""4교시. 앱을 켤 때 DB에 연결하지 못하면 종료 코드 1로 끝낸다."""
import os
import time

import psycopg
import uvicorn
from fastapi import FastAPI, HTTPException

# 앱이 시작될 때마다 한 번 찍힌다. Compose에서 넘겨준 DB 이름도 함께 본다.
print("START", os.environ["PGDATABASE"])
try:
    with psycopg.connect(connect_timeout=2) as db:
        print("DB OK")
except psycopg.Error as error:
    print(error)
    # 터미널에서 오류를 읽을 시간을 둔다. 이 줄은 DB에 다시 연결하지 않는다.
    time.sleep(11)
    raise SystemExit(1)

app = FastAPI()


@app.get("/tickets/{number}")
def ticket(number: int):
    """티켓 번호를 받을 때도 DB가 답하는지 확인한다. 번호는 저장하지 않는다."""
    try:
        with psycopg.connect(connect_timeout=2) as db:
            db.execute("SELECT 1")
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="DB ERROR")
    return {"ticket": number, "db": "OK"}


# 처음에 DB 연결이 실패하면 여기까지 오지 못한다.
uvicorn.run(app, host="0.0.0.0", port=8000)