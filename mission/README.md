# PII Guard & Document Security API

규칙 기반 **LangGraph**와 **FastAPI**, **PyYAML**, **SQLite**, **Docker**를 결합해 문서 내 개인정보(PII) 및 기밀 키워드를 탐지하고 자동 마스킹·재검증 또는 보안 격리(`quarantined`)를 수행하는 API 서비스입니다.

---

## 1. 프로젝트 구조

```text
mission/
├── rules.yaml          # 외부화된 PII 정규식 패턴, 기밀 키워드, 문서 등급 정책
├── pii_graph.py        # 규칙 기반 LangGraph 상태 그래프 (classify → inspect ↔ mask)
├── audit_store.py      # SQLite 감사 로그 저장소 (원문 미저장, 메타데이터만 기록)
├── api.py              # FastAPI 엔드포인트 (/health, /rules, /inspect, /audits, /docs)
├── requirements.txt    # 고정 버전 의존성 목록
├── Dockerfile          # python:3.13-slim + 비루트(10001) 컨테이너 이미지 정의
├── .dockerignore       # 화이트리스트 기반 빌드 컨텍스트 최소화
├── local_checks.py     # FastAPI TestClient 로컬 자동 검증
├── serve.py            # Docker 컨테이너 기동 및 헬스체크/호출 테스트
└── verify_parity.py    # 로컬(TestClient) vs Docker 컨테이너 응답 100% 일치 검증
```

## 2. LangGraph 워크플로우

```text
START ──▶ classify ──▶ inspect ──(approved)──▶ END
                          │ ▲
                (masking) │ │
                          ▼ │
                         mask
                          │
            (quarantined) ▼
                         END
```

- **즉시 승인 (`approved`, 1회)**: 개인정보 및 기밀 키워드가 없는 경우
- **자동 마스킹 후 승인 (`approved`, 2회)**: `notice` / `cs_reply` / `log` 문서에서 PII(주민번호·전화번호·카드번호·이메일) 탐지 → 자동 마스킹 → 재검사 통과
- **보안 격리 (`quarantined`)**:
  - `secret_keywords`(예: `대외비`, `API_SECRET`) 포함 시 즉시 격리
  - `confidential` 등급 문서에 PII가 포함된 경우 마스킹하지 않고 즉시 격리
  - 최대 검사 횟수(`limit`) 도달 시 격리

---

## 3. 로컬 실행 및 검증

```powershell
# 1) 로컬 자동 테스트
..\.venv\Scripts\python.exe local_checks.py

# 2) 로컬 API 서버 실행 (Swagger UI: http://127.0.0.1:8000/docs)
..\.venv\Scripts\python.exe api.py
```

---

## 4. Docker 이미지 빌드 및 로컬 컨테이너 실행

Docker Desktop이 실행된 상태에서 아래 명령을 수행합니다.

```powershell
# 1) 이미지 빌드
docker build -t pii-guard-api:1.0 .

# 2) 컨테이너 백그라운드 실행 (로컬 18560 포트 → 컨테이너 8000 포트)
docker run -d --name pii-guard -p 127.0.0.1:18560:8000 pii-guard-api:1.0

# 3) 상태 확인 및 Swagger UI 접속
# 브라우저에서 http://127.0.0.1:18560/docs 접속
curl.exe http://127.0.0.1:18560/health

# 4) 로컬 vs 컨테이너 응답 일치(Parity) 자동 검증
..\.venv\Scripts\python.exe verify_parity.py

# 5) 컨테이너 중지 및 삭제
docker stop pii-guard
docker rm pii-guard
```

---

## 5. Docker Hub 배포 및 이미지 다운로드·실행 명령어

로컬 검증 완료 후 `<DOCKERHUB_USERNAME>`을 본인의 Docker Hub 계정 ID로 바꿔 실행합니다.

### (1) Docker Hub 로그인 및 이미지 푸시(배포)
```powershell
# 1) Docker Hub 로그인
docker login

# 2) 로컬 이미지에 Docker Hub 저장소 태그 부여
docker tag pii-guard-api:1.0 <DOCKERHUB_USERNAME>/pii-guard-api:1.0
docker tag pii-guard-api:1.0 <DOCKERHUB_USERNAME>/pii-guard-api:latest

# 3) Docker Hub에 이미지 업로드 (Push)
docker push <DOCKERHUB_USERNAME>/pii-guard-api:1.0
docker push <DOCKERHUB_USERNAME>/pii-guard-api:latest
```

### (2) 다른 PC 또는 환경에서 이미지 다운로드(Pull) 및 컨테이너 실행
```powershell
# 1) Docker Hub에서 이미지 다운로드
docker pull <DOCKERHUB_USERNAME>/pii-guard-api:1.0

# 2) 다운로드한 이미지로 컨테이너 실행
docker run -d --name pii-guard-prod -p 8000:8000 <DOCKERHUB_USERNAME>/pii-guard-api:1.0

# 3) 정상 동작 확인
curl.exe http://127.0.0.1:8000/health
# 브라우저에서 http://127.0.0.1:8000/docs 접속하여 Swagger UI 테스트

# 4) 실행 로그 확인 및 종료/정리
docker logs -f pii-guard-prod
docker stop pii-guard-prod
docker rm pii-guard-prod
```
