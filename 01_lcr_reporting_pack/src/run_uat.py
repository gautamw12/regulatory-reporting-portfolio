"""
Run the UAT cases against the LCR engine and write the evidence.

Each case gets a fresh in-memory database: same schema, same reference data,
same SQL scripts as the reporting pack - only the positions differ.

Outputs:
  output/uat_results.csv          one row per check (expected, actual, PASS / FAIL)
  docs/05_UAT_Test_Cases.md       the UAT document, regenerated from the cases and the actual results

Usage:  python src/run_uat.py          (exit code 1 if any check fails)
"""
from __future__ import annotations

import csv
import sys
from collections import defaultdict
from datetime import datetime

import lcr_engine as eng

sys.path.insert(0, str(eng.ROOT / "uat"))
from uat_cases import CASES  # noqa: E402

TOL = 0.0005


def run_case(case: dict) -> list[dict]:
    conn = eng.connect()
    eng.create_schema(conn)
    eng.load_reference(conn)
    by_table: dict[str, list[dict]] = defaultdict(list)
    for table, row in case["positions"]:
        by_table[table].append(row)
    for table, rows in by_table.items():
        eng.insert_rows(conn, table, rows)
    dates = sorted({row["as_of_date"] for _, row in case["positions"]})
    eng.set_parameters(conn, dates[0], dates[-1], **case["params"])
    eng.run_engine(conn)

    results = []
    for label, sql, expected in case["checks"]:
        row = conn.execute(sql).fetchone()
        actual = row[0] if row is not None else None
        if expected is None or actual is None:
            ok = expected is None and actual is None
        elif isinstance(expected, (int, float)) and not isinstance(expected, bool):
            ok = isinstance(actual, (int, float)) and abs(actual - expected) <= TOL
        else:
            ok = str(actual) == str(expected)
        results.append(dict(case_id=case["id"], area=case["area"], title=case["title"], check=label,
                            expected=fmt(expected), actual=fmt(actual), result="PASS" if ok else "FAIL"))
    conn.close()
    return results


def fmt(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, float):
        return f"{v:,.3f}".rstrip("0").rstrip(".")
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


# ----------------------------------------------------------------------------- document rendering
def describe(table: str, r: dict) -> str:
    """One readable line per input position, showing only the attributes that matter."""
    day = r["as_of_date"]
    flags = lambda pairs: ", ".join(name for name, on in pairs if on)
    if table == "pos_cash_reserves":
        return f"{day} | Cash | `{r['account_id']}` | {r['balance_type']} | {r['amount']:,}"
    if table == "pos_securities":
        extra = flags([("encumbered", r["encumbered_flag"] == "Y"), ("not under treasury control", r["treasury_control_flag"] == "N"),
                       ("main index", r["main_index_flag"] == "Y"),
                       (f"matures {r['maturity_date']}", bool(r["maturity_date"]))])
        rw = "" if r["issuer_risk_weight_pct"] is None else f", RW {r['issuer_risk_weight_pct']}%"
        return (f"{day} | Security | `{r['security_id']}` | {r['instrument_type']} / {r['issuer_type']}, "
                f"rating {r['credit_rating'] or 'none'}{rw}{', ' + extra if extra else ''} | {r['market_value']:,}")
    if table == "pos_deposits":
        extra = flags([("insured", r["insured_flag"] == "Y"), ("transactional", r["transactional_flag"] == "Y"),
                       ("relationship", r["relationship_flag"] == "Y"), ("operational", r["operational_flag"] == "Y"),
                       (f"matures {r['maturity_date']}", bool(r["maturity_date"])),
                       ("early withdrawal allowed", r["early_withdrawal_flag"] == "Y")])
        return f"{day} | Deposit | `{r['account_id']}` | {r['customer_type']} {r['product_type']}{', ' + extra if extra else ''} | {r['balance']:,}"
    if table == "pos_loans":
        extra = flags([("non-performing", r["performing_flag"] == "N"), (f"matures {r['maturity_date']}", bool(r["maturity_date"])),
                       (f"payment {r['next_payment_amount']} due {r['next_payment_date']}", bool(r["next_payment_date"]))])
        return f"{day} | Loan | `{r['loan_id']}` | {r['counterparty_type']} {r['product_type']}{', ' + extra if extra else ''} | {r['outstanding_balance']:,}"
    if table == "pos_credit_lines":
        extra = flags([("uncommitted", r["committed_flag"] == "N"), (f"drawn {r['drawn_amount']:,}", r["drawn_amount"] > 0)])
        return f"{day} | Facility | `{r['facility_id']}` | {r['counterparty_type']} {r['facility_type']}{', ' + extra if extra else ''} | limit {r['limit_amount']:,}"
    if table == "pos_secured_funding":
        return (f"{day} | Secured | `{r['trade_id']}` | {r['trade_type']} with {r['counterparty_type']}, collateral "
                f"{r['collateral_class']}, matures {r['maturity_date']} | {r['cash_amount']:,}")
    if table == "pos_other_flows":
        due = f", due {r['due_date']}" if r["due_date"] else ""
        return f"{day} | Other | `{r['item_id']}` | {r['flow_type']}{due} | {r['amount']:,}"
    raise ValueError(table)


