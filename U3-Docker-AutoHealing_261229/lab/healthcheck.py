"""Docker가 API 컨테이너 안에서 실행한다. DB까지 읽을 수 있는지 알아본다.

성공하면 0, 연결 실패나 503 응답이면 1로 끝난다.
종료되는 것은 이 검사 프로그램이다. app.py는 계속 실행될 수 있다.
"""
import sys
from urllib.request import urlopen

# Dockerfile의 제한 시간 3초 안에 오류 원인을 출력하도록 2.5초만 기다린다.
try:
    with urlopen("http://127.0.0.1:8000/health", timeout=2.5) as response:
        print(response.read().decode())
except OSError as error:
    # Docker가 상태 검사 내역에 이 메시지와 종료 코드를 남긴다.
    print(error)
    sys.exit(1)