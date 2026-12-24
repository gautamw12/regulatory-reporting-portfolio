"""
Orchestration for the template engine. The logic is in sql/10_engine.sql and
sql/20_controls.sql; this module loads CSV files into tables and runs them.
"""
from __future__ import annotations

import csv
import hashlib
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR, DATA_DIR, META_DIR = ROOT / "sql", ROOT / "data", ROOT / "metadata"
DATA_TABLES = ["gl_account", "jurisdiction", "entity", "trial_balance"]
META_TABLES = ["report", "report_column", "report_line", "line_mapping", "line_formula", "validation_rule", "validation_term"]
ENGINE_SCRIPTS = ["10_engine.sql", "20_controls.sql"]


def connect(path: str | Path = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def run_script(conn: sqlite3.Connection, name: str) -> None:
    conn.executescript((SQL_DIR / name).read_text(encoding="utf-8"))


def columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]


def load_csv(conn: sqlite3.Connection, table: str, path: Path) -> int:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cols = columns(conn, table)
    conn.executemany(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
                     [[None if r.get(c, "") == "" else r[c] for c in cols] for r in rows])
    return len(rows)


def export_csv(conn: sqlite3.Connection, table: str, path: Path, order_by: str | None = None) -> int:
    cur = conn.execute(f"SELECT * FROM {table}" + (f" ORDER BY {order_by}" if order_by else ""))
    names = [c[0] for c in cur.description]
    rows = cur.fetchall()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(names)
        w.writerows([["" if v is None else v for v in r] for r in rows])
    return len(rows)


def build(metadata_version: str, db_path: str | Path = ":memory:") -> sqlite3.Connection:
    """Create the tables and load the trial balance and one metadata release."""
    conn = connect(db_path)
    run_script(conn, "00_schema.sql")
    for t in DATA_TABLES:
        load_csv(conn, t, DATA_DIR / f"{t}.csv")
    for t in META_TABLES:
        load_csv(conn, t, META_DIR / metadata_version / f"{t}.csv")
    conn.commit()
    return conn


def run(conn: sqlite3.Connection, periods: list[str] | None = None) -> None:
    """Render all reports and run all controls for the requested period ends (default: every period loaded)."""
    conn.execute("DELETE FROM run_request")
    if periods is None:
        periods = [r[0] for r in conn.execute("SELECT DISTINCT period_end FROM trial_balance ORDER BY 1")]
    conn.executemany("INSERT INTO run_request VALUES (?)", [(p,) for p in periods])
    for script in ENGINE_SCRIPTS:
        run_script(conn, script)
    conn.commit()


def sql_fingerprint() -> dict[str, str]:
    """SHA-256 of each engine script: evidence that a metadata release changed no code."""
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in sorted(SQL_DIR.glob("*.sql"))}
