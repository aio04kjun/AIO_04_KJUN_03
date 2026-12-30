"""8교시. FastAPI가 카드와 연결을 템플릿으로 저장하고 실행마다 받은 글과 답을 SQLite에 남긴다."""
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
previous = folder.parent / "07_workflow"
db_file = folder / "templates.db"
# 환경 변수에 키가 없으면 8교시, 7교시, 2교시 순으로 .env를 읽는다. 키는 복사하지 않는다.
load_dotenv(folder / ".env")
load_dotenv(previous / ".env")
load_dotenv(folder.parent / "02_agent" / ".env")
common_key = os.getenv("OPENAI_API_KEY", "").strip()
keys = {}  # 카드 id별로 키를 따로 둔다. 서버를 끄면 사라진다.

with closing(sqlite3.connect(db_file)) as db:
    # 편집 중인 내용, 이름을 붙여 저장한 템플릿, 실행 기록을 따로 둔다.
    db.executescript("""
        CREATE TABLE IF NOT EXISTS board (id INTEGER PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS templates (
            name TEXT PRIMARY KEY, data TEXT NOT NULL,
            saved TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL,
            started TEXT DEFAULT (datetime('now','localtime')), ended TEXT,
            question TEXT NOT NULL, agents TEXT NOT NULL, steps TEXT NOT NULL
        );
        -- 서버가 갑자기 꺼졌다면 마지막으로 저장한 단계까지 남아 있다.
        UPDATE runs SET status='중단' WHERE status='진행 중';
    """)


class Agent(BaseModel):
    """7교시와 같은 형식이다. next_id를 따라가면 다음 카드가 나온다."""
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


class Template(BaseModel):
    """API 키는 템플릿에 넣을 수 없다. 첫 카드에 보낼 예문은 함께 저장한다."""
    model_config = ConfigDict(extra="forbid")
    name: str = Field(default="", max_length=50)
    text: str = Field(default="", max_length=6000)
    agents: list[Agent] = Field(max_length=24)


class Board(Template):
    """카드 목록과 이번에 바꿀 키를 나눠 받는다. 키는 카드 목록에 넣지 않는다."""
    key_for: str | None = None
    api_key: SecretStr | None = None


@app.exception_handler(RequestValidationError)
async def invalid_input(request, error):
    """잘못 입력한 값을 오류 메시지에 그대로 돌려보내지 않는다."""
    return JSONResponse({"detail": "카드 설정과 입력 길이를 확인하세요. 처음 보낼 글은 6,000자까지입니다."}, status_code=422)


@app.get("/api/lesson7")
def lesson7():
    """7교시 DB는 읽기 전용으로 연다. 저장한 카드가 없으면 빈 목록을 보낸다."""
    path = previous / "workflow.db"
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute("SELECT data FROM board WHERE id = 1").fetchone()
    return [Agent(**item).model_dump() for item in json.loads(row[0])] if row else []


@app.get("/api/agents")
def load_agents():
    """8교시에서 편집하던 내용이 없으면 7교시 배치를 읽는다."""
    with closing(sqlite3.connect(db_file)) as db:
        row = db.execute("SELECT data FROM board WHERE id = 1").fetchone()
    if row:
        return json.loads(row[0])
    # 양쪽 모두 처음이라면 브라우저가 연습할 카드 두 장을 놓는다.
    cards = lesson7()
    return {"name": "", "text": "", "agents": cards} if cards else None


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

    # 서버가 받은 값 중 화면에 다시 띄울 세 항목만 DB에 쓴다.
    data = board.model_dump_json(include={"agents", "name", "text"})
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


@app.get("/api/templates")
def templates():
    """목록을 열 때는 이름만 읽고, 불러오기를 눌렀을 때 카드까지 읽는다."""
    with closing(sqlite3.connect(db_file)) as db:
        return [row[0] for row in db.execute("SELECT name FROM templates ORDER BY saved DESC, rowid DESC")]


@app.get("/api/template")
def open_template(name: str):
    """이름이 같은 템플릿 하나를 찾는다."""
    with closing(sqlite3.connect(db_file)) as db:
        row = db.execute("SELECT data FROM templates WHERE name = ?", (name,)).fetchone()
    if not row:
        raise HTTPException(404, "템플릿을 찾지 못했습니다.")
    return json.loads(row[0])


@app.post("/api/templates")
def save_template(item: Template, overwrite: bool = False):
    """처음에는 새 줄에 저장한다. 같은 이름을 쓰려면 화면에서 한 번 더 묻는다."""
    item.name = item.name.strip()
    ids = {a.id for a in item.agents}
    if not item.name or not ids:
        raise HTTPException(400, "이름을 적고 카드를 한 장 이상 놓으세요.")
    if len(ids) != len(item.agents) or any(a.next_id and a.next_id not in ids for a in item.agents):
        raise HTTPException(400, "카드와 선을 확인하세요.")
    data = item.model_dump_json()
    with closing(sqlite3.connect(db_file)) as db:
        try:
            if overwrite:
                db.execute("INSERT OR REPLACE INTO templates (name, data) VALUES (?, ?)", (item.name, data))
            else:
                db.execute("INSERT INTO templates (name, data) VALUES (?, ?)", (item.name, data))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "같은 이름이 있습니다. 덮어쓸까요?")
        db.execute("INSERT OR REPLACE INTO board (id, data) VALUES (1, ?)", (data,))
        db.commit()
    return {"name": item.name}


