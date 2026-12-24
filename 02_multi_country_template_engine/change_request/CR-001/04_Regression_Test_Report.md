# CR-001 — Regression Test Report

| | |
|---|---|
| Change | CR-001: Borealia return BO-AL1, breakdown of loans and advances |
| Release | Metadata v1.0 → v1.1 (`cr001_metadata_release.sql`) |
| Result | **PASSED** — 12 tests, 12 passed, 0 failed |
| Executed | 24 Dec 2026 12:33 by `src/run_regression.py` |
| Evidence file | `output/regression_cell_comparison.csv` (520 cells, baseline against candidate) |

> Generated from the actual run. Figures are in thousands of local currency.

## 1. Method

Both metadata releases are run over the same trial balance for two period ends: 2026-09-30 (before the change takes
effect) and 2026-12-31 (the first period under the new rule). Every cell of all six reports is compared. A change
to one form in one jurisdiction should move only the cells the circular names, from the effective date, and
nothing else anywhere.

## 2. Test results

| Test | Objective | Expected | Result | Evidence |
|---|---|---|---|---|
| RT-01 | The release contains data changes only; engine SQL is untouched | Only INSERT / UPDATE on metadata tables; same engine scripts used for both runs | PASS | 7 statements; verbs INSERT, UPDATE; tables line_formula, line_mapping, report_line, validation_rule, validation_term. Engine script hashes: 00_schema.sql 72ce214bc4cfb622, 10_engine.sql f1deaa75b3c04526, 20_controls.sql aa90212e6c42a35f |
| RT-02 | Period 2026-09-30 (before the effective date): no report changes in any jurisdiction | 0 cells changed, added or removed | PASS | 254 cells compared across 6 reports; changed 0, added 0, removed 0 |
| RT-03 | Period 2026-12-31: Astoria and Cascadia reports unchanged | 0 cells changed, added or removed | PASS | 162 cells compared; changed 0, added 0, removed 0 |
| RT-04 | Period 2026-12-31: Borealia P&L return BO-PL1 unchanged | 0 cells changed, added or removed | PASS | 17 cells compared; changed 0, added 0, removed 0 |
| RT-05 | Period 2026-12-31: every existing cell of BO-AL1 keeps its value, including A.6 and total assets | 0 existing cells changed; 0 removed | PASS | 75 existing cells compared; changed 0, removed 0 |
| RT-06 | Only the four new items appear | 12 new cells: A.6.1 to A.6.4 in three columns | PASS | 12 new cells on lines A.6.1, A.6.2, A.6.3, A.6.4 |
| RT-07 | New items add up to A.6, and A.6 equals the amount reported under the old definition, in every column | Sum of items = A.6 (v1.1) = A.6 (v1.0) | PASS | LCY: items 16,394,420, A.6 new 16,394,420, A.6 old 16,394,420; FCY: items 5,836,608, A.6 new 5,836,608, A.6 old 5,836,608; TOTAL: items 22,231,028, A.6 new 22,231,028, A.6 old 22,231,028 |
| RT-08 | Each new item equals an independent query on the trial balance | Reported = ledger for all four items | PASS | A.6.1 7,734,145 = ledger 7,734,145; A.6.2 2,164,986 = ledger 2,164,986; A.6.3 10,295,848 = ledger 10,295,848; A.6.4 2,036,049 = ledger 2,036,049 |
| RT-09 | Structural controls S01 to S07 pass for both periods after the release | All pass | PASS | 14 of 14 control results PASS |
| RT-10 | Existing validation results are identical; new rule V-BOR-05 runs from the effective date only and passes | 12 existing rules x 2 periods unchanged; V-BOR-05 present for 2026-12-31 only, PASS | PASS | 24 existing results identical: True; new results: V-BOR-05 2026-12-31 PASS |
| RT-11 | Every loan row of the ledger feeds exactly one new item | Ledger loan rows = lineage rows on A.6.1 to A.6.4 | PASS | 32 ledger rows; 32 lineage rows |
| RT-12 | Rebuilding from the exported v1.1 files gives identical reports | All cells identical | PASS | 520 cells compared |

## 3. What the release changed in the metadata

| Table | Rows v1.0 | Rows v1.1 | Added | Updated | Removed |
|---|---:|---:|---:|---:|---:|
| `report` | 6 | 6 | 0 | 0 | 0 |
| `report_column` | 10 | 10 | 0 | 0 | 0 |
| `report_line` | 142 | 147 | 5 | 1 | 0 |
| `line_mapping` | 103 | 112 | 9 | 1 | 0 |
| `line_formula` | 125 | 129 | 4 | 0 | 0 |
| `validation_rule` | 12 | 13 | 1 | 0 | 0 |
| `validation_term` | 33 | 38 | 5 | 0 | 0 |

Total: 24 rows added, 2 updated (end-dated), 0 removed. No table structure changed. No SQL script changed.

## 4. Before and after: the affected part of BO-AL1 at 2026-12-31

| Item | Description | v1.0 Total | v1.1 Total | |
|---|---|---:|---:|---|
| A.5 | &nbsp;&nbsp;Other securities | 2,775,101 | 2,775,101 | same |
| A.6 | &nbsp;&nbsp;Loans and advances to customers | 22,231,028 | 22,231,028 | same |
| A.6.1 | &nbsp;&nbsp;&nbsp;&nbsp;Residential mortgage loans |  | 7,734,145 | new |
| A.6.2 | &nbsp;&nbsp;&nbsp;&nbsp;Other loans and advances to individuals |  | 2,164,986 | new |
| A.6.3 | &nbsp;&nbsp;&nbsp;&nbsp;Loans and advances to corporates and other non-individual customers |  | 10,295,848 | new |
| A.6.4 | &nbsp;&nbsp;&nbsp;&nbsp;Trade finance and trade bills |  | 2,036,049 | new |
| A.7 | &nbsp;&nbsp;Less: provisions | -440,895 | -440,895 | same |
| A.8 | &nbsp;&nbsp;Fixed assets (net) | 334,594 | 334,594 | same |
| A.9 | &nbsp;&nbsp;Other assets | 1,241,512 | 1,241,512 | same |
| A.T | TOTAL ASSETS | 40,149,921 | 40,149,921 | same |

## 5. Conclusion

All tests passed. The release changes one form from its effective date, leaves every other figure in every jurisdiction and period untouched, and keeps item A.6 and total assets equal to the amounts produced under the previous definition. Recommended for release.
