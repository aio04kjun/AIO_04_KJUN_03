"""5교시. FastAPI로 편집 화면을 열고 에이전트의 이름, 역할, 위치를 SQLite에 저장한다."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI()
folder = Path(__file__).resolve().parent
db_file = folder / "builder.db"

# 한 화면에 놓인 에이전트 목록 전체를 JSON 한 덩어리로 보관한다.
# 4교시의 history.db는 건드리지 않는다.
with closing(sqlite3.connect(db_file)) as db:
    db.execute("CREATE TABLE IF NOT EXISTS board (id INTEGER PRIMARY KEY, data TEXT NOT NULL)")


class Agent(BaseModel):
    """카드 한 장에 필요한 값이다. 이름을 바꿔도 id는 그대로 둔다."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    id: str = Field(min_length=1, max_length=64)
    kind: Literal["manager", "lookup", "policy", "writer", "custom"]
    name: str = Field(min_length=1, max_length=30)
    role: str = Field(min_length=1, max_length=160)
    x: int = Field(ge=0, le=1600)
    y: int = Field(ge=0, le=4000)


@app.get("/")
def home():
    """브라우저에서 처음 여는 화면이다. 마우스로 카드를 옮기는 코드도 여기에 있다."""
    return FileResponse(folder / "05_builder.html")


@app.get("/style.css")
def style():
    """목록과 편집판, 카드의 모양을 정한다."""
    return FileResponse(folder / "05_builder.css", media_type="text/css")


@app.get("/api/agents")
def load_agents():
    """처음 열면 빈 목록을, 저장한 적이 있으면 그때의 목록을 돌려준다."""
    with closing(sqlite3.connect(db_file)) as db:
        row = db.execute("SELECT data FROM board WHERE id = 1").fetchone()
    return json.loads(row[0]) if row else []


@app.put("/api/agents")
def save_agents(agents: list[Agent]):
    """배치 저장을 누르면 편집판 한 개를 통째로 저장한다."""
    if len(agents) > 24 or len({a.id for a in agents}) != len(agents):
        raise HTTPException(400, "카드는 24개까지 놓을 수 있고 카드마다 다른 id가 필요합니다.")
    data = json.dumps([a.model_dump() for a in agents], ensure_ascii=False)
    with closing(sqlite3.connect(db_file)) as db:
        # 처음 저장할 때는 새 줄을 만들고, 다음부터는 같은 줄을 바꾼다.
        db.execute("INSERT OR REPLACE INTO board (id, data) VALUES (1, ?)", (data,))
        db.commit()
    return {"count": len(agents)}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=18725, access_log=False)
