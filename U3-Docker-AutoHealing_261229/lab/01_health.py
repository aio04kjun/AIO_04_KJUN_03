"""1교시. PC에서 py -3.13 01_health.py를 실행하고 수령 화면을 함께 본다.

DB만 껐다가 다시 켠다. 그동안 FastAPI가 살아 있는지, 다시 시작한 적이 있는지 비교한다.
실습 중에는 새 수령 기록을 추가하지 않는다.
"""
import time

from lab_tools import api_id, compose, read_api, wait_for


def main():
    """DB 중단 전후에 같은 앱이 같은 수령 기록을 읽는지 검사한다."""
    cid = api_id()
    restarts = wait_for(cid, "healthy")
    before = read_api("/health")
    print("시작 전", before, flush=True)

    try:
        # API는 그대로 둔다. DB만 꺼도 /health가 실패하는지 확인한다.
        compose("stop", "db", show=True)
        during = wait_for(cid, "unhealthy")
        live = read_api("/live")
        problem = read_api("/health", expected=503)
        print("/live 200", live, "/health 503", problem, flush=True)
        if live["boot"] != before["boot"] or during != restarts:
            raise SystemExit("DB를 끈 동안 API가 다시 시작됐습니다. 로그를 확인하세요.")

        print("브라우저에서 수령 버튼을 확인하세요. 12초 뒤 DB를 다시 켭니다.", flush=True)
        time.sleep(12)
    finally:
        # 검사 도중 오류가 나거나 Ctrl+C를 한 번 눌러도 DB를 다시 켜도록 시도한다.
        compose("start", "db", show=True)

    after_restarts = wait_for(cid, "healthy")
    after = read_api("/health")
    print("DB 복구 후", after)
    if after != before or after_restarts != restarts:
        raise SystemExit("실행 번호, 재시작 횟수 또는 수령 건수가 바뀌었습니다.")
    print("PASS 01  앱이 다시 시작되지 않고 DB에 연결됐습니다.")


if __name__ == "__main__":
    main()