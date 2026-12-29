"""PC에서 00·01·02 실습 파일이 함께 쓰는 함수 모음이다.

Python 표준 라이브러리로 Docker와 웹 앱에 직접 요청한다.
Compose 파일은 언제나 이 파일과 같은 폴더에서 찾는다.
"""
import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

# Windows에서 출력을 파일로 저장해도 한글을 UTF-8로 읽을 수 있게 한다.
for stream in (sys.stdout, sys.stderr):
    if not stream.isatty():
        stream.reconfigure(encoding="utf-8")

LAB = Path(__file__).resolve().parent
URL = "http://127.0.0.1:18701"


def docker(*args, show=False):
    """Docker에 명령과 인자를 직접 전달한다. show=True이면 출력을 실시간으로 보여 준다."""
    try:
        result = subprocess.run(
            ["docker", *args], cwd=LAB, check=True,
            stdout=None if show else subprocess.PIPE,
            encoding="utf-8", errors="replace",
        )
    except FileNotFoundError:
        raise SystemExit("Docker Desktop을 설치하고 터미널을 다시 여세요.") from None
    except subprocess.CalledProcessError:
        raise SystemExit("Docker 명령이 실패했습니다. 위 메시지와 Docker Desktop을 확인하세요.") from None
    if not show:
        return result.stdout.strip()


def compose(*args, show=False):
    """이 수업의 compose.yaml에 정의된 서비스에만 명령을 보낸다."""
    return docker("compose", "-f", "compose.yaml", *args, show=show)


def read_api(path, expected=200):
    """HTTP 상태 코드를 검사하고 JSON 본문을 Python 자료로 바꾼다."""
    try:
        with urlopen(URL + path, timeout=10) as response:
            code, data = response.status, json.load(response)
    except HTTPError as error:
        code, data = error.code, json.load(error)
    except OSError as error:
        raise SystemExit(f"API 연결 실패. 00_lab.py up을 먼저 실행하세요. {error}") from None
    if code != expected:
        raise SystemExit(f"{path}에서 {expected}을 예상했지만 {code}이 왔습니다.")
    return data


def api_id():
    """실습 앱의 컨테이너 ID를 한 번만 얻는다. 재시작 후에도 이 ID를 확인한다."""
    cid = compose("ps", "-q", "api")
    if not cid:
        raise SystemExit("API가 꺼져 있습니다. 먼저 00_lab.py up을 실행하세요.")
    return cid


def inspect_api(cid):
    """컨테이너 실행 상태와 검사 결과, 지금까지 다시 켜진 횟수를 따로 읽는다."""
    info = json.loads(docker("inspect", cid))[0]
    if info["Config"]["Image"] != "day54-merch:py":
        raise SystemExit("이 수업용 이미지가 아닙니다. 00_lab.py build와 up을 확인하세요.")
    state = info["State"]
    return state["Status"], state["Health"]["Status"], info["RestartCount"]


def wait_for(cid, target, restarts=None):
    """고정된 시간 뒤에 성공으로 간주하지 않고, 원하는 상태가 실제로 올 때까지 확인한다."""
    deadline = time.monotonic() + 75
    previous = None
    while time.monotonic() < deadline:
        status, health, count = inspect_api(cid)
        if previous != (status, health, count):
            print(f"  {status}  {health}  재시작 {count}회", flush=True)
            previous = status, health, count
        if status == "running" and health == target and (restarts is None or count == restarts):
            return count
        time.sleep(1)
    raise SystemExit("기다린 결과가 나오지 않았습니다. 00_lab.py logs에서 원인을 확인하세요.")