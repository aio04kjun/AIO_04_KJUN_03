import os
import socket
import subprocess
import time

from pathlib import Path
from typing import Literal
from contextlib import asynccontextmanager

import psycopg

from psycopg.rows import dict_row
from dotenv import load_dotenv

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# 1. 환경변수 로드
# ============================================================

load_dotenv()

# 실행환경 구분
USE_SSH = os.getenv("USE_SSH", 'false').lower() == 'true'

# EC2 SSH 접속 정보
SSH_HOST = os.environ["SSH_HOST"]
SSH_PORT = int(os.environ["SSH_PORT"])
SSH_USER = os.environ["SSH_USER"]
SSH_KEY_PATH = os.environ["SSH_KEY_PATH"]


# AWS RDS PostgreSQL 접속 정보
PGHOST = os.environ["PGHOST"]
PGPORT = int(os.environ["PGPORT"])
PGDATABASE = os.environ["PGDATABASE"]
PGUSER = os.environ["PGUSER"]
PGPASSWORD = os.environ["PGPASSWORD"]
PGSSLMODE = os.environ["PGSSLMODE"]
PGCONNECT_TIMEOUT = int(os.environ["PGCONNECT_TIMEOUT"])


# 로컬 SSH 터널 포트
LOCAL_PORT = 15432


# ============================================================
# 2. SSH 터널 생성
# ============================================================

def create_ssh_tunnel():

    # PEM 파일 존재 여부 확인
    if not Path(SSH_KEY_PATH).is_file():

        raise FileNotFoundError(
            f"PEM 파일을 찾을 수 없습니다: {SSH_KEY_PATH}"
        )

    # 로컬 포트 사용 여부 확인
    with socket.socket() as sock:

        try:
            sock.bind(("127.0.0.1", LOCAL_PORT))

        except OSError as exc:
            raise RuntimeError(
                f"{LOCAL_PORT} 포트가 이미 사용 중입니다."
            ) from exc

    # SSH 명령어 구성
    command = [
        r"C:\Windows\System32\OpenSSH\ssh.exe",

        # 원격 명령어 실행 없이 터널만 생성
        "-N",

        # EC2 개인키 파일
        "-i", SSH_KEY_PATH,

        # SSH 포트
        "-p", str(SSH_PORT),

        # 지정한 개인키 사용
        "-o", "IdentitiesOnly=yes",

        # 사용자 입력 대기 방지
        "-o", "BatchMode=yes",

        # SSH 서버 호스트 키 검증
        "-o", "StrictHostKeyChecking=yes",

        # 포트 포워딩 실패 시 종료
        "-o", "ExitOnForwardFailure=yes",

        # 연결 제한 시간
        "-o", "ConnectTimeout=10",

        # SSH 연결 유지
        "-o", "ServerAliveInterval=30",
        "-o", "ServerAliveCountMax=3",

        # 로컬 포트 포워딩
        "-L",
        f"127.0.0.1:{LOCAL_PORT}:{PGHOST}:{PGPORT}",

        # EC2 접속
        f"{SSH_USER}@{SSH_HOST}"
    ]

    # SSH 프로세스 실행
    process = subprocess.Popen(command)

    try:

        # SSH 터널이 열릴 때까지 대기
        for _ in range(60):

            # 프로세스가 비정상 종료된 경우
            if process.poll() is not None:

                raise RuntimeError(
                    "SSH 연결 실패. EC2 주소, PEM 파일, "
                    "사용자명 및 호스트 키를 확인하세요."
                )

            try:

                with socket.create_connection(
                    ("127.0.0.1", LOCAL_PORT),
                    timeout=0.5
                ):

                    print("SSH 터널 생성 완료")
                    print(f"로컬 포트: {LOCAL_PORT}")

                    return process

            except OSError:
                time.sleep(0.2)

        raise TimeoutError("SSH 터널 연결 시간 초과")

    except BaseException:

        close_ssh_tunnel(process)
        raise