@app.get("/api/runs")
def history(q: str = "", page: int = 1):
    """템플릿 이름이나 첫 질문에서 검색어를 찾아 최신 기록부터 보여 준다."""
    with closing(sqlite3.connect(db_file)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT id, name, status, started, ended, question FROM runs
            WHERE instr(name, ?) > 0 OR instr(question, ?) > 0
            ORDER BY id DESC LIMIT 21 OFFSET ?
        """, (q, q, (min(max(1, page), 10000000) - 1) * 20)).fetchall()
    return {"items": [dict(r) for r in rows[:20]], "more": len(rows) > 20}


@app.get("/api/runs/{run_id}")
def run_detail(run_id: int):
    """지금 템플릿이 바뀌었어도 그날 썼던 카드와 답변을 보여 준다."""
    with closing(sqlite3.connect(db_file)) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if not row:
        raise HTTPException(404, "실행 기록을 찾지 못했습니다.")
    return {**dict(row), "agents": json.loads(row["agents"]), "steps": json.loads(row["steps"])}


@app.get("/")
def home():
    """8교시 편집기를 연다."""
    return FileResponse(folder / "08_templates.html")


@app.get("/style.css")
def base_style():
    """편집판과 카드의 기본 모양은 5교시와 같다."""
    return FileResponse(folder.parent / "05_builder" / "05_builder.css", media_type="text/css")


@app.get("/settings.css")
def settings_style():
    """6교시에서 추가한 설정 창과 카드 상태 표시다."""
    return FileResponse(folder.parent / "06_settings" / "06_settings.css", media_type="text/css")


@app.get("/workflow.css")
def workflow_style():
    """카드 양쪽의 연결점, 화살표와 실행 결과 창을 꾸민다."""
    return FileResponse(previous / "07_workflow.css", media_type="text/css")


@app.get("/templates.css")
def template_style():
    """템플릿 선택과 실행 이력 창의 모양을 정한다."""
    return FileResponse(folder / "08_templates.css", media_type="text/css")


@app.post("/api/run")
async def run(work: Template):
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

    # 실행할 때마다 새 번호를 받는다. 그때 썼던 카드도 통째로 남긴다.
    snapshot = json.dumps([a.model_dump() for a in work.agents], ensure_ascii=False)
    with closing(sqlite3.connect(db_file)) as db:
        run_id = db.execute("""
            INSERT INTO runs (name, status, question, agents, steps)
            VALUES (?, '진행 중', ?, ?, '[]')
        """, (work.name.strip() or "이름 없는 작업", work.text.strip(), snapshot)).lastrowid
        db.commit()

    records = []

    def record(status):
        """이 실행 번호에만 단계별 입력과 답변을 쓴다. 모델을 기다리는 동안 DB를 닫아 둔다."""
        with closing(sqlite3.connect(db_file)) as db:
            db.execute("""
                UPDATE runs SET status = ?, steps = ?,
                    ended = CASE WHEN ? = '진행 중' THEN NULL ELSE datetime('now','localtime') END
                WHERE id = ?
            """, (status, json.dumps(records, ensure_ascii=False), status, run_id))
            db.commit()

    async def steps():
        """2. 한 단계씩 모델을 부른다. 브라우저가 바로 읽도록 JSON 한 줄씩 보낸다."""
        text = work.text.strip()
        for i, agent in enumerate(order, 1):
            step = {"step": i, "id": agent.id, "name": agent.name, "model": agent.model}
            step.update(status="진행 중", input=text)
            records.append(step)
            record("진행 중")
            yield json.dumps(step) + "\n"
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
                step.update(status="완료", output=text)
                record("완료" if i == len(order) else "진행 중")
                yield json.dumps(step) + "\n"
                continue

            # 실패 이유만 알리고 다음 모델은 부르지 않는다.
            step.update(status="실패", error=reason)
            record("실패")
            yield json.dumps(step) + "\n"
            return

    async def stream():
        """실행 도중 탭을 닫으면 끝나지 않은 기록을 구분한다."""
        try:
            async for line in steps():
                yield line
        finally:
            with closing(sqlite3.connect(db_file)) as db:
                db.execute("UPDATE runs SET status='중단', ended=datetime('now','localtime') WHERE id=? AND status='진행 중'", (run_id,))
                db.commit()

    return StreamingResponse(stream(), media_type="application/x-ndjson", headers={"X-Run-Id": str(run_id)})


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=18728, access_log=False)
