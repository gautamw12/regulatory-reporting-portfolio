# Mapping Specification — Multi-country Template Engine

| | |
|---|---|
| Document | 04 — Mapping specification |
| Metadata release | v1.1 |
| Generated from | Tables `report`, `report_column`, `report_line`, `line_mapping`, `line_formula` |

> Regenerate with `python src/build_docs.py`. This is the readable form of the metadata: review this, and you have reviewed what the engine runs.

How to read it

- **Data** lines are fed by ledger accounts. "Shown as" says whether debit or credit balances appear as positive figures.
- **Total** lines are built from other lines by the formula shown.
- A mapping such as `104500 [INDIVIDUAL]` takes only the rows of that account booked against that counterparty sector.
- Rows with a "Valid to" date are no longer in force after that date and are kept so that earlier periods can be reproduced.

## AST-BS — Astoria: Form AS-B1, Statement of financial position

Assets first. Columns split each line by residency of the counterparty.

Columns: **Residents** (residency = RES); **Non-residents** (residency = NONRES); **Total** (all rows)

| Item | Description | Type | Shown as | Fed by ledger accounts / formula | Valid from | Valid to |
|---|---|---|---|---|---|---|
| 1 | ASSETS | Header |  |  | 2026-01-01 |  |
| 1.1 | &nbsp;&nbsp;Cash and balances with central bank | Data | Debit + | 100100 to 101100 | 2026-01-01 |  |
| 1.2 | &nbsp;&nbsp;Amounts due from banks | Data | Debit + | 102100 to 102200 | 2026-01-01 |  |
| 1.3 | &nbsp;&nbsp;Debt securities | Total |  | 1.3.1 + 1.3.2 | 2026-01-01 |  |
| 1.3.1 | &nbsp;&nbsp;&nbsp;&nbsp;Government | Data | Debit + | 103100 | 2026-01-01 |  |
| 1.3.2 | &nbsp;&nbsp;&nbsp;&nbsp;Other issuers | Data | Debit + | 103200 | 2026-01-01 |  |
| 1.4 | &nbsp;&nbsp;Equity investments | Data | Debit + | 103300 | 2026-01-01 |  |
| 1.5 | &nbsp;&nbsp;Loans and advances to non-bank customers (gross) | Data | Debit + | 104100 to 104500 | 2026-01-01 |  |
| 1.6 | &nbsp;&nbsp;Less: allowances for credit losses | Data | Debit + | 104900 | 2026-01-01 |  |
| 1.7 | &nbsp;&nbsp;Derivative financial assets | Data | Debit + | 105100 | 2026-01-01 |  |
| 1.8 | &nbsp;&nbsp;Property, plant and equipment (net) | Data | Debit + | 106100 to 106900 | 2026-01-01 |  |
| 1.9 | &nbsp;&nbsp;Other assets | Data | Debit + | 107100 to 107200 | 2026-01-01 |  |
| 1.T | TOTAL ASSETS `TOTAL_ASSETS` | Total |  | 1.1 + 1.2 + 1.3 + 1.4 + 1.5 + 1.6 + 1.7 + 1.8 + 1.9 | 2026-01-01 |  |
| 2 | LIABILITIES | Header |  |  | 2026-01-01 |  |
| 2.1 | &nbsp;&nbsp;Deposits of non-bank customers | Total |  | 2.1.1 + 2.1.2 + 2.1.3 | 2026-01-01 |  |
| 2.1.1 | &nbsp;&nbsp;&nbsp;&nbsp;Demand deposits | Data | Credit + | 200100 | 2026-01-01 |  |
| 2.1.2 | &nbsp;&nbsp;&nbsp;&nbsp;Savings deposits | Data | Credit + | 200200 | 2026-01-01 |  |
| 2.1.3 | &nbsp;&nbsp;&nbsp;&nbsp;Fixed deposits | Data | Credit + | 200300 | 2026-01-01 |  |
| 2.2 | &nbsp;&nbsp;Amounts due to banks | Data | Credit + | 201100 | 2026-01-01 |  |
| 2.3 | &nbsp;&nbsp;Amounts due to head office and related corporations | Data | Credit + | 201200 | 2026-01-01 |  |
| 2.4 | &nbsp;&nbsp;Debt securities issued | Data | Credit + | 202100 | 2026-01-01 |  |
| 2.5 | &nbsp;&nbsp;Derivative financial liabilities | Data | Credit + | 203100 | 2026-01-01 |  |
| 2.6 | &nbsp;&nbsp;Other liabilities | Data | Credit + | 204100 to 204300 | 2026-01-01 |  |
| 2.T | TOTAL LIABILITIES | Total |  | 2.1 + 2.2 + 2.3 + 2.4 + 2.5 + 2.6 | 2026-01-01 |  |
| 3 | EQUITY | Header |  |  | 2026-01-01 |  |
| 3.1 | &nbsp;&nbsp;Head office funds / paid-up capital | Data | Credit + | 300100 | 2026-01-01 |  |
| 3.2 | &nbsp;&nbsp;Reserves | Data | Credit + | 300200 | 2026-01-01 |  |
| 3.3 | &nbsp;&nbsp;Retained earnings | Data | Credit + | 300300 | 2026-01-01 |  |
| 3.4 | &nbsp;&nbsp;Current year profit / (loss) | Data | Credit + | 400000 to 599999 | 2026-01-01 |  |
| 3.T | TOTAL EQUITY | Total |  | 3.1 + 3.2 + 3.3 + 3.4 | 2026-01-01 |  |
| 4.T | TOTAL LIABILITIES AND EQUITY `TOTAL_LIAB_EQUITY` | Total |  | 2.T + 3.T | 2026-01-01 |  |

