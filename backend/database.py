import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).parent / "aegis_telemetry.db"


def _connect() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


def init_db():
    with closing(_connect()) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY,
                timestamp TEXT,
                user_id TEXT,
                model TEXT,
                prompt_preview TEXT,
                risk_score INTEGER,
                status TEXT,
                triggers TEXT,
                latency_ms REAL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS prompt_history (
                id TEXT PRIMARY KEY,
                timestamp TEXT,
                raw_prompt TEXT,
                engineered_prompt TEXT,
                task_mode TEXT,
                precision_level TEXT,
                output_format TEXT,
                before_score INTEGER,
                after_score INTEGER,
                engine_mode TEXT,
                provider TEXT,
                model TEXT,
                ai_output TEXT,
                latency_ms REAL,
                status TEXT
            )
            """
        )


def insert_event(event: dict):
    with closing(_connect()) as conn, conn:
        conn.execute(
            """INSERT INTO events (id, timestamp, user_id, model, prompt_preview, risk_score, status, triggers, latency_ms)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                event["event_id"],
                event["timestamp"],
                event["user_id"],
                event["model"],
                event["prompt_preview"],
                event["risk_score"],
                event["status"],
                json.dumps(event["triggers"]),
                event["latency_ms"],
            ),
        )


def fetch_events(limit: int = 50) -> list[dict]:
    with closing(_connect()) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM events ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
    results = []
    for r in rows:
        item = dict(r)
        item["triggers"] = json.loads(item["triggers"])
        results.append(item)
    return results


def insert_prompt_history(entry: dict):
    with closing(_connect()) as conn, conn:
        conn.execute(
            """INSERT INTO prompt_history (
                id, timestamp, raw_prompt, engineered_prompt, task_mode, precision_level,
                output_format, before_score, after_score, engine_mode, provider, model,
                ai_output, latency_ms, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                entry["id"],
                entry["timestamp"],
                entry["raw_prompt"],
                entry["engineered_prompt"],
                entry["task_mode"],
                entry["precision_level"],
                entry["output_format"],
                entry["before_score"],
                entry["after_score"],
                entry["engine_mode"],
                entry["provider"],
                entry["model"],
                entry.get("ai_output", ""),
                entry["latency_ms"],
                entry["status"],
            ),
        )


def update_prompt_history_execution(
    entry_id: str,
    *,
    engineered_prompt: Optional[str] = None,
    ai_output: str,
    provider: str,
    model: str,
    latency_ms: float,
    status: str,
):
    with closing(_connect()) as conn, conn:
        if engineered_prompt is not None:
            conn.execute(
                """UPDATE prompt_history
                   SET engineered_prompt = ?, ai_output = ?, provider = ?, model = ?, latency_ms = ?, status = ?
                   WHERE id = ?""",
                (engineered_prompt, ai_output, provider, model, latency_ms, status, entry_id),
            )
        else:
            conn.execute(
                """UPDATE prompt_history
                   SET ai_output = ?, provider = ?, model = ?, latency_ms = ?, status = ?
                   WHERE id = ?""",
                (ai_output, provider, model, latency_ms, status, entry_id),
            )


def fetch_prompt_history(limit: int = 25) -> list[dict]:
    with closing(_connect()) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM prompt_history ORDER BY timestamp DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def delete_prompt_history(entry_id: str) -> bool:
    with closing(_connect()) as conn, conn:
        cur = conn.execute("DELETE FROM prompt_history WHERE id = ?", (entry_id,))
        return cur.rowcount > 0