# ============================================================
# 3. SSH 터널 종료
# ============================================================

def close_ssh_tunnel(process):

    if process.poll() is None:

        process.terminate()

        try:
            process.wait(timeout=5)

        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    print("SSH 터널 종료")


# ============================================================
# 4. PostgreSQL 연결 함수
# ============================================================

def get_connection():
    # 로컬실행시 ssh 터널 사용
    if USE_SSH:
        host = "127.0.0.1"
        port = LOCAL_PORT
    # EC2 실행시 RDS 직접 연결
    else:
        host = PGHOST
        port = PGPORT
    
    
    return psycopg.connect(        
        host=host,        
        port=port,

        # RDS 데이터베이스 정보
        dbname=PGDATABASE,
        user=PGUSER,
        password=PGPASSWORD,

        # SSL 암호화
        sslmode=PGSSLMODE,

        # 연결 제한 시간
        connect_timeout=PGCONNECT_TIMEOUT,

        # 조회 결과를 딕셔너리 형태로 반환
        row_factory=dict_row
    )


# ============================================================
# 5. FastAPI 생명주기 관리
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    print("=" * 50)
    print("FastAPI 서버 시작")

    # SSH 터널 생성
    tunnel = None
    try:
        # 실행환경에따라서 연결방식 결정
        if USE_SSH:
            print("로컬 환경 - SSH 터널 연결")
            tunnel = create_ssh_tunnel()
        else:
            print("EC2 환경 - RDS 직접 연결")

        # RDS 연결 확인
        with get_connection() as db:

            result = db.execute(
                """
                SELECT
                    current_database() AS database_name,
                    current_user AS username,
                    inet_server_addr() AS server_ip,
                    inet_server_port() AS server_port
                """
            ).fetchone()

            print("AWS RDS 연결 성공")
            print(result)

            # 기존 테이블 확인
            db.execute(
                """
                SELECT
                    id,
                    name,
                    message,
                    status,
                    created_at
                FROM public.inquiries
                LIMIT 0
                """
            )

            print("public.inquiries 테이블 확인 완료")

        print("=" * 50)

        # FastAPI 서비스 실행
        yield

    finally:
        if tunnel is not None:
            # FastAPI 종료 시 SSH 터널 종료
            close_ssh_tunnel(tunnel)

        print("FastAPI 서버 종료")


# ============================================================
# 6. FastAPI 객체 생성
# ============================================================

app = FastAPI(
    title="AI Campus AWS RDS CRUD",
    description="EC2 SSH 터널을 이용한 PostgreSQL CRUD",
    version="1.0.0",
    lifespan=lifespan
)


# ============================================================
# 7. Pydantic 데이터 모델
# ============================================================

# 처리 상태 제한
Status = Literal["접수", "처리중", "처리완료"]


