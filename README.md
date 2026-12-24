# Regulatory Reporting Portfolio

Two working projects built the way a regulatory reporting change team builds them: requirements, design, data,
SQL, controls, tests, a regulator-style output and a change taken from circular to release note.

| | Project 1 | Project 2 |
|---|---|---|
| | **[Basel III LCR reporting pack](01_lcr_reporting_pack/)** | **[Multi-country regulatory template engine](02_multi_country_template_engine/)** |
| Question it answers | What is the bank's Liquidity Coverage Ratio today, and why did it move since yesterday? | How does one platform produce different regulators' balance sheet and P&L forms from one ledger? |
| Data | 45,673 synthetic positions: 66 daily snapshots of securities, deposits by customer type, loans, credit lines, secured funding | One trial balance with sector, residency and currency dimensions; 3 entities; 2 period ends |
| Logic | SQL rule engine: HQLA levels, haircuts, 40% / 15% caps, run-off rates, 75% inflow cap, the ratio | SQL template engine: line definitions in mapping tables, formulas, effective dating |
| Output | Excel pack laid out like the Pillar 3 **LIQ1** disclosure table, with an interactive day-on-day movement explainer | Excel returns for three mock regulators with different layouts |
| Documents | BRD, functional design, data dictionary, rule catalogue, UAT cases with evidence, explainer guide | Functional design, onboarding guide, controls catalogue, mapping specification |
| Change management | Defect log from test execution | One regulatory change end to end: notice → impact analysis → design update → regression test → release note |
| Assurance | 51 UAT cases (261 checks); independent re-performance agrees on all 66 days; 18 run-time controls | 12 regression tests; 8 planted errors caught; a fourth country onboarded with 27 rows and no SQL change |

**Everything is synthetic.** Demo Bank, its customers, the jurisdictions Astoria, Borealia and Cascadia, their
regulators and their forms are invented. The regulatory rules in Project 1 follow the public Basel Framework.

## Five-minute tour

1. Open [`01_lcr_reporting_pack/output/LCR_Reporting_Pack.xlsx`](01_lcr_reporting_pack/output/). Look at the **LIQ1**
   sheet. Then go to **Movement** and change the yellow date to 11 Aug 2026: the ratio falls 13 points and the
   sheet names the single term deposit that caused it.
2. Read [`01_lcr_reporting_pack/docs/06_Movement_Explainer_Guide.md`](01_lcr_reporting_pack/docs/06_Movement_Explainer_Guide.md),
   section 2.3: what happens when the Level 2B cap starts to bind.
3. Open [`02_multi_country_template_engine/output/Regulatory_Returns_Pack.xlsx`](02_multi_country_template_engine/output/)
   and compare sheets **AST-BS**, **BOR-BS** and **CAS-BS**: one ledger design, three layouts.
4. Read the change request in [`02_multi_country_template_engine/change_request/CR-001/`](02_multi_country_template_engine/change_request/CR-001/),
   ending with the generated regression report.

## What each part demonstrates

| Skill | Where to look |
|---|---|
| Regulatory knowledge (liquidity) | `01…/docs/04_Rule_Catalogue.md`: every rule tied to a Basel paragraph; scope limits stated |
| Requirements | `01…/docs/01_BRD.md`: objectives, scope, 17 requirements each traced to tests |
| Functional design | `01…/docs/02_Functional_Design.md`, `02…/docs/01_Functional_Design.md`: design decisions with the alternatives rejected |
| SQL | `01…/sql/30_cashflows.sql` (generic rule match), `60_movement.sql` (attribution, roll-over netting), `02…/sql/10_engine.sql` (recursive totals, effective dating) |
| Data modelling and data dictionary | `01…/docs/03_Data_Dictionary.md`, `02…/docs/04_Mapping_Specification.md` (both generated from the system) |
| Testing | `01…/docs/05_UAT_Test_Cases.md`: boundary and cap cases with hand calculations; `02…/src/run_control_tests.py`: negative tests |
| Controls and reconciliation | `01…/sql/70_controls.sql`, `02…/sql/20_controls.sql`, `02…/docs/03_Controls_Catalogue.md` |
| Day-to-day analysis | `01…/docs/06_Movement_Explainer_Guide.md` |
| Change management | `02…/change_request/CR-001/` |
| Excel | Both packs: formulas that recompute the engine's totals and compare, lookups driven by a date selector, charts |

## Run it

Python 3.9+ and one package.

```bash
pip install -r requirements.txt
python run_all.py                     # engines, tests, generated documents, Excel packs
python run_all.py --regenerate-data   # also rebuild the synthetic inputs (deterministic)
```

Each project's README lists the individual steps. The engines are plain SQL run on SQLite, which ships with
Python, so there is nothing to install or configure. The SQL is written to be portable; the few SQLite-specific
functions are listed in each functional design.

Note on the Excel files: the two packs in `output/` were recalculated before being saved, so previewers show
values. If you rebuild them with `build_excel.py`, Excel calculates the formulas when you open the file.

## Repository map

```
├── README.md
├── run_all.py
├── requirements.txt
├── 01_lcr_reporting_pack/
│   ├── README.md
│   ├── data/        positions (7 tables, daily) and reference / rule tables
│   ├── sql/         00 schema … 70 controls
│   ├── src/         generator, runner, UAT, independent check, Excel and document builders
│   ├── uat/         test cases
│   ├── docs/        01 BRD … 06 explainer guide
│   └── output/      LCR_Reporting_Pack.xlsx, CSV extracts, UAT evidence
└── 02_multi_country_template_engine/
    ├── README.md
    ├── data/        chart of accounts, entities, trial balance
    ├── metadata/    v1.0 and v1.1 releases
    ├── sql/         schema, engine, controls
    ├── src/         seed, regression, runner, control tests, Excel and document builders
    ├── change_request/CR-001/
    ├── docs/        01 design … 04 mapping specification
    └── output/      Regulatory_Returns_Pack.xlsx, cells, lineage, test results
```

## Sources

Project 1 follows the Basel Framework published by the Bank for International Settlements:

- LCR standard (chapters LCR10 to LCR99): <https://www.bis.org/committees/bcbs/basel-framework/LCR/standard.pdf>
- LCR99 application guidance (summary table of factors): <https://www.bis.org/committees/bcbs/basel-framework/81472/chapter.pdf>
- DIS85 disclosure requirements, template LIQ1: <https://www.bis.org/committees/bcbs/basel-framework/81479/chapter.pdf>

Project 2's mock layouts borrow features from published returns:

- MAS Notice 610, Submission of Statistics and Returns: <https://www.mas.gov.sg/regulation/notices/notice-610>
- HKMA Return of Assets and Liabilities MA(BS)1 and Return of Current Year's Profit and Loss Account MA(BS)1C,
  published under the HKMA's regulatory framework pages (<https://www.hkma.gov.hk>)

## Limits

This is a demonstration, not a production system and not regulatory advice. Project 1 implements the Basel
standard, not any one country's version of it, and leaves out the items listed in its BRD (section 4.2). Four
rates that Basel leaves to national supervisors are assumptions and are labelled as such wherever they appear.
