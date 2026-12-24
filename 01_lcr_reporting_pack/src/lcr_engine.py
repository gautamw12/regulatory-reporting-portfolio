"""
Thin orchestration layer for the LCR engine.

All business logic lives in the SQL scripts under sql/. This module only
  1. creates the tables (00_schema.sql),
  2. loads reference data and positions from CSV,
  3. runs the remaining scripts in order.

The same functions are used by the production-style run (run_lcr.py) and by the
UAT harness (run_uat.py), so tests exercise exactly the SQL that produces the pack.
"""
from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql"
REF_DIR = ROOT / "data" / "reference"
POS_DIR = ROOT / "data" / "positions"

REF_TABLES = ["ref_rating_scale", "ref_instrument_type", "ref_issuer_type", "ref_counterparty_type",
              "ref_flow_type", "ref_driver_line", "ref_liq1_row", "ref_liq1_rollup",
              "ref_hqla_rule", "ref_cashflow_rule"]
POS_TABLES = ["pos_cash_reserves", "pos_securities", "pos_deposits", "pos_loans", "pos_credit_lines",
              "pos_secured_funding", "pos_other_flows"]
ENGINE_SCRIPTS = ["10_staging.sql", "20_hqla.sql", "30_cashflows.sql", "40_lcr.sql", "50_liq1.sql",
                  "60_movement.sql", "70_controls.sql"]

DEFAULT_PARAMETERS = {
    "HORIZON_DAYS": ("30", "Stress horizon in calendar days (LCR20)"),
    "INFLOW_CAP_PCT": ("75", "Cap on inflows as a percentage of outflows (LCR40.1)"),
    "L2_CAP_PCT": ("40", "Cap on Level 2 assets as a percentage of HQLA (LCR30.33-30.35)"),
    "L2B_CAP_PCT": ("15", "Cap on Level 2B assets as a percentage of HQLA (LCR30.36)"),
    "MIN_LCR_PCT": ("100", "Regulatory minimum ratio (LCR20)"),
    "INTERNAL_TRIGGER_PCT": ("110", "Internal early-warning trigger set by the bank's risk appetite (not a Basel number)"),
}


def connect(db_path: str | Path = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def run_script(conn: sqlite3.Connection, name: str) -> None:
    conn.executescript((SQL_DIR / name).read_text(encoding="utf-8"))


def table_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]


def insert_rows(conn: sqlite3.Connection, table: str, rows: list[dict]) -> None:
    """Insert dict rows; missing columns and empty strings become NULL."""
    if not rows:
        return
    cols = table_columns(conn, table)
    unknown = set().union(*(r.keys() for r in rows)) - set(cols)
    if unknown:
        raise ValueError(f"{table}: unknown column(s) {sorted(unknown)}")
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})"
    conn.executemany(sql, [[None if r.get(c) in ("", None) else r.get(c) for c in cols] for r in rows])


def load_csv(conn: sqlite3.Connection, table: str, path: Path) -> int:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    insert_rows(conn, table, rows)
    return len(rows)


def create_schema(conn: sqlite3.Connection) -> None:
    run_script(conn, "00_schema.sql")


def load_reference(conn: sqlite3.Connection) -> None:
    for t in REF_TABLES:
        load_csv(conn, t, REF_DIR / f"{t}.csv")


def set_parameters(conn: sqlite3.Connection, period_start: str, period_end: str, **overrides: str) -> None:
    conn.execute("DELETE FROM run_parameter")
    params = dict(DEFAULT_PARAMETERS)
    params["PERIOD_START"] = (period_start, "First day of the disclosure period")
    params["PERIOD_END"] = (period_end, "Last day of the disclosure period")
    for k, v in overrides.items():
        params[k] = (str(v), params.get(k, ("", "override"))[1])
    conn.executemany("INSERT INTO run_parameter VALUES (?, ?, ?)", [(k, v[0], v[1]) for k, v in params.items()])


def run_engine(conn: sqlite3.Connection) -> None:
    for script in ENGINE_SCRIPTS:
        run_script(conn, script)
    conn.commit()


def query(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    return conn.execute(sql, params).fetchall()