# 공통 문의 데이터
class Inquiry(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    name: str = Field(
        min_length=1,
        max_length=100,
        examples=["이규영"]
    )

    message: str = Field(
        min_length=1,
        examples=["배송 상태를 확인하고 싶습니다."]
    )


# 문의 등록
class NewInquiry(Inquiry):

    status: Status = "접수"


# 문의 수정
class EditInquiry(Inquiry):

    status: Status | None = None


# 처리 상태 수정
class ChangeStatus(BaseModel):

    model_config = ConfigDict(extra="forbid")

    status: Status


# ============================================================
# 8. 데이터베이스 예외 처리
# ============================================================

@app.exception_handler(psycopg.Error)
async def db_error(request, exc):

    return JSONResponse(
        status_code=503,
        content={
            "detail": "데이터베이스 연결 또는 SQL 실행 실패"
        }
    )


# ============================================================
# 9. 공통 SQL 실행 함수
# ============================================================

def query(statement, args=(), many=False):

    with get_connection() as db:

        # SQL 실행
        cur = db.execute(statement, args)

        # 여러 행 조회
        if many:

            return cur.fetchall()

        # 한 행 조회
        result = cur.fetchone()

        # 데이터 존재 여부 확인
        if result is None:

            raise HTTPException(
                status_code=404,
                detail="문의를 찾을 수 없습니다."
            )

        return result

    # 정상 종료 시 자동 COMMIT
    # 예외 발생 시 자동 ROLLBACK
    # DB 연결 자동 종료


# ============================================================
# 10. 기본 접속
# ============================================================

@app.get("/")
def root():

    return {
        "service": "AWS RDS CRUD API",
        "connection": "SSH Tunnel" if USE_SSH else "RDS Direct"
    }


# ============================================================
# 11. RDS 연결 상태 확인
# ============================================================

@app.get("/health")
def health():

    sql = """
        SELECT
            current_database() AS database_name,
            current_timestamp AS server_time,
            ssl AS ssl_enabled
        FROM pg_stat_ssl
        WHERE pid = pg_backend_pid()
    """

    result = query(sql)

    return {
        "database": "ok",
        "connection": "SSH Tunnel" if USE_SSH else "RDS Direct",
        "info": result
    }


# ============================================================
# 12. CREATE - 고객 문의 등록
# ============================================================

@app.post(
    "/inquiries",
    status_code=201,
    summary="고객 문의 등록"
)
def create(data: NewInquiry):

    sql = """
        INSERT INTO public.inquiries
            (name, message, status)
        VALUES
            (%s, %s, %s)
        RETURNING *
    """

    return query(
        sql,
        (data.name, data.message, data.status)
    )


# ============================================================
# 13. READ - 전체 및 상태별 조회
# ============================================================

@app.get(
    "/inquiries",
    summary="전체 문의 및 상태별 조회"
)
def listing(
    status: Status | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):

    # 상태별 조회
    if status:

        sql = """
            SELECT *
            FROM public.inquiries
            WHERE status = %s
            ORDER BY id DESC
            LIMIT %s OFFSET %s
        """

        return query(
            sql,
            (status, limit, offset),
            many=True
        )

    # 전체 조회
    sql = """
        SELECT *
        FROM public.inquiries
        ORDER BY id DESC
        LIMIT %s OFFSET %s
    """

    return query(
        sql,
        (limit, offset),
        many=True
    )


# ============================================================
# 14. READ - 단건 조회
# ============================================================

@app.get(
    "/inquiries/{id}",
    summary="고객 문의 단건 조회"
)
def read(id: int):

    sql = """
        SELECT *
        FROM public.inquiries
        WHERE id = %s
    """

    return query(sql, (id,))


# ============================================================
# 15. UPDATE - 문의 내용 수정
# ============================================================

@app.put(
    "/inquiries/{id}",
    summary="고객 문의 수정"
)
def update(id: int, data: EditInquiry):

    sql = """
        UPDATE public.inquiries
        SET
            name = %s,
            message = %s,
            status = COALESCE(%s, status)
        WHERE id = %s
        RETURNING *
    """

    return query(
        sql,
        (data.name, data.message, data.status, id)
    )


# ============================================================
# 16. PATCH - 처리 상태 변경
# ============================================================

@app.patch(
    "/inquiries/{id}/status",
    summary="문의 처리 상태 변경"
)
def change_status(id: int, data: ChangeStatus):

    sql = """
        UPDATE public.inquiries
        SET status = %s
        WHERE id = %s
        RETURNING *
    """

    return query(
        sql,
        (data.status, id)
    )


# ============================================================
# 17. DELETE - 문의 삭제
# ============================================================

@app.delete(
    "/inquiries/{id}",
    status_code=204,
    summary="고객 문의 삭제"
)
def delete(id: int):

    sql = """
        DELETE FROM public.inquiries
        WHERE id = %s
        RETURNING id
    """

    query(sql, (id,))

    return Response(status_code=204)