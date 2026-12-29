"""수업 준비와 정리. PC에서 py -3.13 00_lab.py build, 이어서 py -3.13 00_lab.py up을 실행한다.

build는 Dockerfile로 이미지를 만들고, up은 그 이미지와 PostgreSQL을 켠다.
status, logs, records로 실습 도중 상태를 볼 수 있다. down은 DB 기록을 남긴다.
"""
import argparse

from lab_tools import URL, api_id, compose, inspect_api, read_api


def main():
    """학생이 직접 고른 단계만 실행한다. up은 이미지를 자동으로 빌드하지 않는다."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["build", "up", "status", "logs", "records", "down"])
    step = parser.parse_args().step

    if step == "build":
        # 설정이 올바른지 확인한 뒤 앱 이미지만 만든다. DB는 공식 이미지를 쓴다.
        compose("config", "-q")
        compose("build", "api", show=True)
        print("이미지를 만들었습니다. 다음 단계는 py -3.13 00_lab.py up 입니다.")
    elif step == "up":
        # 두 서비스의 상태 검사가 모두 성공할 때까지 기다린다.
        compose("up", "-d", "--no-build", "--wait", "--wait-timeout", "100", show=True)
        compose("exec", "-T", "api", "python", "-m", "pip", "check", show=True)
        print("수령대", URL, read_api("/health"))
    elif step == "status":
        # DB 중단 중에도 앱의 실행 상태와 Docker의 검사 결과를 비교할 수 있다.
        compose("ps", "-a", show=True)
        cid = api_id()
        status, health, count = inspect_api(cid)
        print(f"API {cid[:12]}  {status}  {health}  재시작 {count}회")
    elif step == "logs":
        # 두 서비스의 최근 로그를 시간과 함께 읽는다.
        compose("logs", "--tail", "25", "--timestamps", "api", "db", show=True)
    elif step == "records":
        # 웹 화면을 거치지 않고 PostgreSQL에서 직접 수령 내역을 읽는다.
        compose("exec", "-T", "db", "psql", "-U", "booth", "-d", "concert",
                "-c", "SELECT ticket, picked_at FROM pickups ORDER BY picked_at;", show=True)
    else:
        # 볼륨 삭제 옵션을 주지 않으므로 다음 시간에도 수령 내역이 남는다.
        compose("down", show=True)


if __name__ == "__main__":
    main()