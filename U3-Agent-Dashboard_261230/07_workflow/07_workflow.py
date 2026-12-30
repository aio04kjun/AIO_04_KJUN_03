"""7교시. 카드의 화살표를 따라가며 앞 모델의 답을 다음 모델의 입력으로 쓴다."""
import os
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

import uvicorn
from dotenv import load_dotenv
from openai import AsyncOpenAI, AuthenticationError, RateLimitError, APITimeoutError, APIConnectionError, APIStatusError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr

app = FastAPI()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
folder = Path(__file__).resolve().parent
previous = folder.parent / "06_settings"
db_file = folder / "workflow.db"
# 환경 변수에 키가 없으면 7교시, 2교시 순으로 .env를 읽는다. 키는 복사하지 않는다.
load_dotenv(folder / ".env")
load_dotenv(folder.parent / "02_agent" / ".env")
common_key = os.getenv("OPENAI_API_KEY", "").strip()
keys = {}  # 카드 id별로 키를 따로 둔다. 서버를 끄면 사라진다.

with closing(sqlite3.connect(db_file)) as db:
    db.execute("CREATE TABLE IF NOT EXISTS board (id INTEGER PRIMARY KEY, data TEXT NOT NULL)")


class Agent(BaseModel):
    """6교시 카드에 다음 카드의 id를 적을 칸을 더한다."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    id: str = Field(min_length=1, max_length=64)
    kind: Literal["manager", "lookup", "policy", "writer", "custom"]
    name: str = Field(min_length=1, max_length=30)
    role: str = Field(min_length=1, max_length=160)
    x: int = Field(ge=0, le=1600)
    y: int = Field(ge=0, le=4000)
    model: Literal["gpt-5.4-mini", "gpt-5-mini", "gpt-5.4"] = "gpt-5.4-mini"
    prompt: str = Field(default="", max_length=2000)
    next_id: str | None = Field(default=None, min_length=1, max_length=64)


class Board(BaseModel):
    """카드 목록과 이번에 바꿀 키를 나눠 받는다. 키는 카드 목록에 넣지 않는다."""
    model_config = ConfigDict(extra="forbid")
    agents: list[Agent] = Field(max_length=24)
    key_for: str | None = None
    api_key: SecretStr | None = None


@app.exception_handler(RequestValidationError)
async def invalid_input(request, error):
    """잘못 입력한 값을 오류 메시지에 그대로 돌려보내지 않는다."""
    return JSONResponse({"detail": "카드 설정과 입력 길이를 확인하세요. 처음 보낼 글은 6,000자까지입니다."}, status_code=422)


@app.get("/api/lesson6")
def lesson6():
    """6교시 DB는 읽기 전용으로 연다. 저장한 카드가 없으면 빈 목록을 보낸다."""
    path = previous / "settings.db"
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute("SELECT data FROM board WHERE id = 1").fetchone()
    return [Agent(**item).model_dump() for item in json.loads(row[0])] if row else []


@app.get("/api/agents")
def load_agents():
    """7교시에서 저장한 배치가 없으면 6교시의 모델, 프롬프트와 위치를 가져온다."""
    with closing(sqlite3.connect(db_file)) as db:
        row = db.execute("SELECT data FROM board WHERE id = 1").fetchone()
    if row:
        return json.loads(row[0])
    # 양쪽 모두 처음이라면 브라우저가 연습할 카드 두 장을 놓는다.
    return lesson6() or None


@app.get("/api/keys")
async def key_status():
    """브라우저에는 키를 등록한 카드의 id만 보낸다."""
    return {"registered": list(keys), "common": bool(common_key)}


@app.put("/api/agents")
async def save_agents(board: Board):
    """배치와 설정을 저장한다. 키를 바꿀 때는 선택한 카드 한 장만 처리한다."""
    ids = {agent.id for agent in board.agents}
    if len(ids) != len(board.agents):
        raise HTTPException(400, "같은 id를 가진 카드가 있습니다.")

    if any(a.next_id is not None and a.next_id not in ids for a in board.agents):
        raise HTTPException(400, "지운 카드로 이어지는 선이 있습니다.")

    # 키를 비워 두면 기존 키를 쓴다. 삭제를 선택했을 때만 빈 문자열이 온다.
    if board.api_key is not None:
        if board.key_for not in ids:
            raise HTTPException(400, "키를 등록할 카드를 찾지 못했습니다.")
        key = board.api_key.get_secret_value()
        if len(key) > 512 or any(c.isspace() for c in key):
            raise HTTPException(400, "키에 공백이 있는지, 길이가 맞는지 확인하세요.")

    # board 전체를 저장하면 키가 섞인다. agents만 골라서 JSON으로 바꾼다.
    data = json.dumps([agent.model_dump() for agent in board.agents], ensure_ascii=False)
    with closing(sqlite3.connect(db_file)) as db:
        db.execute("INSERT OR REPLACE INTO board (id, data) VALUES (1, ?)", (data,))
        db.commit()

    for removed in keys.keys() - ids:
        del keys[removed]
    if board.api_key is not None:
        if key:
            keys[board.key_for] = key
        else:
            keys.pop(board.key_for, None)
    return {"registered": list(keys)}


@app.get("/")
def home():
    """7교시 편집기를 연다."""
    return FileResponse(folder / "07_workflow.html")


@app.get("/style.css")
def base_style():
    """편집판과 카드의 기본 모양은 5교시와 같다."""
    return FileResponse(folder.parent / "05_builder" / "05_builder.css", media_type="text/css")


@app.get("/settings.css")
def settings_style():
    """6교시에서 추가한 설정 창과 카드 상태 표시다."""
    return FileResponse(previous / "06_settings.css", media_type="text/css")


@app.get("/workflow.css")
def workflow_style():
    """카드 양쪽의 연결점, 화살표와 실행 결과 창을 꾸민다."""
    return FileResponse(folder / "07_workflow.css", media_type="text/css")


class Run(BaseModel):
    """현재 화면에 있는 카드 목록과 첫 카드에 보낼 글을 받는다."""
    agents: list[Agent] = Field(max_length=24)
    text: str = Field(min_length=1, max_length=6000)


@app.post("/api/run")
async def run(work: Run):
    """1. 선을 따라 실행 순서를 정한다. 잘못 연결했다면 비용이 들기 전에 멈춘다."""
    cards = {a.id: a for a in work.agents}
    if len(cards) != len(work.agents) or not work.text.strip():
        raise HTTPException(400, "카드 id와 처음 보낼 글을 확인하세요.")

    # 보내는 쪽에는 next_id가 있다. 받는 쪽에만 있는 카드는 마지막 카드다.
    senders = {a.id for a in work.agents if a.next_id}
    receivers = [a.next_id for a in work.agents if a.next_id]
    if not senders:
        raise HTTPException(400, "카드 오른쪽의 +를 누른 뒤 다음 카드를 누르세요.")
    if not set(receivers) <= cards.keys() or len(receivers) != len(set(receivers)):
        raise HTTPException(400, "한 카드에는 앞 카드 하나만 연결하세요.")
    starts = senders - set(receivers)
    if len(starts) != 1:
        raise HTTPException(400, "처음부터 끝까지 한 줄로 연결하세요. 원을 그리거나 줄을 나누면 실행할 수 없습니다.")

    order = []
    current = starts.pop()
    while current:
        agent = cards[current]
        order.append(agent)
        current = agent.next_id
    if len(order) != len(senders) + 1:
        raise HTTPException(400, "다른 곳에 원으로 연결된 카드가 있습니다. 선을 끊고 다시 연결하세요.")

    # 도중에 키가 없어서 멈추지 않도록 실행할 카드 전부를 먼저 확인한다.
    run_keys = {}
    for i, agent in enumerate(order, 1):
        if not agent.prompt:
            raise HTTPException(400, f"{i}번째 ‘{agent.name}’에 프롬프트를 작성하세요.")
        key = keys.get(agent.id, common_key)
        if not key or key == "practice-only":
            raise HTTPException(400, f"{i}번째 ‘{agent.name}’에 실제 API 키를 등록하세요.")
        run_keys[agent.id] = key

    async def steps():
        """2. 한 단계씩 모델을 부른다. 브라우저가 바로 읽도록 JSON 한 줄씩 보낸다."""
        text = work.text.strip()
        for i, agent in enumerate(order, 1):
            step = {"step": i, "id": agent.id, "name": agent.name, "model": agent.model}
            yield json.dumps({**step, "status": "진행 중", "input": text}) + "\n"
            try:
                async with AsyncOpenAI(api_key=run_keys[agent.id], base_url="https://api.openai.com/v1",
                                       timeout=45, max_retries=0) as client:
                    response = await client.responses.create(
                        model=agent.model, instructions=agent.prompt, input=text,
                        max_output_tokens=1600, store=False,
                    )
                if response.status != "completed" or not response.output_text.strip():
                    raise ValueError("incomplete")
            except AuthenticationError:
                reason = "API 키를 확인하세요. 이 카드에 등록한 키가 공통 키보다 먼저 쓰입니다."
            except RateLimitError:
                reason = "API 사용 한도나 요청 횟수를 확인하세요."
            except APITimeoutError:
                reason = "시간 안에 답을 받지 못했습니다."
            except APIConnectionError:
                reason = "OpenAI에 연결하지 못했습니다. 인터넷 연결을 확인하세요."
            except APIStatusError as error:
                reason = f"모델을 사용할 수 있는지 확인하세요. HTTP {error.status_code}"
            except ValueError:
                reason = "답변이 비었거나 끝까지 오지 않았습니다. 더 짧게 답하도록 프롬프트를 바꿔 보세요."
            except Exception:
                reason = "모델 호출을 마치지 못했습니다. 키와 모델 설정을 확인하세요."
            else:
                # 이 한 줄이 핵심이다. 이번 답변이 다음 반복의 input이 된다.
                text = response.output_text
                yield json.dumps({**step, "status": "완료", "output": text}) + "\n"
                continue

            # 실패 이유만 알리고 다음 모델은 부르지 않는다.
            yield json.dumps({**step, "status": "실패", "error": reason}) + "\n"
            return

    return StreamingResponse(steps(), media_type="application/x-ndjson")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=18727, access_log=False)
