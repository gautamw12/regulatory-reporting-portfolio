"""
Run the LCR engine over the position snapshots and export the results.

Usage:  python src/run_lcr.py [--start 2026-07-01 --end 2026-09-30]

Outputs (output/):
  lcr.db                      SQLite database with positions, rules and every engine table
  lcr_daily_summary.csv       one row per day: HQLA, caps, outflows, inflows, ratio
  lcr_liq1_report.csv         Pillar 3 LIQ1 template values (period averages)
  lcr_movement_*.csv          day-on-day explainer: summary, by line, top positions, commentary
  lcr_controls.csv            data-quality, reconciliation and calculation controls
"""
from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import lcr_engine as eng

OUT = eng.ROOT / "output"

EXPORTS = {
    "lcr_daily_summary.csv": "SELECT * FROM lcr_daily_summary ORDER BY as_of_date",
    "lcr_liq1_report.csv": "SELECT * FROM lcr_liq1_report ORDER BY row_no",
    "lcr_movement_summary.csv": "SELECT * FROM lcr_movement_summary ORDER BY as_of_date",
    "lcr_movement_line.csv": """SELECT m.*, d.line_name FROM lcr_movement_line m
                                JOIN ref_driver_line d ON d.driver_line = m.driver_line
                                ORDER BY m.as_of_date, d.sort_order""",
    "lcr_movement_top_items.csv": "SELECT * FROM lcr_movement_item WHERE impact_rank <= 10 ORDER BY as_of_date, impact_rank",
    "lcr_movement_commentary.csv": "SELECT * FROM lcr_movement_commentary ORDER BY as_of_date",
    "lcr_controls.csv": "SELECT * FROM lcr_dq_result ORDER BY check_id",
}


def export(conn, name: str, sql: str) -> int:
    cur = conn.execute(sql)
    cols = [c[0] for c in cur.description]
    rows = cur.fetchall()
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows([tuple(r) for r in rows])
    return len(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-07-01")
    ap.add_argument("--end", default="2026-09-30")
    ap.add_argument("--db", default=str(OUT / "lcr.db"))
    args = ap.parse_args()

    OUT.mkdir(exist_ok=True)
    db = Path(args.db)
    if db.exists():
        db.unlink()
    t0 = time.time()
    conn = eng.connect(db)
    eng.create_schema(conn)
    eng.load_reference(conn)
    for t in eng.POS_TABLES:
        n = eng.load_csv(conn, t, eng.POS_DIR / f"{t}.csv")
        print(f"loaded {t:22s} {n:7,d} rows")
    eng.set_parameters(conn, args.start, args.end)
    eng.run_engine(conn)
    print(f"engine run complete in {time.time() - t0:.1f}s")

    for name, sql in EXPORTS.items():
        print(f"exported {name:30s} {export(conn, name, sql):6,d} rows")

    s = conn.execute("""SELECT COUNT(*) n, MIN(lcr_pct) lo, MAX(lcr_pct) hi, AVG(lcr_pct) av,
                               AVG(hqla) h, AVG(net_outflows) net FROM lcr_daily_summary""").fetchone()
    print(f"\n{s['n']} daily observations | LCR min {s['lo']:.1f}%  max {s['hi']:.1f}%  average {s['av']:.1f}%")
    print(f"average HQLA {s['h'] / 1e6:,.0f}m | average net outflows {s['net'] / 1e6:,.0f}m")
    print("\ncontrols:")
    for r in conn.execute("SELECT check_id, status, failed_count, check_name FROM lcr_dq_result ORDER BY check_id"):
        print(f"  {r['check_id']}  {r['status']:5s} {r['failed_count']:4d}  {r['check_name']}")
    conn.close()


if __name__ == "__main__":
    main()
