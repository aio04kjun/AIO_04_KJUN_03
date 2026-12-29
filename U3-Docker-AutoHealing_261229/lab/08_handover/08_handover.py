"""8교시. DB가 꺼지기 전과 꺼진 동안 받은 티켓을 로그와 DB에서 찾는다."""
import psycopg
import uvicorn
from fastapi import FastAPI, HTTPException

app = FastAPI()


@app.get("/health")
def health():
    """DB가 답하는지 확인한다. 티켓이 저장됐는지는 SQL로 따로 확인한다."""
    try:
        with psycopg.connect(connect_timeout=2) as db:
            db.execute("SELECT 1")
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="DB ERROR")
    return {"db": "OK"}


@app.post("/tickets/{number}/{desk}", status_code=201)
def save_ticket(number: int, desk: str):
    """요청을 받은 때와 DB에 저장을 마친 때를 구분해서 로그에 남긴다."""
    print("RECEIVED", desk, number)
    try:
        with psycopg.connect(connect_timeout=2) as db:
            result = db.execute(
                "INSERT INTO tickets (number, desk) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (number, desk),
            )
            if result.rowcount == 0:
                print("DUPLICATE", desk, number)
                raise HTTPException(status_code=409, detail="이미 저장한 번호입니다.")
    except psycopg.Error:
        # 503만 보고 저장 여부를 짐작하지 않는다. DB가 돌아오면 이 번호를 찾는다.
        print("DB ERROR", desk, number)
        raise HTTPException(status_code=503, detail="DB 기록을 확인하세요.")

    # 여기까지 왔으면 저장이 끝났다. 가방을 건넸는지는 이 로그로 알 수 없다.
    print("SAVED", desk, number)
    return {"ticket": number, "desk": desk}


# 요청 로그는 위의 print로 남긴다. /health가 찍는 줄은 생략한다.
uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False)