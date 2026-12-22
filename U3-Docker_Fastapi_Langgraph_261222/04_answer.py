from fastapi.testclient import TestClient
from local_checks import app, check, READY

with TestClient(app) as client:
    for limit in (1, 2):
        payload = {"review": "배송 지연", "draft": READY + " 무조건 환불", "limit": limit}
        status = "escalated" if limit == 1 else "approved"
        code, data = check(client, ("보상 단정", payload, 200, status, limit))
        print(limit, code, data["status"], data["issues"])
        assert ("무조건 환불" in data["draft"]) == (limit == 1)