"""2교시. PC에서 py -3.13 02_panic.py를 실행한다.

실습용 API 컨테이너 안에서만 신호를 보낸다. 이 파일은 앱을 다시 켜지 않는다.
Docker가 앱을 다시 시작했는지 실행 번호, 로그, 재시작 횟수로 확인한다.
"""
import json
import time

from lab_tools import api_id, docker, read_api, wait_for


def main():
    """종료 코드 42로 앱이 끝나면 같은 컨테이너에서 새 앱이 실행돼야 한다."""
    cid = api_id()
    count = wait_for(cid, "healthy")
    info = json.loads(docker("inspect", cid))[0]
    policy = info["HostConfig"]["RestartPolicy"]
    if policy["Name"] != "on-failure" or policy["MaximumRetryCount"] != 3:
        raise SystemExit("compose.yaml의 restart 설정을 확인하고 00_lab.py up을 실행하세요.")

    before = read_api("/health")
    print("시작 전", before, flush=True)
    print("11초 뒤 앱을 종료합니다. 브라우저의 실행 번호를 적어 두세요.", flush=True)
    time.sleep(11)

    # 컨테이너 안에서 실행하는 짧은 Python 코드다. PC의 프로세스에는 신호를 보내지 않는다.
    # app.py가 신호를 받으면 PANIC을 기록한 뒤 즉시 종료한다.
    signal_code = "import os, signal; os.kill(1, signal.SIGUSR1)"
    try:
        docker("exec", cid, "python", "-c", signal_code)
    except SystemExit:
        # PID 1이 먼저 끝나면 신호를 보낸 프로그램도 함께 끝날 수 있다.
        print("신호를 보내던 프로그램이 끝났습니다. Docker가 앱을 다시 켰는지 확인합니다.")

    # 검사 중에는 아무것도 재시작하지 않는다. 같은 컨테이너 ID에서 한 번 늘어야 한다.
    wait_for(cid, "healthy", restarts=count + 1)
    after = read_api("/health")
    logs = docker("logs", "--tail", "80", cid)
    for line in logs.splitlines():
        if line.startswith(("PANIC", "START")):
            print(line)

    # 이번 실행의 종료 로그와 새 프로세스 시작 로그를 모두 확인한다.
    if f"PANIC {before['boot']} exit=42" not in logs or f"START {after['boot']} pid 1" not in logs:
        raise SystemExit("종료와 시작 로그를 확인할 수 없습니다.")
    if before["boot"] == after["boot"] or before["count"] != after["count"]:
        raise SystemExit("실행 번호가 그대로이거나 수령 건수가 달라졌습니다.")
    print("자동 재시작 후", after)
    print("PASS 02  앱은 한 번 다시 시작했고 수령 건수는 그대로입니다.")


if __name__ == "__main__":
    main()