import sqlite3
from contextlib import closing
from fastapi import FastAPI

app = FastAPI()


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
