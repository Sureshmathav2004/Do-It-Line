import sqlite3
from pathlib import Path

DB = Path(__file__).with_name("doit.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks(
  id TEXT PRIMARY KEY, type TEXT, details_json TEXT, status TEXT, step TEXT,
  question TEXT, answer TEXT, reference TEXT, result TEXT, path TEXT,
  h_doer_session TEXT, h_checker_session TEXT, view_url TEXT, used_route INTEGER DEFAULT 0,
  agent_seconds REAL DEFAULT 0, started_at REAL, finished_at REAL, error TEXT);
CREATE TABLE IF NOT EXISTS reports(
  reference TEXT PRIMARY KEY, postcode TEXT, house_number TEXT, bin_type TEXT,
  out_by_7am TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS cases(
  reference TEXT PRIMARY KEY, kind TEXT, summary TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS events(
  task_id TEXT, at REAL, kind TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS routes(
  site TEXT, task TEXT, path TEXT, notes TEXT, updated_at REAL, PRIMARY KEY(site, task));
"""


def conn():
    c = sqlite3.connect(DB, timeout=10, isolation_level=None)
    c.row_factory = sqlite3.Row
    return c


def init():
    with conn() as c:
        c.executescript(SCHEMA)
        for col in ("arrived_at REAL", "nav_seconds REAL"):
            try:
                c.execute(f"ALTER TABLE tasks ADD COLUMN {col}")
            except sqlite3.OperationalError:
                pass  # already there
