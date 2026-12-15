"""Opt-in local history. Never store file names, content or selected quotes."""
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

DB = Path(".runtime/semantic-history.sqlite3")


def remember(result: dict, db: Path = DB):
    db.parent.mkdir(exist_ok=True, parents=True)
    with sqlite3.connect(db) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY,
            checked_at TEXT NOT NULL, rule TEXT NOT NULL, status TEXT NOT NULL,
            model TEXT NOT NULL, elapsed_ms INTEGER NOT NULL
        )""")
        con.execute("INSERT INTO runs (checked_at,rule,status,model,elapsed_ms) VALUES(?,?,?,?,?)",
                    (datetime.now(timezone.utc).isoformat(timespec="seconds"), result["rule"]["id"],
                     result["status"], result["model"], result["elapsed_ms"]))
        con.execute("DELETE FROM runs WHERE id NOT IN (SELECT id FROM runs ORDER BY id DESC LIMIT 100)")


def recent(db: Path = DB) -> list:
    if not db.is_file():
        return []
    with sqlite3.connect(db) as con:
        con.row_factory = sqlite3.Row
        return [dict(row) for row in con.execute("""SELECT checked_at, rule, status, model, elapsed_ms
                                                    FROM runs ORDER BY id DESC LIMIT 10""")]
