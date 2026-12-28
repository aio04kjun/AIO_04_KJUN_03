import sqlite3
from contextlib import closing
from socket import gethostname
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

app = FastAPI()
templates = Jinja2Templates(directory=".")


def query(sql, values=()):
    with closing(sqlite3.connect("memo.db")) as db:
        rows = db.execute(sql, values).fetchall()
        db.commit()
        return rows


query("CREATE TABLE IF NOT EXISTS memos (id INTEGER PRIMARY KEY, text TEXT NOT NULL)")


@app.get("/health")
def health():
    query("SELECT id FROM memos LIMIT 1")
    return {"ok": True}


@app.get("/")
def home(request: Request):
    memos = query("SELECT id, text FROM memos ORDER BY id DESC")
    return templates.TemplateResponse(
        request=request, name="index.html",
        context={"memos": memos, "server": gethostname(), "editable": True}
    )


@app.post("/add")
def add(text: str = Form(...)):
    if not text.strip():
        raise HTTPException(400, "메모를 입력하세요.")
    query("INSERT INTO memos(text) VALUES (?)", (text.strip(),))
    print("CREATE", flush=True)
    return RedirectResponse("/", status_code=303)


@app.post("/edit/{memo_id}")
def edit(memo_id: int, text: str = Form(...)):
    if not text.strip():
        raise HTTPException(400, "메모를 입력하세요.")
    query("UPDATE memos SET text=? WHERE id=?", (text.strip(), memo_id))
    print("UPDATE", memo_id, flush=True)
    return RedirectResponse("/", status_code=303)


@app.post("/delete/{memo_id}")
def delete(memo_id: int):
    query("DELETE FROM memos WHERE id=?", (memo_id,))
    print("DELETE", memo_id, flush=True)
    return RedirectResponse("/", status_code=303)
