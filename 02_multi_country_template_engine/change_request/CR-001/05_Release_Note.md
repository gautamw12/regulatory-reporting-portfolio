# Release Note — Metadata Release v1.1 (CR-001)

| | |
|---|---|
| Release | Metadata v1.1 |
| Previous release | v1.0 |
| Change request | CR-001: Borealia Return BO-AL1, breakdown of loans and advances to customers |
| Type | Metadata only. No engine code, no table structure, no interface change |
| Effective for | Reporting periods ending on or after 31 December 2026 |
| Test evidence | `04_Regression_Test_Report.md` (12 of 12 passed); `output/control_test_results.csv` (11 of 11 passed) |

## What changes for users

| Who | What you will see |
|---|---|
| Preparers of the Borealia return | BO-AL1 for 31 December 2026 shows four new items under A.6: residential mortgages, other lending to individuals, lending to corporates and other non-individual customers, and trade finance. A.6 is now their total |
| Reviewers | A.6 and total assets are the same figures as under the previous form. One new validation (V-BOR-05) appears and passes |
| Astoria and Cascadia teams | Nothing |
| Anyone rerunning September 2026 or earlier | The previous form, unchanged |

## What is in the release

| Table | Added | End-dated |
|---|---:|---:|
| `report_line` | 5 | 1 |
| `line_mapping` | 9 | 1 |
| `line_formula` | 4 | 0 |
| `validation_rule` | 1 | 0 |
| `validation_term` | 5 | 0 |
| **Total** | **24** | **2** |

Files: `change_request/CR-001/cr001_metadata_release.sql`; resulting metadata in `metadata/v1.1/`.

## Figures at 31 December 2026 (Demo Bank – Borealia Branch, BOD thousands, Total column)

| Item | | v1.0 | v1.1 |
|---|---|---:|---:|
| A.6 | Loans and advances to customers | 22,231,028 | 22,231,028 |
| A.6.1 | Residential mortgage loans | | 7,734,145 |
| A.6.2 | Other loans and advances to individuals | | 2,164,986 |
| A.6.3 | Loans and advances to corporates and other non-individual customers | | 10,295,848 |
| A.6.4 | Trade finance and trade bills | | 2,036,049 |
| A.T | Total assets | 40,149,921 | 40,149,921 |

## Known points

1. **Overdrafts are split by counterparty sector.** The split between A.6.2 and A.6.3 depends on the sector coded
   on each overdraft account in the ledger. An overdraft with no sector will stop the run (control S03) and must
   be corrected at source.
2. **Sectors with no overdrafts today** (non-bank financial, government, bank) are already mapped to A.6.3.
3. **Three interpretation questions** are open with the regulator's helpdesk (Impact Analysis, section 7). The
   working assumptions are implemented. A different answer would be a change to mapping rows only.

## Deployment

1. Back up the metadata tables (or keep release v1.0, which is unchanged in `metadata/v1.0/`).
2. Run `cr001_metadata_release.sql`.
3. Run the engine for 30 September and 31 December 2026.
4. Confirm: structural controls S01 to S07 pass; V-BOR-05 passes for December and is absent for September.
5. Run `python src/run_regression.py` and file the report.

## Rollback

Reload metadata release v1.0, or reverse the script as described in the Design Update, section 8. No data
migration is involved in either direction.

## Sign-off

| Role | Decision |
|---|---|
| Business analyst (author) | Ready for release |
| Tester | Regression and negative tests passed |
| Head of Regulatory Reporting | *Pending — sign-off block for the approver* |
