# Functional Design — Multi-country Regulatory Template Engine

| | |
|---|---|
| Document | 01 — Functional design |
| Version | 1.1 (metadata release v1.1) |
| Code | `sql/00_schema.sql`, `sql/10_engine.sql`, `sql/20_controls.sql`; orchestration in `src/` |
| Related | 02 Onboarding a Jurisdiction, 03 Controls Catalogue, 04 Mapping Specification, change request CR-001 |

## 1. Problem

A banking group reports a balance sheet and a profit and loss account to a regulator in every country where it
operates. The numbers come from one ledger. The forms do not look alike:

| | Astoria | Borealia | Cascadia |
|---|---|---|---|
| Order | Assets first | Liabilities first; capital inside total liabilities | Assets first |
| Columns | Residents, Non-residents, Total | Local currency, Foreign currencies, Total | One amount |
| Breakdown of loans | One line | One line (four from December 2026) | By counterparty sector |
| Breakdown of deposits | By product | By product | By counterparty sector |
| P&L | Net sub-totals | Year to date, income then charges | Expenses shown in brackets as positive amounts |
| Modelled on | Residency split as in MAS Notice 610 returns | HKMA MA(BS)1 and MA(BS)1C | EU FINREP balance sheet and P&L |

The jurisdictions, regulators and forms are invented. The layouts borrow real features so that the differences
are realistic; none of them reproduces an actual form.

If each form has its own program, a group with thirty countries maintains thirty programs, and each new
regulatory circular becomes a development project. The design goal is the opposite: **one engine, and each form
described as data.**

## 2. Design in one page

```mermaid
flowchart LR
    TB[(trial_balance<br/>account + sector + residency + currency)]
    subgraph Metadata["Metadata: one set of rows per form"]
        L[report_line<br/>what the form looks like]
        C[report_column<br/>which slice each column shows]
        M[line_mapping<br/>which accounts feed which line]
        F[line_formula<br/>how totals are built]
        V[validation_rule / term<br/>the regulator's checks]
    end
    TB --> E1
    M --> E1[1 Lineage]
    E1 --> E2[2 Data cells]
    L --> E2
    C --> E2
    E2 --> E3[3 Totals]
    F --> E3
    E3 --> E4[4 Grid: rep_cell]
    E4 --> X[[Excel returns]]
    E4 --> K[Structural controls S01-S07]
    V --> W[Validation results]
    E4 --> W
```

The engine SQL (`10_engine.sql`) is about 100 lines. It names no country, no form, no line and no account.

## 3. The ledger

`trial_balance` holds one row per period end, entity, account and three reporting dimensions.

| Column | Values | Why it is there |
|---|---|---|
| `account_code` | Group chart of accounts, 48 accounts | What the balance is |
| `counterparty_sector` | Central bank, Government, Bank, Non-bank FI, Corporate, Individual, NA | Sector breakdowns (Cascadia; Borealia from December 2026) |
| `residency` | RES, NONRES | Residency columns (Astoria) |
| `currency_type` | LCY, FCY | Currency columns (Borealia) |
| `balance` | Thousands of reporting currency; **debit +, credit −** | P&L accounts are year to date |

The trial balance is taken **before closing**: income and expense accounts still carry balances, and their net
is the current-year profit. Balance-sheet forms therefore map the whole P&L account range to their "current year
profit" line, and the form balances.

A form that needs a breakdown the ledger does not carry cannot be produced by mapping alone. That is a data
requirement on Finance, and finding it is the first job of an impact analysis.

## 4. The metadata model

| Table | One row is | Key columns |
|---|---|---|
| `report` | A form | `report_code`, jurisdiction, regulator's form reference, `statement_type` (BS or PL) |
| `report_column` | A column of a form | Label, order, optional `residency_filter` and `currency_filter`, `is_total` |
| `report_line` | A line of a form | Regulator's item number, label, order, indent, `line_type` (HEADER, DATA, TOTAL), `display_sign`, `semantic_tag`, validity dates |
| `line_mapping` | A slice of the ledger feeding a DATA line | Account range, optional sector / residency / currency criteria, validity dates, `change_ref` |
| `line_formula` | One component of a TOTAL line | Component item, operator (+1 or −1), validity dates |
| `validation_rule` | A regulator's cross-check | Type, severity, tolerance, validity dates, source |
| `validation_term` | One cell on one side of a rule | Side (L or R), report, item, column, period offset, multiplier |

Four ideas make the model work.

**Columns are filters.** A column is a filter on the ledger's dimensions. "Residents" is `residency = RES`. "Total"
has no filter. A ledger row is added to every column whose filter it satisfies, so it reaches its dimension column
and the total column in one pass. A new column style is a row, not code.

**Display sign.** The ledger stores debits as positive. A deposit line shows credit balances as positive figures, so
its `display_sign` is −1. A contra account such as loan-loss allowances sits among the assets with `display_sign`
+1 and so appears as a negative figure, which is what "Less: allowances" means.

**Totals refer to items, not accounts.** A formula lists item numbers with signs. A component may itself be a
total. The engine expands formulas down to data lines at run time with a recursive query. Splitting a data line
into a total with sub-items (change request CR-001) therefore needs no change to any formula that refers to it.

**Validity dates on everything that defines a form.** A row applies when `valid_from ≤ period end ≤ valid_to`.
A regulatory change closes old rows and opens new ones. Rerunning an old period reproduces the old form. Nothing
is overwritten, so the history of every line is in the table.

## 5. Engine steps

