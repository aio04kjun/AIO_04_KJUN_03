"""1교시. FastAPI가 대시보드와 예시 기록을 보낸다. 실제 AI는 호출하지 않는다."""
from datetime import datetime, timedelta
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse

app = FastAPI()
folder = Path(__file__).parent
agents = ["오케스트레이터", "예매 조회", "취소 규정 확인", "답변 작성"]

# 문의 한 건에서 일어난 일을 시간 순서로 적었다.
# 각 줄은 담당 에이전트, 상태, 화면에 보여 줄 내용이다.
steps = [
    ("오케스트레이터", "진행 중", "취소 문의를 받아 예매 조회를 요청했습니다."),
    ("예매 조회", "완료", "예매 내역에서 티켓 2장을 찾았습니다."),
    ("취소 규정 확인", "실패", "시간 안에 취소 규정을 불러오지 못했습니다."),
    ("취소 규정 확인", "진행 중", "취소 규정을 다시 불러오고 있습니다."),
    ("취소 규정 확인", "완료", "공연 날짜에 맞는 취소 규정을 찾았습니다."),
    ("답변 작성", "진행 중", "예매 내역과 취소 규정을 바탕으로 답변을 쓰고 있습니다."),
    ("답변 작성", "완료", "취소 방법과 환불 금액을 안내하는 답변을 작성했습니다."),
    ("오케스트레이터", "완료", "답변을 확인하고 문의를 마쳤습니다."),
]
history = []


def add_record(when):
    """한 줄씩 끝까지 읽으면 다음 문의 번호로 같은 예시를 시작한다."""
    number = 101 + len(history) // len(steps)
    agent, status, message = steps[len(history) % len(steps)]
    history.append({
        "time": when.strftime("%m/%d %H:%M:%S"),
        "number": number, "agent": agent, "status": status, "message": message,
    })


# 처음에는 101번의 전체 기록과 102번이 실패한 지점까지 보여 준다.
now = datetime.now()
for seconds in range(55, 0, -5):
    add_record(now - timedelta(seconds=seconds))


@app.get("/")
def home():
    """브라우저가 처음 열 화면이다."""
    return FileResponse(folder / "01_dashboard.html")


@app.get("/style.css")
def stylesheet():
    """화면의 색과 배치를 정한 파일을 보낸다."""
    return FileResponse(folder / "01_dashboard.css", media_type="text/css")


@app.get("/api/dashboard")
async def dashboard():
    """맨 위에 가장 최근 기록이 오도록 순서를 뒤집어 보낸다."""
    return {"agents": agents, "history": history[::-1]}


@app.post("/api/next")
async def next_record():
    """버튼을 한 번 누르면 예시 기록 한 줄을 추가한다."""
    add_record(datetime.now())
    return history[-1]


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=18721, access_log=False)
