from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

import psycopg
from psycopg.rows import dict_row


# ============================================================
# 1. FastAPI 객체 생성
# ============================================================

app = FastAPI(
    title="AI Campus RDS 문의 관리",
    description="AWS RDS PostgreSQL CRUD 실습",
    version="1.0.0"
)


# ============================================================
# 2. Pydantic 요청 데이터 모델 정의
# ============================================================

# 처리 상태를 세 가지 값으로 제한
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
        examples=["배송일을 변경하고 싶습니다."]
    )


# 신규 문의 등록
class NewInquiry(Inquiry):
    status: Status = "접수"


# 문의 수정
class EditInquiry(Inquiry):
    status: Status | None = None


# 처리 상태 변경
class ChangeStatus(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    status: Status


# ============================================================
# 3. 데이터베이스 예외 처리
# ============================================================

@app.exception_handler(psycopg.Error)
async def db_error(request, exc):

    return JSONResponse(
        status_code=503,
        content={
            "detail": "DB 작업 실패. 연결 및 권한을 확인하세요."
        }
    )


# ============================================================
# 4. 공통 SQL 실행 함수
# ============================================================

def query(statement, args=(), many=False):

    # PostgreSQL 연결
    # 접속 정보는 환경변수에서 자동으로 읽어온다.
    with psycopg.connect(row_factory=dict_row) as db:

        # SQL 실행
        cur = db.execute(statement, args)

        # 여러 행 조회
        if many:
            return cur.fetchall()

        # 한 행 조회
        result = cur.fetchone()

        # 데이터가 존재하지 않는 경우
        if result is None:
            raise HTTPException(
                status_code=404,
                detail="문의를 찾을 수 없습니다."
            )

        return result

    # 정상 처리 시 자동 COMMIT
    # 예외 발생 시 자동 ROLLBACK
    # 데이터베이스 연결 자동 종료


# ============================================================
# 5. 데이터베이스 연결 상태 확인
# ============================================================

@app.get("/health")
def health():

    sql = """
        SELECT id, name, message, status, created_at
        FROM public.inquiries
        LIMIT 1
    """

    query(sql, many=True)

    return {
        "database": "ok"
    }


# ============================================================
# 6. CREATE - 고객 문의 등록
# ============================================================

@app.post("/inquiries", status_code=201)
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
# 7. READ - 전체 조회 및 상태별 조회
# ============================================================

@app.get("/inquiries")
def listing(
    status: Status | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):

    # 처리 상태가 전달된 경우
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

    # 처리 상태가 전달되지 않은 경우 전체 조회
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
# 8. READ - 단건 조회
# ============================================================

@app.get("/inquiries/{id}")
def read(id: int):

    sql = """
        SELECT *
        FROM public.inquiries
        WHERE id = %s
    """

    return query(sql, (id,))


# ============================================================
# 9. UPDATE - 문의 내용 수정
# ============================================================

@app.put("/inquiries/{id}")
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
# 10. PATCH - 처리 상태만 변경
# ============================================================

@app.patch("/inquiries/{id}/status")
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
# 11. DELETE - 고객 문의 삭제
# ============================================================

@app.delete("/inquiries/{id}", status_code=204)
def delete(id: int):

    sql = """
        DELETE FROM public.inquiries
        WHERE id = %s
        RETURNING id
    """

    query(sql, (id,))

    return Response(status_code=204)