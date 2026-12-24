# Controls Catalogue — Multi-country Template Engine

| | |
|---|---|
| Document | 03 — Controls catalogue |
| Metadata release | v1.1 |
| Generated from | `sql/20_controls.sql` (structural controls) and tables `validation_rule`, `validation_term` |

> Regenerate with `python src/build_docs.py`.

## 1. Two kinds of control

| | Structural controls | Validation rules |
|---|---|---|
| Question | Is the metadata complete, and is each form faithful to the ledger? | Does the form satisfy the regulator's own cross-checks? |
| Defined in | SQL, once, for all jurisdictions | Metadata rows, per jurisdiction |
| Finds lines by | Semantic tag (`TOTAL_ASSETS`, `TOTAL_LIAB_EQUITY`, `NET_PROFIT`) | Report, item and column |
| A new country needs | Nothing, apart from tagging three lines | Its own rule rows |
| Proven by | Negative tests CT-01 to CT-08 | Negative tests CT-01, CT-04, CT-07 |

## 2. Structural controls

| ID | Control | What a pass means | On failure |
|---|---|---|---|
| S01 | Trial balance: debits equal credits for every entity | Ledger extract is complete and internally consistent | Stop. Return the extract to Finance. |
| S02 | Every account in the trial balance exists in the chart of accounts | No account has been opened without the reporting team knowing | Stop. Add the account to the chart and map it. |
| S03 | Every ledger row feeds exactly one line of each report that should contain it | Nothing is left out of a form and nothing is counted twice. Balance-sheet forms must take every account; P&L forms every income and expense account | Stop. Fix the mapping rows named in the detail. |
| S04 | Lines, mappings and formulas are consistent | No line defined twice for the same date, no mapping to a non-data line, no formula pointing at a missing line, no empty data or total line | Stop. Correct the metadata release. |
| S05 | Reported total assets equal ledger assets | The rendered balance sheet is faithful to the ledger, whatever its layout (uses semantic tag TOTAL_ASSETS) | Stop. Investigate with S03 detail. |
| S06 | Reported total liabilities and equity equal ledger liabilities, equity and current-year result | As S05 for the other side of the balance sheet (tag TOTAL_LIAB_EQUITY) | Stop. |
| S07 | Reported profit after tax equals ledger income less expenses | The rendered P&L is faithful to the ledger (tag NET_PROFIT) | Stop. |

## 3. Validation rules

A rule states that the sum of its left-hand cells equals the sum of its right-hand cells, within a tolerance.

- **ERROR** rules block submission.
- **WARNING** rules can fail for a legitimate reason and then need a written explanation.
- A rule whose terms are not all available is reported as **NOT_RUN** (for example a prior-period rule in the first period loaded).

### Astoria

| Rule | Check | Type | Severity | Left side | = | Right side | In force | Source |
|---|---|---|---|---|---|---|---|---|
| V-AST-01 | Total assets equal total liabilities and equity | Intra Report | Error | AST-BS item 1.T [TOTAL] | = | AST-BS item 4.T [TOTAL] | from 2026-01-01 | Form AS-B1 completion note 4 |
| V-AST-02 | Total assets: residents plus non-residents equal total | Intra Report | Error | AST-BS item 1.T [NONRES] + AST-BS item 1.T [RES] | = | AST-BS item 1.T [TOTAL] | from 2026-01-01 | Form AS-B1 completion note 5 |
| V-AST-03 | Total liabilities and equity: residents plus non-residents equal total | Intra Report | Error | AST-BS item 4.T [NONRES] + AST-BS item 4.T [RES] | = | AST-BS item 4.T [TOTAL] | from 2026-01-01 | Form AS-B1 completion note 5 |
| V-AST-04 | Current year profit in the balance sheet equals profit after tax in the P&L | Cross Report | Error | AST-BS item 3.4 [TOTAL] | = | AST-PL item P17 [TOTAL] | from 2026-01-01 | Cross-form check AS-B1 / AS-P1 |
| V-AST-05 | Movement in total equity equals profit for the period | Cross Period | Warning | AST-BS item 3.T [TOTAL] − AST-BS item 3.T [TOTAL] (previous period) | = | AST-PL item P17 [TOTAL] − AST-PL item P17 [TOTAL] (previous period) | from 2026-01-01 | Internal analytical check |

### Borealia

| Rule | Check | Type | Severity | Left side | = | Right side | In force | Source |
|---|---|---|---|---|---|---|---|---|
| V-BOR-01 | Total liabilities equal total assets | Intra Report | Error | BOR-BS item L.T [TOTAL] | = | BOR-BS item A.T [TOTAL] | from 2026-01-01 | Return BO-AL1 instruction A.3 |
| V-BOR-02 | Total assets: local plus foreign currency equal total | Intra Report | Error | BOR-BS item A.T [FCY] + BOR-BS item A.T [LCY] | = | BOR-BS item A.T [TOTAL] | from 2026-01-01 | Return BO-AL1 instruction A.4 |
| V-BOR-03 | Current profit in the balance sheet equals profit after tax in the P&L return | Cross Report | Error | BOR-BS item L.1.3 [TOTAL] | = | BOR-PL item 13 [TOTAL] | from 2026-01-01 | Cross-return check BO-AL1 / BO-PL1 |
| V-BOR-04 | Movement in capital and reserves equals profit for the period | Cross Period | Warning | BOR-BS item L.1 [TOTAL] − BOR-BS item L.1 [TOTAL] (previous period) | = | BOR-PL item 13 [TOTAL] − BOR-PL item 13 [TOTAL] (previous period) | from 2026-01-01 | Internal analytical check |
| V-BOR-05 | Loans and advances: items A.6.1 to A.6.4 add up to item A.6 | Intra Report | Error | BOR-BS item A.6.1 [TOTAL] + BOR-BS item A.6.2 [TOTAL] + BOR-BS item A.6.3 [TOTAL] + BOR-BS item A.6.4 [TOTAL] | = | BOR-BS item A.6 [TOTAL] | from 2026-12-31 | Circular BBC/2026/07 annex, check 6a |

### Cascadia

| Rule | Check | Type | Severity | Left side | = | Right side | In force | Source |
|---|---|---|---|---|---|---|---|---|
| V-CAS-01 | Total assets equal total equity and total liabilities | Intra Report | Error | CAS-BS item 100 [TOTAL] | = | CAS-BS item 310 [TOTAL] | from 2026-01-01 | CA-F01 validation v0101 |
| V-CAS-02 | Profit for the year in the balance sheet equals the P&L statement | Cross Report | Error | CAS-BS item 240 [TOTAL] | = | CAS-PL item 120 [TOTAL] | from 2026-01-01 | Cross-template validation v0207 |
| V-CAS-03 | Movement in total equity equals profit for the period | Cross Period | Warning | CAS-BS item 300 [TOTAL] − CAS-BS item 300 [TOTAL] (previous period) | = | CAS-PL item 120 [TOTAL] − CAS-PL item 120 [TOTAL] (previous period) | from 2026-01-01 | Internal analytical check |

## 4. Limits of the validation model

The model expresses equalities between sums of cells, across reports and across two periods. It does not express
inequalities ("item A must not exceed item B"), conditional rules, or checks against external data. Those would
need an operator column on `validation_rule` and are listed in the Functional Design backlog.
