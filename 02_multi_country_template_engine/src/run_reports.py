"""
Render every report for every period with the current metadata release.

Outputs (output/):
  templates.db                 SQLite database: ledger, metadata, rendered cells, lineage, controls
  report_cells.csv             every cell of every report
  validation_results.csv       regulator validation rules, per entity and period
  control_results.csv          structural controls S01 to S07
  lineage.csv                  ledger row -> report line, for drill-down

Usage:  python src/run_reports.py [--release v1.1]
"""
from __future__ import annotations

import argparse

import engine

OUT = engine.ROOT / "output"


def current_release() -> str:
    return (engine.META_DIR / "current_release.txt").read_text(encoding="utf-8").strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", default=None, help="metadata release folder, e.g. v1.0 (default: current_release.txt)")
    args = ap.parse_args()
    release = args.release or current_release()

    OUT.mkdir(exist_ok=True)
    db = OUT / "templates.db"
    if db.exists():
        db.unlink()
    conn = engine.build(release, db)
    engine.run(conn)
    engine.export_csv(conn, "rep_cell", OUT / "report_cells.csv", "period_end, entity_code, report_code, line_order, column_order")
    engine.export_csv(conn, "rep_validation_result", OUT / "validation_results.csv", "period_end, entity_code, rule_id")
    engine.export_csv(conn, "rep_control_result", OUT / "control_results.csv", "period_end, control_id")
    engine.export_csv(conn, "rep_lineage", OUT / "lineage.csv", "period_end, entity_code, report_code, line_code, account_code")

    print(f"metadata release {release}")
    for r in conn.execute("""SELECT j.jurisdiction_name, COUNT(DISTINCT rp.report_code) reports,
                                    (SELECT COUNT(*) FROM report_line l JOIN report x ON x.report_code = l.report_code
                                      WHERE x.jurisdiction_code = j.jurisdiction_code) line_rows,
                                    (SELECT COUNT(*) FROM line_mapping m JOIN report x ON x.report_code = m.report_code
                                      WHERE x.jurisdiction_code = j.jurisdiction_code) mapping_rows
                             FROM jurisdiction j JOIN report rp ON rp.jurisdiction_code = j.jurisdiction_code
                             GROUP BY j.jurisdiction_code ORDER BY 1"""):
        print(f"  {r['jurisdiction_name']:10s} {r['reports']} reports, {r['line_rows']:3d} line rows, {r['mapping_rows']:3d} mapping rows")
    n = conn.execute("SELECT COUNT(*) FROM rep_cell").fetchone()[0]
    print(f"{n} cells rendered for periods " + ", ".join(r[0] for r in conn.execute("SELECT period_end FROM run_request ORDER BY 1")))
    print("\nstructural controls:")
    for r in conn.execute("SELECT period_end, control_id, status, control_name FROM rep_control_result ORDER BY 1, 2"):
        print(f"  {r['period_end']} {r['control_id']} {r['status']:5s} {r['control_name']}")
    print("\nvalidation rules:")
    for r in conn.execute("""SELECT period_end, status, COUNT(*) n FROM rep_validation_result GROUP BY 1, 2 ORDER BY 1, 2"""):
        print(f"  {r['period_end']} {r['status']:8s} {r['n']}")
    for r in conn.execute("SELECT * FROM rep_validation_result WHERE status IN ('FAIL', 'WARN') ORDER BY 1, 2, 3"):
        print(f"  -> {r['period_end']} {r['entity_code']} {r['rule_id']} {r['status']}: {r['rule_name']}; difference {r['difference']:,.0f}")
    conn.close()


if __name__ == "__main__":
    main()
