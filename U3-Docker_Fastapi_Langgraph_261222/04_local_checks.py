from fastapi.testclient import TestClient
from api import app

READY = "불편을 드려 죄송합니다. 고객센터로 연락 주세요."
CASES = [
    ("즉시 승인", {"review": "배송 지연", "draft": READY}, 200, "approved", 1),
    ("수정 후 승인", {"review": "상품 파손", "draft": "무조건 환불"}, 200, "approved", 2),
    ("한도 소진", {"review": "배송 지연", "draft": "확인 중", "limit": 1}, 200, "escalated", 1),
    ("입력 오류", {"review": "배송 지연", "draft": "  "}, 422, None, None),
]


def check(client, case):
    name, payload, code, status, attempt = case
    response = client.post("/review", json=payload)
    data = response.json()
    assert response.status_code == code, name
    if code == 200:
        assert (data["status"], data["attempt"]) == (status, attempt), name
    else:
        assert data["detail"][0]["loc"][-1] == "draft", name
    return response.status_code, data


if __name__ == "__main__":
    with TestClient(app) as client:
        for case in CASES:
            code, data = check(client, case)
            print("PASS", case[0], code, data.get("status", "validation_error"))