HEADER = """# UAT Test Cases and Results — LCR Reporting Pack

| | |
|---|---|
| Document | 05 — User Acceptance Test cases and evidence |
| System under test | LCR engine v1.0 (SQL scripts 10 to 70) |
| Test basis | BRD (01), Functional Design (02), Rule Catalogue (04) |
| Status | **{status}** — {n_cases} cases, {n_checks} checks, {n_pass} passed, {n_fail} failed |
| Last executed | {run_at} |

> This document is generated by `src/run_uat.py` from the case definitions in `uat/uat_cases.py` and the
> values the engine actually returned. The "Actual" columns are evidence, not typed-in expectations.

## 1. Approach

Each case is a small, hand-built bank: a handful of positions with round numbers, so the expected answer can be
worked out on paper before the engine runs. The case then runs through **the same SQL scripts and the same rule
tables** that produce the reporting pack. Only the input positions differ.

Cases concentrate on the places where a liquidity calculation usually goes wrong:

- **Boundaries** — day 30 versus day 31; AA- versus A+; BBB- versus BB+; inflows at exactly 75% of outflows; Level 2B at exactly 15%.
- **Caps** — each cap binding alone, both together, and the degenerate case of no Level 1 assets.
- **Exclusions** — encumbered assets, non-performing loans, financial issuers, balances outside the horizon.
- **Double counting** — a maturing government bond must appear in the stock only, never also as an inflow.
- **Bad data** — unknown codes, duplicates, stale dates: the engine must stay conservative and say so.
- **The explainer** — attribution must add up exactly and name the right driver.

Amounts in the cases are plain units. As-of date is 31 March 2026 unless a case uses two days.

## 2. Entry and exit criteria

| | Criterion |
|---|---|
| Entry | Rule tables loaded and signed off against the Rule Catalogue; SQL scripts under version control; reference data loaded |
| Exit | 100% of checks pass; any failed check has a defect reference and a retest; evidence file `output/uat_results.csv` archived with the release |

## 3. Requirement coverage

| Requirement | Covered by |
|---|---|
{coverage}

## 4. Summary of results

| Case | Area | Scenario | Checks | Result |
|---|---|---|---|---|
{summary}

## 5. Defects raised during test execution

| Ref | Found by | Description | Resolution | Retest |
|---|---|---|---|---|
| DEF-001 | System test, control DQ07 | Rule I300 (encumbered security: no inflow) was tagged `CONSERVATIVE_DEFAULT`, so every encumbered bond was reported as a default-rule hit (132 false alerts over the quarter). | Rule is a deliberate policy, not a fallback. `rate_basis` changed to `INTERNAL_POLICY` in `ref_cashflow_rule`. Data change only. | DQ07 passes on the full quarter |
| DEF-002 | UAT-D05 | Control CA03 returned FAIL when the run held a single reporting date: with no day pair to explain, the count of residuals was NULL instead of zero. | `70_controls.sql`: NULL count treated as zero; detail text now says there is no day pair. | UAT-D05 passes |
| DEF-003 | UAT-D05 | Test data, not the engine: the clean-data fixture had no secured-funding or other-flow rows, so completeness control RC03 failed. | Control behaviour confirmed as correct. Fixture completed, and the original behaviour kept as its own case (UAT-D06). | UAT-D05 and UAT-D06 pass |

## 6. Case detail
"""


