# Project 2 — Multi-country Regulatory Template Engine

One trial balance, three regulators, three different balance-sheet and P&L forms, one engine. Each form is
described by rows in metadata tables, so adding a country or implementing a regulatory change means adding rows,
not rewriting SQL.

**Everything is invented:** Demo Bank, the jurisdictions Astoria, Borealia and Cascadia, their regulators and
their forms. The layouts borrow features from published returns (MAS Notice 610, HKMA MA(BS)1 and MA(BS)1C, EU
FINREP) so that the differences between them are realistic.

## What it shows

| | |
|---|---|
| Same ledger, different forms | Residency columns (Astoria); liabilities first with currency columns (Borealia); counterparty-sector rows (Cascadia) |
| Metadata, not code | 147 line rows, 112 mapping rows, 129 formula rows. The engine SQL is 105 lines and names no country, form or account |
| Controls | 7 structural controls shared by every country, 13 regulator validation rules held as data |
| Controls that are proven | 8 planted errors, each caught by the expected control |
| A regulatory change, end to end | CR-001: one line split into four. 24 rows added, 2 end-dated, 0 lines of SQL changed, 12 regression tests |
| A new country | Test CT-10 onboards a fourth jurisdiction with 27 inserted rows and the unchanged engine |

## Start here

| If you have | Open |
|---|---|
| 2 minutes | `output/Regulatory_Returns_Pack.xlsx`: compare sheets **AST-BS**, **BOR-BS** and **CAS-BS** |
| 10 minutes | `change_request/CR-001/` in order: notice → impact analysis → design update → regression report → release note |
| 20 minutes | `docs/01_Functional_Design.md`, then `docs/04_Mapping_Specification.md` |
| An interest in the SQL | `sql/10_engine.sql` (the whole engine) and control S03 in `sql/20_controls.sql` |

## Contents

```
02_multi_country_template_engine/
├── data/                       group chart of accounts, entities, trial balance (2 periods x 3 entities)
├── metadata/
│   ├── v1.0/                   baseline release: reports, columns, lines, mappings, formulas, validations
│   ├── v1.1/                   after change request CR-001
│   └── current_release.txt
├── sql/
│   ├── 00_schema.sql           tables
│   ├── 10_engine.sql           lineage → data cells → totals → grid
│   └── 20_controls.sql         structural controls S01-S07 and the validation-rule evaluator
├── src/
│   ├── seed_baseline.py        initial load of the synthetic ledger and metadata v1.0
│   ├── run_regression.py       applies CR-001, exports v1.1, compares every cell, writes the test report
│   ├── run_reports.py          renders all reports with the current release
│   ├── run_control_tests.py    negative tests of the controls, and the onboarding test
│   ├── build_docs.py           controls catalogue and mapping specification, generated from metadata
│   └── build_excel.py          Excel returns pack
├── change_request/CR-001/
│   ├── 01_Regulatory_Notice.md        mock circular
│   ├── 02_Impact_Analysis.md
│   ├── 03_Design_Update.md
│   ├── cr001_metadata_release.sql     the release: INSERT and UPDATE on metadata only
│   ├── 04_Regression_Test_Report.md   generated from the run
│   └── 05_Release_Note.md
├── docs/
│   ├── 01_Functional_Design.md
│   ├── 02_Onboarding_a_Jurisdiction.md
│   ├── 03_Controls_Catalogue.md       generated
│   └── 04_Mapping_Specification.md    generated
└── output/                     Excel pack, rendered cells, lineage, control and test results
```

## Run it

Python 3.9 or later; `openpyxl` for the Excel pack only.

```bash
python src/seed_baseline.py        # optional: data/ and metadata/v1.0 are already there
python src/run_regression.py       # CR-001: v1.0 -> v1.1, 12 regression tests
python src/run_reports.py          # render both periods with the current release
python src/run_control_tests.py    # 11 tests: planted errors and onboarding
python src/build_docs.py           # regenerate documents 03 and 04
python src/build_excel.py          # write output/Regulatory_Returns_Pack.xlsx
```

## Results at 31 December 2026 (thousands of local currency)

| Entity | Form style | Total assets | Profit after tax | Structural controls | Validations |
|---|---|---:|---:|---|---|
| Demo Bank – Astoria Branch | Residency columns | 24,174,990 | 124,333 | 7 of 7 pass | 5 of 5 pass |
| Demo Bank – Borealia Branch | Currency columns, liabilities first | 40,149,921 | 203,443 | 7 of 7 pass | 5 of 5 pass |
| Demo Bank (Cascadia) Ltd | Sector rows | 14,826,801 | 89,214 | 7 of 7 pass | 2 pass, 1 warning |

The warning is deliberate. Rule V-CAS-03 expects the movement in equity to equal profit for the period. Cascadia
paid a dividend of 30,000 in the fourth quarter, so equity moved by 30,000 less. The rule is a WARNING, not an
ERROR, because it can fail for a good reason; it then needs an explanation, which is on the Validations sheet.

## How the engine works, in five sentences

1. Each ledger row is matched to the mapping rows in force for its entity's forms; this is kept as lineage.
2. Matched rows are summed into each line and each column whose filter they satisfy, with the line's display sign.
3. Totals are built from formulas over item numbers, expanded recursively, so totals can use totals.
4. Every metadata row has validity dates, so an old period always renders the form as it was then.
5. Structural controls find "total assets" or "net profit" in any layout through a tag on the line, and compare it with the ledger.

## Known limits

Mapping criteria and validation rules are equalities; the ledger carries balances only; there is no currency
translation or consolidation. Each limit is listed with its effect and a proposed approach in the Functional
Design, section 10.
