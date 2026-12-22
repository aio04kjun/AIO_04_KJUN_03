import subprocess
import time
from contextlib import contextmanager
import httpx

IMAGE = "day50-review:1.0"


def docker(*args):
    return subprocess.check_output(["docker", *args], encoding="utf-8").strip()


@contextmanager
def running(port=18550):
    cid = docker("run", "-d", "--rm", "--label", "lab=day50-review",
                 "-p", f"127.0.0.1:{port}:8000", IMAGE)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False,
                          timeout=3) as client:
            for _ in range(60):
                try:
                    response = client.get("/health")
                    if response.status_code == 200 and response.json().get("service") == "day50-review":
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.5)
            else:
                raise RuntimeError("API 준비 실패: " + docker("logs", "--tail", "10", cid))
            yield client
    finally:
        docker("stop", "-t", "5", cid)  # 이번 호출이 만든 ID만 종료


if __name__ == "__main__":
    with running() as client:
        print("127.0.0.1:18550 -> 8000", client.get("/health").json())
        result = client.post("/review", json={"review": "상품 파손", "draft": "무조건 환불"})
        result.raise_for_status()
        print(result.status_code, result.json())
        assert result.json()["attempt"] == 2 and result.json()["status"] == "approved"
    print("실습 컨테이너 종료")