def render_doc(all_results: list[dict]) -> str:
    by_case: dict[str, list[dict]] = defaultdict(list)
    for r in all_results:
        by_case[r["case_id"]].append(r)
    n_fail = sum(r["result"] == "FAIL" for r in all_results)

    coverage: dict[str, list[str]] = defaultdict(list)
    for c in CASES:
        for req in expand_reqs(c["reqs"]):
            coverage[req].append(c["id"])
    cov_lines = "\n".join(f"| {req} | {', '.join(ids)} |" for req, ids in sorted(coverage.items()))
    sum_lines = "\n".join(
        f"| {c['id']} | {c['area']} | {c['title']} | {len(by_case[c['id']])} | "
        f"{'PASS' if all(r['result'] == 'PASS' for r in by_case[c['id']]) else '**FAIL**'} |" for c in CASES)

    out = [HEADER.format(status="PASSED" if n_fail == 0 else "FAILED", n_cases=len(CASES), n_checks=len(all_results),
                         n_pass=len(all_results) - n_fail, n_fail=n_fail,
                         run_at=datetime.now().strftime("%d %b %Y %H:%M"), coverage=cov_lines, summary=sum_lines)]
    for c in CASES:
        out.append(f"\n### {c['id']} — {c['title']}\n")
        out.append(f"**Area:** {c['area']} &nbsp;|&nbsp; **Requirements:** {c['reqs']}"
                   + (f" &nbsp;|&nbsp; **Parameter override:** {c['params']}" if c["params"] else "") + "\n")
        out.append("**Input positions**\n")
        out.append("| As of | Type | Id | Attributes | Amount |\n|---|---|---|---|---|")
        out.extend("| " + describe(t, r) + " |" for t, r in c["positions"])
        out.append(f"\n**Expected result (hand calculation):** {c['working']}\n")
        out.append("| Check | Expected | Actual | Result |\n|---|---|---|---|")
        out.extend(f"| {r['check']} | {r['expected']} | {r['actual']} | {r['result']} |" for r in by_case[c["id"]])
    return "\n".join(out) + "\n"


def expand_reqs(text: str) -> list[str]:
    """'BR-01 to BR-12' and 'BR-05, BR-10' -> list of ids."""
    out = []
    for part in text.split(","):
        part = part.strip()
        if " to " in part:
            lo, hi = (int(x.split("-")[1]) for x in part.split(" to "))
            out.extend(f"BR-{i:02d}" for i in range(lo, hi + 1))
        else:
            out.append(part)
    return out


def main() -> int:
    all_results: list[dict] = []
    for c in CASES:
        res = run_case(c)
        all_results.extend(res)
        failed = [r for r in res if r["result"] == "FAIL"]
        print(f"{c['id']:9s} {'PASS' if not failed else 'FAIL'}  {c['title']}")
        for r in failed:
            print(f"            x {r['check']}: expected {r['expected']}, got {r['actual']}")

    (eng.ROOT / "output").mkdir(exist_ok=True)
    with open(eng.ROOT / "output" / "uat_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_results[0].keys()))
        w.writeheader()
        w.writerows(all_results)
    (eng.ROOT / "docs" / "05_UAT_Test_Cases.md").write_text(render_doc(all_results), encoding="utf-8")

    n_fail = sum(r["result"] == "FAIL" for r in all_results)
    print(f"\n{len(CASES)} cases, {len(all_results)} checks, {n_fail} failed")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
