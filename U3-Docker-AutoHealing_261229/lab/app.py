"""컨테이너에서 실행하는 공연장 기념품 수령대 API.

Dockerfile의 CMD가 이 파일을 실행한다. PC에서는 00_lab.py로 컨테이너를 켠다.
1교시는 /live와 /health를 비교하고, 2교시는 panic과 BOOT를 살펴본다.
"""
import os
import re
import signal
from uuid import uuid4

import psycopg
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

app = FastAPI()
# 앱이 새로 시작할 때마다 바뀐다. 같은 컨테이너에서 앱이 다시 떴는지 비교할 때 쓴다.
BOOT = uuid4().hex[:8]


class Pickup(BaseModel):
    """브라우저가 보낸 티켓 번호 한 개를 받는다."""
    ticket: str


def query(sql, args=()):
    """한 번의 요청마다 DB에 연결한다. 성공하면 저장하고 실패하면 HTTP 503을 돌려준다."""
    # PostgreSQL 주소와 계정은 compose.yaml의 PG 환경 변수에서 읽는다.
    try:
        with psycopg.connect(connect_timeout=2, options="-c statement_timeout=1500") as conn:
            return conn.execute(sql, args).fetchall()
    except psycopg.Error as error:
        print("DB ERROR", type(error).__name__, flush=True)
        raise HTTPException(503, "수령 내역을 읽을 수 없습니다.") from error


@app.get("/")
def home():
    """브라우저가 열 첫 화면을 보낸다. 여기서는 DB를 읽지 않는다."""
    return FileResponse("index.html")


@app.get("/live")
def live():
    """앱 프로세스가 대답하는지만 확인한다."""
    return {"boot": BOOT}


@app.get("/health")
def health():
    """검사 프로그램과 웹 화면이 함께 쓰는 주소다. 실제 수령 기록을 읽어 본다."""
    count = query("SELECT count(*) FROM pickups")[0][0]
    return {"boot": BOOT, "count": count}


@app.get("/pickups")
def recent():
    """직원이 최근에 받아 간 티켓을 확인할 수 있도록 최신 8건을 보낸다."""
    rows = query("SELECT ticket, picked_at FROM pickups ORDER BY picked_at DESC LIMIT 8")
    return [{"ticket": ticket, "at": at} for ticket, at in rows]


@app.post("/pickups", status_code=201)
def pickup(order: Pickup):
    """입력값을 정리하고 DB에 한 번만 쓴다. 같은 티켓이라면 409를 돌려준다."""
    ticket = order.ticket.strip().upper()
    if not re.fullmatch("[A-Z0-9-]{1,12}", ticket):
        raise HTTPException(400, "영문, 숫자, 붙임표로 1~12자를 입력하세요.")
    # init.sql에서 정한 기본 키가 중복이면 삽입을 건너뛰므로 rows가 비어 있다.
    rows = query(
        "INSERT INTO pickups(ticket) VALUES (%s) ON CONFLICT DO NOTHING RETURNING ticket",
        (ticket,),
    )
    if not rows:
        raise HTTPException(409, f"{ticket}은 이미 받아 간 표입니다.")
    print("PICKUP", ticket, "boot", BOOT, flush=True)
    return {"ticket": ticket, "boot": BOOT}


# 2교시 전용. 터미널에서 보낸 신호를 받으면 메인 프로세스를 즉시 끝낸다.
# 웹에서 누구나 앱을 끌 수 있는 주소는 만들지 않는다.
def panic(signum, frame):
    """2교시 신호를 받으면 로그를 남기고 PID 1을 의도적으로 끝낸다."""
    print("PANIC", BOOT, "exit=42", flush=True)
    os._exit(42)


if __name__ == "__main__":
    signal.signal(signal.SIGUSR1, panic)
    print("START", BOOT, "pid", os.getpid(), flush=True)
    uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False)