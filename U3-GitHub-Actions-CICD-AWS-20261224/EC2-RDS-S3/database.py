import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row


BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


def get_connection():
    """PostgreSQL 데이터베이스 연결"""

    return psycopg.connect(
        host=os.environ["PGHOST"],
        port=int(os.getenv("PGPORT", "5432")),
        dbname=os.environ["PGDATABASE"],
        user=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"],
        sslmode=os.getenv("PGSSLMODE", "require"),
        connect_timeout=int(
            os.getenv("PGCONNECT_TIMEOUT", "6")
        ),
        row_factory=dict_row
    )


def get_resource(resource_id: int):
    """리소스 ID를 이용하여 저장소 정보 조회"""
    sql = """
        SELECT
            id,
            resource_name,
            description,
            storage_type,
            region,
            bucket_name,
            object_key,
            content_type,
            encoding,
            created_at
        FROM public.resource_files
        WHERE id = %s
          AND is_active = TRUE
    """

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                sql,
                (resource_id,)
            )

            resource = cursor.fetchone()

    return resource