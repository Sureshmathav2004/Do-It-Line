"""Site-route memory: the navigation path that worked, per (site, task).

Stored in SQLite. Cognee can replace this behind the same two functions once an
LLM key is available (see .claude/skills/cognee-site-memory).
"""
import sqlite3, time
from db import conn


def save_route(site: str, task: str, path: str, notes: str = "") -> None:
    with conn() as c:
        c.execute("INSERT OR REPLACE INTO routes(site, task, path, notes, updated_at) VALUES (?,?,?,?,?)",
                  (site, task, path, notes, time.time()))


def get_route(site: str, task: str):
    with conn() as c:
        row = c.execute("SELECT path, notes FROM routes WHERE site=? AND task=?", (site, task)).fetchone()
    return (row["path"], row["notes"]) if row else None


def clear() -> None:
    with conn() as c:
        c.execute("DELETE FROM routes")
