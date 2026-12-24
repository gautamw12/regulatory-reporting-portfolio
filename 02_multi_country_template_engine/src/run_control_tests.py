"""
Negative tests: plant an error, confirm the right control catches it.
Plus one positive test: onboard a fourth jurisdiction using rows only.

A control that has never been seen to fail proves nothing. Each test starts
from a clean copy of the current release, breaks one thing, runs the engine
and checks which controls react.

Outputs:  output/control_test_results.csv
Usage:    python src/run_control_tests.py      (exit code 1 if any test fails)
"""
from __future__ import annotations

import csv
import sys

import engine
from run_reports import current_release

PERIOD = "2026-12-31"
RESULTS: list[dict] = []


def fresh():
    return engine.build(current_release())


def status(conn, control_id: str) -> str:
    return conn.execute("SELECT status FROM rep_control_result WHERE period_end = ? AND control_id = ?", (PERIOD, control_id)).fetchone()[0]


def detail(conn, control_id: str) -> str:
    return conn.execute("SELECT detail FROM rep_control_result WHERE period_end = ? AND control_id = ?", (PERIOD, control_id)).fetchone()[0]


def rule(conn, rule_id: str) -> str:
    return conn.execute("SELECT status FROM rep_validation_result WHERE period_end = ? AND rule_id = ?", (PERIOD, rule_id)).fetchone()[0]


def record(test_id: str, planted: str, expectation: str, checks: list[tuple[str, str, str]], evidence: str = "") -> None:
    ok = all(actual == expected for _, expected, actual in checks)
    RESULTS.append(dict(test_id=test_id, planted_error=planted, expected=expectation,
                        observed="; ".join(f"{name} {actual}" for name, _, actual in checks),
                        evidence=evidence[:200], result="PASS" if ok else "FAIL"))
    print(f"{test_id}  {'PASS' if ok else 'FAIL'}  {planted}")


