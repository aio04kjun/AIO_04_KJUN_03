from fastapi.testclient import TestClient

from local_checks import CASES, app, check
from serve import running

if __name__ == "__main__":
    with TestClient(app) as local:
        expected = [check(local, case) for case in CASES]

    with running() as remote:
        actual = [check(remote, case) for case in CASES]
        for case, left, right in zip(CASES, expected, actual):
            assert left == right, f"{case[0]} 불일치:\n  local={left}\n  remote={right}"
            print(f"PASS [Parity] {case[0]} -> HTTP {right[0]} 일치")

        audits = remote.get("/audits?limit=10")
        assert audits.status_code == 200 and len(audits.json()) == 6
        print(f"PASS [Container Audits] {len(audits.json())}건 기록 확인")

    print(f"ALL PASS ({len(CASES)}/{len(CASES)} Parity + Audits)")
