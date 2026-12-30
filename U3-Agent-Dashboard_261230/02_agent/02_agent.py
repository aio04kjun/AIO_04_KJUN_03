"""2교시. 1교시 대시보드에 예매 상담 에이전트가 직접 남긴 기록을 보낸다."""
import os
from datetime import datetime
from itertools import count
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_openai import ChatOpenAI
from openai import AuthenticationError, RateLimitError
from pydantic import BaseModel, Field

# 키는 서버에서만 읽는다. 실습 폴더에 .env가 없으면 상위 폴더에서 찾는다.
load_dotenv()
app = FastAPI()
screen = Path(__file__).resolve().parent.parent / "01_dashboard"
model_name = os.getenv("OPENAI_MODEL") or "gpt-4.1-mini"
agent_name = "예매 상담"
history = []
numbers = count(201)

# 수업용 예매 내역이다. 금액은 티켓 한 장 가격이고 days는 공연까지 남은 날이다.
bookings = {
    "T101": {"title": "여름밤 공연", "price": 55000, "qty": 2, "days": 10},
    "T102": {"title": "주말 재즈 공연", "price": 80000, "qty": 1, "days": 3},
}


class Inquiry(BaseModel):
    """화면에서 보낸 예매 번호와 질문을 받는다."""
    ticket: str = Field(min_length=1, max_length=12)
    question: str = Field(min_length=1, max_length=300)


def record(number, status, message):
    """1교시에서 쓰던 다섯 항목을 그대로 남긴다."""
    history.append({
        "time": datetime.now().strftime("%m/%d %H:%M:%S"),
        "number": number, "agent": agent_name,
        "status": status, "message": message,
    })


@app.post("/api/ask")
async def ask(inquiry: Inquiry):
    """문의마다 번호를 붙이고, 모델이 고른 도구와 마지막 답을 기록한다."""
    number = next(numbers)
    ticket = inquiry.ticket.strip().upper()
    question = inquiry.question.strip()
    record(number, "진행 중", f"{ticket} · {question}")
    booking = bookings.get(ticket)
    if not booking or not question:
        message = "예매 번호를 찾을 수 없습니다." if not booking else "질문을 입력하세요."
        record(number, "실패", message)
        raise HTTPException(400, message)

    # 도구는 이 문의에서 고른 예매 한 건만 읽는다. 도구를 실행할 때만 로그가 생긴다.
    @tool
    async def lookup_booking() -> str:
        """공연 이름, 예매한 장수, 한 장 가격과 공연까지 남은 날을 조회한다."""
        info = (f"{booking['title']}, {booking['qty']}장, 한 장 {booking['price']:,}원, "
                f"공연까지 {booking['days']}일")
        record(number, "진행 중", "예매 조회 · " + info)
        return info

    @tool
    async def calculate_refund() -> str:
        """전체 티켓을 취소할 때 결제액, 수수료와 돌려받을 금액을 계산한다."""
        paid = booking["price"] * booking["qty"]
        # 실습용 규칙. 7일 이상 남으면 무료, 7일 미만이면 결제액의 10%를 뺀다.
        fee = 0 if booking["days"] >= 7 else paid // 10
        info = f"결제 {paid:,}원, 수수료 {fee:,}원, 환불 {paid-fee:,}원"
        record(number, "진행 중", "환불액 계산 · " + info)
        return info

    if not os.getenv("OPENAI_API_KEY"):
        record(number, "실패", "서버의 .env에 OPENAI_API_KEY를 설정하세요.")
        raise HTTPException(503, "API 키가 없습니다.")

    try:
        # 모델은 질문을 읽고 필요한 도구를 고른다. 실제 취소나 결제는 할 수 없다.
        model = ChatOpenAI(model=model_name, timeout=25, max_retries=0)
        agent = create_agent(
            model=model,
            tools=[lookup_booking, calculate_refund],
            system_prompt=(
                "공연 예매 상담을 맡았다. 한국어로 세 문장 안에서 답한다. "
                "예매 정보는 lookup_booking으로 조회하고, 환불액은 반드시 "
                "calculate_refund로 계산한다. 도구가 알려 준 사실만 사용한다. "
                "실제 취소는 할 수 없다. 관련 없는 질문에는 예매 문의만 받는다고 답한다."
            ),
        )
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": question}]},
            config={"recursion_limit": 8},
        )
        answer = result["messages"][-1].text
        if not answer.strip():
            raise ValueError("empty answer")
    except AuthenticationError:
        message = "API 키를 확인하고 서버를 다시 켜세요."
    except RateLimitError:
        message = "모델의 사용 한도와 요청 횟수를 확인하세요."
    except Exception as error:
        # 예외 본문에는 민감한 값이 들어갈 수 있어 오류 이름만 남긴다.
        message = f"답변을 마치지 못했습니다. 모델과 연결을 확인하세요. ({type(error).__name__})"
    else:
        record(number, "완료", answer)
        return {"number": number, "answer": answer}

    record(number, "실패", message)
    raise HTTPException(502, message)


@app.get("/api/dashboard")
async def dashboard():
    """예시 대신 현재 서버에 접수된 문의의 기록을 최신순으로 보낸다."""
    return {"agents": [agent_name], "history": history[::-1], "mode": "live",
            "model": model_name, "configured": bool(os.getenv("OPENAI_API_KEY"))}


@app.get("/")
def home():
    """1교시에서 사용한 화면을 그대로 연다."""
    return FileResponse(screen / "01_dashboard.html")


@app.get("/style.css")
def stylesheet():
    """1교시와 같은 화면 스타일을 사용한다."""
    return FileResponse(screen / "01_dashboard.css", media_type="text/css")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=18722, access_log=False)