| Step | What happens | Output |
|---|---|---|
| 1 Lineage | Each ledger row is matched to the mapping rows in force for its entity's reports: account within range, and each non-empty criterion equal | `rep_lineage`: ledger row → report line |
| 2 Data cells | Lineage rows are summed by line and by every column whose filter they satisfy, times the line's display sign | Data cells |
| 3 Totals | Formulas are flattened to data lines, carrying signs through nested totals, and summed | Total cells |
| 4 Grid | Every line in force × every column × every entity of the jurisdiction, zero-filled | `rep_cell` |

`rep_lineage` is kept. It answers "which ledger rows are in this cell?" with one query, and it is what the
completeness control reads.

If two versions of a line are in force on the same date (a release forgot to close the old one), the engine uses
the newer version and control S04 reports the overlap. This behaviour was added after negative test CT-08 showed
that the first version of the engine stopped with a database constraint error instead of a clear control message.

## 6. Controls

Full list in document 03. In summary:

| Layer | Controls | Same for every country? |
|---|---|---|
| Ledger | S01 balances, S02 accounts known | Yes |
| Metadata | S03 every ledger row feeds exactly one line per report; S04 lines, mappings and formulas consistent | Yes |
| Rendering | S05 to S07: total assets, total liabilities and equity, and net profit on each form equal the ledger | Yes, through semantic tags |
| Regulator's checks | Validation rules: balance-sheet identity, column additivity, P&L tie to equity, equity movement | No: rows per jurisdiction |

**Semantic tags** are what let one control serve every layout. Each balance-sheet form tags its total-assets line
`TOTAL_ASSETS`, wherever it sits and whatever it is called. S05 compares the tagged cell with the sum of
asset-class accounts in the ledger. Borealia's form has no "total liabilities and equity" line as such; its
"Total liabilities" includes capital and carries the tag `TOTAL_LIAB_EQUITY`.

**S03 is the control that matters most.** A mapping engine fails quietly: an unmapped account simply does not
appear, and a doubly mapped one appears twice. S03 counts, for every ledger row and every report that should
contain it, how many lines it feeds, and requires exactly one.

**Controls are tested by making them fail.** `src/run_control_tests.py` plants eight different errors and checks
that the expected control reports each one (document 03; results in `output/control_test_results.csv`).

## 7. A regulatory change, end to end

Change request CR-001 is worked through in `change_request/CR-001/`:

| Stage | Document | Outcome |
|---|---|---|
| Trigger | `01_Regulatory_Notice.md` | Mock circular: split one balance-sheet line into four |
| Impact analysis | `02_Impact_Analysis.md` | Data available; metadata-only change; three interpretation questions raised |
| Design update | `03_Design_Update.md` | 24 rows added, 2 end-dated; overdrafts mapped by sector |
| Build | `cr001_metadata_release.sql` | 7 INSERT / UPDATE statements |
| Test | `04_Regression_Test_Report.md` (generated) | 12 tests; 520 cells compared; only the 12 expected new cells differ |
| Release | `05_Release_Note.md` | Metadata v1.1 |

## 8. Adding a country

Document 02 gives the steps. As a test, `run_control_tests.py` (CT-10) onboards a fourth jurisdiction with a
condensed balance sheet by inserting 27 rows, runs the unchanged engine, and checks that the new form passes the
structural controls and ties to the ledger.

## 9. Design decisions

| Decision | Alternative | Reason |
|---|---|---|
| Mapping by account range plus optional dimension criteria | Mapping by a product-class attribute on the account | Ranges are how charts of accounts are organised and how analysts read mappings; dimensions cover the cases ranges cannot |
| Criteria are equalities; empty = any | Free-form SQL conditions per row | Reviewable by a non-developer; cannot inject logic; completeness can be tested mechanically |
| Totals by formula over item numbers | Totals by mapping accounts again | A total can never disagree with its parts; splitting a line needs no formula change elsewhere |
| Effective dating | Versioned copies of the whole metadata set | Old periods reproduce from the same tables; each row carries its own history and change reference |
| Semantic tags on three lines per jurisdiction | A reconciliation coded per form | One control for all countries |
| Completeness as "exactly one line per report" | Compare totals only | Total checks miss two offsetting errors; a row-level count does not |
| Excel totals as formulas generated from `line_formula` | Paste engine totals | The workbook becomes an independent check of the engine |
| Metadata as CSV releases under version control | Edit tables in place | A release is a reviewable difference: 24 rows added, 2 end-dated |

## 10. Limitations and backlog

| Ref | Item | Effect | Approach |
|---|---|---|---|
| T-01 | Mapping criteria are equalities | "All sectors except individuals" needs one row per sector (see CR-001) | Sector groups table, or a NOT operator |
| T-02 | Validation rules are equalities between sums | No inequalities or conditional rules | Operator column on `validation_rule` |
| T-03 | One total column per form; column filters on residency and currency only | A form with a maturity-bucket column needs a new dimension | Generic dimension-filter table |
| T-04 | No currency translation or consolidation | One entity per jurisdiction, in its own currency | Out of scope |
| T-05 | Balances only | No flows, averages or counts | Additional measure column on the ledger and on mappings |
| T-06 | Warnings are explained outside the system | Explanation of V-CAS-03 sits in the Excel pack | Explanation table keyed by rule, entity and period |
| T-07 | No approval workflow for metadata releases | Releases are scripts under version control | Maker-checker on metadata tables |

## 11. Portability

The SQL uses common table expressions, one recursive CTE and window functions. SQLite-specific items are
`GROUP_CONCAT` and `printf` in the detail text of controls (replace with `STRING_AGG` / `LISTAGG` and `FORMAT`).