## AST-PL — Astoria: Form AS-P1, Statement of profit or loss (year to date)

Net presentation with sub-totals for net interest income and net fee income.

Columns: **Year to date** (all rows)

| Item | Description | Type | Shown as | Fed by ledger accounts / formula | Valid from | Valid to |
|---|---|---|---|---|---|---|
| P1 | Interest income | Data | Credit + | 400100 to 400300 | 2026-01-01 |  |
| P2 | Interest expense | Data | Debit + | 500100 to 500300 | 2026-01-01 |  |
| P3 | Net interest income | Total |  | P1 − P2 | 2026-01-01 |  |
| P4 | Fee and commission income | Data | Credit + | 410100 to 410200 | 2026-01-01 |  |
| P5 | Fee and commission expense | Data | Debit + | 510100 | 2026-01-01 |  |
| P6 | Net fee and commission income | Total |  | P4 − P5 | 2026-01-01 |  |
| P7 | Net trading income | Data | Credit + | 420100 to 420200 | 2026-01-01 |  |
| P8 | Other operating income | Data | Credit + | 430100 | 2026-01-01 |  |
| P9 | Total operating income | Total |  | P3 + P6 + P7 + P8 | 2026-01-01 |  |
| P10 | Staff costs | Data | Debit + | 520100 | 2026-01-01 |  |
| P11 | Other operating expenses | Data | Debit + | 520200 to 520300 | 2026-01-01 |  |
| P12 | Total operating expenses | Total |  | P10 + P11 | 2026-01-01 |  |
| P13 | Operating profit before allowances | Total |  | − P12 + P9 | 2026-01-01 |  |
| P14 | Allowances for credit losses | Data | Debit + | 530100 | 2026-01-01 |  |
| P15 | Profit before tax | Total |  | P13 − P14 | 2026-01-01 |  |
| P16 | Income tax expense | Data | Debit + | 540100 | 2026-01-01 |  |
| P17 | Profit after tax `NET_PROFIT` | Total |  | P15 − P16 | 2026-01-01 |  |

## BOR-BS — Borealia: Return BO-AL1, Return of assets and liabilities

Liabilities first; capital and reserves are part of total liabilities. Columns split each line by currency.

Columns: **Local currency** (currency = LCY); **Foreign currencies** (currency = FCY); **Total** (all rows)

