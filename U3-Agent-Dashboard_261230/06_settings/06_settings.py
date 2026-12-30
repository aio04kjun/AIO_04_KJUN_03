"""6교시. 5교시 카드를 가져와 모델과 프롬프트를 저장한다. API 키는 메모리에만 둔다."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr

app = FastAPI()
folder = Path(__file__).resolve().parent
previous = folder.parent / "05_builder"
db_file = folder / "settings.db"
keys = {}  # 카드 id별로 키를 따로 둔다. 서버를 끄면 사라진다.

with closing(sqlite3.connect(db_file)) as db:
    db.execute("CREATE TABLE IF NOT EXISTS board (id INTEGER PRIMARY KEY, data TEXT NOT NULL)")


class Agent(BaseModel):
    """5교시 카드에 모델과 프롬프트 두 칸을 더한다."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    id: str = Field(min_length=1, max_length=64)
    kind: Literal["manager", "lookup", "policy", "writer", "custom"]
    name: str = Field(min_length=1, max_length=30)
    role: str = Field(min_length=1, max_length=160)
    x: int = Field(ge=0, le=1600)
    y: int = Field(ge=0, le=4000)
    model: Literal["gpt-5.4-mini", "gpt-5-mini", "gpt-5.4"] = "gpt-5.4-mini"
    prompt: str = Field(default="", max_length=2000)


class Board(BaseModel):
    """카드 목록과 이번에 바꿀 키를 나눠 받는다. 키는 카드 목록에 넣지 않는다."""
    model_config = ConfigDict(extra="forbid")
    agents: list[Agent] = Field(max_length=24)
    key_for: str | None = None
    api_key: SecretStr | None = None


@app.exception_handler(RequestValidationError)
async def invalid_input(request, error):
    """잘못 입력한 값을 오류 메시지에 그대로 돌려보내지 않는다."""
    return JSONResponse({"detail": "이름, 맡은 일, 모델과 프롬프트 길이를 확인하세요."}, status_code=422)


@app.get("/api/lesson5")
def lesson5():
    """5교시 DB는 읽기 전용으로 연다. 저장한 카드가 없으면 빈 목록을 보낸다."""
    path = previous / "builder.db"
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute("SELECT data FROM board WHERE id = 1").fetchone()
    return [Agent(**item).model_dump() for item in json.loads(row[0])] if row else []


@app.get("/api/agents")
def load_agents():
    """처음에는 5교시 배치를 읽고, 저장한 뒤부터는 6교시 배치를 연다."""
    with closing(sqlite3.connect(db_file)) as db:
        row = db.execute("SELECT data FROM board WHERE id = 1").fetchone()
    return json.loads(row[0]) if row else lesson5()


@app.get("/api/keys")
async def key_status():
    """브라우저에는 키를 등록한 카드의 id만 보낸다."""
    return list(keys)


@app.put("/api/agents")
async def save_agents(board: Board):
    """배치와 설정을 저장한다. 키를 바꿀 때는 선택한 카드 한 장만 처리한다."""
    ids = {agent.id for agent in board.agents}
    if len(ids) != len(board.agents):
        raise HTTPException(400, "같은 id를 가진 카드가 있습니다.")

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
    """6교시 편집기를 연다."""
    return FileResponse(folder / "06_settings.html")


@app.get("/style.css")
def base_style():
    """편집판과 카드의 기본 모양은 5교시와 같다."""
    return FileResponse(previous / "05_builder.css", media_type="text/css")


@app.get("/settings.css")
def settings_style():
    """6교시에서 추가한 설정 창과 카드 상태 표시다."""
    return FileResponse(folder / "06_settings.css", media_type="text/css")


if __name__ == "__main__":
    # 이 PC 안에서만 쓴다. 키와 프롬프트를 외부 서비스로 보내지 않는다.
    uvicorn.run(app, host="127.0.0.1", port=18726, access_log=False)