def main() -> int:
    # CT-00 baseline: nothing planted, nothing fires
    c = fresh(); engine.run(c)
    n_bad = c.execute("SELECT COUNT(*) FROM rep_control_result WHERE status <> 'PASS'").fetchone()[0]
    n_fail = c.execute("SELECT COUNT(*) FROM rep_validation_result WHERE status = 'FAIL'").fetchone()[0]
    record("CT-00", "Nothing (clean run)", "No structural control fails; no ERROR validation fails",
           [("controls not passed", "0", str(n_bad)), ("validations failed", "0", str(n_fail))])

    # CT-01 a mapping row is deleted
    c = fresh()
    c.execute("DELETE FROM line_mapping WHERE report_code = 'AST-BS' AND line_code = '1.4'")
    engine.run(c)
    record("CT-01", "Mapping for Astoria line 1.4 (equity investments) deleted",
           "S03 names account 103300 as unmapped; S04 flags the empty line; S05 and V-AST-01 fail because total assets are short",
           [("S03", "FAIL", status(c, "S03")), ("S04", "FAIL", status(c, "S04")), ("S05", "FAIL", status(c, "S05")),
            ("V-AST-01", "FAIL", rule(c, "V-AST-01"))], detail(c, "S03"))

    # CT-02 an account is mapped twice
    c = fresh()
    c.execute("""INSERT INTO line_mapping VALUES ('M-TEST-DUP', 'AST-BS', '1.9', '103300', '103300', NULL, NULL, NULL, '2026-01-01', NULL, 'TEST')""")
    engine.run(c)
    record("CT-02", "Account 103300 mapped to two Astoria lines (double count)",
           "S03 reports 'mapped 2 times'; S05 fails because total assets are overstated",
           [("S03", "FAIL", status(c, "S03")), ("S05", "FAIL", status(c, "S05"))], detail(c, "S03"))

    # CT-03 the ledger starts using a counterparty sector that one layout does not expect
    c = fresh()
    c.execute("INSERT INTO trial_balance VALUES (?, 'DB-CAS', '104300', 'BANK', 'RES', 'LCY', 5000)", (PERIOD,))
    c.execute("UPDATE trial_balance SET balance = balance - 5000 WHERE period_end = ? AND entity_code = 'DB-CAS' AND account_code = '101100'", (PERIOD,))
    engine.run(c)
    record("CT-03", "Cascadia ledger books a corporate term loan to a bank: a sector the sector-based layout has no line for",
           "Ledger still balances (S01 PASS); S03 names CAS-BS 104300/BANK as unmapped; S05 fails",
           [("S01", "PASS", status(c, "S01")), ("S03", "FAIL", status(c, "S03")), ("S05", "FAIL", status(c, "S05"))], detail(c, "S03"))

    # CT-04 the trial balance does not balance
    c = fresh()
    c.execute("UPDATE trial_balance SET balance = balance + 1000 WHERE period_end = ? AND entity_code = 'DB-BOR' AND account_code = '100100' AND currency_type = 'LCY'", (PERIOD,))
    engine.run(c)
    record("CT-04", "Borealia trial balance out by 1,000", "S01 fails and names the entity; V-BOR-01 fails",
           [("S01", "FAIL", status(c, "S01")), ("V-BOR-01", "FAIL", rule(c, "V-BOR-01"))], detail(c, "S01"))

    # CT-05 an account that is not in the chart of accounts
    c = fresh()
    c.execute("INSERT INTO trial_balance VALUES (?, 'DB-AST', '108800', 'NA', 'RES', 'LCY', 250)", (PERIOD,))
    c.execute("UPDATE trial_balance SET balance = balance - 250 WHERE period_end = ? AND entity_code = 'DB-AST' AND account_code = '101100'", (PERIOD,))
    engine.run(c)
    record("CT-05", "New ledger account 108800 not in the chart of accounts", "S02 names the account",
           [("S02", "FAIL", status(c, "S02"))], detail(c, "S02"))

    # CT-06 a formula refers to a line that does not exist
    c = fresh()
    c.execute("INSERT INTO line_formula VALUES ('CAS-BS', '100', '075', 1, '2026-01-01', NULL)")
    engine.run(c)
    record("CT-06", "Cascadia total assets formula refers to line 075, which does not exist", "S04 reports the broken reference",
           [("S04", "FAIL", status(c, "S04"))], detail(c, "S04"))

    # CT-07 a P&L account is left out of the P&L form but still reaches the balance sheet
    c = fresh()
    c.execute("DELETE FROM line_mapping WHERE report_code = 'BOR-PL' AND line_code = '9'")
    engine.run(c)
    record("CT-07", "Impairment charge unmapped in the Borealia P&L return only",
           "S03 names BOR-PL 530100; cross-return rule V-BOR-03 fails (balance-sheet profit no longer equals P&L profit); S07 fails",
           [("S03", "FAIL", status(c, "S03")), ("V-BOR-03", "FAIL", rule(c, "V-BOR-03")), ("S07", "FAIL", status(c, "S07"))], detail(c, "S03"))

    # CT-08 two versions of the same line in force at once
    c = fresh()
    c.execute("UPDATE report_line SET valid_to = NULL WHERE report_code = 'BOR-BS' AND line_code = 'A.6' AND valid_from = '2026-01-01'")
    engine.run(c)
    record("CT-08", "Old definition of Borealia item A.6 not end-dated: two versions in force", "S04 reports the line as defined twice",
           [("S04", "FAIL", status(c, "S04"))], detail(c, "S04"))

    # CT-09 a metadata release applied to the wrong period: rerun an earlier period and confirm it is unaffected
    c = fresh(); engine.run(c, ["2026-09-30"])
    n_new = c.execute("SELECT COUNT(*) FROM rep_cell WHERE line_code LIKE 'A.6.%'").fetchone()[0]
    typ = c.execute("SELECT line_type FROM rep_cell WHERE report_code = 'BOR-BS' AND line_code = 'A.6' AND column_code = 'TOTAL'").fetchone()[0]
    record("CT-09", "Nothing: an earlier period (30 Sep 2026) is rerun with the current release",
           "The form is rendered as it stood then: A.6 is a data line and the new items are absent",
           [("A.6 line type", "DATA", typ), ("new item cells", "0", str(n_new))])

    # CT-10 onboarding: a fourth jurisdiction added with rows only
    c = fresh()
    c.executescript("""
        INSERT INTO jurisdiction VALUES ('DEL', 'Deltora', 'Deltora Central Bank', 'Condensed five-line balance sheet');
        INSERT INTO entity VALUES ('DB-DEL', 'Demo Bank - Deltora Branch', 'DEL', 'DLD');
        INSERT INTO trial_balance SELECT period_end, 'DB-DEL', account_code, counterparty_sector, residency, currency_type, balance
                                  FROM trial_balance WHERE entity_code = 'DB-CAS';
        INSERT INTO report VALUES ('DEL-BS', 'DEL', 'Schedule D-1', 'Condensed balance sheet', 'BS', 'Test jurisdiction');
        INSERT INTO report_column VALUES ('DEL-BS', 'TOTAL', 1, 'Amount', NULL, NULL, 'Y');
        INSERT INTO report_line VALUES
            ('DEL-BS', '1', 10, 'Liquid assets',            'DATA',  0,  1, NULL, '2026-01-01', NULL),
            ('DEL-BS', '2', 20, 'Loans (net)',              'DATA',  0,  1, NULL, '2026-01-01', NULL),
            ('DEL-BS', '3', 30, 'Other assets',             'DATA',  0,  1, NULL, '2026-01-01', NULL),
            ('DEL-BS', '4', 40, 'TOTAL ASSETS',             'TOTAL', 0,  1, 'TOTAL_ASSETS', '2026-01-01', NULL),
            ('DEL-BS', '5', 50, 'Deposits and borrowings',  'DATA',  0, -1, NULL, '2026-01-01', NULL),
            ('DEL-BS', '6', 60, 'Other liabilities',        'DATA',  0, -1, NULL, '2026-01-01', NULL),
            ('DEL-BS', '7', 70, 'Capital and reserves',     'DATA',  0, -1, NULL, '2026-01-01', NULL),
            ('DEL-BS', '8', 80, 'TOTAL LIABILITIES AND CAPITAL', 'TOTAL', 0, 1, 'TOTAL_LIAB_EQUITY', '2026-01-01', NULL);
        INSERT INTO line_mapping VALUES
            ('M-DEL-1', 'DEL-BS', '1', '100100', '103300', NULL, NULL, NULL, '2026-01-01', NULL, 'ONBOARD'),
            ('M-DEL-2', 'DEL-BS', '2', '104100', '104900', NULL, NULL, NULL, '2026-01-01', NULL, 'ONBOARD'),
            ('M-DEL-3', 'DEL-BS', '3', '105100', '107200', NULL, NULL, NULL, '2026-01-01', NULL, 'ONBOARD'),
            ('M-DEL-5', 'DEL-BS', '5', '200100', '202100', NULL, NULL, NULL, '2026-01-01', NULL, 'ONBOARD'),
            ('M-DEL-6', 'DEL-BS', '6', '203100', '204300', NULL, NULL, NULL, '2026-01-01', NULL, 'ONBOARD'),
            ('M-DEL-7', 'DEL-BS', '7', '300100', '599999', NULL, NULL, NULL, '2026-01-01', NULL, 'ONBOARD');
        INSERT INTO line_formula VALUES
            ('DEL-BS', '4', '1', 1, '2026-01-01', NULL), ('DEL-BS', '4', '2', 1, '2026-01-01', NULL), ('DEL-BS', '4', '3', 1, '2026-01-01', NULL),
            ('DEL-BS', '8', '5', 1, '2026-01-01', NULL), ('DEL-BS', '8', '6', 1, '2026-01-01', NULL), ('DEL-BS', '8', '7', 1, '2026-01-01', NULL);
        INSERT INTO validation_rule VALUES ('V-DEL-01', 'Total assets equal total liabilities and capital', 'INTRA_REPORT', 'ERROR', 0.5, '2026-01-01', NULL, 'Test');
        INSERT INTO validation_term VALUES ('V-DEL-01', 'L', 'DEL-BS', '4', 'TOTAL', 0, 1), ('V-DEL-01', 'R', 'DEL-BS', '8', 'TOTAL', 0, 1);
    """)
    engine.run(c)
    ta = c.execute("SELECT value FROM rep_cell WHERE period_end = ? AND report_code = 'DEL-BS' AND line_code = '4'", (PERIOD,)).fetchone()[0]
    ref = c.execute("SELECT value FROM rep_cell WHERE period_end = ? AND report_code = 'CAS-BS' AND line_code = '100'", (PERIOD,)).fetchone()[0]
    n_ok = c.execute("SELECT COUNT(*) FROM rep_control_result WHERE status <> 'PASS'").fetchone()[0]
    record("CT-10", "Nothing: a fourth jurisdiction (Deltora) onboarded with 27 inserted metadata rows and no SQL change",
           "New report renders; all structural controls pass; total assets equal the same ledger rendered in the Cascadia layout",
           [("controls not passed", "0", str(n_ok)), ("V-DEL-01", "PASS", rule(c, "V-DEL-01")),
            ("total assets equal Cascadia rendering", "True", str(abs(ta - ref) < 0.5))], f"DEL-BS total assets {ta:,.0f}")

    out = engine.ROOT / "output"
    out.mkdir(exist_ok=True)
    with open(out / "control_test_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(RESULTS[0].keys()))
        w.writeheader()
        w.writerows(RESULTS)
    failed = sum(r["result"] == "FAIL" for r in RESULTS)
    print(f"\n{len(RESULTS)} tests, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