| Item | Description | Type | Shown as | Fed by ledger accounts / formula | Valid from | Valid to |
|---|---|---|---|---|---|---|
| I | I. LIABILITIES | Header |  |  | 2026-01-01 |  |
| L.1 | &nbsp;&nbsp;Capital and reserves | Total |  | L.1.1 + L.1.2 + L.1.3 | 2026-01-01 |  |
| L.1.1 | &nbsp;&nbsp;&nbsp;&nbsp;Paid-up capital | Data | Credit + | 300100 | 2026-01-01 |  |
| L.1.2 | &nbsp;&nbsp;&nbsp;&nbsp;Reserves and retained profits | Data | Credit + | 300200 to 300300 | 2026-01-01 |  |
| L.1.3 | &nbsp;&nbsp;&nbsp;&nbsp;Current profit / (loss) | Data | Credit + | 400000 to 599999 | 2026-01-01 |  |
| L.2 | &nbsp;&nbsp;Due to banks | Data | Credit + | 201100 | 2026-01-01 |  |
| L.3 | &nbsp;&nbsp;Due to group companies | Data | Credit + | 201200 | 2026-01-01 |  |
| L.4 | &nbsp;&nbsp;Deposits from customers | Total |  | L.4.1 + L.4.2 + L.4.3 | 2026-01-01 |  |
| L.4.1 | &nbsp;&nbsp;&nbsp;&nbsp;Demand deposits and current accounts | Data | Credit + | 200100 | 2026-01-01 |  |
| L.4.2 | &nbsp;&nbsp;&nbsp;&nbsp;Savings deposits | Data | Credit + | 200200 | 2026-01-01 |  |
| L.4.3 | &nbsp;&nbsp;&nbsp;&nbsp;Time, call and notice deposits | Data | Credit + | 200300 | 2026-01-01 |  |
| L.5 | &nbsp;&nbsp;Negotiable debt instruments issued | Data | Credit + | 202100 | 2026-01-01 |  |
| L.6 | &nbsp;&nbsp;Other liabilities | Data | Credit + | 203100 to 204300 | 2026-01-01 |  |
| L.T | TOTAL LIABILITIES `TOTAL_LIAB_EQUITY` | Total |  | L.1 + L.2 + L.3 + L.4 + L.5 + L.6 | 2026-01-01 |  |
| II | II. ASSETS | Header |  |  | 2026-01-01 |  |
| A.1 | &nbsp;&nbsp;Cash | Data | Debit + | 100100 | 2026-01-01 |  |
| A.2 | &nbsp;&nbsp;Due from central bank | Data | Debit + | 101100 | 2026-01-01 |  |
| A.3 | &nbsp;&nbsp;Due from banks | Data | Debit + | 102100 to 102200 | 2026-01-01 |  |
| A.4 | &nbsp;&nbsp;Government bills and bonds | Data | Debit + | 103100 | 2026-01-01 |  |
| A.5 | &nbsp;&nbsp;Other securities | Data | Debit + | 103200 to 103300 | 2026-01-01 |  |
| A.6 | &nbsp;&nbsp;Loans and advances to customers | Data | Debit + | 104100 to 104500 | 2026-01-01 | 2026-12-30 |
| A.6 | &nbsp;&nbsp;Loans and advances to customers | Total |  | A.6.1 + A.6.2 + A.6.3 + A.6.4 | 2026-12-31 |  |
| A.6.1 | &nbsp;&nbsp;&nbsp;&nbsp;Residential mortgage loans | Data | Debit + | 104100 | 2026-12-31 |  |
| A.6.2 | &nbsp;&nbsp;&nbsp;&nbsp;Other loans and advances to individuals | Data | Debit + | 104200; 104500 [INDIVIDUAL] | 2026-12-31 |  |
| A.6.3 | &nbsp;&nbsp;&nbsp;&nbsp;Loans and advances to corporates and other non-individual customers | Data | Debit + | 104300; 104500 [CORPORATE]; 104500 [NON_BANK_FI]; 104500 [GOVERNMENT]; 104500 [BANK] | 2026-12-31 |  |
| A.6.4 | &nbsp;&nbsp;&nbsp;&nbsp;Trade finance and trade bills | Data | Debit + | 104400 | 2026-12-31 |  |
| A.7 | &nbsp;&nbsp;Less: provisions | Data | Debit + | 104900 | 2026-01-01 |  |
| A.8 | &nbsp;&nbsp;Fixed assets (net) | Data | Debit + | 106100 to 106900 | 2026-01-01 |  |
| A.9 | &nbsp;&nbsp;Other assets | Data | Debit + | 105100; 107100 to 107200 | 2026-01-01 |  |
| A.T | TOTAL ASSETS `TOTAL_ASSETS` | Total |  | A.1 + A.2 + A.3 + A.4 + A.5 + A.6 + A.7 + A.8 + A.9 | 2026-01-01 |  |

## BOR-PL — Borealia: Return BO-PL1, Return of current year's profit and loss account

Year to date from the first day of the financial year.

