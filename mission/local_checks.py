from fastapi.testclient import TestClient

from api import app

CASES = [
    (
        "즉시 승인",
        {"doc_type": "notice", "content": "내일 오전 2시에 정기 점검이 있습니다.", "limit": 2},
        200,
        "approved",
        1,
        0,
    ),
    (
        "전화/이메일 마스킹 후 승인",
        {
            "doc_type": "cs_reply",
            "content": "연락처 010-1234-5678, 메일 support@example.com 으로 문의하세요.",
            "limit": 2,
        },
        200,
        "approved",
        2,
        2,
    ),
    (
        "주민번호/카드번호 마스킹 후 승인",
        {
            "doc_type": "log",
            "content": "rrn=900101-1234567 card=1234-5678-9012-3456",
            "limit": 2,
        },
        200,
        "approved",
        2,
        2,
    ),
    (
        "한도 소진으로 격리",
        {"doc_type": "cs_reply", "content": "고객 연락처 010-9876-5432", "limit": 1},
        200,
        "quarantined",
        1,
        0,
    ),
    (
        "기밀 키워드 즉시 격리",
        {"doc_type": "notice", "content": "[대외비] API_SECRET 유출 주의", "limit": 3},
        200,
        "quarantined",
        1,
        0,
    ),
    (
        "기밀 문서(confidential) 즉시 격리",
        {"doc_type": "confidential", "content": "임원 연락처 010-5555-7777", "limit": 3},
        200,
        "quarantined",
        1,
        0,
    ),
    (
        "공백 입력 오류",
        {"doc_type": "notice", "content": "   ", "limit": 2},
        422,
        None,
        None,
        None,
    ),
]


def check(client, case):
    name, payload, code, status, attempt, masked_count = case
    response = client.post("/inspect", json=payload)
    data = response.json()
    assert response.status_code == code, f"{name}: expected {code}, got {response.status_code} ({data})"
    if code == 200:
        assert (data["status"], data["attempt"], data["masked_count"]) == (
            status,
            attempt,
            masked_count,
        ), f"{name}: unexpected response {data}"
        if status == "approved":
            assert "010-1234-5678" not in data["sanitized_content"], name
            assert "900101-1234567" not in data["sanitized_content"], name
            assert "1234-5678-9012-3456" not in data["sanitized_content"], name
            assert "support@example.com" not in data["sanitized_content"], name
    else:
        assert data["detail"][0]["loc"][-1] == "content", f"{name}: {data}"
    return response.status_code, data


if __name__ == "__main__":
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200 and health.json()["ok"] is True
        rules = client.get("/rules")
        assert rules.status_code == 200 and "rrn" in rules.json()["pii_types"]

        for case in CASES:
            code, data = check(client, case)
            print("PASS", case[0], code, data.get("status", "validation_error"))

        audits = client.get("/audits?limit=10")
        assert audits.status_code == 200 and len(audits.json()) >= 6
        print(f"PASS 감사 이력 조회 ({len(audits.json())}건)")
