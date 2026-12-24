"""
CR-001 release and regression test.

  1. Baseline   : metadata v1.0, both periods rendered.
  2. Release    : the CR-001 script (data changes only) is applied to a copy of v1.0;
                  the result is exported as metadata v1.1.
  3. Candidate  : metadata v1.1, both periods rendered.
  4. Regression : every cell of every report is compared, and the release is
                  checked for what it should and should not have changed.

Outputs:
  metadata/v1.1/*.csv                                   the new metadata release
  output/regression_cell_comparison.csv                 every cell, baseline against candidate
  output/regression_test_results.csv                    one row per regression test
  change_request/CR-001/04_Regression_Test_Report.md    the evidence document

Usage:  python src/run_regression.py     (exit code 1 if any test fails)
"""
from __future__ import annotations

import csv
import re
import sys
from datetime import datetime

import engine

CR_DIR = engine.ROOT / "change_request" / "CR-001"
RELEASE_SQL = CR_DIR / "cr001_metadata_release.sql"
BASE, CAND = "v1.0", "v1.1"
EFFECTIVE = "2026-12-31"
BEFORE = "2026-09-30"
KEYS = {
    "report": ["report_code"], "report_column": ["report_code", "column_code"],
    "report_line": ["report_code", "line_code", "valid_from"], "line_mapping": ["mapping_id"],
    "line_formula": ["report_code", "line_code", "component_line_code", "valid_from"],
    "validation_rule": ["rule_id"], "validation_term": ["rule_id", "side", "report_code", "line_code", "column_code", "period_offset"],
}
ORDER = {"report_line": "report_code, line_order, valid_from", "line_mapping": "report_code, mapping_id",
         "line_formula": "report_code, line_code, valid_from, component_line_code"}


def cells(conn) -> dict[tuple, float | None]:
    return {(r["period_end"], r["entity_code"], r["report_code"], r["line_code"], r["column_code"]): r["value"]
            for r in conn.execute("SELECT * FROM rep_cell")}


def table_rows(conn, table: str) -> dict[tuple, tuple]:
    cols = engine.columns(conn, table)
    key_idx = [cols.index(k) for k in KEYS[table]]
    return {tuple(r[i] for i in key_idx): tuple(r) for r in conn.execute(f"SELECT * FROM {table}")}


def money(v) -> str:
    return "" if v is None else f"{v:,.0f}"