Columns: **Year to date** (all rows)

| Item | Description | Type | Shown as | Fed by ledger accounts / formula | Valid from | Valid to |
|---|---|---|---|---|---|---|
| 1.1 | &nbsp;&nbsp;Interest income | Data | Credit + | 400100 to 400300 | 2026-01-01 |  |
| 1.2 | &nbsp;&nbsp;Interest expenses | Data | Debit + | 500100 to 500300 | 2026-01-01 |  |
| 1 | Net interest income | Total |  | 1.1 − 1.2 | 2026-01-01 |  |
| 2 | Gains less losses from trading | Data | Credit + | 420100 to 420200 | 2026-01-01 |  |
| 3.1 | &nbsp;&nbsp;Fees and commissions receivable | Data | Credit + | 410100 to 410200 | 2026-01-01 |  |
| 3.2 | &nbsp;&nbsp;Fees and commissions payable | Data | Debit + | 510100 | 2026-01-01 |  |
| 3 | Net fees and commissions | Total |  | 3.1 − 3.2 | 2026-01-01 |  |
| 4 | Other income | Data | Credit + | 430100 | 2026-01-01 |  |
| 5 | Total income | Total |  | 1 + 2 + 3 + 4 | 2026-01-01 |  |
| 6 | Staff expenses | Data | Debit + | 520100 | 2026-01-01 |  |
| 7 | Premises and equipment expenses | Data | Debit + | 520200 | 2026-01-01 |  |
| 8 | Other expenses | Data | Debit + | 520300 | 2026-01-01 |  |
| 9 | Net charge for provisions | Data | Debit + | 530100 | 2026-01-01 |  |
| 10 | Total expenses and other charges | Total |  | 6 + 7 + 8 + 9 | 2026-01-01 |  |
| 11 | Profit / (loss) before tax | Total |  | − 10 + 5 | 2026-01-01 |  |
| 12 | Net charge for tax | Data | Debit + | 540100 | 2026-01-01 |  |
| 13 | Profit / (loss) after tax `NET_PROFIT` | Total |  | 11 − 12 | 2026-01-01 |  |

## CAS-BS — Cascadia: Template CA-F01, Balance sheet statement

Single carrying-amount column. Securities, loans and deposits are broken down by counterparty sector.

Columns: **Carrying amount** (all rows)

