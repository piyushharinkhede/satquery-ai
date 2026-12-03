import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import settings


def initialize_database() -> None:
    path = settings.resolve(settings.database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                filename TEXT NOT NULL,
                image_path TEXT NOT NULL,
                result_json TEXT NOT NULL
            )
            """
        )
        connection.commit()


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    path: Path = settings.resolve(settings.database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    try:
        yield db
    finally:
        db.close()


def save_analysis(
    analysis_id: str, filename: str, image_path: str, result: dict[str, Any]
) -> str:
    created_at = datetime.now(timezone.utc).isoformat()
    with connection() as db:
        db.execute(
            "INSERT INTO analyses (id, created_at, filename, image_path, result_json) VALUES (?, ?, ?, ?, ?)",
            (analysis_id, created_at, filename, image_path, json.dumps(result)),
        )
        db.commit()
    return created_at


def get_analysis(analysis_id: str) -> dict[str, Any] | None:
    with connection() as db:
        row = db.execute(
            "SELECT id, created_at, filename, image_path, result_json FROM analyses WHERE id = ?",
            (analysis_id,),
        ).fetchone()
    if row is None:
        return None
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "filename": row["filename"],
        "image_path": row["image_path"],
        "result": json.loads(row["result_json"]),
    }


def update_analysis_result(analysis_id: str, result: dict[str, Any]) -> bool:
    with connection() as db:
        cursor = db.execute(
            "UPDATE analyses SET result_json = ? WHERE id = ?",
            (json.dumps(result), analysis_id),
        )
        db.commit()
    return cursor.rowcount > 0


def list_analyses(limit: int = 50) -> list[dict[str, Any]]:
    with connection() as db:
        rows = db.execute(
            "SELECT id, created_at, filename, result_json FROM analyses ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    entries = []
    for row in rows:
        result = json.loads(row["result_json"])
        entries.append(
            {
                "id": row["id"],
                "created_at": row["created_at"],
                "filename": row["filename"],
                "summary": result.get("summary", {}),
                "status": result.get("status", {}),
            }
        )
    return entries
