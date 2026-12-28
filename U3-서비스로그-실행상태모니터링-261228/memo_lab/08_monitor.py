"""8교시 · PC에서 실행하는 읽기 전용 모니터."""
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from time import perf_counter

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse

app = FastAPI()
servers = {"memo1": 18501, "memo2": 18502, "memo3": 18503}


def docker(*args):
    # docker logs는 표준 출력과 표준 오류를 모두 사용한다.
    return subprocess.check_output(
        ["docker", *args], stderr=subprocess.STDOUT, timeout=4,
        encoding="utf-8", errors="replace"
    ).splitlines()


def check_web(port):
    connection = HTTPConnection("127.0.0.1", port, timeout=1)
    start = perf_counter()
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        if response.status != 200:
            return f"HTTP {response.status}", None
        if json.load(response) == {"ok": True}:
            return "200 OK", round((perf_counter() - start) * 1000, 1)
        return "본문 오류", None
    except (OSError, HTTPException, ValueError):
        return "FAIL", None
    finally:
        connection.close()


def read_server(name, state):
    port = servers[name]
    web, ms = check_web(port)
    logs = []
    if state not in ("missing", "unknown"):
        try:
            logs = docker("logs", "--timestamps", "--tail", "200", name)
        except (OSError, subprocess.SubprocessError):
            logs = None
    return dict(name=name, port=port, state=state, web=web, ms=ms, logs=logs)


@app.get("/")
def dashboard():
    return FileResponse(Path(__file__).with_name("dashboard.html"))


@app.get("/api/status")
def status():
    try:
        lines = docker("ps", "-a", "--format", "{{.Names}} {{.State}}")
        states = dict(line.split() for line in lines if len(line.split()) == 2)
        states = {name: states.get(name, "missing") for name in servers}
    except (OSError, subprocess.SubprocessError):
        states = {name: "unknown" for name in servers}

    # 한 서버의 응답을 기다리는 동안 나머지 서버도 함께 확인한다.
    with ThreadPoolExecutor(max_workers=3) as pool:
        items = list(pool.map(read_server, servers, states.values()))
    return {"time": datetime.now().strftime("%H:%M:%S"), "servers": items}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=18510, access_log=False)