| Item | Description | Type | Shown as | Fed by ledger accounts / formula | Valid from | Valid to |
|---|---|---|---|---|---|---|
| A | ASSETS | Header |  |  | 2026-01-01 |  |
| 010 | &nbsp;&nbsp;Cash, cash balances at central banks and other demand deposits | Data | Debit + | 100100 to 101100; 102100 | 2026-01-01 |  |
| 020 | &nbsp;&nbsp;Debt securities | Total |  | 021 + 022 + 023 + 024 | 2026-01-01 |  |
| 021 | &nbsp;&nbsp;&nbsp;&nbsp;General governments | Data | Debit + | 103100; 103200 [GOVERNMENT] | 2026-01-01 |  |
| 022 | &nbsp;&nbsp;&nbsp;&nbsp;Credit institutions | Data | Debit + | 103200 [BANK] | 2026-01-01 |  |
| 023 | &nbsp;&nbsp;&nbsp;&nbsp;Other financial corporations | Data | Debit + | 103200 [NON_BANK_FI] | 2026-01-01 |  |
| 024 | &nbsp;&nbsp;&nbsp;&nbsp;Non-financial corporations | Data | Debit + | 103200 [CORPORATE] | 2026-01-01 |  |
| 030 | &nbsp;&nbsp;Equity instruments | Data | Debit + | 103300 | 2026-01-01 |  |
| 040 | &nbsp;&nbsp;Loans and advances | Total |  | 041 + 042 + 043 + 044 + 045 + 046 | 2026-01-01 |  |
| 041 | &nbsp;&nbsp;&nbsp;&nbsp;Credit institutions | Data | Debit + | 102200 | 2026-01-01 |  |
| 042 | &nbsp;&nbsp;&nbsp;&nbsp;Other financial corporations | Data | Debit + | 104100 to 104500 [NON_BANK_FI] | 2026-01-01 |  |
| 043 | &nbsp;&nbsp;&nbsp;&nbsp;Non-financial corporations | Data | Debit + | 104100 to 104500 [CORPORATE] | 2026-01-01 |  |
| 044 | &nbsp;&nbsp;&nbsp;&nbsp;Households | Data | Debit + | 104100 to 104500 [INDIVIDUAL] | 2026-01-01 |  |
| 045 | &nbsp;&nbsp;&nbsp;&nbsp;General governments | Data | Debit + | 104100 to 104500 [GOVERNMENT] | 2026-01-01 |  |
| 046 | &nbsp;&nbsp;&nbsp;&nbsp;(-) Accumulated impairment | Data | Debit + | 104900 | 2026-01-01 |  |
| 050 | &nbsp;&nbsp;Derivatives | Data | Debit + | 105100 | 2026-01-01 |  |
| 060 | &nbsp;&nbsp;Tangible assets | Data | Debit + | 106100 to 106900 | 2026-01-01 |  |
| 070 | &nbsp;&nbsp;Other assets | Data | Debit + | 107100 to 107200 | 2026-01-01 |  |
| 100 | TOTAL ASSETS `TOTAL_ASSETS` | Total |  | 010 + 020 + 030 + 040 + 050 + 060 + 070 | 2026-01-01 |  |
| L | LIABILITIES | Header |  |  | 2026-01-01 |  |
| 110 | &nbsp;&nbsp;Deposits | Total |  | 111 + 112 + 113 + 114 + 115 + 116 | 2026-01-01 |  |
| 111 | &nbsp;&nbsp;&nbsp;&nbsp;Credit institutions | Data | Credit + | 201100 | 2026-01-01 |  |
| 112 | &nbsp;&nbsp;&nbsp;&nbsp;Group entities | Data | Credit + | 201200 | 2026-01-01 |  |
| 113 | &nbsp;&nbsp;&nbsp;&nbsp;General governments | Data | Credit + | 200100 to 200300 [GOVERNMENT] | 2026-01-01 |  |
| 114 | &nbsp;&nbsp;&nbsp;&nbsp;Other financial corporations | Data | Credit + | 200100 to 200300 [NON_BANK_FI] | 2026-01-01 |  |
| 115 | &nbsp;&nbsp;&nbsp;&nbsp;Non-financial corporations | Data | Credit + | 200100 to 200300 [CORPORATE] | 2026-01-01 |  |
| 116 | &nbsp;&nbsp;&nbsp;&nbsp;Households | Data | Credit + | 200100 to 200300 [INDIVIDUAL] | 2026-01-01 |  |
| 120 | &nbsp;&nbsp;Debt securities issued | Data | Credit + | 202100 | 2026-01-01 |  |
| 130 | &nbsp;&nbsp;Derivatives | Data | Credit + | 203100 | 2026-01-01 |  |
| 140 | &nbsp;&nbsp;Other liabilities | Data | Credit + | 204100 to 204300 | 2026-01-01 |  |
| 200 | TOTAL LIABILITIES | Total |  | 110 + 120 + 130 + 140 | 2026-01-01 |  |
| E | EQUITY | Header |  |  | 2026-01-01 |  |
| 210 | &nbsp;&nbsp;Capital | Data | Credit + | 300100 | 2026-01-01 |  |
| 220 | &nbsp;&nbsp;Other reserves | Data | Credit + | 300200 | 2026-01-01 |  |
| 230 | &nbsp;&nbsp;Retained earnings | Data | Credit + | 300300 | 2026-01-01 |  |
| 240 | &nbsp;&nbsp;Profit or loss for the year | Data | Credit + | 400000 to 599999 | 2026-01-01 |  |
| 300 | TOTAL EQUITY | Total |  | 210 + 220 + 230 + 240 | 2026-01-01 |  |
| 310 | TOTAL EQUITY AND TOTAL LIABILITIES `TOTAL_LIAB_EQUITY` | Total |  | 200 + 300 | 2026-01-01 |  |

## CAS-PL — Cascadia: Template CA-F02, Statement of profit or loss

Expense rows are shown in brackets in the label and reported as positive amounts.

Columns: **Current period** (all rows)

