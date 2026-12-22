from contextlib import contextmanager
import subprocess
import time

import httpx

IMAGE = "pii-guard-api:1.0"


def docker(*args: str) -> str:
    return subprocess.check_output(["docker", *args], encoding="utf-8").strip()


@contextmanager
def running(port: int = 18560):
    cid = docker(
        "run",
        "-d",
        "--rm",
        "--label",
        "lab=pii-guard-api",
        "-p",
        f"127.0.0.1:{port}:8000",
        IMAGE,
    )
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}",
            trust_env=False,
            timeout=5,
        ) as client:
            for _ in range(60):
                try:
                    response = client.get("/health")
                    if (
                        response.status_code == 200
                        and response.json().get("service") == "pii-guard-api"
                    ):
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.5)
            else:
                raise RuntimeError("API 준비 실패: " + docker("logs", "--tail", "20", cid))
            yield client
    finally:
        docker("stop", "-t", "5", cid)


if __name__ == "__main__":
    with running() as client:
        print("HEALTH:", client.get("/health").json())
        result = client.post(
            "/inspect",
            json={
                "doc_type": "cs_reply",
                "content": "담당자 010-1234-5678 / test@example.com 확인 요청",
                "limit": 2,
            },
        )
        result.raise_for_status()
        body = result.json()
        print("INSPECT:", result.status_code, body)
        assert body["status"] == "approved" and body["attempt"] == 2 and body["masked_count"] == 2
    print("컨테이너 정상 종료")
