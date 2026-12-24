# Project 1 — Basel III LCR Reporting Pack

A working Liquidity Coverage Ratio process for a fictional bank: synthetic position data, a rule-driven SQL
engine, the Pillar 3 LIQ1 template in Excel, a day-on-day movement explainer, and the document set a regulatory
reporting change project produces.

**All data is synthetic. Demo Bank Ltd does not exist.**

## What it produces

| Result for Q3 2026 (66 business days) | |
|---|---|
| Average LCR (LIQ1 row 23) | 123.6% |
| Quarter-end LCR | 114.3% |
| Highest / lowest daily LCR | 140.1% on 1 Jul / 109.5% on 7 Sep |
| Days the 15% Level 2B cap was binding | 11 (24 Aug to 7 Sep) |
| Days below the 110% internal trigger | 1 |
| Positions processed | 45,673 source rows, each traceable to a rule |

The quarter contains scripted events (a large withdrawal, a term deposit crossing into the 30-day window, a
portfolio switch that makes the Level 2B cap bind) so the explainer has real movements to explain. The engine does
not know about them; it finds them.

## Start here

| If you have | Open |
|---|---|
| 2 minutes | `output/LCR_Reporting_Pack.xlsx` → **LIQ1** sheet, then **Movement** (change the yellow date to 11 Aug or 24 Aug 2026) |
| 10 minutes | `docs/06_Movement_Explainer_Guide.md` — three real days explained step by step |
| 30 minutes | `docs/01_BRD.md` → `docs/02_Functional_Design.md` → `docs/04_Rule_Catalogue.md` |
| An interest in the SQL | `sql/30_cashflows.sql` (the generic rule match) and `sql/60_movement.sql` (the attribution) |

## Contents

```
01_lcr_reporting_pack/
├── data/
│   ├── positions/        7 source tables, one snapshot per business day (CSV)
│   └── reference/        rule tables, code mappings, LIQ1 row definitions (CSV)
├── sql/
│   ├── 00_schema.sql     tables
│   ├── 10_staging.sql    derivation rules: horizon, stable, operational, undrawn ...
│   ├── 20_hqla.sql       classify liquid assets, apply haircuts
│   ├── 30_cashflows.sql  apply run-off, drawdown and inflow rates
│   ├── 40_lcr.sql        40% / 15% caps, 75% inflow cap, the ratio
│   ├── 50_liq1.sql       LIQ1 template: quarter averages of daily values
│   ├── 60_movement.sql   day-on-day explainer and draft commentary
│   └── 70_controls.sql   18 data-quality, reconciliation and calculation controls
├── src/
│   ├── generate_data.py      synthetic bank (deterministic)
│   ├── run_lcr.py            load, run the SQL, export results
│   ├── run_uat.py            51 executable UAT cases → evidence + UAT document
│   ├── independent_check.py  second implementation in plain Python; must agree with SQL
│   ├── build_excel.py        Excel reporting pack
│   └── build_docs.py         data dictionary and rule catalogue, generated from the system
├── uat/uat_cases.py      the test cases: small hand-built banks with hand calculations
├── output/               Excel pack, CSV extracts, UAT evidence
└── docs/
    ├── 01_BRD.md                      business requirements
    ├── 02_Functional_Design.md        how it works and why
    ├── 03_Data_Dictionary.md          every table and column (generated)
    ├── 04_Rule_Catalogue.md           every rule with its Basel reference (generated)
    ├── 05_UAT_Test_Cases.md           cases, expected and actual results (generated)
    └── 06_Movement_Explainer_Guide.md how to explain a daily move
```

## Run it

Python 3.9 or later. The only package needed is `openpyxl`, and only for the Excel pack.

```bash
pip install openpyxl

python src/generate_data.py      # optional: the CSVs are already in data/positions
python src/run_lcr.py            # builds output/lcr.db and the CSV extracts
python src/run_uat.py            # 51 cases, 261 checks
python src/independent_check.py  # plain-Python recomputation, compared with SQL for all 66 days
python src/build_docs.py         # regenerates documents 03 and 04
python src/build_excel.py        # writes output/LCR_Reporting_Pack.xlsx
```

`output/lcr.db` is a SQLite file you can open with any SQLite client to run the queries in the documents.
It is rebuilt by `run_lcr.py` and is not kept in the repository.

## How the calculation is assured

| Layer | What it shows | Result |
|---|---|---|
| UAT cases | Each rule, boundary and cap gives the hand-calculated answer | 51 cases, 261 checks, all pass |
| Independent re-performance | A second implementation with no shared code gets the same HQLA, outflows, inflows and net outflows | 66 of 66 days agree to the cent |
| Excel recomputation | Caps, inflow cap, ratio and attribution totals recomputed by formula in the pack | Largest difference 0.000% |
| Engine controls | Source-to-engine reconciliation, cap limits respected, explainer has no residual | 16 pass; 2 alerts that are meant to fire (ratio below internal trigger for a day; cap binding) |

## Design choices worth a look

- **Rules are rows.** 16 HQLA rules and 61 cash-flow rules live in CSV tables with a priority and a Basel reference.
  The SQL has one generic matching statement. The rule catalogue is generated from the tables, so it cannot drift.
- **Nothing drops out.** A position the rules do not recognise gets a conservative default (100% outflow, no
  inflow, not HQLA) and is reported by a control, instead of vanishing in a join.
- **The explainer has no residual.** The change in the ratio is split exactly into an HQLA effect and a
  net-outflow effect, then into lines and positions. Caps are lines too, so "the cap started to bind" is visible.
- **Reason codes.** Each moving position is labelled: balance change, entered the 30-day window, rolled over,
  became ineligible, reclassified. That tells the analyst whether to call Treasury or the data owner.

## Known limits

Version 1.0 leaves out the unwind of securities financing transactions in the cap calculation, currency-level
LCR and consolidation, and it assumes four rates that Basel leaves to national supervisors. Each is listed with
its effect in the BRD (section 4.2), the Functional Design (section 13) and the Rule Catalogue (section 10).