| Item | Description | Type | Shown as | Fed by ledger accounts / formula | Valid from | Valid to |
|---|---|---|---|---|---|---|
| 010 | Interest income | Data | Credit + | 400100 to 400300 | 2026-01-01 |  |
| 020 | (Interest expenses) | Data | Debit + | 500100 to 500300 | 2026-01-01 |  |
| 030 | Fee and commission income | Data | Credit + | 410100 to 410200 | 2026-01-01 |  |
| 040 | (Fee and commission expenses) | Data | Debit + | 510100 | 2026-01-01 |  |
| 050 | Gains or (-) losses on financial assets and liabilities held for trading, net | Data | Credit + | 420100 to 420200 | 2026-01-01 |  |
| 060 | Other operating income | Data | Credit + | 430100 | 2026-01-01 |  |
| 070 | TOTAL OPERATING INCOME, NET | Total |  | 010 − 020 + 030 − 040 + 050 + 060 | 2026-01-01 |  |
| 080 | (Administrative expenses) | Total |  | 081 + 082 | 2026-01-01 |  |
| 081 | &nbsp;&nbsp;(Staff expenses) | Data | Debit + | 520100 | 2026-01-01 |  |
| 082 | &nbsp;&nbsp;(Other administrative expenses) | Data | Debit + | 520200 to 520300 | 2026-01-01 |  |
| 090 | (Impairment on financial assets) | Data | Debit + | 530100 | 2026-01-01 |  |
| 100 | PROFIT OR (-) LOSS BEFORE TAX | Total |  | 070 − 080 − 090 | 2026-01-01 |  |
| 110 | (Tax expense) | Data | Debit + | 540100 | 2026-01-01 |  |
| 120 | PROFIT OR (-) LOSS FOR THE YEAR `NET_PROFIT` | Total |  | 100 − 110 | 2026-01-01 |  |

## Chart of accounts

| Account | Name | Class | Normal side |
|---|---|---|---|
| 100100 | Cash and coins | Asset | DR |
| 101100 | Balances with central bank | Asset | DR |
| 102100 | Placements with banks - nostro and call | Asset | DR |
| 102200 | Placements with banks - term | Asset | DR |
| 103100 | Government securities | Asset | DR |
| 103200 | Other debt securities | Asset | DR |
| 103300 | Equity investments | Asset | DR |
| 104100 | Residential mortgage loans | Asset | DR |
| 104200 | Other personal loans | Asset | DR |
| 104300 | Corporate term loans | Asset | DR |
| 104400 | Trade finance and bills | Asset | DR |
| 104500 | Overdrafts | Asset | DR |
| 104900 | Allowance for loan losses | Asset | CR |
| 105100 | Derivative financial assets | Asset | DR |
| 106100 | Property and equipment - cost | Asset | DR |
| 106900 | Accumulated depreciation | Asset | CR |
| 107100 | Accrued interest receivable | Asset | DR |
| 107200 | Other assets | Asset | DR |
| 200100 | Demand deposits | Liability | CR |
| 200200 | Savings deposits | Liability | CR |
| 200300 | Time deposits | Liability | CR |
| 201100 | Deposits and balances of banks | Liability | CR |
| 201200 | Amounts due to head office and group | Liability | CR |
| 202100 | Debt securities issued | Liability | CR |
| 203100 | Derivative financial liabilities | Liability | CR |
| 204100 | Accrued interest payable | Liability | CR |
| 204200 | Other liabilities | Liability | CR |
| 204300 | Current tax payable | Liability | CR |
| 300100 | Share capital / head office capital | Equity | CR |
| 300200 | Statutory and other reserves | Equity | CR |
| 300300 | Retained earnings brought forward | Equity | CR |
| 400100 | Interest income - loans | Income | CR |
| 400200 | Interest income - securities | Income | CR |
| 400300 | Interest income - banks | Income | CR |
| 410100 | Fee and commission income - lending | Income | CR |
| 410200 | Fee and commission income - other services | Income | CR |
| 420100 | Net trading income - foreign exchange | Income | CR |
| 420200 | Net trading income - securities and derivatives | Income | CR |
| 430100 | Other operating income | Income | CR |
| 500100 | Interest expense - deposits | Expense | DR |
| 500200 | Interest expense - banks and group | Expense | DR |
| 500300 | Interest expense - debt issued | Expense | DR |
| 510100 | Fee and commission expense | Expense | DR |
| 520100 | Staff costs | Expense | DR |
| 520200 | Premises and equipment | Expense | DR |
| 520300 | Other operating expenses | Expense | DR |
| 530100 | Impairment charge on loans | Expense | DR |
| 540100 | Income tax expense | Expense | DR |