def main() -> int:
    # ---- 1. baseline
    base = engine.build(BASE)
    engine.run(base)
    base_cells = cells(base)

    # ---- 2. release: apply the script to a copy of v1.0 and export v1.1
    cand = engine.build(BASE)
    script = RELEASE_SQL.read_text(encoding="utf-8")
    cand.executescript(script)
    cand.commit()
    for t in engine.META_TABLES:
        engine.export_csv(cand, t, engine.META_DIR / CAND / f"{t}.csv", ORDER.get(t))
    (engine.META_DIR / "current_release.txt").write_text(CAND + "\n", encoding="utf-8")

    # ---- 3. candidate
    engine.run(cand)
    cand_cells = cells(cand)

    tests: list[tuple[str, str, str, bool, str]] = []

    def test(tid: str, objective: str, expected: str, ok: bool, evidence: str) -> None:
        tests.append((tid, objective, expected, ok, evidence))
        print(f"{tid}  {'PASS' if ok else 'FAIL'}  {objective}")

    # RT-01 the release is data only
    # split on semicolons that are outside quoted text
    statements = [s.strip() for s in re.split(r";(?=(?:[^']*'[^']*')*[^']*$)", re.sub(r"--[^\n]*", "", script)) if s.strip()]
    verbs = sorted({s.split()[0].upper() for s in statements})
    touched = sorted({re.search(r"(?:INTO|UPDATE)\s+(\w+)", s, re.I).group(1) for s in statements})
    data_only = set(verbs) <= {"INSERT", "UPDATE"} and set(touched) <= set(engine.META_TABLES)
    fp = engine.sql_fingerprint()
    test("RT-01", "The release contains data changes only; engine SQL is untouched",
         "Only INSERT / UPDATE on metadata tables; same engine scripts used for both runs", data_only,
         f"{len(statements)} statements; verbs {', '.join(verbs)}; tables {', '.join(touched)}. "
         f"Engine script hashes: " + ", ".join(f"{k} {v}" for k, v in fp.items()))

    def compare(filter_fn):
        keys = [k for k in set(base_cells) | set(cand_cells) if filter_fn(k)]
        changed = [k for k in keys if k in base_cells and k in cand_cells and (base_cells[k] or 0) != (cand_cells[k] or 0)]
        added = [k for k in keys if k not in base_cells]
        removed = [k for k in keys if k not in cand_cells]
        return keys, changed, added, removed

    # RT-02 period before the effective date
    keys, ch, ad, rm = compare(lambda k: k[0] == BEFORE)
    test("RT-02", f"Period {BEFORE} (before the effective date): no report changes in any jurisdiction",
         "0 cells changed, added or removed", not (ch or ad or rm),
         f"{len(keys)} cells compared across 6 reports; changed {len(ch)}, added {len(ad)}, removed {len(rm)}")

    # RT-03 other jurisdictions in the effective period
    keys, ch, ad, rm = compare(lambda k: k[0] == EFFECTIVE and not k[2].startswith("BOR"))
    test("RT-03", f"Period {EFFECTIVE}: Astoria and Cascadia reports unchanged", "0 cells changed, added or removed",
         not (ch or ad or rm), f"{len(keys)} cells compared; changed {len(ch)}, added {len(ad)}, removed {len(rm)}")

    # RT-04 the other Borealia report
    keys, ch, ad, rm = compare(lambda k: k[0] == EFFECTIVE and k[2] == "BOR-PL")
    test("RT-04", f"Period {EFFECTIVE}: Borealia P&L return BO-PL1 unchanged", "0 cells changed, added or removed",
         not (ch or ad or rm), f"{len(keys)} cells compared; changed {len(ch)}, added {len(ad)}, removed {len(rm)}")

    # RT-05 / RT-06 the changed report
    keys, ch, ad, rm = compare(lambda k: k[0] == EFFECTIVE and k[2] == "BOR-BS")
    test("RT-05", f"Period {EFFECTIVE}: every existing cell of BO-AL1 keeps its value, including A.6 and total assets",
         "0 existing cells changed; 0 removed", not (ch or rm),
         f"{len(keys) - len(ad)} existing cells compared; changed {len(ch)}, removed {len(rm)}")
    new_lines = sorted({k[3] for k in ad})
    test("RT-06", "Only the four new items appear", "12 new cells: A.6.1 to A.6.4 in three columns",
         new_lines == ["A.6.1", "A.6.2", "A.6.3", "A.6.4"] and len(ad) == 12, f"{len(ad)} new cells on lines {', '.join(new_lines)}")

    # RT-07 new items add up to A.6 in every column
    parts = {}
    ok7 = True
    for col in ("LCY", "FCY", "TOTAL"):
        total = cand_cells[(EFFECTIVE, "DB-BOR", "BOR-BS", "A.6", col)]
        s = sum(cand_cells[(EFFECTIVE, "DB-BOR", "BOR-BS", f"A.6.{i}", col)] for i in range(1, 5))
        old = base_cells[(EFFECTIVE, "DB-BOR", "BOR-BS", "A.6", col)]
        parts[col] = (s, total, old)
        ok7 &= abs(s - total) < 0.5 and abs(total - old) < 0.5
    test("RT-07", "New items add up to A.6, and A.6 equals the amount reported under the old definition, in every column",
         "Sum of items = A.6 (v1.1) = A.6 (v1.0)", ok7,
         "; ".join(f"{c}: items {money(v[0])}, A.6 new {money(v[1])}, A.6 old {money(v[2])}" for c, v in parts.items()))

    # RT-08 each new item agrees with the ledger, computed without the engine
    indep = {
        "A.6.1": "account_code = '104100'",
        "A.6.2": "account_code = '104200' OR (account_code = '104500' AND counterparty_sector = 'INDIVIDUAL')",
        "A.6.3": "account_code = '104300' OR (account_code = '104500' AND counterparty_sector <> 'INDIVIDUAL')",
        "A.6.4": "account_code = '104400'",
    }
    ev, ok8 = [], True
    for ln, where in indep.items():
        ledger = cand.execute(f"SELECT SUM(balance) FROM trial_balance WHERE period_end = ? AND entity_code = 'DB-BOR' AND ({where})",
                              (EFFECTIVE,)).fetchone()[0]
        reported = cand_cells[(EFFECTIVE, "DB-BOR", "BOR-BS", ln, "TOTAL")]
        ok8 &= abs(ledger - reported) < 0.5
        ev.append(f"{ln} {money(reported)} = ledger {money(ledger)}")
    test("RT-08", "Each new item equals an independent query on the trial balance", "Reported = ledger for all four items", ok8, "; ".join(ev))

    # RT-09 structural controls
    ctl = cand.execute("SELECT COUNT(*) n, SUM(status = 'PASS') p FROM rep_control_result").fetchone()
    test("RT-09", "Structural controls S01 to S07 pass for both periods after the release", "All pass",
         ctl["n"] == ctl["p"], f"{ctl['p']} of {ctl['n']} control results PASS")

    # RT-10 validation rules
    def vals(conn):
        return {(r["period_end"], r["entity_code"], r["rule_id"]): (r["status"], r["difference"]) for r in conn.execute("SELECT * FROM rep_validation_result")}
    vb, vc = vals(base), vals(cand)
    same_old = all(vc.get(k) == v for k, v in vb.items())
    new_keys = sorted(set(vc) - set(vb))
    ok10 = same_old and new_keys == [(EFFECTIVE, "DB-BOR", "V-BOR-05")] and vc[new_keys[0]][0] == "PASS"
    test("RT-10", "Existing validation results are identical; new rule V-BOR-05 runs from the effective date only and passes",
         "12 existing rules x 2 periods unchanged; V-BOR-05 present for 2026-12-31 only, PASS", ok10,
         f"{len(vb)} existing results identical: {same_old}; new results: " + ", ".join(f"{k[2]} {k[0]} {vc[k][0]}" for k in new_keys))

    # RT-11 lineage of the loan book
    n_tb = cand.execute("""SELECT COUNT(*) FROM trial_balance WHERE period_end = ? AND entity_code = 'DB-BOR'
                           AND account_code BETWEEN '104100' AND '104500'""", (EFFECTIVE,)).fetchone()[0]
    n_lin = cand.execute("""SELECT COUNT(*) FROM rep_lineage WHERE period_end = ? AND entity_code = 'DB-BOR' AND report_code = 'BOR-BS'
                            AND account_code BETWEEN '104100' AND '104500' AND line_code LIKE 'A.6.%'""", (EFFECTIVE,)).fetchone()[0]
    test("RT-11", "Every loan row of the ledger feeds exactly one new item", "Ledger loan rows = lineage rows on A.6.1 to A.6.4",
         n_tb == n_lin, f"{n_tb} ledger rows; {n_lin} lineage rows")

    # RT-12 the exported release reproduces the same result
    again = engine.build(CAND)
    engine.run(again)
    test("RT-12", "Rebuilding from the exported v1.1 files gives identical reports", "All cells identical",
         cells(again) == cand_cells, f"{len(cand_cells)} cells compared")

    # ---- metadata difference
    diff_rows = []
    for t in engine.META_TABLES:
        b, c = table_rows(base, t), table_rows(cand, t)
        added = len(set(c) - set(b))
        removed = len(set(b) - set(c))
        changed = sum(1 for k in set(b) & set(c) if b[k] != c[k])
        diff_rows.append((t, len(b), len(c), added, changed, removed))

    # ---- cell comparison file
    out = engine.ROOT / "output"
    out.mkdir(exist_ok=True)
    with open(out / "regression_cell_comparison.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["period_end", "entity_code", "report_code", "line_code", "column_code", "value_v1_0", "value_v1_1", "status"])
        for k in sorted(set(base_cells) | set(cand_cells)):
            b, c = base_cells.get(k), cand_cells.get(k)
            status = "NEW" if k not in base_cells else "REMOVED" if k not in cand_cells else "SAME" if (b or 0) == (c or 0) else "CHANGED"
            w.writerow([*k, "" if b is None else b, "" if c is None else c, status])

    with open(out / "regression_test_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["test_id", "objective", "expected", "result", "evidence"])
        w.writerows([[t[0], t[1], t[2], "PASS" if t[3] else "FAIL", t[4]] for t in tests])

    # ---- report
    def side_by_side() -> list[str]:
        rows = ["| Item | Description | v1.0 Total | v1.1 Total | |", "|---|---|---:|---:|---|"]
        lines = cand.execute("""SELECT line_code, line_label, indent, valid_from FROM report_line
                                WHERE report_code = 'BOR-BS' AND line_order BETWEEN 200 AND 320
                                  AND ? BETWEEN valid_from AND COALESCE(valid_to, '9999-12-31') ORDER BY line_order""", (EFFECTIVE,))
        for ln in lines:
            k = (EFFECTIVE, "DB-BOR", "BOR-BS", ln["line_code"], "TOTAL")
            flag = "new" if k not in base_cells else ("same" if (base_cells[k] or 0) == (cand_cells[k] or 0) else "CHANGED")
            rows.append(f"| {ln['line_code']} | {'&nbsp;&nbsp;' * ln['indent']}{ln['line_label']} | {money(base_cells.get(k))} | {money(cand_cells.get(k))} | {flag} |")
        return rows

    n_fail = sum(not t[3] for t in tests)
    md = [f"""# CR-001 — Regression Test Report

| | |
|---|---|
| Change | CR-001: Borealia return BO-AL1, breakdown of loans and advances |
| Release | Metadata v1.0 → v1.1 (`cr001_metadata_release.sql`) |
| Result | **{'PASSED' if n_fail == 0 else 'FAILED'}** — {len(tests)} tests, {len(tests) - n_fail} passed, {n_fail} failed |
| Executed | {datetime.now():%d %b %Y %H:%M} by `src/run_regression.py` |
| Evidence file | `output/regression_cell_comparison.csv` ({len(set(base_cells) | set(cand_cells))} cells, baseline against candidate) |

> Generated from the actual run. Figures are in thousands of local currency.

## 1. Method

Both metadata releases are run over the same trial balance for two period ends: {BEFORE} (before the change takes
effect) and {EFFECTIVE} (the first period under the new rule). Every cell of all six reports is compared. A change
to one form in one jurisdiction should move only the cells the circular names, from the effective date, and
nothing else anywhere.

## 2. Test results

| Test | Objective | Expected | Result | Evidence |
|---|---|---|---|---|"""]
    md += [f"| {t[0]} | {t[1]} | {t[2]} | {'PASS' if t[3] else '**FAIL**'} | {t[4]} |" for t in tests]
    md += ["", "## 3. What the release changed in the metadata", "",
           "| Table | Rows v1.0 | Rows v1.1 | Added | Updated | Removed |", "|---|---:|---:|---:|---:|---:|"]
    md += [f"| `{d[0]}` | {d[1]} | {d[2]} | {d[3]} | {d[4]} | {d[5]} |" for d in diff_rows]
    md += ["", f"Total: {sum(d[3] for d in diff_rows)} rows added, {sum(d[4] for d in diff_rows)} updated (end-dated), "
               f"{sum(d[5] for d in diff_rows)} removed. No table structure changed. No SQL script changed.",
           "", f"## 4. Before and after: the affected part of BO-AL1 at {EFFECTIVE}", ""]
    md += side_by_side()
    md += ["", "## 5. Conclusion", "",
           ("All tests passed. The release changes one form from its effective date, leaves every other figure in every "
            "jurisdiction and period untouched, and keeps item A.6 and total assets equal to the amounts produced under "
            "the previous definition. Recommended for release." if n_fail == 0 else
            "One or more tests failed. Not recommended for release."), ""]
    (CR_DIR / "04_Regression_Test_Report.md").write_text("\n".join(md), encoding="utf-8")
    print(f"\n{len(tests)} tests, {n_fail} failed. Report written to change_request/CR-001/04_Regression_Test_Report.md")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
