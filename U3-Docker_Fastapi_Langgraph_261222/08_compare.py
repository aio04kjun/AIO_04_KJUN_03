from fastapi.testclient import TestClient
from local_checks import app, CASES, check
from serve import running

with TestClient(app) as local:
    expected = [check(local, case) for case in CASES]

for round_no in (1, 2):
    with running() as remote:
        actual = [check(remote, case) for case in CASES]
        for case, left, right in zip(CASES, expected, actual):
            assert left == right, case[0]
            print(round_no, case[0], right[0], "일치")
    print(f"{round_no}번째 컨테이너 종료")
print("PASS 8/8")