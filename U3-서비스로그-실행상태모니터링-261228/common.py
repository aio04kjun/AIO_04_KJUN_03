"""공통 도구 · 주소, 간단한 HTTP 조회, 결과 파일."""
from http.client import HTTPConnection, HTTPException
from pathlib import Path
import json

PORTS = {"memo1": 18501, "memo2": 18502, "memo3": 18503}
OUT = Path(__file__).parent / "output"
CURRENT = OUT / "current.txt"


def get(name, path):
    conn = HTTPConnection("127.0.0.1", PORTS[name], timeout=2)
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        response.read()
        return response.status
    except (OSError, HTTPException):
        return 0  # HTTP 응답을 받지 못한 경우
    finally:
        conn.close()


def save(file, data):
    temp = file.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(file)


def read(file):
    if not file.exists():
        raise SystemExit(f"{file.name} 없음 · 교안의 앞 단계를 먼저 실행하세요.")
    return json.loads(file.read_text(encoding="utf-8"))


def current():
    if not CURRENT.exists():
        raise SystemExit("먼저 09_requests.py memo2 를 실행하세요.")
    return OUT / CURRENT.read_text(encoding="utf-8").strip()