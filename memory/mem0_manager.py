import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
DB_PATH = ROOT_DIR / "data" / "customer_ops.db"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ensure_table() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS user_memory (
                memory_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                fact_type TEXT NOT NULL,
                fact_text TEXT NOT NULL,
                source_text TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, fact_type, fact_text)
            )
            """
        )


def _extract_facts(conversation_text: str) -> list[tuple[str, str]]:
    facts: list[tuple[str, str]] = []
    text = conversation_text.strip()
    if not text:
        return facts

    for line in re.split(r"[\n.!?]+", text):
        line = line.strip()
        if not line:
            continue
        lowered = line.lower()
        if any(token in lowered for token in ("prefer", "favorite", "likes", "wants", "language")):
            facts.append(("preference", line))
        if any(token in lowered for token in ("problem", "issue", "defective", "damaged", "broken", "complaint", "failed")):
            facts.append(("past_issue", line))

    if not facts:
        facts.append(("conversation_summary", text[:500]))
    return list(dict.fromkeys(facts))


def get_user_memory(user_id: str) -> list[dict[str, str]]:
    normalized_user_id = user_id.strip()
    if not normalized_user_id:
        return []
    _ensure_table()

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT memory_id, user_id, fact_type, fact_text, source_text,
                   created_at, updated_at
            FROM user_memory
            WHERE user_id = ?
            ORDER BY updated_at DESC, memory_id DESC
            """,
            (normalized_user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def save_user_memory(user_id: str, conversation_text: str) -> list[dict[str, str]]:
    normalized_user_id = user_id.strip()
    normalized_conversation = conversation_text.strip()
    if not normalized_user_id:
        raise ValueError("user_id must not be empty")
    if not normalized_conversation:
        return get_user_memory(normalized_user_id)

    _ensure_table()
    now = _utc_now()
    with sqlite3.connect(DB_PATH) as connection:
        for fact_type, fact_text in _extract_facts(normalized_conversation):
            connection.execute(
                """
                INSERT INTO user_memory
                    (user_id, fact_type, fact_text, source_text, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, fact_type, fact_text)
                DO UPDATE SET source_text = excluded.source_text,
                              updated_at = excluded.updated_at
                """,
                (
                    normalized_user_id,
                    fact_type,
                    fact_text,
                    normalized_conversation,
                    now,
                    now,
                ),
            )
    return get_user_memory(normalized_user_id)
