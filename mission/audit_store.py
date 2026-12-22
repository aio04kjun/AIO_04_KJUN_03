from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from typing import Any

DEFAULT_DB_PATH = Path(
    os.environ.get("AUDIT_DB_PATH", str(Path(tempfile.gettempdir()) / "pii_audit.db"))
)


def _connect(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DEFAULT_DB_PATH) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                doc_type TEXT NOT NULL,
                status TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                attempt INTEGER NOT NULL,
                masked_count INTEGER NOT NULL,
                findings_json TEXT NOT NULL
            )
            """
        )


def record_audit(
    doc_type: str,
    result: dict[str, Any],
    db_path: Path = DEFAULT_DB_PATH,
) -> int:
    """개인정보 원문은 저장하지 않고 보안 검수 요약 메타데이터만 기록합니다."""
    created_at = datetime.now(timezone.utc).isoformat()
    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO audit_logs (
                created_at, doc_type, status, risk_level,
                attempt, masked_count, findings_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                created_at,
                doc_type,
                result["status"],
                result["risk_level"],
                result["attempt"],
                result["masked_count"],
                json.dumps(result["findings"], ensure_ascii=False),
            ),
        )
        return int(cursor.lastrowid)


def list_audits(limit: int = 20, db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, doc_type, status, risk_level,
                   attempt, masked_count, findings_json
            FROM audit_logs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        {
            "id": row["id"],
            "created_at": row["created_at"],
            "doc_type": row["doc_type"],
            "status": row["status"],
            "risk_level": row["risk_level"],
            "attempt": row["attempt"],
            "masked_count": row["masked_count"],
            "findings": json.loads(row["findings_json"]),
        }
        for row in rows
    ]
