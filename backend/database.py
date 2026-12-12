import sqlite3
import json
from pathlib import Path

DB_PATH = Path(__file__).parent / "aegis_telemetry.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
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
    """)
    conn.commit()
    conn.close()

def insert_event(event: dict):
    conn = sqlite3.connect(DB_PATH)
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
    conn.commit()
    conn.close()

def fetch_events(limit: int = 50) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM events ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    results = []
    for r in rows:
        item = dict(r)
        item["triggers"] = json.loads(item["triggers"])
        results.append(item)
    return results
